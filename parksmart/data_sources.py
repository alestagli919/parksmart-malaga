"""Obtención de datos: datos abiertos de Málaga, OpenStreetMap (Overpass) y modo sin conexión."""
from __future__ import annotations

import hashlib
import json
import logging
import time

from dataclasses import dataclass

import pandas as pd
import requests

from . import config
from .classifier import classify_elements, to_features
from .malaga_open_data import fetch_malaga, parkings_to_features, pmr_to_features, save_snapshot
from .models import Category, Feature

log = logging.getLogger(__name__)


# --------------------------------------------------------------------------- caché
def _cache_get(key: str, ttl: int) -> dict | list | None:
    path = config.CACHE_DIR / f"{hashlib.sha1(key.encode()).hexdigest()}.json"
    if path.exists() and time.time() - path.stat().st_mtime < ttl:
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def _cache_put(key: str, value) -> None:
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = config.CACHE_DIR / f"{hashlib.sha1(key.encode()).hexdigest()}.json"
    path.write_text(json.dumps(value), encoding="utf-8")


# ------------------------------------------------------------------- OpenStreetMap
def overpass_query(lat: float, lon: float, radius_m: int) -> str:
    """Consulta Overpass: calles con aparcamiento, parkings, vados y accesos, más las calles base."""
    around = f"(around:{radius_m},{lat},{lon})"
    return f"""
[out:json][timeout:25];
(
  way{around}["highway"]["parking"];
  way{around}[~"^parking:(both|left|right)$"~"."];
  way{around}[~"^parking:lane:.*"~"."];
  way{around}[~"^parking:condition:.*"~"."];
  nwr{around}["amenity"="parking"];
  node{around}["amenity"="parking_entrance"];
  way{around}["highway"="service"]["service"="driveway"];
  node{around}["entrance"="garage"];
  way{around}["highway"~"^(primary|secondary|tertiary|residential|unclassified|living_street|pedestrian)$"];
);
out tags geom center;
"""


def fetch_osm(lat: float, lon: float, radius_m: int = config.SEARCH_RADIUS_M) -> tuple[list[Feature], list[list]]:
    """Descarga y clasifica los datos de OSM. Devuelve (elementos de aparcamiento, calles base)."""
    query = overpass_query(lat, lon, radius_m)
    data = _cache_get(query, ttl=24 * 3600)
    if data is None:
        resp = requests.post(
            config.OVERPASS_URL, data={"data": query},
            headers={"User-Agent": config.USER_AGENT}, timeout=40,
        )
        resp.raise_for_status()
        data = resp.json()
        _cache_put(query, data)

    elements = data.get("elements", [])
    streets = [
        [(p["lat"], p["lon"]) for p in el["geometry"]]
        for el in elements
        if el.get("type") == "way" and "geometry" in el and "highway" in el.get("tags", {})
    ]
    features = to_features(classify_elements(elements))
    return features, streets


# ------------------------------------------------------------------- modo sin conexión
def load_sample() -> tuple[list[Feature], list[list]]:
    """Datos de ejemplo incluidos en el repositorio (inventados, para probar sin Internet)."""
    raw = json.loads(config.SAMPLE_DATA.read_text(encoding="utf-8"))
    feats = [
        Feature(
            id=f["id"], category=Category(f["category"]), name=f.get("name", ""),
            coords=[tuple(c) for c in f["coords"]], capacity=f.get("capacity"),
            free_spaces=f.get("free_spaces"), price_eur_h=f.get("price_eur_h"),
            reason=f.get("reason", ""), source="ejemplo",
        )
        for f in raw["features"]
    ]
    streets = [[tuple(c) for c in s] for s in raw["streets"]]
    return feats, streets


def parkings_from_features(feats: list[Feature]) -> pd.DataFrame:
    """Tabla de parkings (mismas columnas que ``parse_parkings``) a partir de elementos."""
    rows = [{
        "nombre": f.name, "direccion": f.reason, "lat": f.center[0], "lon": f.center[1],
        "plazas": f.capacity, "libres": f.free_spaces, "precio_eur_h": f.price_eur_h,
        "precios": "", "horario": "", "pmr": False,
    } for f in feats if f.category == Category.GARAGE]
    df = pd.DataFrame(rows, columns=["nombre", "direccion", "lat", "lon", "plazas", "libres",
                                     "precio_eur_h", "precios", "horario", "pmr"])
    df[["plazas", "libres"]] = df[["plazas", "libres"]].astype(float)
    df["ocupacion"] = (1 - df["libres"] / df["plazas"]).clip(0, 1)
    return df


@dataclass
class Area:
    features: list[Feature]
    streets: list[list]
    parkings: pd.DataFrame  # parkings municipales (para la tabla y las estadísticas)
    origin: str


def load_area(lat: float, lon: float, offline: bool = False) -> Area:
    """Carga todo lo disponible alrededor de un punto.

    1. Datos abiertos del Ayuntamiento: parkings, ocupación en directo y plazas PMR.
    2. OpenStreetMap: calles, aparcamiento en la calle, vados y carga y descarga.
    Si no hay conexión se usan los datos de ejemplo del repositorio.
    """
    if offline:
        feats, streets = load_sample()
        return Area(feats, streets, parkings_from_features(feats), "datos de ejemplo")

    feats: list[Feature] = []
    streets: list[list] = []
    origins = []
    parkings = None
    try:
        parkings, pmr = fetch_malaga()
        save_snapshot(parkings)
        feats += parkings_to_features(parkings) + pmr_to_features(pmr)
        origins.append("datos abiertos de Málaga")
    except Exception as exc:
        log.warning("Portal de datos abiertos no disponible: %s", exc)
    try:
        osm_feats, streets = fetch_osm(lat, lon)
        feats += [f for f in osm_feats if f.category != Category.GARAGE or parkings is None]
        origins.append("OpenStreetMap")
    except Exception as exc:
        log.warning("OSM no disponible: %s", exc)

    if not origins:
        feats, streets = load_sample()
        return Area(feats, streets, parkings_from_features(feats), "datos de ejemplo (sin conexión)")
    if parkings is None:
        parkings = parkings_from_features(feats)
    return Area(feats, streets, parkings, " + ".join(origins))
