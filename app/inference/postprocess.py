"""Postproceso: mapa de anomalía (lienzo 1024 x 320) -> veredicto, confianza y cajas.

- Solo cuenta lo que está dentro de la hoja (el fondo gris no puede generar cajas).
- Píxeles con anomalía >= umbral -> regiones conexas -> se descartan las muy chicas -> una caja por región.
- Confianza: qué tan lejos está el puntaje del umbral (0,5 justo en el umbral; cerca de 1 = muy seguro).
"""
import cv2
import numpy as np

AREA_MINIMA = 150   # px del lienzo; ruido por debajo de esto


def confianza(score: float, umbral: float) -> float:
    """Distancia al umbral llevada a [0,5; 1]. Sirve para mandar a revisión manual las piezas dudosas."""
    if score >= umbral:
        c = 0.5 + 0.5 * min(1.0, (score - umbral) / max(1e-6, 1.0 - umbral))
    else:
        c = 0.5 + 0.5 * min(1.0, (umbral - score) / max(1e-6, umbral))
    return round(float(c), 3)


def regiones(mapa: np.ndarray, mascara: np.ndarray, umbral: float, maximo: int = 5):
    """Devuelve [(bbox_lienzo [x,y,w,h], score)] ordenadas de mayor a menor score."""
    m = ((mapa >= umbral) & mascara).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < AREA_MINIMA:
            continue
        out.append(([int(x), int(y), int(w), int(h)], float(np.clip(mapa[lab == i].max(), 0, 1))))
    out.sort(key=lambda r: -r[1])
    return out[:maximo]
