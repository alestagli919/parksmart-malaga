"""Búsqueda de calles y direcciones con Nominatim (OpenStreetMap)."""
from __future__ import annotations

import logging

import requests

from . import config

log = logging.getLogger(__name__)

# Lugares conocidos para poder buscar sin conexión.
OFFLINE_PLACES = {
    "centro": (36.7213, -4.4214),
    "plaza de la constitucion": (36.7213, -4.4214),
    "calle larios": (36.7196, -4.4222),
    "alameda principal": (36.7180, -4.4230),
    "muelle uno": (36.7180, -4.4150),
    "malagueta": (36.7195, -4.4110),
    "teatinos": (36.7180, -4.4780),
    "huelin": (36.7030, -4.4400),
    "estacion maria zambrano": (36.7120, -4.4320),
}


def _normalize(text: str) -> str:
    table = str.maketrans("áéíóúüñ", "aeiouun")
    return text.lower().translate(table).strip()


def geocode(query: str, offline: bool = False) -> tuple[float, float, str] | None:
    """Convierte un texto («calle Larios», «Teatinos») en (lat, lon, nombre)."""
    key = _normalize(query)
    for name, (lat, lon) in OFFLINE_PLACES.items():
        if key and (key in name or name in key):
            local = (lat, lon, name.title())
            break
    else:
        local = None

    if offline:
        return local

    s, w, n, e = config.MALAGA_BBOX
    try:
        resp = requests.get(
            config.NOMINATIM_URL,
            params={"q": f"{query}, Málaga", "format": "json", "limit": 1,
                    "viewbox": f"{w},{n},{e},{s}", "bounded": 1},
            headers={"User-Agent": config.USER_AGENT}, timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
        if results:
            r = results[0]
            return float(r["lat"]), float(r["lon"]), r["display_name"].split(",")[0]
    except Exception as exc:
        log.warning("Nominatim no disponible: %s", exc)
    return local
