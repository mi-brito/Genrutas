"""Arma una tabla por estación del Metro: demanda real (objetivo) + características del lugar.

Fuentes (todas públicas):
- Afluencia diaria del Metro CDMX (datos.cdmx.gob.mx), 2021-01 a 2026-11.
- GTFS estático de la CDMX (datos.cdmx.gob.mx): ubicación de estaciones y de paradas de
  corredores concesionados (microbús), RTP, Metrobús, Trolebús, Pumabús, etc.
- OpenStreetMap (Overpass): escuelas, universidades, hospitales, comercios, oficinas...
"""
import json, os, re, unicodedata, zipfile
import numpy as np
import pandas as pd

DATOS = os.environ.get("GENRUTAS_DATOS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos"))
ZOCALO = (19.4326, -99.1332)


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def corrige(s):
    try:
        return s.encode("latin1").decode("utf8")
    except Exception:
        return s


# Nombres que cambian entre la base de afluencia y el GTFS
ALIAS = {
    "etiopiayplazadelatransparencia": "etiopiaplazadelatransparencia",
    "ferreriayarenaciudaddemexico": "ferreriaarenaciudaddemexico",
    "garibaldiylagunilla": "garibaldilagunilla",
    "lavillaybasilica": "lavillabasilica",
    "ninosheroesypoderjudicialcdmx": "ninosheroes",
    "viverosyderechoshumanos": "viverosderechoshumanos",
    "zocalo": "zocalotenochtitlan",
}


def km(lat1, lon1, lat2, lon2):
    """Distancia haversine en km (acepta arreglos)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def afluencia():
    df = pd.read_csv(f"{DATOS}/metro_simple.csv")
    df["estacion"] = df["estacion"].map(corrige)
    df["k"] = df["estacion"].map(norm)
    df["fecha"] = pd.to_datetime(df["fecha"])
    # Suma de todas las líneas que pasan por la estación (estaciones de transbordo)
    diario = df.groupby(["k", "fecha"], as_index=False)["afluencia"].sum()
    return diario


def gtfs():
    z = zipfile.ZipFile(f"{DATOS}/gtfs.zip")
    rd = lambda n: pd.read_csv(z.open(n), dtype=str)
    routes, trips, st, stops = rd("routes.txt"), rd("trips.txt"), rd("stop_times.txt"), rd("stops.txt")
    stops["lat"] = stops["stop_lat"].astype(float)
    stops["lon"] = stops["stop_lon"].astype(float)
    st["stop_sequence"] = st["stop_sequence"].astype(int)
    m = st.merge(trips[["trip_id", "route_id"]]).merge(routes[["route_id", "agency_id", "route_short_name"]])
    # Terminales del Metro: primera o última parada de algún viaje
    ext = m[m.agency_id == "METRO"].groupby("trip_id")["stop_sequence"].agg(["min", "max"]).reset_index()
    mm = m[m.agency_id == "METRO"].merge(ext, on="trip_id")
    term = set(mm.loc[(mm.stop_sequence == mm["min"]) | (mm.stop_sequence == mm["max"]), "stop_id"])
    metro = m[m.agency_id == "METRO"][["stop_id", "route_short_name"]].drop_duplicates().merge(stops)
    metro["k"] = metro["stop_name"].map(norm).replace(ALIAS)
    metro["terminal"] = metro["stop_id"].isin(term)
    est = metro.groupby("k").agg(lat=("lat", "mean"), lon=("lon", "mean"),
                                 n_lineas=("route_short_name", "nunique"),
                                 terminal=("terminal", "max")).reset_index()
    otras = m[m.agency_id != "METRO"][["stop_id", "route_id", "agency_id"]].drop_duplicates().merge(
        stops[["stop_id", "lat", "lon"]])
    return est, otras


def poi():
    d = json.load(open(f"{DATOS}/osm_poi.json"))
    filas = []
    for e in d["elements"]:
        t = e.get("tags", {})
        lat = e.get("lat", e.get("center", {}).get("lat"))
        lon = e.get("lon", e.get("center", {}).get("lon"))
        if lat is None:
            continue
        a = t.get("amenity")
        if a in ("school", "college"):
            c = "escuelas"
        elif a == "university":
            c = "universidades"
        elif a in ("hospital", "clinic"):
            c = "salud"
        elif a in ("restaurant", "fast_food", "cafe"):
            c = "comida"
        elif a == "marketplace":
            c = "mercados"
        elif a == "bank":
            c = "bancos"
        elif a == "place_of_worship":
            c = "templos"
        elif "shop" in t:
            c = "comercios"
        elif "office" in t:
            c = "oficinas"
        else:
            continue
        filas.append((lat, lon, c))
    return pd.DataFrame(filas, columns=["lat", "lon", "cat"])


def poblacion():
    """Centroides de AGEB urbanas de la CDMX con su población (Censo 2020)."""
    d = json.load(open(f"{DATOS}/ageb_demografia.json"))
    filas = []
    for f in d["features"]:
        pob = f["properties"].get("pob") or 0
        g = f["geometry"]
        if not g:
            continue
        anillos = g["coordinates"] if g["type"] == "Polygon" else [p[0] for p in g["coordinates"]]
        pts = np.array([c for a in anillos[:1] for c in a] if g["type"] == "Polygon" else [c for a in anillos for c in a])
        filas.append((pts[:, 1].mean(), pts[:, 0].mean(), pob))
    return pd.DataFrame(filas, columns=["lat", "lon", "pob"])


def tabla(inicio="2025-12-01", fin="2026-11-30"):
    diario = afluencia()
    est, otras = gtfs()
    p = poi()
    pob = poblacion()

    # Objetivo: afluencia media en días hábiles del último año, sin días cerrados
    v = diario[(diario.fecha >= inicio) & (diario.fecha <= fin) & (diario.fecha.dt.dayofweek < 5)
               & (diario.afluencia > 100)]
    obj = v.groupby("k")["afluencia"].agg(["mean", "count"]).reset_index()
    obj = obj[obj["count"] >= 120].rename(columns={"mean": "afluencia_habil"})

    t = est.merge(obj[["k", "afluencia_habil"]], on="k")
    t["dist_zocalo"] = km(t.lat, t.lon, *ZOCALO)

    filas = []
    for _, r in t.iterrows():
        d_bus = km(r.lat, r.lon, otras.lat.values, otras.lon.values)
        cerca = otras[d_bus <= 0.4]
        d_poi = km(r.lat, r.lon, p.lat.values, p.lon.values)
        conteo = p[d_poi <= 0.8]["cat"].value_counts()
        fila = {
            "k": r.k,
            "rutas_microbus": cerca[cerca.agency_id == "CC"].route_id.nunique(),
            "rutas_rtp": cerca[cerca.agency_id == "RTP"].route_id.nunique(),
            "rutas_metrobus": cerca[cerca.agency_id.isin(["MB", "TROLE", "TL", "CBB", "SUB", "INTERURBANO"])].route_id.nunique(),
            "paradas_bus": cerca.stop_id.nunique(),
        }
        d_pob = km(r.lat, r.lon, pob.lat.values, pob.lon.values)
        fila["pob_1km"] = float(pob.pob.values[d_pob <= 1.0].sum())
        fila["pob_2km"] = float(pob.pob.values[d_pob <= 2.0].sum())
        for c in ["escuelas", "universidades", "salud", "comida", "mercados", "bancos", "templos", "comercios", "oficinas"]:
            fila[c] = int(conteo.get(c, 0))
        filas.append(fila)
    t = t.merge(pd.DataFrame(filas), on="k")
    t["terminal"] = t["terminal"].astype(int)
    return t, diario


if __name__ == "__main__":
    t, _ = tabla()
    t.to_csv("estaciones.csv", index=False)
    print(t.shape)
    print(t.describe().T[["mean", "min", "max"]].round(1))
    print(t.sort_values("afluencia_habil", ascending=False)[["k", "afluencia_habil", "n_lineas", "terminal", "rutas_microbus", "comercios"]].head(10))
