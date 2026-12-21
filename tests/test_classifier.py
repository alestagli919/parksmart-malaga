from parksmart.classifier import classify_elements, classify_tags
from parksmart.models import Category


def test_vado_es_prohibido():
    cat, reason = classify_tags({"highway": "service", "service": "driveway"})
    assert cat == Category.NO_PARKING
    assert "Vado" in reason


def test_entrada_parking_es_prohibido():
    assert classify_tags({"amenity": "parking_entrance"})[0] == Category.NO_PARKING


def test_parking_subterraneo_es_de_pago():
    assert classify_tags({"amenity": "parking", "parking": "underground"})[0] == Category.GARAGE


def test_parking_superficie_gratis():
    assert classify_tags({"amenity": "parking", "fee": "no"})[0] == Category.FREE


def test_parking_privado_no_cuenta():
    assert classify_tags({"amenity": "parking", "access": "private"})[0] == Category.NO_PARKING


def test_calle_con_aparcamiento_libre_esquema_nuevo():
    assert classify_tags({"highway": "residential", "parking:both": "lane"})[0] == Category.FREE


def test_calle_con_aparcamiento_esquema_antiguo():
    tags = {"highway": "residential", "parking:lane:right": "parallel"}
    assert classify_tags(tags)[0] == Category.FREE


def test_zona_azul():
    tags = {"highway": "tertiary", "parking:both": "lane", "parking:both:fee": "yes"}
    assert classify_tags(tags)[0] == Category.PAID_STREET


def test_zona_azul_esquema_antiguo():
    tags = {"highway": "tertiary", "parking:lane:both": "parallel", "parking:condition:both": "ticket"}
    assert classify_tags(tags)[0] == Category.PAID_STREET


def test_carga_y_descarga():
    tags = {"highway": "residential", "parking:right": "lane", "parking:right:restriction": "loading_only"}
    cat, reason = classify_tags(tags)
    assert cat == Category.NO_PARKING
    assert reason == "Carga y descarga"


def test_restriccion_horaria():
    tags = {"highway": "residential", "parking:right": "lane",
            "parking:right:restriction:conditional": "loading_only @ (Mo-Fr 08:00-14:00)"}
    assert classify_tags(tags)[0] == Category.TIME_RESTRICTED


def test_calle_sin_aparcamiento():
    assert classify_tags({"highway": "primary", "parking:both": "no"})[0] == Category.NO_PARKING


def test_sin_datos():
    assert classify_tags({"highway": "residential"})[0] == Category.UNVERIFIED


def test_classify_elements_descarta_calles_sin_datos():
    elements = [
        {"type": "way", "id": 1, "tags": {"highway": "residential"},
         "geometry": [{"lat": 36.72, "lon": -4.42}, {"lat": 36.721, "lon": -4.42}]},
        {"type": "way", "id": 2, "tags": {"highway": "residential", "parking:both": "lane"},
         "geometry": [{"lat": 36.72, "lon": -4.42}, {"lat": 36.721, "lon": -4.421}]},
        {"type": "node", "id": 3, "lat": 36.72, "lon": -4.42, "tags": {"amenity": "parking_entrance"}},
    ]
    df = classify_elements(elements)
    assert list(df["id"]) == ["way/2", "node/3"]
    assert list(df["category"]) == [Category.FREE, Category.NO_PARKING]


def test_classify_elements_vacio():
    assert classify_elements([]).empty
