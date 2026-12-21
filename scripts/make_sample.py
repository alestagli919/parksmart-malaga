"""Genera data/sample_malaga.json: un barrio INVENTADO alrededor del centro de Málaga.

Sirve para probar la app sin conexión. Las calles, plazas y parkings no
corresponden a la realidad (salvo la posición aproximada del centro).

    python scripts/make_sample.py
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

LAT0, LON0 = 36.7213, -4.4214
M_LAT = 1 / 110_540
M_LON = 1 / (111_320 * math.cos(math.radians(LAT0)))
random.seed(7)


def pt(dx_m: float, dy_m: float) -> list[float]:
    return [round(LAT0 + dy_m * M_LAT, 6), round(LON0 + dx_m * M_LON, 6)]


streets, features = [], []
STEP, SPAN = 120, 480
for k in range(-SPAN, SPAN + 1, STEP):
    streets.append([pt(-SPAN, k), pt(SPAN, k)])   # calles este-oeste
    streets.append([pt(k, -SPAN), pt(k, SPAN)])   # calles norte-sur

CATS = ["gratuito", "pago_calle", "prohibido", "horario", "sin_verificar"]
WEIGHTS = [0.32, 0.30, 0.16, 0.10, 0.12]
REASONS = {
    "gratuito": "Aparcamiento en la calle",
    "pago_calle": "Zona azul / SARE",
    "prohibido": "Prohibido estacionar",
    "horario": "Carga y descarga 8:00-14:00",
    "sin_verificar": "Sin datos de aparcamiento",
}
n = 0
for k in range(-SPAN, SPAN + 1, STEP):
    for a in range(-SPAN, SPAN, STEP):
        for horizontal in (True, False):
            if random.random() < 0.35:
                continue
            cat = random.choices(CATS, WEIGHTS)[0]
            # cerca del centro hay más zona azul, lejos más aparcamiento libre
            if abs(a) + abs(k) > 600 and cat == "pago_calle":
                cat = "gratuito"
            s, e = a + 12, a + STEP - 12
            coords = [pt(s, k), pt(e, k)] if horizontal else [pt(k, s), pt(k, e)]
            n += 1
            f = {"id": f"ejemplo/tramo{n}", "category": cat, "coords": coords, "reason": REASONS[cat]}
            if cat == "pago_calle":
                f["price_eur_h"] = 1.0
            features.append(f)

for i, (dx, dy) in enumerate([(-300, 90), (40, -360), (260, 210), (-150, -240), (380, -60)]):
    cap = random.choice([180, 250, 320, 410])
    features.append({
        "id": f"ejemplo/parking{i}", "category": "parking", "name": f"Parking Ejemplo {i + 1}",
        "coords": [pt(dx, dy)], "capacity": cap, "free_spaces": random.randint(0, cap // 3),
        "price_eur_h": round(random.uniform(1.8, 3.2), 2), "reason": "Parking de pago",
    })
for i in range(14):
    dx = random.randrange(-SPAN, SPAN, STEP) + random.randint(20, 100)
    dy = random.randrange(-SPAN, SPAN + 1, STEP)
    features.append({"id": f"ejemplo/vado{i}", "category": "prohibido",
                     "coords": [pt(dx, dy)], "reason": "Vado / entrada de garaje"})

for i in range(8):
    dx = random.randrange(-SPAN, SPAN + 1, STEP)
    dy = random.randrange(-SPAN, SPAN, STEP) + random.randint(20, 100)
    features.append({"id": f"ejemplo/pmr{i}", "category": "pmr",
                     "coords": [pt(dx, dy)], "reason": "Plaza PMR (ejemplo)"})

out = Path(__file__).resolve().parent.parent / "data" / "sample_malaga.json"
out.write_text(json.dumps({
    "_nota": "Datos INVENTADOS para probar ParkSmart sin conexión. No usar para aparcar.",
    "streets": streets, "features": features,
}, ensure_ascii=False), encoding="utf-8")
print(f"{out}: {len(streets)} calles, {len(features)} elementos")
