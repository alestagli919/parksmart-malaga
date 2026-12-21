"""Pruebas del procesado de los CSV del portal de datos abiertos (sin Internet)."""
import numpy as np
import pandas as pd

from parksmart.malaga_open_data import (
    extract_coords, hourly_profile, name_similarity, occupancy_stats, parse_parkings, parse_pmr, parse_price,
)

# Mismas columnas que publica el portal (ver diccionario de datos de cada recurso).
UBICACION = pd.DataFrame({
    "ID": [1, 2, 3],
    "NOMBRE": ["Aparcamiento Plaza de la Marina", "Parking Alcazaba", "Aparcamiento Camas"],
    "DIRECCION": ["Plaza de la Marina s/n", "Calle Alcazabilla", "Calle Camas"],
    "SDOGEOMETRIA": ["POINT (-4.4205 36.7189)", "POINT (-4.4165 36.7212)", "POINT (-4.4270 36.7240)"],
    "NROPLAZAS": [400, 250, 300],
    "PRECIOS": ["0,045 €/min", "2,50 € la hora", ""],
    "HORARIOS": ["24 horas", "7:00 a 23:00", "24 horas"],
    "ACCESOPMR": ["Si", "No", "Si"],
})
OCUPACION = pd.DataFrame({"id": ["10", "20"], "libres": [100, 0], "dato": ["x", "y"]})
CATALOGO = pd.DataFrame({"id": ["10", "20"], "nombre": ["PLAZA DE LA MARINA", "ALCAZABA"]})


def test_extract_coords_desde_wkt():
    c = extract_coords(UBICACION)
    assert np.allclose(c["lat"], [36.7189, 36.7212, 36.7240])
    assert np.allclose(c["lon"], [-4.4205, -4.4165, -4.4270])


def test_extract_coords_descarta_fuera_de_malaga():
    df = pd.DataFrame({"lat": [36.72, 40.4], "lon": [-4.42, -3.7]})
    c = extract_coords(df)
    assert not np.isnan(c.loc[0, "lat"]) and np.isnan(c.loc[1, "lat"])


def test_parse_price():
    assert parse_price("0,045 €/min") == 2.7
    assert parse_price("2,50 € la hora") == 2.5
    assert parse_price("") is None
    assert parse_price(None) is None


def test_name_similarity():
    assert name_similarity("Aparcamiento Plaza de la Marina", "PLAZA DE LA MARINA") == 1.0
    assert name_similarity("Parking Alcazaba", "Camas") == 0.0


def test_parse_parkings_une_ocupacion_por_nombre():
    df = parse_parkings(UBICACION, OCUPACION, CATALOGO)
    assert list(df["libres"].fillna(-1)) == [100, 0, -1]
    assert df.loc[0, "ocupacion"] == 0.75
    assert df.loc[1, "ocupacion"] == 1.0
    assert np.isnan(df.loc[2, "ocupacion"])
    assert list(df["pmr"]) == [True, False, True]
    assert df.loc[0, "precio_eur_h"] == 2.7


def test_parse_parkings_sin_ocupacion():
    df = parse_parkings(UBICACION)
    assert df["libres"].isna().all()


def test_parse_pmr_quita_html():
    raw = pd.DataFrame({"wkb_geometry": ["POINT (-4.42 36.72)"], "description": ["<b>Calle Larios</b> 2 plazas"]})
    out = parse_pmr(raw)
    assert out.loc[0, "descripcion"] == "Calle Larios 2 plazas"


def test_occupancy_stats():
    st = occupancy_stats(parse_parkings(UBICACION, OCUPACION, CATALOGO))
    assert st["con_datos"] == 2
    assert st["libres_totales"] == 100
    assert st["casi_llenos"] == 1
    assert abs(st["ocupacion_media"] - 0.875) < 1e-9


def test_hourly_profile():
    hist = pd.DataFrame({"fecha": pd.to_datetime(["2026-12-01 09:00", "2026-12-02 09:30", "2026-12-01 18:00"]),
                         "ocupacion": [0.5, 0.7, 0.9]})
    prof = hourly_profile(hist)
    assert prof.shape == (24,)
    assert abs(prof[9] - 0.6) < 1e-9 and prof[18] == 0.9 and np.isnan(prof[3])
