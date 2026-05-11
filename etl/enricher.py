"""
enricher.py — Enriquecimiento del dataset con Open Data Valencia.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from loguru import logger
from shapely.geometry import Point, shape

ROOT     = Path(__file__).resolve().parent.parent
OPENDATA = ROOT / "data" / "raw" / "opendata"

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="INFO")

RADIO_TRANSPORTE_M = 500
RADIO_COLEGIOS_M   = 1_000
RADIO_VERDE_M      = 500

DEG_TO_M_LAT = 111_320.0
DEG_TO_M_LON = 111_320.0 * np.cos(np.radians(39.47))


def haversine_vectorized(lat1, lon1, lat2, lon2):
    R = 6_371_000.0
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    a = (np.sin(dlat/2)**2
         + np.cos(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.sin(dlon/2)**2)
    return R * 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))


def haversine_single(lat1, lon1, lat2, lon2):
    return float(haversine_vectorized(np.array([lat1]), np.array([lon1]), lat2, lon2)[0])


def _load_geojson(filename):
    with open(OPENDATA / filename, encoding="utf-8") as f:
        return json.load(f)["features"]


def _load_transport():
    rows = []
    for feat in _load_geojson("valenbisi.geojson"):
        c = feat["geometry"]["coordinates"]
        rows.append({"lat": c[1], "lon": c[0], "tipo": "valenbisi",
                     "nombre": feat["properties"].get("name", "")})
    for feat in _load_geojson("emt.geojson"):
        c = feat["geometry"]["coordinates"]
        p = feat["properties"]
        rows.append({"lat": c[1], "lon": c[0], "tipo": "emt",
                     "nombre": p.get("denominacion", ""), "lineas": p.get("lineas", "")})
    for feat in _load_geojson("fgv.geojson"):
        c = feat["geometry"]["coordinates"]
        p = feat["properties"]
        rows.append({"lat": c[1], "lon": c[0], "tipo": "fgv",
                     "nombre": p.get("nombre", ""), "linea": p.get("linea", "")})
    df = pd.DataFrame(rows)
    logger.info(f"Transporte cargado: {len(df):,} puntos ({df['tipo'].value_counts().to_dict()})")
    return df


def _load_colegios():
    rows = []
    for feat in _load_geojson("centros_educativos.geojson"):
        c = feat["geometry"]["coordinates"]
        p = feat["properties"]
        try:
            gp = p.get("geo_point_2d", "")
            lat_str, lon_str = gp.split(",")
            lat, lon = float(lat_str.strip()), float(lon_str.strip())
        except Exception:
            lat, lon = c[1], c[0]
        regimen = str(p.get("regimen", "")).upper()
        rows.append({"lat": lat, "lon": lon, "nombre": p.get("dlibre", ""),
                     "regimen": regimen,
                     "es_publico":    1 if "PÚBLICO" in regimen or "PUBLIC" in regimen else 0,
                     "es_concertado": 1 if "CONCERT" in regimen else 0})
    df = pd.DataFrame(rows)
    logger.info(f"Centros educativos cargados: {len(df):,}")
    return df


def _load_protected_trees():
    rows = []
    for feat in _load_geojson("protected_trees.geojson"):
        c = feat["geometry"]["coordinates"]
        p = feat["properties"]
        rows.append({"lat": c[1], "lon": c[0],
                     "especie":    p.get("especie", ""),
                     "proteccion": p.get("proteccion", ""),
                     "barrio":     p.get("barrio", ""),
                     "es_monumental": 1 if (p.get("proteccion") or "").upper() == "MONUMENTAL" else 0})
    df = pd.DataFrame(rows)
    logger.info(f"Árboles protegidos cargados: {len(df):,} ({df['es_monumental'].sum()} monumentales)")
    return df


def _load_zonas_verdes():
    zonas = []
    for feat in _load_geojson("zonas_verdes.geojson"):
        try:
            geom = shape(feat["geometry"])
            p    = feat["properties"]
            zonas.append({"geometry": geom,
                          "nombre":   p.get("nombre", ""),
                          "barrio":   p.get("barrio", ""),
                          "area_m2":  float(p.get("st_area(shape)", 0) or 0),
                          "centroid": (geom.centroid.y, geom.centroid.x)})
        except Exception:
            pass
    logger.info(f"Zonas verdes cargadas: {len(zonas):,} polígonos")
    return zonas


def _load_barrios():
    barrios_geom = []
    for feat in _load_geojson("barrios.geojson"):
        try:
            geom = shape(feat["geometry"])
            p    = feat["properties"]
            barrios_geom.append({"geometry": geom,
                                 "codbarrio": str(p.get("codbarrio", "")),
                                 "nombre":    p.get("nombre", "")})
        except Exception:
            pass
    vuln_df = pd.read_csv(OPENDATA / "vulnerabilidad-por-barrios.csv", sep=";")
    vuln_df.columns = [c.strip() for c in vuln_df.columns]
    vuln_df["_nombre_norm"] = (vuln_df["Nombre"].str.upper().str.strip()
                                .str.normalize("NFKD")
                                .str.encode("ascii", errors="ignore")
                                .str.decode("ascii"))
    logger.info(f"Barrios cargados: {len(barrios_geom)} polígonos, {len(vuln_df)} filas de vulnerabilidad")
    return barrios_geom, vuln_df


# ── Carga única al importar ───────────────────────────────────────────────────

logger.info("Cargando capas Open Data Valencia...")
_TRANSPORT    = _load_transport()
_COLEGIOS     = _load_colegios()
_TREES        = _load_protected_trees()
_ZONAS_GREEN  = _load_zonas_verdes()
_BARRIOS_GEOM, _VULN_DF = _load_barrios()

_T_LAT  = _TRANSPORT["lat"].values
_T_LON  = _TRANSPORT["lon"].values
_C_LAT  = _COLEGIOS["lat"].values
_C_LON  = _COLEGIOS["lon"].values
_TR_LAT = _TREES["lat"].values
_TR_LON = _TREES["lon"].values


# ── Funciones de enriquecimiento ──────────────────────────────────────────────

def _transport_features(lat, lon):
    dists    = haversine_vectorized(_T_LAT, _T_LON, lat, lon)
    mask_500 = dists <= RADIO_TRANSPORTE_M
    nearby   = _TRANSPORT[mask_500].copy()
    nearby["dist_m"] = dists[mask_500]
    n_metro  = int((nearby["tipo"] == "fgv").sum())
    n_bus    = int((nearby["tipo"] == "emt").sum())
    n_bici   = int((nearby["tipo"] == "valenbisi").sum())
    dist_min = float(dists.min()) if len(dists) > 0 else 9999.0
    top5 = nearby.nsmallest(5, "dist_m")[["tipo","nombre","lat","lon","dist_m"]].to_dict(orient="records")
    return {
        "dist_transporte_min_m": round(dist_min, 1),
        "n_transporte_500m":     int(mask_500.sum()),
        "n_metro_500m":          n_metro,
        "n_bus_500m":            n_bus,
        "n_bici_500m":           n_bici,
        "transport_score":       round((n_metro*3) + (n_bus*1) + (n_bici*0.5), 2),
        "_top5_paradas":         top5,
    }


def _education_features(lat, lon):
    dists   = haversine_vectorized(_C_LAT, _C_LON, lat, lon)
    mask_1k = dists <= RADIO_COLEGIOS_M
    nearby  = _COLEGIOS[mask_1k].copy()
    nearby["dist_m"] = dists[mask_1k]
    dist_min = float(dists.min()) if len(dists) > 0 else 9999.0
    top5 = nearby.nsmallest(5, "dist_m")[["nombre","regimen","lat","lon","dist_m"]].to_dict(orient="records")
    return {
        "dist_colegio_min_m":      round(dist_min, 1),
        "n_colegios_1km":          int(mask_1k.sum()),
        "n_colegios_publicos_1km": int(nearby["es_publico"].sum()),
        "n_colegios_concert_1km":  int(nearby["es_concertado"].sum()),
        "_top5_colegios":          top5,
    }


def _tree_features(lat, lon):
    dists    = haversine_vectorized(_TR_LAT, _TR_LON, lat, lon)
    mask_500 = dists <= RADIO_TRANSPORTE_M
    nearby   = _TREES[mask_500].copy()
    nearby["dist_m"] = dists[mask_500]
    dist_min = float(dists.min()) if len(dists) > 0 else 9999.0
    top5 = nearby.nsmallest(5, "dist_m")[["especie","proteccion","lat","lon","dist_m"]].to_dict(orient="records")
    return {
        "n_arboles_protegidos_500m":   int(mask_500.sum()),
        "n_arboles_monumentales_500m": int(nearby["es_monumental"].sum()),
        "dist_arbol_protegido_min_m":  round(dist_min, 1),
        "_top5_arboles":               top5,
    }


def _green_features(lat, lon):
    pt        = Point(lon, lat)
    lat_delta = RADIO_VERDE_M / DEG_TO_M_LAT
    lon_delta = RADIO_VERDE_M / DEG_TO_M_LON
    total_m2  = 0.0
    n_zonas   = 0
    dist_min  = 9_999.0
    nearest_nombre = ""
    for z in _ZONAS_GREEN:
        cy, cx = z["centroid"]
        if abs(cy - lat) > lat_delta * 3 or abs(cx - lon) > lon_delta * 3:
            continue
        dist_centroide = haversine_single(lat, lon, cy, cx)
        if dist_centroide > RADIO_VERDE_M * 3:
            continue
        dist_m = pt.distance(z["geometry"]) * DEG_TO_M_LAT
        if dist_m <= RADIO_VERDE_M:
            n_zonas  += 1
            total_m2 += z["area_m2"]
        if dist_centroide < dist_min:
            dist_min = dist_centroide
            nearest_nombre = z["nombre"]
    return {
        "dist_zona_verde_min_m": round(dist_min, 1),
        "m2_zona_verde_500m":    round(total_m2, 0),
        "n_zonas_verdes_500m":   n_zonas,
        "_nombre_zona_verde":    nearest_nombre,
    }


def _barrio_features(lat, lon):
    pt = Point(lon, lat)
    codbarrio     = None
    nombre_barrio = "Desconocido"
    for b in _BARRIOS_GEOM:
        if b["geometry"].contains(pt):
            codbarrio     = b["codbarrio"]
            nombre_barrio = b["nombre"]
            break
    if codbarrio is None and _BARRIOS_GEOM:
        dists = [haversine_single(lat, lon, b["geometry"].centroid.y, b["geometry"].centroid.x)
                 for b in _BARRIOS_GEOM]
        idx           = int(np.argmin(dists))
        codbarrio     = _BARRIOS_GEOM[idx]["codbarrio"]
        nombre_barrio = _BARRIOS_GEOM[idx]["nombre"]
    nombre_norm = nombre_barrio.upper().strip().encode("ascii", errors="ignore").decode("ascii")
    for art in ["L'", "EL ", "LA ", "LES ", "LOS ", "ELS "]:
        nombre_norm = nombre_norm.replace(art, "")
    vuln_row = _VULN_DF[_VULN_DF["_nombre_norm"].str.replace(
        r"^(L'|EL |LA |LES |LOS |ELS )", "", regex=True
    ).str.contains(nombre_norm[:6], na=False)]
    if not vuln_row.empty:
        r = vuln_row.iloc[0]
        return {"codbarrio": codbarrio, "nombre_barrio": nombre_barrio,
                "vul_ind_global":      float(r.get("Ind_Global", 0) or 0),
                "vul_cat_global":      str(r.get("Vul_Global", "")),
                "vul_ind_economico":   float(r.get("Ind_Econom", 0) or 0),
                "vul_ind_demografico": float(r.get("Ind_Dem", 0) or 0),
                "vul_ind_equipamiento":float(r.get("Ind_Equip", 0) or 0)}
    return {"codbarrio": codbarrio, "nombre_barrio": nombre_barrio,
            "vul_ind_global": 0.0, "vul_cat_global": "",
            "vul_ind_economico": 0.0, "vul_ind_demografico": 0.0, "vul_ind_equipamiento": 0.0}


# ── API pública ───────────────────────────────────────────────────────────────

MODEL_FEATURES = [
    "dist_transporte_min_m", "n_transporte_500m",
    "n_metro_500m", "n_bus_500m", "n_bici_500m", "transport_score",
    "dist_colegio_min_m", "n_colegios_1km",
    "n_colegios_publicos_1km", "n_colegios_concert_1km",
    "dist_zona_verde_min_m", "m2_zona_verde_500m", "n_zonas_verdes_500m",
    "n_arboles_protegidos_500m", "n_arboles_monumentales_500m", "dist_arbol_protegido_min_m",
    "vul_ind_global", "vul_ind_economico", "vul_ind_demografico", "vul_ind_equipamiento",
]


def enrich_single(lat: float, lon: float) -> dict:
    t  = _transport_features(lat, lon)
    e  = _education_features(lat, lon)
    g  = _green_features(lat, lon)
    tr = _tree_features(lat, lon)
    b  = _barrio_features(lat, lon)
    return {**t, **e, **g, **tr, **b}


def get_context(lat: float, lon: float) -> dict:
    result = enrich_single(lat, lon)
    transport_pts = result.pop("_top5_paradas",      [])
    colegios_pts  = result.pop("_top5_colegios",     [])
    zona_nombre   = result.pop("_nombre_zona_verde",  "")
    arboles_pts   = result.pop("_top5_arboles",       [])
    return {
        "barrio": {
            "codbarrio":             result["codbarrio"],
            "nombre_barrio":         result["nombre_barrio"],
            "vulnerabilidad_global": result["vul_ind_global"],
            "categoria_global":      result["vul_cat_global"],
        },
        "transport": {
            "puntos":   transport_pts,
            "features": {k: result[k] for k in [
                "dist_transporte_min_m", "n_transporte_500m",
                "n_metro_500m", "n_bus_500m", "n_bici_500m", "transport_score"]},
        },
        "educacion": {
            "centros":  colegios_pts,
            "features": {k: result[k] for k in [
                "dist_colegio_min_m", "n_colegios_1km",
                "n_colegios_publicos_1km", "n_colegios_concert_1km"]},
        },
        "zonas_verdes": {
            "nombre_mas_cercana": zona_nombre,
            "puntos": [
                {"nombre": z["nombre"], "lat": z["centroid"][0], "lon": z["centroid"][1]}
                for z in sorted(
                    [z for z in _ZONAS_GREEN
                     if haversine_single(lat, lon, z["centroid"][0], z["centroid"][1]) <= RADIO_VERDE_M],
                    key=lambda z: haversine_single(lat, lon, z["centroid"][0], z["centroid"][1])
                )[:10]
            ],
            "features": {k: result[k] for k in [
                "dist_zona_verde_min_m", "m2_zona_verde_500m", "n_zonas_verdes_500m"]},
        },
        "arboles_protegidos": {
            "puntos": arboles_pts,
            "features": {k: result[k] for k in [
                "n_arboles_protegidos_500m", "n_arboles_monumentales_500m",
                "dist_arbol_protegido_min_m"]},
        },
        "model_features": {k: result.get(k) for k in MODEL_FEATURES},
    }


def enrich_dataset(df: pd.DataFrame, verbose: bool = True) -> pd.DataFrame:
    logger.info(f"Enriqueciendo {len(df):,} inmuebles con Open Data Valencia...")
    records = []
    n = len(df)
    for i, (_, row) in enumerate(df.iterrows()):
        result = enrich_single(float(row["latitude"]), float(row["longitude"]))
        records.append({k: result.get(k) for k in MODEL_FEATURES})
        if verbose and (i + 1) % 1000 == 0:
            logger.info(f"  Progreso: {i+1:,}/{n:,} ({(i+1)/n*100:.1f}%)")
    enriched = pd.DataFrame(records, index=df.index)
    cols_to_drop = [c for c in ["distance_metro"] if c in df.columns]
    if cols_to_drop:
        df = df.drop(columns=cols_to_drop)
        logger.info(f"Columnas reemplazadas por Open Data: {cols_to_drop}")
    df_out = pd.concat([df, enriched], axis=1)
    logger.success(f"Enriquecimiento completado — {len(MODEL_FEATURES)} features añadidas")
    return df_out


if __name__ == "__main__":
    lat, lon = 39.4590, -0.3720
    logger.info(f"Test enrich_single — Ruzafa ({lat}, {lon})")
    result = enrich_single(lat, lon)
    for k, v in result.items():
        if not k.startswith("_"):
            logger.info(f"  {k}: {v}")
    ctx = get_context(lat, lon)
    logger.info(f"  Barrio: {ctx['barrio']['nombre_barrio']}")
    logger.info(f"  Árboles 500m: {ctx['arboles_protegidos']['features']['n_arboles_protegidos_500m']}")