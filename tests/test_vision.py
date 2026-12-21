import cv2
import numpy as np

from parksmart.vision import analyze_image


def _calle():
    img = np.full((400, 600, 3), (120, 120, 120), np.uint8)  # asfalto gris
    return img


def test_imagen_limpia_sin_detecciones():
    assert not analyze_image(_calle()).parking_forbidden


def test_detecta_bordillo_amarillo():
    img = _calle()
    cv2.line(img, (20, 340), (580, 330), (0, 220, 255), 8)  # BGR amarillo
    res = analyze_image(img)
    assert any(d.kind == "bordillo_amarillo" for d in res.detections)
    assert res.parking_forbidden


def test_detecta_senal_prohibido():
    img = _calle()
    cv2.circle(img, (300, 120), 60, (0, 0, 220), -1)   # anillo rojo
    cv2.circle(img, (300, 120), 44, (200, 90, 20), -1)  # interior azul
    res = analyze_image(img)
    assert any(d.kind == "senal_prohibido" for d in res.detections)
