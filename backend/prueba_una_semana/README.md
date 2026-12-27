# Prueba de una semana (pronóstico para paradas nuevas)

Prueba si, con una o dos semanas de conteos de una estación que el modelo nunca vio, el pronóstico de MindSpore y gradient boosting le gana al promedio por día de la semana que haría un planificador.

## Datos (públicos, se descargan una vez en `datos/`)

- `metro_simple.csv`: afluencia diaria del Metro CDMX (datos.cdmx.gob.mx, conjunto "afluencia-diaria-del-metro-cdmx", recurso "Afluencia Diaria del Metro (Simple)").
- `gtfs.zip`: GTFS estático de la CDMX (datos.cdmx.gob.mx, conjunto "gtfs").
- `ageb_demografia.json`: Características demográficas AGEB, Censo 2020 (datos.cdmx.gob.mx, GeoJSON).
- `osm_poi.json`: escuelas, universidades, salud, comercios y oficinas de OpenStreetMap (Overpass API, caja 19.15,-99.35,19.65,-98.90).

Otra carpeta de datos: `GENRUTAS_DATOS=/ruta/a/datos`.

## Uso

```bash
python caracteristicas.py      # arma estaciones.csv (162 estaciones con sus características)
python prueba_pocos_dias.py    # prueba con 2 semanas de conteo (2 al 15 de febrero de 2026)
python prueba_frio.py          # prueba sin ningún dato de la estación (no funcionó, ver resultados)
```

Para una semana, cambia `CAL_INI` a `2026-02-09` en `prueba_pocos_dias.py`.

## Resultados (162 estaciones, validación cruzada en 5 grupos)

| Datos de la estación nueva | Método | Error diario promedio | En festivos y vacaciones | Estaciones donde gana |
| --- | --- | --- | --- | --- |
| 1 semana | Promedio por día de la semana | 14.8% | 27.9% | — |
| 1 semana | MindSpore + gradient boosting | 12.0% | 14.7% | 98% |
| 2 semanas | Promedio por día de la semana | 14.6% | 24.2% | — |
| 2 semanas | MindSpore + gradient boosting | 12.5% | 14.3% | 96% |

Sin ningún dato (solo características del lugar): error mediano de 37%, contra 41% de adivinar una estación típica.
