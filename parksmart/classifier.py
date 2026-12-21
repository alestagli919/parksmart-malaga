"""Clasifica elementos de OpenStreetMap en tipos de aparcamiento.

Usa el etiquetado de aparcamiento en calle de OSM, tanto el esquema actual
(``parking:left``, ``parking:both:restriction``...) como el antiguo
(``parking:lane:*``, ``parking:condition:*``), y las entradas de garaje y vados
(``service=driveway``, ``amenity=parking_entrance``).
"""
from __future__ import annotations

import pandas as pd

from .models import Category, Feature

SIDES = ("both", "left", "right")
PARKING_LAYOUTS = {
    "lane", "street_side", "on_kerb", "half_on_kerb", "shoulder",
    "parallel", "diagonal", "perpendicular", "marked", "yes",
}
NO_PARKING_VALUES = {"no", "no_parking", "no_stopping", "fire_lane", "separate"}
NO_PARKING_RESTRICTIONS = {"no_parking", "no_stopping", "loading_only", "charging", "bus_stop"}
PAID_CONDITIONS = {"ticket", "disc", "residents", "customers"}


def _side_values(tags: dict, *prefixes: str) -> list[str]:
    """Devuelve los valores de ``prefix:both``, ``prefix:left`` y ``prefix:right``."""
    out = []
    for prefix in prefixes:
        if prefix in tags:
            out.append(str(tags[prefix]))
        for side in SIDES:
            value = tags.get(f"{prefix}:{side}")
            if value:
                out.append(str(value))
    return out


def classify_tags(tags: dict) -> tuple[Category, str]:
    """Devuelve la categoría y el motivo para un conjunto de etiquetas OSM."""
    # 1. Vados y entradas de garaje: nunca se puede aparcar delante.
    if tags.get("amenity") == "parking_entrance":
        return Category.NO_PARKING, "Entrada de parking"
    if tags.get("highway") == "service" and tags.get("service") == "driveway":
        return Category.NO_PARKING, "Vado / entrada de garaje"
    if tags.get("entrance") == "garage" or tags.get("barrier") == "lift_gate":
        return Category.NO_PARKING, "Acceso de vehículos"

    # 2. Parkings (edificio, subterráneo o explanada).
    if tags.get("amenity") == "parking":
        paid = tags.get("fee") == "yes" or tags.get("parking") in {"multi-storey", "underground"}
        if paid:
            return Category.GARAGE, "Parking de pago"
        if tags.get("access") in {"private", "customers"}:
            return Category.NO_PARKING, "Parking privado"
        return Category.FREE, "Parking gratuito en superficie"

    # 3. Aparcamiento en la calle.
    layouts = _side_values(tags, "parking", "parking:lane")
    restrictions = _side_values(tags, "parking:restriction") + [
        v for k, v in tags.items() if k.startswith("parking:") and k.endswith(":restriction")
    ]
    conditional = [k for k in tags if k.startswith("parking:") and k.endswith(":conditional")]
    conditions = _side_values(tags, "parking:condition")
    fees = _side_values(tags, "parking:fee") + [
        v for k, v in tags.items() if k.startswith("parking:") and k.endswith(":fee")
    ]

    if conditional:
        if any("loading" in str(tags[k]) for k in conditional):
            return Category.TIME_RESTRICTED, "Carga y descarga en horario"
        return Category.TIME_RESTRICTED, "Restricción horaria"
    if any(r in NO_PARKING_RESTRICTIONS for r in restrictions):
        reason = "Carga y descarga" if "loading_only" in restrictions else "Prohibido estacionar"
        return Category.NO_PARKING, reason
    if layouts and all(v in NO_PARKING_VALUES for v in layouts):
        return Category.NO_PARKING, "Sin aparcamiento en la calle"
    if any(c in NO_PARKING_VALUES for c in conditions):
        return Category.NO_PARKING, "Prohibido estacionar"
    if "yes" in fees or any(c in PAID_CONDITIONS for c in conditions):
        return Category.PAID_STREET, "Zona azul / SARE"
    if any(v in PARKING_LAYOUTS for v in layouts):
        return Category.FREE, "Aparcamiento en la calle"

    return Category.UNVERIFIED, "Sin datos de aparcamiento"


def classify_elements(elements: list[dict]) -> pd.DataFrame:
    """Convierte elementos de Overpass (con geometría) en un DataFrame clasificado.

    Columnas: id, name, category, reason, coords, capacity, tags.
    Los tramos de calle sin ninguna etiqueta de aparcamiento se descartan.
    """
    rows = []
    for el in elements:
        tags = el.get("tags", {}) or {}
        if el.get("type") == "node":
            coords = [(el["lat"], el["lon"])]
        elif "geometry" in el:
            coords = [(p["lat"], p["lon"]) for p in el["geometry"]]
        elif "center" in el:
            coords = [(el["center"]["lat"], el["center"]["lon"])]
        else:
            continue
        rows.append({"id": f"{el.get('type', 'x')}/{el.get('id')}", "tags": tags, "coords": coords})

    df = pd.DataFrame(rows, columns=["id", "tags", "coords"])
    if df.empty:
        return df.assign(name=[], category=[], reason=[], capacity=[])

    result = df["tags"].apply(classify_tags)
    # dtype=object: Pandas 3 convertiría el Enum en texto y luego no se podría comparar.
    df["category"] = pd.Series([r[0] for r in result], index=df.index, dtype=object)
    df["reason"] = result.map(lambda r: r[1])
    df["name"] = df["tags"].map(lambda t: t.get("name", ""))
    df["capacity"] = pd.to_numeric(df["tags"].map(lambda t: t.get("capacity")), errors="coerce")

    # Una calle sin etiquetas de aparcamiento no aporta información: fuera.
    is_plain_street = df["category"].map(lambda c: Category(c) is Category.UNVERIFIED) & df["tags"].map(
        lambda t: "highway" in t and not any(k.startswith("parking") for k in t)
    )
    return df[~is_plain_street].reset_index(drop=True)


def to_features(df: pd.DataFrame, source: str = "osm") -> list[Feature]:
    feats = []
    for row in df.itertuples(index=False):
        cap = None if pd.isna(row.capacity) else int(row.capacity)
        feats.append(Feature(
            id=row.id, category=Category(row.category), coords=list(row.coords), name=row.name,
            capacity=cap, reason=row.reason, source=source, tags=row.tags,
        ))
    return feats
