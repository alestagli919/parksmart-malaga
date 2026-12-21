"""Análisis de imágenes con OpenCV (módulo EXPERIMENTAL).

Busca en una foto de la calle indicios de que NO se puede aparcar:

* **Bordillo amarillo** (línea amarilla continua = prohibido estacionar).
* **Señal circular azul con borde rojo** (prohibido estacionar / parada).
* **Placa de vado** (rectángulo blanco con zona roja, típica en Málaga).

Son heurísticas de color y forma, no un modelo entrenado: sirven para marcar
una zona como "sospechosa" y pedir que se revise, nunca para afirmar que un
sitio es legal. Usa solo fotos propias o con licencia abierta: las condiciones
de Google Street View no permiten analizar sus imágenes de forma automática.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Detection:
    kind: str          # "bordillo_amarillo" | "senal_prohibido" | "placa_vado"
    confidence: float  # 0..1 (heurística)
    box: tuple[int, int, int, int]  # x, y, ancho, alto


@dataclass
class VisionResult:
    detections: list[Detection] = field(default_factory=list)

    @property
    def parking_forbidden(self) -> bool:
        return any(d.confidence >= 0.5 for d in self.detections)

    def summary(self) -> str:
        if not self.detections:
            return "No se han detectado señales de prohibición (revisa igualmente la señalización)."
        kinds = sorted({d.kind.replace("_", " ") for d in self.detections})
        return "Posible prohibición: " + ", ".join(kinds)


def _mask(hsv: np.ndarray, ranges: list[tuple[tuple, tuple]]) -> np.ndarray:
    m = np.zeros(hsv.shape[:2], np.uint8)
    for lo, hi in ranges:
        m |= cv2.inRange(hsv, np.array(lo), np.array(hi))
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


RED = [((0, 90, 70), (10, 255, 255)), ((170, 90, 70), (180, 255, 255))]
YELLOW = [((18, 90, 120), (35, 255, 255))]
BLUE = [((95, 90, 60), (130, 255, 255))]


def detect_yellow_curb(img: np.ndarray) -> list[Detection]:
    """Líneas amarillas largas y finas en la mitad inferior de la imagen."""
    h, w = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = _mask(hsv, YELLOW)
    mask[: h // 2] = 0
    out = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in contours:
        x, y, cw, ch = cv2.boundingRect(c)
        elongation = max(cw, ch) / max(1, min(cw, ch))
        if max(cw, ch) > 0.25 * w and elongation > 6:
            conf = min(1.0, 0.4 + elongation / 40 + max(cw, ch) / w / 2)
            out.append(Detection("bordillo_amarillo", round(conf, 2), (x, y, cw, ch)))
    return out


def detect_no_parking_sign(img: np.ndarray) -> list[Detection]:
    """Círculos con interior azul y anillo rojo (señales R-307 / R-308)."""
    gray = cv2.medianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 5)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    red, blue = _mask(hsv, RED), _mask(hsv, BLUE)
    circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=30,
                               param1=100, param2=30, minRadius=10, maxRadius=200)
    out = []
    if circles is None:
        return out
    for x, y, r in np.round(circles[0]).astype(int):
        inner = np.zeros_like(red)
        cv2.circle(inner, (x, y), int(r * 0.7), 255, -1)
        ring = np.zeros_like(red)
        cv2.circle(ring, (x, y), r, 255, -1)
        ring = cv2.subtract(ring, inner)
        blue_ratio = cv2.countNonZero(blue & inner) / max(1, cv2.countNonZero(inner))
        red_ratio = cv2.countNonZero(red & ring) / max(1, cv2.countNonZero(ring))
        if blue_ratio > 0.3 and red_ratio > 0.3:
            conf = min(1.0, (blue_ratio + red_ratio) / 1.4)
            out.append(Detection("senal_prohibido", round(conf, 2), (x - r, y - r, 2 * r, 2 * r)))
    return out


def detect_vado_plate(img: np.ndarray) -> list[Detection]:
    """Rectángulos claros con una franja roja dentro (placa de vado permanente)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    white = _mask(hsv, [((0, 0, 190), (180, 40, 255))])
    red = _mask(hsv, RED)
    out = []
    contours, _ = cv2.findContours(white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w * h < 600 or not 0.4 < h / max(1, w) < 2.5:
            continue
        approx = cv2.approxPolyDP(c, 0.04 * cv2.arcLength(c, True), True)
        if len(approx) != 4:
            continue
        red_ratio = cv2.countNonZero(red[y:y + h, x:x + w]) / (w * h)
        if 0.08 < red_ratio < 0.6:
            out.append(Detection("placa_vado", round(min(1.0, 0.4 + red_ratio), 2), (x, y, w, h)))
    return out


def analyze_image(img: np.ndarray) -> VisionResult:
    """Ejecuta todos los detectores sobre una imagen BGR (como la devuelve ``cv2.imread``)."""
    return VisionResult(detect_yellow_curb(img) + detect_no_parking_sign(img) + detect_vado_plate(img))


def analyze_file(path: str) -> VisionResult:
    img = cv2.imread(path)
    if img is None:
        raise FileNotFoundError(f"No se puede leer la imagen: {path}")
    return analyze_image(img)


def annotate(img: np.ndarray, result: VisionResult) -> np.ndarray:
    """Dibuja las detecciones sobre una copia de la imagen."""
    out = img.copy()
    for d in result.detections:
        x, y, w, h = d.box
        cv2.rectangle(out, (x, y), (x + w, y + h), (0, 0, 255), 2)
        cv2.putText(out, f"{d.kind} {d.confidence:.0%}", (x, max(15, y - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1, cv2.LINE_AA)
    return out
