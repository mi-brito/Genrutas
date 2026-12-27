"""Prueba de arranque en frío: ¿se puede estimar la demanda de una estación que el modelo
nunca vio, solo con las características del lugar?

Validación cruzada por estación (10 partes, repetida con 3 semillas): en cada vuelta se
esconde ~10% de las estaciones, se entrena con el resto y se mide el error en las escondidas.
"""
import sys
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import KFold

import mindspore as ms
from mindspore import nn, ops, Tensor

ms.set_context(mode=ms.GRAPH_MODE, device_target="CPU")

t = pd.read_csv("estaciones.csv")
CONTEOS = ["rutas_microbus", "rutas_rtp", "rutas_metrobus", "paradas_bus", "escuelas", "universidades",
           "salud", "comida", "mercados", "bancos", "templos", "comercios", "oficinas", "pob_1km", "pob_2km"]
OTRAS = ["n_lineas", "terminal", "dist_zocalo", "lat", "lon"]
X = np.column_stack([np.log1p(t[CONTEOS].values), t[OTRAS].values]).astype(np.float32)
y = np.log(t["afluencia_habil"].values).astype(np.float32)
lat, lon = t["lat"].values, t["lon"].values


def km(a1, o1, a2, o2):
    a1, o1, a2, o2 = map(np.radians, (a1, o1, a2, o2))
    h = np.sin((a2 - a1) / 2) ** 2 + np.cos(a1) * np.cos(a2) * np.sin((o2 - o1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(h))


class Red(nn.Cell):
    def __init__(self, n, h=32):
        super().__init__()
        self.f = nn.SequentialCell(nn.Dense(n, h), nn.ReLU(), nn.Dense(h, h), nn.ReLU(), nn.Dense(h, 1))

    def construct(self, x):
        return self.f(x).squeeze(-1)


def mindspore_fit_predict(Xtr, ytr, Xte, semillas=(0, 1, 2, 3, 4), epocas=800):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-6
    ym, ys = ytr.mean(), ytr.std()
    xtr = Tensor((Xtr - mu) / sd)
    ttr = Tensor((ytr - ym) / ys)
    xte = Tensor((Xte - mu) / sd)
    preds = []
    for s in semillas:
        ms.set_seed(s)
        red = Red(Xtr.shape[1])
        opt = nn.Adam(red.trainable_params(), learning_rate=3e-3, weight_decay=1e-2)
        paso = nn.TrainOneStepCell(nn.WithLossCell(red, nn.MSELoss()), opt)
        paso.set_train()
        for _ in range(epocas):
            paso(xtr, ttr)
        red.set_train(False)
        preds.append(red(xte).asnumpy() * ys + ym)
    return np.mean(preds, axis=0)


def evalua(nombre, real_log, pred_log):
    r, p = np.exp(real_log), np.exp(pred_log)
    ape = np.abs(p - r) / r
    return {"modelo": nombre, "error_medio_%": 100 * ape.mean(), "error_mediano_%": 100 * np.median(ape),
            "dentro_de_±30%": 100 * np.mean(ape <= 0.3)}


preds = {k: np.zeros((3, len(y))) for k in ["mediana", "vecinas", "gradient_boosting", "mindspore", "promedio_gb_ms"]}
for rep, semilla in enumerate([0, 1, 2]):
    for tr, te in KFold(10, shuffle=True, random_state=semilla).split(X):
        preds["mediana"][rep, te] = np.median(y[tr])
        for i in te:
            d = km(lat[i], lon[i], lat[tr], lon[tr])
            preds["vecinas"][rep, i] = y[tr][np.argsort(d)[:3]].mean()
        gb = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, min_samples_leaf=8,
                                           l2_regularization=1.0, random_state=0).fit(X[tr], y[tr])
        preds["gradient_boosting"][rep, te] = gb.predict(X[te])
        preds["mindspore"][rep, te] = mindspore_fit_predict(X[tr], y[tr], X[te])
        preds["promedio_gb_ms"][rep, te] = (preds["gradient_boosting"][rep, te] + preds["mindspore"][rep, te]) / 2
    print("repetición", rep + 1, "lista", file=sys.stderr, flush=True)

filas = []
for k, P in preds.items():
    rs = [evalua(k, y, P[r]) for r in range(3)]
    filas.append({c: (np.mean([x[c] for x in rs]) if c != "modelo" else k) for c in rs[0]})
res = pd.DataFrame(filas).round(1)
print(res.to_string(index=False))
res.to_csv("resultados_frio.csv", index=False)
np.save("preds_frio.npy", {k: v.mean(0) for k, v in preds.items()}, allow_pickle=True)
