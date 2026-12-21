import numpy as np

from parksmart.data_sources import load_sample
from parksmart.models import Category, Feature
from parksmart.scoring import haversine_m, recommend

CENTRO = (36.7213, -4.4214)


def test_haversine_distancia_conocida():
    # Plaza de la Constitución -> Catedral de Málaga: unos 300 m
    d = haversine_m(*CENTRO, np.array([36.7202]), np.array([-4.4192]))[0]
    assert 200 < d < 300


def test_haversine_cero():
    assert haversine_m(*CENTRO, np.array([CENTRO[0]]), np.array([CENTRO[1]]))[0] == 0


def _f(i, cat, dlat, **kw):
    return Feature(id=str(i), category=cat, coords=[(CENTRO[0] + dlat, CENTRO[1])], **kw)


def test_recomienda_solo_donde_se_puede_aparcar():
    feats = [_f(1, Category.NO_PARKING, 0.0001), _f(2, Category.FREE, 0.002),
             _f(3, Category.TIME_RESTRICTED, 0.0002)]
    recs = recommend(feats, *CENTRO)
    assert [r.feature.id for r in recs] == ["2"]


def test_mas_cerca_y_gratis_gana():
    feats = [_f(1, Category.FREE, 0.001), _f(2, Category.FREE, 0.004), _f(3, Category.GARAGE, 0.001)]
    recs = recommend(feats, *CENTRO)
    assert recs[0].feature.id == "1"


def test_parking_lleno_va_al_final():
    feats = [_f(1, Category.GARAGE, 0.0005, capacity=100, free_spaces=0),
             _f(2, Category.GARAGE, 0.003, capacity=100, free_spaces=50)]
    recs = recommend(feats, *CENTRO)
    assert recs[0].feature.id == "2"


def test_descarta_lejanos():
    assert recommend([_f(1, Category.FREE, 0.05)], *CENTRO) == []


def test_datos_de_ejemplo_cargan_y_recomiendan():
    feats, streets = load_sample()
    assert streets and feats
    assert {f.category for f in feats} >= {Category.FREE, Category.GARAGE, Category.NO_PARKING}
    recs = recommend(feats, *CENTRO)
    assert len(recs) == 5
    assert recs == sorted(recs, key=lambda r: -r.score)
