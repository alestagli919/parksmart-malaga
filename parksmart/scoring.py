"""Distancias y puntuación de alternativas con NumPy."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import config
from .models import Category, Feature

EARTH_RADIUS_M = 6_371_000

# Precio orientativo por categoría cuando no se conoce (€/h).
DEFAULT_PRICE = {Category.FREE: 0.0, Category.PAID_STREET: 1.0, Category.GARAGE: 2.5}


def haversine_m(lat: float, lon: float, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    """Distancia en metros desde (lat, lon) a cada punto de los vectores ``lats``/``lons``."""
    lat1, lon1 = np.radians(lat), np.radians(lon)
    lat2, lon2 = np.radians(lats), np.radians(lons)
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(a))


@dataclass
class Recommendation:
    feature: Feature
    distance_m: float
    walk_min: float
    price_eur_h: float
    score: float  # 0 = peor, 1 = mejor


def recommend(features: list[Feature], lat: float, lon: float, top: int = 5,
              max_distance_m: float = 1500) -> list[Recommendation]:
    """Ordena los sitios donde SÍ se puede aparcar según distancia, precio y ocupación."""
    candidates = [f for f in features if f.category.can_park]
    if not candidates:
        return []

    centers = np.array([f.center for f in candidates])
    dist = haversine_m(lat, lon, centers[:, 0], centers[:, 1])
    price = np.array([f.price_eur_h if f.price_eur_h is not None else DEFAULT_PRICE[f.category]
                      for f in candidates])
    # Ocupación desconocida = 0,5 (neutral); un parking lleno queda el último.
    occ = np.array([f.occupancy if f.occupancy is not None else 0.5 for f in candidates])

    def norm(x: np.ndarray) -> np.ndarray:
        span = x.max() - x.min()
        return np.zeros_like(x) if span == 0 else (x - x.min()) / span

    penalty = (config.WEIGHT_DISTANCE * norm(dist)
               + config.WEIGHT_PRICE * norm(price)
               + config.WEIGHT_OCCUPANCY * occ)
    score = 1 - penalty
    score[occ >= 1.0] = 0.0
    score[dist > max_distance_m] = -1.0

    order = np.argsort(-score)
    out = []
    for i in order[:top]:
        if score[i] < 0:
            break
        out.append(Recommendation(
            feature=candidates[i], distance_m=float(dist[i]),
            walk_min=float(dist[i] / 80),  # unos 80 m por minuto andando
            price_eur_h=float(price[i]), score=float(score[i]),
        ))
    return out
