"""Datos abiertos del Ayuntamiento de Málaga (https://datosabiertos.malaga.eu).

Conjuntos que usa la aplicación (todos en CSV, licencia CC BY 4.0):

1. **Ocupación de aparcamientos públicos municipales**: plazas libres de cada
   parking, actualizado cada pocos minutos (columnas ``id``, ``libres``, ``dato``).
2. **Catálogo** de esos parkings: relaciona el ``id`` con el nombre.
3. **Ubicación de aparcamientos públicos municipales** (EPSG:4326): nombre,
   dirección, coordenadas, plazas, precios y horarios.
4. **Aparcamientos para personas con movilidad reducida** (EPSG:4326): ubicación
   de las plazas PMR con una descripción en HTML.

El portal no siempre mantiene los mismos nombres de columna, así que las
funciones ``parse_*`` buscan las columnas de forma flexible. Están separadas de
la descarga para poder probarlas sin Internet.
"""
from __future__ import annotations

import hashlib
import html
import io
import re
import time
import unicodedata
from datetime import datetime

import numpy as np
import pandas as pd
import requests

from . import config
from .models import Category, Feature

# ----------------------------------------------------------------- utilidades
def normalize(text: str) -> str:
    """Minúsculas, sin tildes ni signos: «Parking Plaza de la Marina» -> «parking plaza de la marina»."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower()).strip()


STOPWORDS = {"aparcamiento", "parking", "de", "del", "la", "el", "los", "las", "y", "p", "publico", "municipal"}


def _tokens(name: str) -> set[str]:
    return {t for t in normalize(name).split() if t not in STOPWORDS}


def name_similarity(a: str, b: str) -> float:
    """Parecido entre dos nombres (índice de Jaccard sobre palabras significativas)."""
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def find_col(df: pd.DataFrame, *candidates: str) -> str | None:
    """Primera columna cuyo nombre (en minúsculas) coincide o contiene algún candidato."""
    cols = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        if cand in cols:
            return cols[cand]
    for cand in candidates:
        for low, orig in cols.items():
            if cand in low:
                return orig
    return None


POINT_RE = re.compile(r"POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)", re.I)


def extract_coords(df: pd.DataFrame) -> pd.DataFrame:
    """Devuelve un DataFrame con columnas ``lat`` y ``lon`` (NaN si no se puede leer)."""
    c_lat, c_lon = find_col(df, "lat", "latitude", "latitud"), find_col(df, "lon", "longitude", "longitud")
    if c_lat and c_lon and c_lat != c_lon:
        lat = pd.to_numeric(df[c_lat], errors="coerce")
        lon = pd.to_numeric(df[c_lon], errors="coerce")
    else:
        c_geo = find_col(df, "wkb_geometry", "sdogeometria", "geometry", "geom")
        if c_geo is None:
            return pd.DataFrame({"lat": np.nan, "lon": np.nan}, index=df.index)
        xy = df[c_geo].astype(str).str.extract(POINT_RE).astype(float)
        # En WKT el orden es (x=lon, y=lat); si viniera al revés lo detectamos por el rango.
        swapped = xy[0].abs() > xy[1].abs()
        lon = xy[0].where(~swapped, xy[1])
        lat = xy[1].where(~swapped, xy[0])
    s, w, n, e = config.MALAGA_BBOX
    inside = lat.between(s - 0.2, n + 0.2) & lon.between(w - 0.2, e + 0.2)
    return pd.DataFrame({"lat": lat.where(inside), "lon": lon.where(inside)}, index=df.index)


PRICE_RE = re.compile(r"(\d+[.,]\d+|\d+)\s*(?:€|eur)", re.I)


def parse_price(text) -> float | None:
    """Extrae un precio orientativo por hora de un texto libre de tarifas.

    Si hay precio por minuto (habitual en Málaga) lo pasa a hora.
    """
    if not isinstance(text, str) or not text.strip():
        return None
    clean = html.unescape(re.sub(r"<[^>]+>", " ", text))
    per_min = re.search(r"(\d+[.,]\d+)\s*(?:€|eur)\w*\s*/?\s*(?:por\s+)?min", clean, re.I)
    if per_min:
        return round(float(per_min.group(1).replace(",", ".")) * 60, 2)
    m = PRICE_RE.search(clean)
    return float(m.group(1).replace(",", ".")) if m else None


def strip_html(text) -> str:
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


# ------------------------------------------------------------------ descarga
def read_csv_url(url: str, ttl: int = config.CACHE_TTL_S) -> pd.DataFrame:
    """Descarga un CSV con Requests (con caché en disco) y lo lee con Pandas."""
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = config.CACHE_DIR / f"{hashlib.sha1(url.encode()).hexdigest()}.csv"
    if not path.exists() or time.time() - path.stat().st_mtime > ttl:
        resp = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=25)
        resp.raise_for_status()
        path.write_bytes(resp.content)
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.StringIO(raw.decode(enc)), sep=None, engine="python")
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se puede leer {url}")


# ----------------------------------------------------------------- procesado
def parse_parkings(ubicacion: pd.DataFrame, ocupacion: pd.DataFrame | None = None,
                   catalogo: pd.DataFrame | None = None) -> pd.DataFrame:
    """Une ubicación + catálogo + ocupación en una tabla limpia de parkings.

    Columnas: nombre, direccion, lat, lon, plazas, libres, ocupacion, precio_eur_h,
    precios, horario, pmr.
    """
    df = pd.DataFrame(index=ubicacion.index)
    c = lambda *n: find_col(ubicacion, *n)  # noqa: E731
    df["nombre"] = ubicacion[c("nombre", "name", "text")].astype(str).str.strip()
    c_dir = c("direccion", "address")
    df["direccion"] = ubicacion[c_dir].astype(str).map(strip_html) if c_dir else ""
    df[["lat", "lon"]] = extract_coords(ubicacion)
    c_pl = c("nroplazas", "totalplazas", "plazas", "capacidad")
    df["plazas"] = pd.to_numeric(ubicacion[c_pl], errors="coerce") if c_pl else np.nan
    c_pr = c("precios", "tarifa", "description")
    df["precios"] = ubicacion[c_pr].map(strip_html) if c_pr else ""
    df["precio_eur_h"] = ubicacion[c_pr].map(parse_price) if c_pr else np.nan
    c_h = c("horarios", "horario")
    df["horario"] = ubicacion[c_h].map(strip_html) if c_h else ""
    c_pmr = c("accesopmr")
    df["pmr"] = ubicacion[c_pmr].astype(str).str.lower().str.startswith(("s", "y")) if c_pmr else False
    df = df.dropna(subset=["lat", "lon"]).drop_duplicates("nombre").reset_index(drop=True)

    df["libres"] = np.nan
    if ocupacion is not None and catalogo is not None and not ocupacion.empty:
        o_id, o_lib = find_col(ocupacion, "id", "poiid"), find_col(ocupacion, "libres")
        k_id, k_nom = find_col(catalogo, "id", "poiid"), find_col(catalogo, "nombre", "name")
        if o_id and o_lib and k_id and k_nom:
            occ = ocupacion[[o_id, o_lib]].rename(columns={o_id: "id", o_lib: "libres"})
            cat = catalogo[[k_id, k_nom]].rename(columns={k_id: "id", k_nom: "nombre_cat"})
            occ["id"], cat["id"] = occ["id"].astype(str).str.strip(), cat["id"].astype(str).str.strip()
            live = occ.merge(cat, on="id", how="inner")
            live["libres"] = pd.to_numeric(live["libres"], errors="coerce")
            # Los nombres del catálogo y de la ubicación no son idénticos: emparejamos por parecido.
            for _, row in live.iterrows():
                sims = df["nombre"].map(lambda n: name_similarity(n, row["nombre_cat"])).to_numpy()
                if sims.size and sims.max() >= 0.5:
                    df.loc[int(sims.argmax()), "libres"] = row["libres"]

    # La ocupación (0..1) solo se calcula cuando conocemos plazas totales y libres.
    with np.errstate(divide="ignore", invalid="ignore"):
        occ = 1 - df["libres"].to_numpy(float) / df["plazas"].to_numpy(float)
    df["ocupacion"] = np.clip(occ, 0, 1)
    return df


def parse_pmr(df: pd.DataFrame) -> pd.DataFrame:
    """Plazas para personas con movilidad reducida: lat, lon, descripcion."""
    out = extract_coords(df)
    c_desc = find_col(df, "description", "descripcion", "direccion")
    out["descripcion"] = df[c_desc].map(strip_html) if c_desc else ""
    return out.dropna(subset=["lat", "lon"]).reset_index(drop=True)


def parkings_to_features(df: pd.DataFrame) -> list[Feature]:
    feats = []
    for i, r in df.iterrows():
        feats.append(Feature(
            id=f"malaga/parking/{i}", category=Category.GARAGE, name=r["nombre"],
            coords=[(float(r["lat"]), float(r["lon"]))],
            capacity=None if pd.isna(r["plazas"]) else int(r["plazas"]),
            free_spaces=None if pd.isna(r["libres"]) else int(r["libres"]),
            price_eur_h=None if pd.isna(r["precio_eur_h"]) else float(r["precio_eur_h"]),
            reason=r["direccion"] or "Parking municipal", source="datosabiertos.malaga.eu",
            tags={"horario": r["horario"], "precios": r["precios"], "pmr": bool(r["pmr"])},
        ))
    return feats


def pmr_to_features(df: pd.DataFrame) -> list[Feature]:
    return [Feature(id=f"malaga/pmr/{i}", category=Category.PMR, coords=[(r.lat, r.lon)],
                    reason=r.descripcion[:80] or "Plaza PMR", source="datosabiertos.malaga.eu")
            for i, r in enumerate(df.itertuples(index=False))]


def fetch_malaga() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Descarga y procesa los cuatro conjuntos. Devuelve (parkings, plazas_pmr)."""
    ubic = read_csv_url(config.MALAGA_UBICACION_URL, ttl=24 * 3600)
    try:
        ocup = read_csv_url(config.MALAGA_OCUPACION_URL)
        cat = read_csv_url(config.MALAGA_CATALOGO_URL, ttl=24 * 3600)
    except Exception:
        ocup = cat = None
    parkings = parse_parkings(ubic, ocup, cat)
    try:
        pmr = parse_pmr(read_csv_url(config.MALAGA_PMR_URL, ttl=24 * 3600))
    except Exception:
        pmr = pd.DataFrame(columns=["lat", "lon", "descripcion"])
    return parkings, pmr


# ---------------------------------------------------------- histórico y stats
HISTORY_FILE = "historial_ocupacion.csv"


def save_snapshot(parkings: pd.DataFrame, when: datetime | None = None) -> None:
    """Guarda la ocupación actual para ir construyendo un histórico propio."""
    snap = parkings.loc[parkings["ocupacion"].notna(), ["nombre", "libres", "plazas", "ocupacion"]].copy()
    if snap.empty:
        return
    snap.insert(0, "fecha", (when or datetime.now()).isoformat(timespec="minutes"))
    path = config.CACHE_DIR / HISTORY_FILE
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    snap.to_csv(path, mode="a", header=not path.exists(), index=False)


def load_history() -> pd.DataFrame:
    path = config.CACHE_DIR / HISTORY_FILE
    if not path.exists():
        return pd.DataFrame(columns=["fecha", "nombre", "libres", "plazas", "ocupacion"])
    return pd.read_csv(path, parse_dates=["fecha"])


def occupancy_stats(parkings: pd.DataFrame) -> dict:
    """Indicadores globales con NumPy: plazas libres totales, ocupación media, percentiles..."""
    occ = parkings["ocupacion"].dropna().to_numpy(float)
    libres = parkings["libres"].dropna().to_numpy(float)
    plazas = parkings["plazas"].dropna().to_numpy(float)
    if occ.size == 0:
        return {"parkings": len(parkings), "con_datos": 0}
    return {
        "parkings": len(parkings),
        "con_datos": int(occ.size),
        "plazas_totales": int(plazas.sum()),
        "libres_totales": int(libres.sum()),
        "ocupacion_media": float(np.mean(occ)),
        "ocupacion_mediana": float(np.median(occ)),
        "ocupacion_p90": float(np.percentile(occ, 90)),
        "desviacion": float(np.std(occ)),
        "casi_llenos": int(np.sum(occ >= 0.9)),
    }


def hourly_profile(history: pd.DataFrame) -> np.ndarray:
    """Ocupación media por hora del día (24 valores, NaN donde no hay datos)."""
    prof = np.full(24, np.nan)
    if history.empty:
        return prof
    h = history.assign(hora=pd.to_datetime(history["fecha"]).dt.hour)
    means = h.groupby("hora")["ocupacion"].mean()
    prof[means.index.to_numpy(int)] = means.to_numpy(float)
    return prof
