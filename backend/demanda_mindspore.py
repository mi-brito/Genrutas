"""
Pronóstico de demanda diaria con MindSpore, el framework de IA de Huawei.

Es una red neuronal pequeña (perceptrón multicapa) que aprende la afluencia diaria de
Metro Universidad + Copilco a partir de las mismas variables que el modelo de gradient
boosting (día de la semana, periodo escolar, festivos, estacionalidad y clima).

Tiene la misma interfaz que un regresor de scikit-learn (fit / predict), así que
demanda_cu.ModeloDemanda puede usarlo sin cambiar nada más. Corre en CPU; en Huawei Cloud
puede entrenarse igual en un ECS o como trabajo de entrenamiento de ModelArts.
"""

import numpy as np

try:
    import mindspore as ms
    from mindspore import nn, ops, Tensor
    DISPONIBLE = True
except ImportError:  # sin MindSpore instalado, demanda_cu vuelve a scikit-learn
    DISPONIBLE = False


# Columnas de demanda_cu.COLUMNAS: dia_semana, periodo, semana_semestre, festivo,
# dia_anio_sen, dia_anio_cos, anio, lluvia_mm, temp_c
_DIA, _PERIODO, _SEMANA, _FESTIVO, _SEN, _COS, _ANIO = range(7)


def _codificar(X, estadisticas=None, interacciones=False):
    """Convierte las variables del día en entradas para la red: one-hot para día de la semana
    y periodo, y escala de 0 a 1 o estandarizada para lo demás. Los NaN del clima se
    reemplazan por el promedio del entrenamiento."""
    X = np.asarray(X, dtype=float)
    columnas = [
        np.eye(7)[X[:, _DIA].astype(int)],
        np.eye(3)[X[:, _PERIODO].astype(int)],
        (X[:, _SEMANA] / 18.0)[:, None],
        X[:, _FESTIVO][:, None],
        X[:, _SEN][:, None],
        X[:, _COS][:, None],
        ((X[:, _ANIO] - 2022.0) / 4.0)[:, None],
    ]
    if interacciones:  # día de la semana × periodo escolar (21 combinaciones)
        dia, periodo = X[:, _DIA].astype(int), X[:, _PERIODO].astype(int)
        columnas.append(np.eye(21)[dia * 3 + periodo])
    clima = X[:, 7:]
    if estadisticas is None:
        media = np.nanmean(clima, axis=0) if clima.size else np.zeros(clima.shape[1])
        desv = np.nanstd(clima, axis=0) if clima.size else np.ones(clima.shape[1])
        estadisticas = (np.nan_to_num(media), np.where(desv > 0, desv, 1.0))
    if clima.shape[1]:
        media, desv = estadisticas
        clima = np.where(np.isnan(clima), media, clima)
        columnas.append((clima - media) / desv)
    return np.hstack(columnas).astype(np.float32), estadisticas


if DISPONIBLE:
    class _Red(nn.Cell):
        def __init__(self, entradas, ocultas=64):
            super().__init__()
            self.capas = nn.SequentialCell([
                nn.Dense(entradas, ocultas), nn.ReLU(),
                nn.Dense(ocultas, ocultas), nn.ReLU(),
                nn.Dense(ocultas, 1),
            ])

        def construct(self, x):
            return self.capas(x)


class RegresorMindSpore:
    """Regresor con interfaz de scikit-learn entrenado con MindSpore.

    Aprende log(afluencia) estandarizado con error cuadrático medio, optimizador Adam y paro
    temprano sobre el último 10% del entrenamiento.
    """

    def __init__(self, epocas=1500, tasa=3e-3, ocultas=64, semilla=0, paciencia=150, perdida="mse",
                 validacion=0.1, interacciones=False):
        if not DISPONIBLE:
            raise ImportError("MindSpore no está instalado (pip install mindspore)")
        self.epocas, self.tasa, self.ocultas = epocas, tasa, ocultas
        self.semilla, self.paciencia = semilla, paciencia
        self.tipo_perdida, self.validacion, self.interacciones = perdida, validacion, interacciones
        self.red = None

    def fit(self, X, y):
        ms.set_seed(self.semilla)
        np.random.seed(self.semilla)
        ms.set_context(mode=ms.PYNATIVE_MODE, device_target="CPU")

        entradas, self.estadisticas = _codificar(X, interacciones=self.interacciones)
        objetivo = np.log(np.asarray(y, dtype=float))
        self.media_y, self.desv_y = objetivo.mean(), objetivo.std() or 1.0
        objetivo = ((objetivo - self.media_y) / self.desv_y).astype(np.float32)[:, None]

        # Paro temprano: el último 10% (en orden de fechas) se usa para elegir la mejor época.
        corte = int(len(entradas) * (1 - self.validacion)) if self.validacion else len(entradas)
        x_ent, y_ent = Tensor(entradas[:corte]), Tensor(objetivo[:corte])
        x_val, y_val = (Tensor(entradas[corte:]), objetivo[corte:]) if corte < len(entradas) else (x_ent, objetivo[:corte])

        self.red = _Red(entradas.shape[1], self.ocultas)
        optimizador = nn.Adam(self.red.trainable_params(), learning_rate=self.tasa, weight_decay=1e-4)
        perdida = nn.L1Loss() if self.tipo_perdida == "l1" else nn.MSELoss()

        def paso(x, y):
            return perdida(self.red(x), y)

        gradiente = ms.value_and_grad(paso, None, optimizador.parameters)

        mejor, mejores_pesos, sin_mejora = np.inf, None, 0
        for _ in range(self.epocas):
            self.red.set_train(True)
            _, grads = gradiente(x_ent, y_ent)
            optimizador(grads)
            self.red.set_train(False)
            error = float(np.mean(np.abs(self.red(x_val).asnumpy() - y_val)))
            if error < mejor - 1e-5:
                mejor, sin_mejora = error, 0
                mejores_pesos = {p.name: p.asnumpy().copy() for p in self.red.get_parameters()}
            else:
                sin_mejora += 1
                if sin_mejora > self.paciencia:
                    break
        if mejores_pesos:
            for p in self.red.get_parameters():
                p.set_data(Tensor(mejores_pesos[p.name]))
        return self

    def predict(self, X):
        entradas, _ = _codificar(X, self.estadisticas, self.interacciones)
        self.red.set_train(False)
        salida = self.red(Tensor(entradas)).asnumpy()[:, 0]
        return np.exp(salida * self.desv_y + self.media_y)

    def guardar(self, ruta):
        """Guarda los pesos en formato de checkpoint de MindSpore (para ModelArts u OBS)."""
        ms.save_checkpoint(self.red, ruta)


class RegresorPromedio:
    """Promedio de dos regresores (por ejemplo gradient boosting + MindSpore)."""

    def __init__(self, *regresores):
        self.regresores = regresores

    def fit(self, X, y):
        for r in self.regresores:
            r.fit(X, y)
        return self

    def predict(self, X):
        return np.mean([r.predict(X) for r in self.regresores], axis=0)
