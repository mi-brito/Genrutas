
import io
import json
import math
import os
import random
from collections import namedtuple
from datetime import datetime, time, timedelta

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from urllib.parse import urlencode
from urllib.request import urlopen, Request


def cargar_dotenv_simple(ruta='.env'):
    """Carga variables desde un archivo .env si existe, sin dependencia externa."""
    if not os.path.exists(ruta):
        return
    with open(ruta, 'r', encoding='utf-8') as archivo:
        for linea in archivo:
            linea = linea.strip()
            if not linea or linea.startswith('#') or '=' not in linea:
                continue
            clave, valor = linea.split('=', 1)
            clave = clave.strip()
            valor = valor.strip().strip('"').strip("'")
            os.environ.setdefault(clave, valor)


cargar_dotenv_simple()

def crear_matriz_de_distancias_y_tiempos(coordenadas):
    """
    Solicita a la API de Mapbox las matrices de distancias (en metros) y
    tiempos de viaje (en segundos), formateando correctamente las coordenadas
    para evitar el error 422.
    """
    mapbox_api_key = os.getenv("MAPBOX_API_KEY")
    if not mapbox_api_key:
        print("ADVERTENCIA: No se encontró MAPBOX_API_KEY.")
        return None, None

    # --- LÓGICA DE FORMATEO DE COORDENADAS ---
    # Mapbox requiere formato "longitud,latitud" (lon,lat).
    # Tu algoritmo guarda las coordenadas en una estructura anidada donde:
    # c[0][0] es latitud y c[0][1] es longitud.
    try:
        coords_str = ";".join([f"{c[0][1]},{c[0][0]}" for c in coordenadas])
    except (TypeError, IndexError):
        print("Advertencia: Estructura de coordenadas inesperada. Intentando formato plano...")
        # Fallback por si la estructura cambia a una lista simple de tuplas
        try:
            coords_str = ";".join([f"{lon},{lat}" for lat, lon in coordenadas])
        except Exception as e:
             print(f"ERROR CRÍTICO: No se pudieron formatear las coordenadas: {e}")
             return None, None

    # Construcción de la URL solicitando distancia y duración
    url = f"https://api.mapbox.com/directions-matrix/v1/mapbox/driving/{coords_str}"
    params = {
        'access_token': mapbox_api_key,
        'annotations': 'distance,duration'
    }

    try:
        query = urlencode(params)
        request = Request(f"{url}?{query}", headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode('utf-8'))

        if data.get('code') == 'Ok' and 'distances' in data and 'durations' in data:
            print("Matrices de distancias y tiempos creadas exitosamente.")
            # Devuelve: (matriz_distancias, matriz_tiempos)
            return data['distances'], data['durations']
        else:
            print(f"ERROR MAPBOX: {data.get('message', 'Respuesta incompleta')}")
            return None, None

    except Exception as e:
        print(f"ERROR DE CONEXIÓN con Mapbox: {e}")
        return None, None
    

def crear_matriz_haversine(coordenadas, factor_desvio=1.3, velocidad_kmh=20.0):
    """
    Alternativa sin API externa: distancia en línea recta (haversine) multiplicada
    por un factor de desvío urbano, y tiempo con una velocidad promedio.
    Se usa cuando no hay MAPBOX_API_KEY o cuando hay más de 25 puntos
    (límite de la Matrix API de Mapbox). Devuelve metros y segundos.
    """
    radio_tierra_m = 6371000.0
    puntos = [c[0] for c in coordenadas]
    n = len(puntos)
    distancias = [[0.0] * n for _ in range(n)]
    tiempos = [[0.0] * n for _ in range(n)]
    velocidad_ms = velocidad_kmh * 1000.0 / 3600.0
    for i in range(n):
        lat1, lon1 = math.radians(puntos[i][0]), math.radians(puntos[i][1])
        for j in range(n):
            if i == j:
                continue
            lat2, lon2 = math.radians(puntos[j][0]), math.radians(puntos[j][1])
            a = (math.sin((lat2 - lat1) / 2) ** 2
                 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
            d = 2 * radio_tierra_m * math.asin(math.sqrt(a)) * factor_desvio
            distancias[i][j] = d
            tiempos[i][j] = d / velocidad_ms
    return distancias, tiempos


def obtener_matrices(coordenadas, velocidad_kmh=20.0):
    """Usa Mapbox si hay llave y caben los puntos; si no, la alternativa haversine."""
    if os.getenv("MAPBOX_API_KEY") and len(coordenadas) <= 25:
        distancias, tiempos = crear_matriz_de_distancias_y_tiempos(coordenadas)
        if distancias and tiempos:
            return distancias, tiempos, "mapbox"
    distancias, tiempos = crear_matriz_haversine(coordenadas, velocidad_kmh=velocidad_kmh)
    return distancias, tiempos, "haversine"


# --- Función para preparar los datos del frontend para el algoritmo ---
def preparar_datos_para_algoritmo(nodos, capacidad_vehiculo, ventana_tiempo, num_camiones):
    """
    Transforma los datos recibidos del frontend (nodos, capacidad, ventana de tiempo)
    al formato que requiere el algoritmo NSGA-II.
    """
    # Número de nodos (incluyendo el depósito)
    num_nodos = len(nodos)
    # Número de camiones (puedes ajustar si tu frontend lo envía diferente)
    num_camiones = num_camiones  # Valor por defecto, cámbialo si lo recibes del frontend
    # Capacidad de cada camión
    capacidad = capacidad_vehiculo
    # Coordenadas y demanda de cada nodo: [( (x, y), demanda ), ...]
    coordenadas = []
    for nodo in nodos:
        coordenadas.append([(nodo['lat'], nodo['lng']), nodo.get('demanda', 0)])
    # Horario (ventana de tiempo)
    horario = ventana_tiempo
    return num_nodos, num_camiones, capacidad, coordenadas, horario
# --- Función para generar gráficas y subirlas a Azure Blob Storage ---
import io
def generar_graficas_y_subir(final_population, blob_service_client, container_name):
    """
    Genera las gráficas de resultados y las sube a Azure Blob Storage, devolviendo las URLs públicas.
    """
    urls = {}
    # Crear el contenedor si no existe
    try:
        blob_service_client.create_container(container_name)
    except Exception:
        pass  # El contenedor ya existe

    # Gráfica 1: Progreso de la optimización (mejor, peor, promedio)
    plt.figure()
    x_generacion = np.linspace(0, 100, 100)
    plt.plot(x_generacion, y_mejor, label='Best')
    plt.plot(x_generacion, y_peor, label='Worst')
    plt.plot(x_generacion, y_promedio, label='Average')
    plt.title('NSGA-II route optimization')
    plt.xlabel('Generation')
    plt.ylabel('Fitness')
    plt.legend(loc='upper right')
    plt.xlim(1,100)
    buffer1 = io.BytesIO()
    plt.savefig(buffer1, format='png')
    plt.close()
    buffer1.seek(0)
    nombre_blob1 = 'optimizacion_progreso.png'
    blob_client1 = blob_service_client.get_blob_client(container=container_name, blob=nombre_blob1)
    blob_client1.upload_blob(buffer1, overwrite=True)
    url1 = blob_client1.url
    urls['optimizacion_progreso'] = url1

    # Gráfica 2: Soluciones finales (carga vs distancia)
    plt.figure()
    for x, y in zip(cargas_soluciones, trayectos_soluciones):
        plt.scatter(x, y, color='blue', marker='o')
    plt.title('Load and distance of the solutions')
    plt.xlabel('Load')
    plt.ylabel('Distance')
    buffer2 = io.BytesIO()
    plt.savefig(buffer2, format='png')
    plt.close()
    buffer2.seek(0)
    nombre_blob2 = 'soluciones_finales.png'
    blob_client2 = blob_service_client.get_blob_client(container=container_name, blob=nombre_blob2)
    blob_client2.upload_blob(buffer2, overwrite=True)
    url2 = blob_client2.url
    urls['soluciones_finales'] = url2

    return urls
from collections import namedtuple
import csv
import math
import os
import sys
import random
import numpy as np
from time import perf_counter
from datetime import datetime, time, timedelta

import pandas as pd

# Nueva tupla de tipo Individuo que tiene su solucion y la evaluacion de la solucion
Individuo = namedtuple('Individuo', ['solucion', 'evaluacion', 'evaluacion_trayecto', 'evaluacion_energia', 'evaluacion_tiempo', 'dominacion', 'distancia'])

# Matrices y mapeos globales usados durante la evaluación.
# Se cargan en alg_NSGA2() para que las funciones internas no tengan que
# cambiar de firma en cascada.
MATRIZ_DISTANCIAS_GLOBAL = None
COORD_A_INDICE_GLOBAL = {}

# Para la graficas
y_mejor = []
y_mejor_actual = []
y_promedio = []
y_peor = [] 
y_peor_actual = []
trayectos_soluciones = []
cargas_soluciones = []
tiempos_soluciones = []


# Lectura de un archivo .txt para recuperar datos para el problema
def leer_archivo(ruta_archivo):    
    coordenadas = []
    num_camiones = 0
    num_nodos = 0
    capacidad_camion = 0        

    with open(ruta_archivo, 'r') as archivo:
        # Leer todas las líneas en una lista
        lineas = archivo.readlines()
    
    with open(ruta_archivo, 'r') as archivo:        
        lim_inf_coordenadas = 0
        lim_sup_coordenadas = 0
        lim_inf_residuos = 0
        lim_sup_residuos = 0
        num_linea = 0
        
        for linea in archivo:
            num_linea += 1
            linea = linea.strip()

            # Recuperamos la cantidad de camiones
            if linea.startswith('NAME'):
                num = linea.find('k')
                num_camiones = linea[num+1:]
            # Recuperamos la capacidad de cada camion
            elif linea.startswith('CAPACITY'):
                _, _, capacidad_camion = linea.split()
            # Recuperamos la cantidad de nodos
            elif linea.startswith('DIMENSION'):
                _, _, num_nodos = linea.split()
            # Guardamos el numero de linea donde comienza una seccion del archivo
            elif linea.startswith('NODE_COORD_SECTION'):
                lim_inf_coordenadas = num_linea
            # Guardamos el numero de linea donde termina una seccion del archivo y comienza otra seccion del archivo
            elif linea.startswith('DEMAND_SECTION'):
                lim_sup_coordenadas = num_linea - 2
                lim_inf_residuos = num_linea
            # Guardamos el numero de linea donde termina la otra seccion del archivo
            elif linea.startswith('DEPOT_SECTION'):                
                lim_sup_residuos = num_linea - 2 
            else:
                continue            
    
    # Filtrar las líneas deseadas
    lineas_deseadas = [linea for i, linea in enumerate(lineas) if i >= lim_inf_coordenadas and i <= lim_sup_coordenadas]
    # Recuperar coordenadas
    for linea in lineas_deseadas:
        _, x, y = linea.split()
        coordenadas.append([(int(x),int(y)), 0])

    # Filtrar las líneas deseadas
    lineas_deseadas = [linea for i, linea in enumerate(lineas) if i >= lim_inf_residuos and i <= lim_sup_residuos]
    num_linea = 0
    # Recuperar cantidad de residuos acumulados de cada contenedor
    for linea in lineas_deseadas:
        _, residuos = linea.split()
        coordenadas[num_linea][1] = int(residuos)
        num_linea += 1

    return num_nodos, num_camiones, capacidad_camion, coordenadas

# Divide un periodo de tiempo en periodos de tiempo iguales
def dividir_horas(intervalos, horario):
    hora_inicio_dt = datetime.strptime(horario[0], "%H:%M:%S")
    hora_fin_dt = datetime.strptime(horario[1], "%H:%M:%S")

    duracion = hora_fin_dt - hora_inicio_dt
    intervalo_duracion = duracion / intervalos
    periodos = []

    inicio_intervalo = hora_inicio_dt
    for _ in range(intervalos):
        fin_intervalo = inicio_intervalo + intervalo_duracion
        periodos.append((inicio_intervalo.time(), fin_intervalo.time()))
        inicio_intervalo = fin_intervalo

    return periodos

# Función para generar una hora aleatoria
def generar_hora_aleatoria(horario, hora_final):         
    hora_inicio_dt = datetime.strptime(str(horario[0]).split(".")[0], "%H:%M:%S")
    hora_fin_dt = datetime.strptime(hora_final, "%H:%M:%S")    
    diferencia = hora_fin_dt - hora_inicio_dt
    total_segundos = diferencia.total_seconds()
    segundos_aleatorios = random.randint(0, int(total_segundos))
    hora_aleatoria = (hora_inicio_dt + timedelta(seconds=segundos_aleatorios)).time()

    return str(hora_aleatoria)

# Obtiene la distancia euclidiana, que representara el trafico que tiene una calle
def distancia_euclidiana(x, y):
    distancia_x = x[1] - x[0]
    distancia_y = y[1] - y[0]
    distancia = math.sqrt(distancia_x**2 + distancia_y**2)
    return distancia


def obtener_distancia_entre_puntos(punto_origen, punto_destino):
    """
    Devuelve la distancia entre dos nodos.
    Si existe una matriz de distancias cargada, la usa; si no, cae a distancia euclidiana.
    """
    global MATRIZ_DISTANCIAS_GLOBAL, COORD_A_INDICE_GLOBAL

    if MATRIZ_DISTANCIAS_GLOBAL is not None and COORD_A_INDICE_GLOBAL:
        idx_origen = COORD_A_INDICE_GLOBAL.get(tuple(punto_origen[0]))
        idx_destino = COORD_A_INDICE_GLOBAL.get(tuple(punto_destino[0]))
        if idx_origen is not None and idx_destino is not None:
            distancia = MATRIZ_DISTANCIAS_GLOBAL[idx_origen][idx_destino]
            if distancia is not None:
                return distancia

    return distancia_euclidiana(punto_origen[0], punto_destino[0])

# --- Simulación eléctrica de una ruta -------------------------------------
# Parámetros del vehículo eléctrico. alg_NSGA2() los actualiza en cada corrida.
MATRIZ_TIEMPOS_GLOBAL = None
ESTACIONES_GLOBAL = []          # índices (en la matriz) de las estaciones de carga
PARAMS_EV = {
    "autonomia_kwh": None,      # batería útil; None = sin restricción de batería
    "consumo_kwh_km": 1.2,      # consumo base del vehículo vacío
    "factor_carga": 0.10,       # +10 % de consumo con el vehículo lleno
    "potencia_carga_kw": 60.0,  # cargador
    "reserva": 0.10,            # no bajar de 10 % de batería
    "servicio_s": 300,          # tiempo por parada
    "inicio_s": 6 * 3600,       # hora de salida (segundos desde 00:00)
    "fin_s": 22 * 3600,         # fin de la ventana operativa
    "capacidad": 0,
    "velocidad_kmh": 20.0,      # solo si no hay matriz de tiempos
}


def _indice(punto):
    return COORD_A_INDICE_GLOBAL.get(tuple(punto[0]))


def _dist_idx(i, j):
    if MATRIZ_DISTANCIAS_GLOBAL is not None and i is not None and j is not None:
        d = MATRIZ_DISTANCIAS_GLOBAL[i][j]
        if d is not None:
            return d
    return 0.0


def _tiempo_idx(i, j, distancia_m):
    if MATRIZ_TIEMPOS_GLOBAL is not None and i is not None and j is not None:
        t = MATRIZ_TIEMPOS_GLOBAL[i][j]
        if t is not None:
            return t
    return distancia_m / (PARAMS_EV["velocidad_kmh"] * 1000 / 3600)


def simular_ruta(trayecto):
    """
    Recorre la ruta de un vehículo eléctrico y devuelve distancia (m), tiempo (s),
    energía (kWh), carga, recargas y la secuencia de paradas. Si la batería
    bajaría de la reserva, el vehículo se desvía a la estación de carga que
    menos alarga el trayecto y recarga al 100 %.
    """
    p = PARAMS_EV
    autonomia = p["autonomia_kwh"]
    consumo = p["consumo_kwh_km"]
    capacidad = p["capacidad"] or 1
    bateria = autonomia if autonomia else math.inf
    reserva = (autonomia or 0) * p["reserva"]

    distancia = tiempo = energia = 0.0
    carga = 0
    bateria_insuficiente = False
    recargas = []
    idx_prev = _indice(trayecto[0])
    pasos = [{"idx": idx_prev, "llegada_s": 0.0, "salida_s": 0.0, "carga": 0, "tipo": "base", "kwh": 0.0}]

    def gasto(d_m):
        return d_m / 1000 * consumo * (1 + p["factor_carga"] * min(carga, capacidad) / capacidad)

    for k in range(1, len(trayecto)):
        punto = trayecto[k]
        idx = _indice(punto)
        d = _dist_idx(idx_prev, idx)
        e = gasto(d)

        if autonomia and bateria - e < reserva and ESTACIONES_GLOBAL:
            # Desvío a la estación que menos alarga el tramo.
            est = min(ESTACIONES_GLOBAL, key=lambda s: _dist_idx(idx_prev, s) + _dist_idx(s, idx))
            d1 = _dist_idx(idx_prev, est)
            e1 = gasto(d1)
            distancia += d1
            tiempo += _tiempo_idx(idx_prev, est, d1)
            energia += e1
            bateria -= e1
            if bateria < 0:
                bateria_insuficiente = True
            kwh = autonomia - max(bateria, 0)
            llegada = tiempo
            tiempo += kwh / p["potencia_carga_kw"] * 3600
            bateria = autonomia
            recargas.append({"estacion": est, "kwh": round(kwh, 2), "minutos": round(kwh / p["potencia_carga_kw"] * 60, 1)})
            pasos.append({"idx": est, "llegada_s": llegada, "salida_s": tiempo, "carga": carga, "tipo": "recarga", "kwh": round(kwh, 2)})
            idx_prev = est
            d = _dist_idx(idx_prev, idx)
            e = gasto(d)

        distancia += d
        tiempo += _tiempo_idx(idx_prev, idx, d)
        energia += e
        bateria -= e
        if bateria < 0:
            bateria_insuficiente = True

        llegada = tiempo
        es_final = k == len(trayecto) - 1
        if not es_final:
            carga += punto[1]
            tiempo += p["servicio_s"]
        pasos.append({"idx": idx, "llegada_s": llegada, "salida_s": tiempo, "carga": carga,
                      "tipo": "base" if es_final else "parada", "kwh": 0.0})
        idx_prev = idx

    return {
        "distancia_m": distancia,
        "tiempo_s": tiempo,
        "energia_kwh": energia,
        "carga": carga,
        "recargas": recargas,
        "bateria_insuficiente": bateria_insuficiente,
        "pasos": pasos,
    }


# Evalua el recorrido realizado por un camion, de acuerdo al trafico que hubo y la carga de residuos que se recogieron
def evaluar_recorrido(trayecto):
    trafico = 0
    num_residuos = 0
    i = 1
    while i < len(trayecto):
        trafico += obtener_distancia_entre_puntos(trayecto[i-1], trayecto[i])
        num_residuos += trayecto[i][1]
        i += 1
    return trafico, num_residuos

# Evalua el trabajo de un camion, con una capacidad de carga limitada, de acuerdo al recorrido que hizo y el tiempo que le llevo en hacerlo
def evaluar_camion(camion, capacidad, penalizacion=1000):
    """
    Tres objetivos a minimizar: distancia (m), energía (kWh) y tiempo de la ruta (s).
    El tiempo sale del recorrido real (matriz de tiempos + servicio + recargas).
    Cada restricción violada (capacidad, ventana horaria, batería) multiplica
    los tres objetivos para empujar la solución hacia atrás en el frente.
    """
    r = simular_ruta(camion[0])
    violaciones = 0
    if r["carga"] > capacidad:
        violaciones += 1
    if PARAMS_EV["inicio_s"] + r["tiempo_s"] > PARAMS_EV["fin_s"]:
        violaciones += 1
    if r["bateria_insuficiente"] or (PARAMS_EV["autonomia_kwh"] and not ESTACIONES_GLOBAL
                                     and r["energia_kwh"] > PARAMS_EV["autonomia_kwh"]):
        violaciones += 1
    factor = 1 + penalizacion * violaciones
    evaluacion_trafico = r["distancia_m"] * factor
    evaluacion_energia = r["energia_kwh"] * factor
    evaluacion_tiempo = r["tiempo_s"] * factor
    return evaluacion_trafico, evaluacion_trafico, evaluacion_energia, evaluacion_tiempo

# Evalua una solucion, que representa los recorridos realizados por la cantidad de camiones que se definio con sus horarios establecidos de cada uno
def evaluar_individuo(individuo, capacidad):        
    eval_ind = 0
    eval_trafico = 0
    eval_carga = 0
    eval_tiempo = 0
    
    for i in individuo[0]:
        eval, eval_Tr, eval_C, eval_Ti = evaluar_camion(i,capacidad)    
        eval_ind += eval
        eval_trafico += eval_Tr
        eval_carga += eval_C
        eval_tiempo += eval_Ti

    individuo = individuo._replace(evaluacion=eval_ind, evaluacion_trayecto=eval_trafico, evaluacion_energia=eval_carga, evaluacion_tiempo=eval_tiempo)
    return individuo

# Evalua a una poblacion de soluciones
def evaluar_poblacion(poblacion, capacidad):
    # Evalua a cada individuo de la poblacion
    j = 0
    for i in poblacion:        
        poblacion[j] = evaluar_individuo(i, capacidad)
        j += 1

# Genera una poblacion de soluciones con representacion de conjuntos de permutaciones
# - solucion[0] = Trayecto del camion
# - solucion[1] = Horario del camion
# - solucion[2] = Hora en que finalizo su trabajo el camion
def genera_poblacion(num_nodos, num_camiones, coordenadas, horario):
    poblacion = []    
    deposito = coordenadas[0]
    i = 0
    while i < 100:      
        coordenadas_agregadas = []  
        solucion = []    
        periodos = dividir_horas(num_camiones, horario)            
        nodos = 1
        camion = 1                              
        while camion <= num_camiones:                                     
            dimension = num_nodos-1
            datos_camion = []
            trayecto = []            
            num_contenedores = 0            
            trayecto.append(deposito)
            coordenadas_agregadas.append(deposito)                
            if dimension > 0:
                num_contenedores = random.randint(1, dimension)
            contenedores = 1
            while contenedores <= num_contenedores:
                coordenada = random.choice(coordenadas)
                if coordenada not in coordenadas_agregadas:                    
                    trayecto.append(coordenada)
                    coordenadas_agregadas.append(coordenada)
                    nodos += 1
                contenedores += 1                                                                 
            if camion == num_camiones and nodos < num_nodos:
                coordenadas_faltantes = [coordenada for coordenada in coordenadas if coordenada not in coordenadas_agregadas]
                for coordenada in coordenadas_faltantes:
                    trayecto.append(coordenada)
                    nodos += 1
            trayecto.append(deposito) 
            datos_camion.append(trayecto)
            datos_camion.append(periodos[camion-1])
            hora_que_finalizo = generar_hora_aleatoria(periodos[camion-1], horario[1])
            datos_camion.append(hora_que_finalizo)
            solucion.append(datos_camion)
            dimension = dimension - contenedores               
            camion += 1                                       
        individuo = Individuo(solucion, 0, 0, 0, 0, [0,None], 0)
        poblacion.append(individuo)
        i += 1    
    
    return poblacion

# Regresa dos individuos de la poblacion que seran los padres
def seleccion_por_torneo(poblacion, capacidad):
    seleccionados = []
    k = 0    
    # Seleccionamos k individuos de la poblacion
    while k < 10:
        individuo = random.choice(poblacion)
        if individuo not in seleccionados:                    
            seleccionados.append(individuo)
        k += 1
    seleccionados = sorted(seleccionados, key=lambda individuo: individuo.evaluacion)  # ya evaluados
    # Obtenemos al mejor de los seleccionados
    mejor_de_seleccionados_1 = seleccionados[0]

    seleccionados = []
    k = 0    
    # Seleccionamos otros k individuos de la poblacion
    while k < 10:
        individuo = random.choice(poblacion)
        if individuo not in seleccionados:                    
            seleccionados.append(individuo)
        k += 1
    seleccionados = sorted(seleccionados, key=lambda individuo: individuo.evaluacion)  # ya evaluados
    # Obtenemos al mejor de los seleccionados
    mejor_de_seleccionados_2 = seleccionados[0]
    
    return poblacion.index(mejor_de_seleccionados_1), poblacion.index(mejor_de_seleccionados_2)

# Realiza el cruce para permutaciones, con probabilidad pc => [0.6-0.9], 
# para los horarios de los hijos uno tendra el horario del primer padre y el otro del segundo,
# para los trayectos de cada camion de los hijos seran de diferentes tamaños al de los padres
def cruza_de_permutaciones(sol1, sol2, pc, horario):    
    trayecto_de_sol1 = []
    trayecto_de_sol2 = []
    sol_hijo1 = []
    sol_hijo2 = []
    trayecto_de_h1 = []
    trayecto_de_h2 = []    
    
    # Recupera el trayecto de los camiones a los contenedores, sin contar al deposito, de la primera solucion
    for camion in sol1:
        trayecto = camion[0]
        deposito = trayecto[0]
        contenedor = 1
        while trayecto[contenedor] != deposito:
            trayecto_de_sol1.append(trayecto[contenedor])
            contenedor += 1
    # Recupera el trayecto de los camiones a los contenedores, sin contar al deposito, de la segunda solucion
    for camion in sol2:
        trayecto = camion[0]
        deposito = trayecto[0]
        contenedor = 1
        while trayecto[contenedor] != deposito:
            trayecto_de_sol2.append(trayecto[contenedor])
            contenedor += 1

    tamanio = len(trayecto_de_sol1)
    indice_comienzo = random.randrange(0, tamanio)
    indice_final = random.randrange(indice_comienzo, tamanio)
    indices_no_agregados = []
    ind = 0
    # Se agregan unas coordenadas, el hijo 1 del padre A y el hijo 2 del padre B
    while ind < tamanio:
        if ind >= indice_comienzo and ind <= indice_final:
            if np.random.rand() <= pc:
                trayecto_de_h1.append(trayecto_de_sol1[ind])
                trayecto_de_h2.append(trayecto_de_sol2[ind])
            else:
                trayecto_de_h1.append(None)
                trayecto_de_h2.append(None)
                indices_no_agregados.append(ind)
        else:            
            trayecto_de_h1.append(None)
            trayecto_de_h2.append(None)         
            indices_no_agregados.append(ind)   
        ind += 1    
    # Se agregan las coordenadas faltantes de los padres, el hijo 1 del padre B y el hijo 2 del padre A
    for indice in indices_no_agregados:
        if trayecto_de_h1[indice] == None and trayecto_de_h2[indice] == None:
            ind = 0
            while ind < len(trayecto_de_sol1):
                if trayecto_de_sol2[ind] not in trayecto_de_h1:
                    trayecto_de_h1[indice] = trayecto_de_sol2[ind]
                ind += 1
            ind = 0
            while ind < len(trayecto_de_sol1):
                if trayecto_de_sol1[ind] not in trayecto_de_h2:
                    trayecto_de_h2[indice] = trayecto_de_sol1[ind]            
                ind += 1            

    # Se crea la primer solucion de acuerdo a la definicion establecida y del trayecto que se realizo anteriormente para el hijo 1
    num_camiones = len(sol1)
    num_nodos = len(trayecto_de_h1) + 1
    sol_hijo1 = []
    camion = 1
    nodos = 1
    while camion <= num_camiones:
        dimension = len(trayecto_de_h1)-1
        datos_camion = []
        trayecto_h1 = []
        trayecto_h1.append(deposito)              
        if dimension > 0:
            num_contenedores = random.randint(1, dimension)
        contenedores = 1
        while contenedores < num_contenedores:
            contenedor = trayecto_de_h1[0]
            trayecto_h1.append(contenedor)            
            trayecto_de_h1.remove(contenedor)
            contenedores += 1                                                         
        if camion == num_camiones and nodos < num_nodos:
            contenedores_faltantes = [coordenada for coordenada in trayecto_de_h1 if coordenada not in trayecto_h1]
            for contenedor in contenedores_faltantes:
                trayecto_h1.append(contenedor)
                trayecto_de_h1.remove(contenedor)
                nodos += 1
        
        trayecto_h1.append(deposito) 
        datos_camion.append(trayecto_h1)
        datos_camion.append(sol1[camion-1][1])
        hora_que_finalizo = generar_hora_aleatoria(sol1[camion-1][1], horario[1])
        datos_camion.append(hora_que_finalizo)
        sol_hijo1.append(datos_camion)
        dimension = dimension - contenedores               
        camion += 1  
    ind1 = Individuo(sol_hijo1, 0, 0, 0, 0, [0,None], 0)

    # Se crea la segunda solucion de acuerdo a la definicion establecida y del trayecto que se realizo anteriormente para el hijo 2
    num_camiones = len(sol2)
    num_nodos = len(trayecto_de_h2) + 1
    sol_hijo2 = []
    camion = 1
    nodos = 1
    while camion <= num_camiones:
        dimension = len(trayecto_de_h2)-1
        datos_camion = []
        trayecto_h2 = []
        trayecto_h2.append(deposito)              
        if dimension > 0:
            num_contenedores = random.randint(1, dimension)
        contenedores = 1
        while contenedores < num_contenedores:
            contenedor = trayecto_de_h2[0]
            trayecto_h2.append(contenedor)            
            trayecto_de_h2.remove(contenedor)
            contenedores += 1                                                 
        
        if camion == num_camiones and nodos < num_nodos:
            contenedores_faltantes = [coordenada for coordenada in trayecto_de_h2 if coordenada not in trayecto_h2]
            for contenedor in contenedores_faltantes:
                trayecto_h2.append(contenedor)
                trayecto_de_h2.remove(contenedor)
                nodos += 1        
        trayecto_h2.append(deposito) 
        datos_camion.append(trayecto_h2)
        datos_camion.append(sol2[camion-1][1])
        hora_que_finalizo = generar_hora_aleatoria(sol2[camion-1][1], horario[1])
        datos_camion.append(hora_que_finalizo)
        sol_hijo2.append(datos_camion)
        dimension = dimension - contenedores               
        camion += 1  
    ind2 = Individuo(sol_hijo2, 0, 0, 0, 0, [0,None], 0)

    return ind1, ind2

# Realiza la mutacion de un individuo, con probabilidad pc => [0.01-0.1]
def mutacion(solucion, pm):
    trayecto_de_sol = []
    # Recupera el trayecto de los camiones a los contenedores, sin contar al deposito
    for camion in solucion:
        trayecto = camion[0]
        deposito = trayecto[0]
        contenedor = 1
        while trayecto[contenedor] != deposito:
            trayecto_de_sol.append(trayecto[contenedor])
            contenedor += 1
    
    # Se intercambia la ubicacion de dos contenedores, para establecer un recorrido diferente
    i = 0
    while i < len(trayecto_de_sol):
        if np.random.rand() <= pm:
            temp = trayecto_de_sol[i]
            pos_random = random.randint(i, len(trayecto_de_sol)-1)
            trayecto_de_sol[i] = trayecto_de_sol[pos_random]
            trayecto_de_sol[pos_random] = temp                         
        i += 1
    
    # Se actualizan los nuevos recorridos de cada camion
    deposito = solucion[0][0][0]
    camion = 0
    ind = 0
    while camion < len(solucion):
        i = 0
        while i < len(solucion[camion][0]):              
            if solucion[camion][0][i] != deposito:
                solucion[camion][0][i] = trayecto_de_sol[ind]
                ind += 1
            i += 1     
        camion += 1   
    mut = Individuo(solucion, 0, 0, 0, 0, [0,None], 0)
    
    return mut

# Elimina las sublistas vacias de una lista
def limpiar_lista(lista):    
    lista = [sublista for sublista in lista if sublista]
    return lista 

# Obtiene el promedio de una poblacion de acuerdo a la evaluacion de cada individuo
def promedio(poblacion):
    suma_aptitudes = 0
    for i in poblacion:
        suma_aptitudes += i.evaluacion
    y_promedio.append(suma_aptitudes/len(poblacion))

# Ordena la poblacion de acuerdo al ordenamiento no determinado, non-determinated sorting, regresando una lista de sublistas de indices de las 
# ubicaciones de los individuos, de donde deberan de estar ubicados
# A(x1|y1) domina a B(x2|y2) cuando:
# (x1 ≤ x2 y y1 ≤ y2) y (x1 < x2 o y1 < y2)
def ordenamiento_no_determinado(poblacion):
    # Reinicia los contadores: los sobrevivientes traen los de la generación anterior
    for k in range(len(poblacion)):
        poblacion[k] = poblacion[k]._replace(dominacion=[0, None])
    # Se calcula lo dominacion de cada individuo
    i = 0
    while i < len(poblacion):     
        dominados = []   
        j = 0
        while j < len(poblacion):              
            if poblacion[i] != poblacion[j]:
                # i domina a j: no es peor en ningún objetivo y es mejor en al menos uno (todos se minimizan)
                if (poblacion[i].evaluacion_trayecto <= poblacion[j].evaluacion_trayecto and poblacion[i].evaluacion_energia <= poblacion[j].evaluacion_energia and poblacion[i].evaluacion_tiempo <= poblacion[j].evaluacion_tiempo) and (poblacion[i].evaluacion_trayecto < poblacion[j].evaluacion_trayecto or poblacion[i].evaluacion_energia < poblacion[j].evaluacion_energia or poblacion[i].evaluacion_tiempo < poblacion[j].evaluacion_tiempo):                    
                    dominados.append(j)
                    dominacion = list(poblacion[i].dominacion)
                    poblacion[i] = poblacion[i]._replace(dominacion=[dominacion[0], dominados])  
                    dominacion = list(poblacion[j].dominacion)
                    contador_dominaciones = dominacion[0]+1                    
                    poblacion[j] = poblacion[j]._replace(dominacion=[contador_dominaciones, dominacion[1]])                                        
            j += 1
        i += 1

    # Se crea el primer rango
    rango_k = []
    cont_ind = 0    
    i = 0
    while i < len(poblacion):
        dominacion = list(poblacion[i].dominacion)
        if dominacion[0] == 0:
            rango_k.append(i)
            cont_ind += 1
        i += 1
    rangos = []
    rangos.append(rango_k)

    # Se crean los demas rangos
    crea_rango = True
    iter = 0
    while crea_rango and iter < 100:            
        rango_n = []                
        i = 0
        while i < len(poblacion):            
            for j in rango_k:   
                if poblacion[i] != poblacion[j]:     
                    dominacion_j = list(poblacion[j].dominacion)                
                    if dominacion_j[1] is not None and i in dominacion_j[1]:
                        dominacion_i = list(poblacion[i].dominacion)
                        contador_dominaciones = dominacion_i[0]-1                    
                        poblacion[i] = poblacion[i]._replace(dominacion=[contador_dominaciones, dominacion_i[1]])
                        if contador_dominaciones == 0:
                            rango_n.append(i)
                            cont_ind += 1
                j += 1
            i += 1
        rangos.append(rango_n)
        if cont_ind == len(poblacion):
            break
        rango_k = rango_n 
        iter += 1   
    rangos = limpiar_lista(rangos)    

    return rangos

# Ordena la poblacion de acuerdo al ordenamiento por distancia de aglomeracion, crowding distance sorting
def ordenamiento_por_distancia_de_aglomeracion(poblacion, rangos, capacidad):
    # Por cada individuo de los rangos se obtiene la distancia de aglomeracion y se ordena cada rango de acuerdo a esa distancia
    indice_pob = 0
    for rango in rangos:
        rango_de_poblacion = []
        indice = indice_pob
        # Se recupera los individuos de un rango
        for ind in rango:
            rango_de_poblacion.append(poblacion[indice])
            indice += 1

        # Se ordena el rango de acuerdo a la evaluacion de cada individuo
        rango_de_poblacion = sorted(rango_de_poblacion, key=lambda individuo: individuo.evaluacion)  # ya evaluados

        # Se calcula la distancia de aglomeracion de cada individuo del rango
        rango_de_poblacion[0] = rango_de_poblacion[0]._replace(distancia=math.inf)        
        rango_de_poblacion[len(rango_de_poblacion)-1] = rango_de_poblacion[len(rango_de_poblacion)-1]._replace(distancia=math.inf)        
        ind = 0
        while ind < len(rango_de_poblacion):
            if rango_de_poblacion[ind] is not rango_de_poblacion[0] and rango_de_poblacion[ind] is not rango_de_poblacion[len(rango_de_poblacion)-1]:
                distancia_ind = rango_de_poblacion[ind].distancia
                if rango_de_poblacion[len(rango_de_poblacion)-1].evaluacion - rango_de_poblacion[0].evaluacion != 0:
                    rango_de_poblacion[ind] = rango_de_poblacion[ind]._replace(distancia=distancia_ind+(rango_de_poblacion[ind+1].evaluacion - rango_de_poblacion[ind-1].evaluacion)/(rango_de_poblacion[len(rango_de_poblacion)-1].evaluacion - rango_de_poblacion[0].evaluacion))                                
            ind += 1

        # Se ordena el rango de acuerdo a la distancia de aglomeracion de cada individuo
        rango_de_poblacion = sorted(rango_de_poblacion, key=lambda individuo: individuo.distancia, reverse=True)

        # Se actualiza el nuevo orden de ese rango en la poblacion
        for individuo in rango_de_poblacion:
            poblacion[indice_pob] = individuo
            indice_pob += 1
    
    return poblacion

# Obtiene el mejor individuo de cierto rango
def obtiene_mejor_individuo_del_rango(rango):    
    mejor_individuo = Individuo(None, math.inf, 0, 0, 0, [0,None], 0)    
    iter = 0
    for individuo in rango:
        if iter == 0:
            mejor_individuo = individuo
        elif individuo.evaluacion < mejor_individuo.evaluacion:
            mejor_individuo = individuo
        iter += 1
    return mejor_individuo

# Obtiene el peor individuo de cierto rango
def obtiene_peor_individuo_del_rango(rango):    
    peor_individuo = Individuo(None, 0, 0, 0, 0, [0,None], 0)    
    iter = 0
    for individuo in rango:
        if iter == 0:
            peor_individuo = individuo
        elif individuo.evaluacion > peor_individuo.evaluacion:
            peor_individuo = individuo
        iter += 1
    return peor_individuo

# Aplica el algoritmo NSGA-II de acuerdo a los datos que se reciben
def alg_NSGA2(num_nodos, num_camiones, coordenadas, horario, capacidad, matriz_distancias=None,
              matriz_tiempos=None, estaciones=None, params_ev=None):
    """estaciones: lista [((lat, lng), 0), ...] que va DESPUÉS de coordenadas en las matrices."""
    # Reiniciar métricas globales en cada ejecución para evitar que se acumulen
    # entre peticiones HTTP o ejecuciones locales.
    global y_mejor, y_mejor_actual, y_promedio, y_peor, y_peor_actual
    global trayectos_soluciones, cargas_soluciones, tiempos_soluciones
    global MATRIZ_DISTANCIAS_GLOBAL, COORD_A_INDICE_GLOBAL
    y_mejor = []
    y_mejor_actual = []
    y_promedio = []
    y_peor = []
    y_peor_actual = []
    trayectos_soluciones = []
    cargas_soluciones = []
    tiempos_soluciones = []
    global MATRIZ_TIEMPOS_GLOBAL, ESTACIONES_GLOBAL, PARAMS_EV
    MATRIZ_DISTANCIAS_GLOBAL = matriz_distancias
    MATRIZ_TIEMPOS_GLOBAL = matriz_tiempos
    estaciones = estaciones or []
    todos = list(coordenadas) + list(estaciones)
    COORD_A_INDICE_GLOBAL = {tuple(nodo[0]): indice for indice, nodo in enumerate(todos)}
    ESTACIONES_GLOBAL = list(range(len(coordenadas), len(todos))) if matriz_distancias is not None else []
    PARAMS_EV = {**PARAMS_EV, "capacidad": int(capacidad), **(params_ev or {})}

    mejor_solucion = Individuo(None, 0, 0, 0, 0, [0,None], 0)
    peor_solucion = Individuo(None, 0, 0, 0, 0, [0,None], 0)            

    # Inicializa poblacion
    poblacion = genera_poblacion(int(num_nodos), int(num_camiones), coordenadas, horario)    

    gen = 0
    while gen < 100:
        mejor_solucion_actual = Individuo(None, 0, 0, 0, 0, [0,None], 0)
        peor_solucion_actual = Individuo(None, 0, 0, 0, 0, [0,None], 0)
        print(f'Generación = {gen+1}')
        # Se agregan individuos a la poblacion
        iter = 0
        # Se evalúa una vez por generación; los hijos se evalúan al nacer (antes se reevaluaba
        # a toda la población en cada una de las 50 iteraciones, con el mismo resultado).
        evaluar_poblacion(poblacion, int(capacidad))
        while iter < 50:
            # Seleccion por torneo de padres    
            padre1, padre2 = seleccion_por_torneo(poblacion, int(capacidad))
            # Cruza de permutaciones
            hijo1, hijo2 = cruza_de_permutaciones(poblacion[padre1].solucion, poblacion[padre2].solucion, random.uniform(0.6, 0.9), horario)
            # Mutacion de los hijos
            hijo1 = mutacion(hijo1.solucion, random.uniform(0.01, 0.1))
            hijo2 = mutacion(hijo2.solucion, random.uniform(0.01, 0.1))
            # Se agregan los hijos (ya evaluados) a la poblacion
            poblacion.append(evaluar_individuo(hijo1, int(capacidad)))
            poblacion.append(evaluar_individuo(hijo2, int(capacidad)))
            iter += 1  
        tamanio_poblacion = len(poblacion)

        # Evaluacion de la poblacion
        evaluar_poblacion(poblacion, int(capacidad))        
        # Aplica ordenamiento no determinado a la poblacion
        orden_indices = ordenamiento_no_determinado(poblacion)                  
        copia_poblacion = list(poblacion)  # copia real: antes era un alias y duplicaba individuos
        ind = 0
        # Ordena la poblacion de acuerdo a la lista de indices que se obtuvo
        for rango in orden_indices:
            for indice in rango:
                poblacion[ind] = copia_poblacion[indice]
                ind += 1        
        # Aplica ordenamiento por distancia de aglomeracion a la poblacion
        poblacion = ordenamiento_por_distancia_de_aglomeracion(poblacion, orden_indices, capacidad)    
        # Se eliminan los ultimos elementos de la poblacion
        # Sobrevive la mejor mitad (por rango y crowding distance). Antes se usaba remove(),
        # que con individuos repetidos borraba copias de los mejores en lugar de los peores.
        poblacion = poblacion[:tamanio_poblacion // 2]
        
        mejores_de_rangos = []
        peores_de_rangos = []
        inicio = 0
        # Se obtiene el mejor y el peor de cada rango
        for rango in orden_indices:
            tramo = poblacion[inicio:inicio + len(rango)]
            inicio += len(rango)
            if not tramo:
                break
            mejores_de_rangos.append(obtiene_mejor_individuo_del_rango(tramo))
            peores_de_rangos.append(obtiene_peor_individuo_del_rango(tramo))

        # Se busca el mejor de la generacion
        for individuo in mejores_de_rangos:
            if gen == 0 and mejor_solucion.evaluacion == 0:
                mejor_solucion = individuo               
            if mejor_solucion_actual.evaluacion == 0:
                mejor_solucion_actual = individuo                 
            if individuo.evaluacion < mejor_solucion_actual.evaluacion:
                mejor_solucion_actual = individuo
        y_mejor_actual.append(mejor_solucion_actual.evaluacion)

        # Se actualiza la mejor solucion encontrada
        if mejor_solucion_actual.evaluacion < mejor_solucion.evaluacion:
            mejor_solucion = mejor_solucion_actual
        y_mejor.append(mejor_solucion.evaluacion)

        # Se busca el peor de la generacion
        for individuo in peores_de_rangos:
            if gen == 0 and peor_solucion.evaluacion == 0:
                peor_solucion = individuo               
            if peor_solucion_actual.evaluacion == 0:
                peor_solucion_actual = individuo        
            if individuo.evaluacion > peor_solucion_actual.evaluacion:
                peor_solucion_actual = individuo
        y_peor_actual.append(peor_solucion_actual.evaluacion)

        # Se actualiza la peor solucion encontrada
        if peor_solucion_actual.evaluacion > peor_solucion.evaluacion:
            peor_solucion = peor_solucion_actual
        y_peor.append(peor_solucion.evaluacion)

        # Se obtiene el promedio de la evaluacion de los individuos de la poblacion
        promedio(poblacion)
        gen += 1

    # Recupera las evaluaciones de cada individuo de la poblacion final
    for individuo in poblacion:
        trayectos_soluciones.append(individuo.evaluacion_trayecto)
        cargas_soluciones.append(individuo.evaluacion_energia)
        tiempos_soluciones.append(individuo.evaluacion_tiempo)

    # Se agrega las evaluaciones de la mejor solucion que se haya encontrado durante todo el proceso
    if mejor_solucion != mejor_solucion_actual:
        trayectos_soluciones.append(mejor_solucion.evaluacion_trayecto)
        cargas_soluciones.append(mejor_solucion.evaluacion_energia)
        tiempos_soluciones.append(mejor_solucion.evaluacion_tiempo)

    historial_fitness = [
        {"mejor": mejor, "promedio": promedio}
        for mejor, promedio in zip(y_mejor, y_promedio)
    ]

    # Devuelve la población final completa para que main.py pueda construir
    # el frente de Pareto y los KPIs, más el historial de fitness por generación.
    return poblacion, historial_fitness

# Función para generar un nombre de archivo único
def obtener_nombre(base_name, extension, nombre_archivo):
    ruta = './output'      
    os.makedirs(ruta,exist_ok=True)  
    carpeta_rem = f'{nombre_archivo}-Graficas' 
    ruta_carpeta = os.path.join(ruta, carpeta_rem)
    counter = 1
    filename = f"{base_name}{extension}"
    while os.path.exists(f'{ruta_carpeta}/{filename}'):
        filename = f"{base_name}_{counter}{extension}"
        counter += 1
    return filename
