"""Prueba "pocos días": con solo 2 semanas de conteo en un lugar nuevo, ¿se puede pronosticar
la demanda diaria del resto del año?

- El modelo aprende de las estaciones de entrenamiento (2022-2025) cómo cambia la demanda
  respecto al nivel de cada estación: día de la semana, días festivos, Semana Santa,
  vacaciones de verano y de fin de año, temporada, y el tipo de estación.
- Para una estación que nunca vio, usa 2 semanas normales de 2026 (2 al 15 de febrero) para
  estimar su nivel, y pronostica del 16 de febrero al 30 de noviembre de 2026.
- Referencia: lo que haría un planificador con esas 2 semanas: el promedio de cada día de la
  semana observado en ellas.
"""
import sys
from datetime import date, timedelta
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import KFold
import mindspore as ms
from mindspore import nn, Tensor

from caracteristicas import afluencia

ms.set_context(mode=ms.GRAPH_MODE, device_target="CPU")

CAL_INI, CAL_FIN = pd.Timestamp("2026-02-02"), pd.Timestamp("2026-02-15")
PRU_INI, PRU_FIN = pd.Timestamp("2026-02-16"), pd.Timestamp("2026-11-30")


def pascua(a):
    """Domingo de Pascua (algoritmo anónimo gregoriano)."""
    b, c = divmod(a, 100)
    d = (19 * (a % 19) + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - (c % 4)) % 7
    f = d + e - 7 * ((a % 19 + 11 * d + 22 * e) // 451) + 114
    return date(a, f // 31, f % 31 + 1)


def n_lunes(a, mes, n):
    d = date(a, mes, 1)
    d += timedelta(days=(0 - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def festivos(a):
    return {date(a, 1, 1), n_lunes(a, 2, 1), n_lunes(a, 3, 3), date(a, 5, 1), date(a, 9, 16),
            n_lunes(a, 11, 3), date(a, 12, 25)}


def calendario(fechas):
    f = pd.DatetimeIndex(fechas)
    dow = f.dayofweek.values
    X = np.zeros((len(f), 7), np.float32)
    X[np.arange(len(f)), dow] = 1
    doy = f.dayofyear.values
    fest = np.array([d.date() in festivos(d.year) for d in f])
    sem_santa = np.array([0 <= (pascua(d.year) - d.date()).days <= 3 for d in f])
    sem_pascua = np.array([-7 <= (pascua(d.year) - d.date()).days <= 9 for d in f])
    verano = np.array([(d.month == 7 and d.day >= 13) or d.month == 8 and d.day <= 20 for d in f])
    invierno = np.array([(d.month == 12 and d.day >= 18) or (d.month == 1 and d.day <= 6) for d in f])
    extra = np.column_stack([np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25),
                             fest, sem_santa, sem_pascua, verano, invierno]).astype(np.float32)
    return np.hstack([X, extra])


def prepara():
    diario = afluencia()
    diario = diario[diario.afluencia > 100].copy()
    est = pd.read_csv("estaciones.csv")
    diario = diario[diario.k.isin(est.k)]
    CONT = ["rutas_microbus", "paradas_bus", "escuelas", "universidades", "comercios", "oficinas", "comida"]
    fe = np.column_stack([np.log1p(est[CONT].values), est[["n_lineas", "terminal", "dist_zocalo"]].values])
    fe = (fe - fe.mean(0)) / (fe.std(0) + 1e-6)
    fe = pd.DataFrame(fe.astype(np.float32), index=est.k)
    return diario, fe


def entrena_mindspore(X, y, semilla=0, pasos=600):
    ms.set_seed(semilla)

    class Red(nn.Cell):
        def __init__(self, n, h=64):
            super().__init__()
            self.f = nn.SequentialCell(nn.Dense(n, h), nn.ReLU(), nn.Dense(h, h), nn.ReLU(), nn.Dense(h, 1))

        def construct(self, x):
            return self.f(x).squeeze(-1)

    red = Red(X.shape[1])
    opt = nn.Adam(red.trainable_params(), learning_rate=3e-3, weight_decay=1e-4)
    paso = nn.TrainOneStepCell(nn.WithLossCell(red, nn.L1Loss()), opt)
    paso.set_train()
    rng = np.random.default_rng(semilla)
    for _ in range(pasos):
        i = rng.choice(len(X), 8192, replace=False)
        paso(Tensor(X[i]), Tensor(y[i]))
    red.set_train(False)
    return lambda Z: red(Tensor(Z)).asnumpy()


def main():
    diario, fe = prepara()
    estaciones = np.array(sorted(diario.k.unique()))
    diario["anio"] = diario.fecha.dt.year
    # Objetivo de entrenamiento: log(afluencia / media de la estación en ese año)
    ent = diario[(diario.fecha >= "2022-01-01") & (diario.fecha <= "2025-12-31")].copy()
    ent["nivel"] = ent.groupby(["k", "anio"]).afluencia.transform("mean")
    ent["r"] = np.log(ent.afluencia / ent.nivel)

    especiales = []
    res = {"referencia_2_semanas": [], "gradient_boosting": [], "mindspore": [], "promedio_gb_ms": []}
    for parte, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=0).split(estaciones)):
        e_tr, e_te = estaciones[tr], estaciones[te]
        d = ent[ent.k.isin(e_tr)]
        X = np.hstack([calendario(d.fecha), fe.loc[d.k].values])
        y = d.r.values.astype(np.float32)
        gb = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.1, loss="absolute_error",
                                           random_state=0).fit(X, y)
        red = entrena_mindspore(X, y)
        for k in e_te:
            s = diario[diario.k == k].set_index("fecha").afluencia
            cal = s[CAL_INI:CAL_FIN]
            pru = s[PRU_INI:PRU_FIN]
            if len(cal) < 10 or len(pru) < 150:
                continue
            # Referencia: promedio de cada día de la semana en las 2 semanas de conteo
            por_dia = cal.groupby(cal.index.dayofweek).mean()
            ref = np.array([por_dia.get(w, cal.mean()) for w in pru.index.dayofweek])
            Xc = np.hstack([calendario(cal.index), np.tile(fe.loc[k].values, (len(cal), 1))])
            Xp = np.hstack([calendario(pru.index), np.tile(fe.loc[k].values, (len(pru), 1))])
            dow_c, dow_p = cal.index.dayofweek.values, pru.index.dayofweek.values
            esp = (Xp[:, 9:14].sum(1) > 0)  # festivo, Semana Santa, Pascua, verano, invierno
            especiales.append(esp)
            hib = {}
            for nombre, f in [("gradient_boosting", gb.predict), ("mindspore", red)]:
                rc, rp = np.exp(f(Xc)), np.exp(f(Xp))
                base_dow = np.array([rc[dow_c == w].mean() if (dow_c == w).any() else rc.mean() for w in dow_p])
                hib[nombre] = np.where(esp, ref * rp / base_dow, ref)
                res[nombre].append(np.abs(hib[nombre] - pru.values) / pru.values)
            prom = (hib["gradient_boosting"] + hib["mindspore"]) / 2
            res["promedio_gb_ms"].append(np.abs(prom - pru.values) / pru.values)
            res["referencia_2_semanas"].append(np.abs(ref - pru.values) / pru.values)
        print("parte", parte + 1, "lista", file=sys.stderr, flush=True)

    filas = []
    for k, v in res.items():
        por_est = np.array([x.mean() for x in v])
        todo = np.concatenate(v)
        m_esp = np.concatenate(especiales)
        filas.append({"modelo": k, "estaciones": len(v), "error_diario_medio_%": 100 * todo.mean(),
                      "error_diario_mediano_%": 100 * np.median(todo),
                      "error_medio_dias_normales_%": 100 * todo[~m_esp].mean(),
                      "error_medio_dias_especiales_%": 100 * todo[m_esp].mean(),
                      "estaciones_donde_gana_a_referencia_%": np.nan})
    base = np.array([x.mean() for x in res["referencia_2_semanas"]])
    for f in filas:
        if f["modelo"] != "referencia_2_semanas":
            f["estaciones_donde_gana_a_referencia_%"] = 100 * np.mean(
                np.array([x.mean() for x in res[f["modelo"]]]) < base)
    out = pd.DataFrame(filas).round(1)
    print(out.to_string(index=False))
    out.to_csv("resultados_pocos_dias.csv", index=False)


if __name__ == "__main__":
    main()
