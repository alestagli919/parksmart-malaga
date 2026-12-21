"""Configuración general de ParkSmart Málaga."""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "ParkSmart Málaga"
USER_AGENT = "ParkSmartMalaga/1.0 (proyecto educativo; github.com/alestagli919/parksmart-malaga)"

# Centro de Málaga (Plaza de la Constitución) y caja que cubre el término municipal.
MALAGA_CENTER = (36.7213, -4.4214)
MALAGA_BBOX = (36.65, -4.56, 36.78, -4.33)  # (sur, oeste, norte, este)

# Radio por defecto alrededor del destino para descargar datos (metros).
SEARCH_RADIUS_M = 600

# Servicios públicos.
OVERPASS_URL = os.getenv("PARKSMART_OVERPASS_URL", "https://overpass-api.de/api/interpreter")
NOMINATIM_URL = os.getenv("PARKSMART_NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")

# Portal de datos abiertos del Ayuntamiento de Málaga (https://datosabiertos.malaga.eu).
# Licencia CC BY 4.0. Si el portal cambia alguna ruta, se puede corregir aquí o con
# variables de entorno sin tocar el resto del código.
_DA = "https://datosabiertos.malaga.eu/recursos"
MALAGA_OCUPACION_URL = os.getenv(
    "PARKSMART_OCUPACION_URL", f"{_DA}/aparcamientos/ocupappublicosmun/ocupappublicosmun.csv")
MALAGA_CATALOGO_URL = os.getenv(
    "PARKSMART_CATALOGO_URL", f"{_DA}/aparcamientos/ocupappublicosmun/catalogo.csv")
MALAGA_UBICACION_URL = os.getenv(
    "PARKSMART_UBICACION_URL",
    f"{_DA}/aparcamientos/ubappublicosmun/da_aparcamientosPublicosMunicipales-4326.csv")
MALAGA_PMR_URL = os.getenv(
    "PARKSMART_PMR_URL", f"{_DA}/transporte/trafico/da_aparcamientosMovilidadReducida-4326.csv")

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DATA = ROOT / "data" / "sample_malaga.json"
CACHE_DIR = Path(os.getenv("PARKSMART_CACHE", Path.home() / ".cache" / "parksmart"))
CACHE_TTL_S = 15 * 60  # los datos de ocupación caducan rápido

# Pesos de la puntuación de recomendaciones (ver scoring.py).
WEIGHT_DISTANCE = 0.6
WEIGHT_PRICE = 0.25
WEIGHT_OCCUPANCY = 0.15
