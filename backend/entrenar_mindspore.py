"""
Entrena el pronóstico de demanda con MindSpore y guarda el modelo y sus métricas.

Sirve igual en tu computadora, en un servidor ECS o como trabajo de entrenamiento de
Huawei Cloud ModelArts (los datos se leen de una carpeta y el resultado se escribe en otra;
en ModelArts esas carpetas se conectan a un bucket de OBS).

    python entrenar_mindspore.py --datos datos/cu --salida salida_modelo

Deja en --salida:
  demanda_mindspore.ckpt   pesos de la red (checkpoint de MindSpore)
  metricas.json            error en el año de prueba contra las referencias simples
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--datos", default=None,
                        help="carpeta con metro_universidad_diario.csv y clima_cu_horario.csv")
    parser.add_argument("--salida", default="salida_modelo")
    parser.add_argument("--motor", default="mindspore", choices=["mindspore", "ensamble", "sklearn"])
    args, _ = parser.parse_known_args()  # ModelArts puede agregar argumentos propios

    import demanda_cu
    if args.datos:
        demanda_cu.CARPETA = os.path.abspath(args.datos)
        demanda_cu.cargar_metro.cache_clear()
        demanda_cu.cargar_clima.cache_clear()

    modelo = demanda_cu.ModeloDemanda(args.motor)
    metricas = modelo.entrenar()

    os.makedirs(args.salida, exist_ok=True)
    regresor = modelo.modelo
    redes = [regresor] if hasattr(regresor, "guardar") else [
        r for r in getattr(regresor, "regresores", []) if hasattr(r, "guardar")]
    for red in redes:
        red.guardar(os.path.join(args.salida, "demanda_mindspore.ckpt"))
    with open(os.path.join(args.salida, "metricas.json"), "w", encoding="utf-8") as archivo:
        json.dump(metricas, archivo, ensure_ascii=False, indent=2)

    print(json.dumps({"motor": metricas["motor"], "error_modelo_pct": metricas["modelo"]["mape_pct"],
                      "error_semana_anterior_pct": metricas["referencia_semana_anterior"]["mape_pct"],
                      "error_promedio_dia_pct": metricas["referencia_promedio_dia_semana"]["mape_pct"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
