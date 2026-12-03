"""Preproceso: la MISMA cadena que generó el dataset de PatchCore, para que el modelo vea imágenes
como las de entrenamiento.

foto -> silueta (color vs. mesa + GrabCut) -> rotación al eje largo, punta a la izquierda ->
sin mango -> recorte del borde -> lienzo 1024 x 320 con fondo gris 128.

Se guarda la transformación (matriz 3x3 foto -> lienzo) para devolver las cajas en píxeles de la
foto ORIGINAL, que es lo que pide el contrato. Si la segmentación falla, se usa la foto completa
redimensionada (y se informa con `segmentada=False`).

Si la imagen YA es un lienzo (1024 x 320 o 512 x 160, como las del dataset del repo), no se vuelve a
segmentar ni a rotar: se usa tal cual. Re-alinear un lienzo lo deforma (lo voltea, estira y recorta)
y el modelo lo marca como DEFECTO aunque la pieza esté buena.
"""
from dataclasses import dataclass

import cv2
import numpy as np

CW, CH, MARGEN, FONDO = 1024, 320, 24, 128
UMBRAL_MANGO = 75      # gris por debajo del cual la pieza se considera mango (negro)
ESCALA_TRABAJO = 0.25  # la segmentación se hace sobre la foto reducida (rapidez)


@dataclass
class Preprocesada:
    lienzo: np.ndarray        # BGR 320 x 1024
    mascara: np.ndarray       # bool 320 x 1024, True = hoja
    T: np.ndarray             # 3x3, coordenadas foto original -> lienzo
    segmentada: bool


def _silueta(img: np.ndarray) -> np.ndarray:
    """Máscara uint8 (0/1) de hoja + mango a tamaño original."""
    s = ESCALA_TRABAJO if max(img.shape[:2]) > 1200 else 1.0
    sm = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(cv2.GaussianBlur(sm, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    ref = np.median(lab.reshape(-1, 3), 0)                       # color típico de la mesa
    d = np.sqrt((((lab - ref) ** 2) * [1, 2.5, 2.5]).sum(2))
    fg = (d > 28).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, labs, st, _ = cv2.connectedComponentsWithStats(fg)
    if n < 2:
        raise ValueError("sin pieza")
    cr = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    cand = [i for i in range(1, n) if st[i, 4] > 0.2 * st[1:, 4].max()]
    fg = (labs == min(cand, key=lambda i: cr[labs == i].mean())).astype(np.uint8)   # acero = poco saturado
    if fg.sum() < 0.01 * fg.size:
        raise ValueError("pieza demasiado pequeña")
    # El acero brillante cerca del mango se confunde con la mesa por color, pero su CONTORNO (lomo, filo y
    # mango) sí aparece como borde. Las zonas cerradas por bordes que se solapan con la semilla de color se
    # suman a la hoja: así no se pierde el tramo del grabado.
    bordes = cv2.dilate(cv2.Canny(cv2.GaussianBlur(cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY), (3, 3), 0), 20, 60),
                        np.ones((3, 3), np.uint8))
    n, reg, st, _ = cv2.connectedComponentsWithStats((bordes == 0).astype(np.uint8), connectivity=4)
    claro_max = np.percentile(lab[..., 0][fg > 0], 95)       # la mesa es más clara que el acero más claro
    semilla = fg.copy()
    for i in range(1, n):
        if st[i, 4] < 0.25 * fg.size:
            zona = reg == i
            if semilla[zona].mean() > 0.3 and lab[..., 0][zona].mean() <= claro_max:
                fg[zona] = 1
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    cn, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    fg = np.zeros_like(fg)
    cv2.drawContours(fg, [max(cn, key=cv2.contourArea)], -1, 1, -1)
    gc = np.full(fg.shape, cv2.GC_PR_BGD, np.uint8)
    gc[cv2.dilate(fg, np.ones((25, 25), np.uint8)) == 0] = cv2.GC_BGD
    gc[fg > 0] = cv2.GC_PR_FGD
    gc[cv2.erode(fg, np.ones((9, 9), np.uint8)) > 0] = cv2.GC_FGD
    cv2.grabCut(sm, gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    m = np.isin(gc, [cv2.GC_FGD, cv2.GC_PR_FGD]).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    n, labs, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        raise ValueError("sin pieza tras GrabCut")
    m = (labs == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    cn, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    m = np.zeros_like(m)
    cv2.drawContours(m, cn, -1, 1, -1)
    m = cv2.resize(m * 255, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    return (cv2.GaussianBlur(m, (9, 9), 0) > 127).astype(np.uint8)


def _reparar_columnas(rm: np.ndarray, x0: int, x1: int) -> np.ndarray:
    """Cerca del mango el acero brilla igual que la mesa y GrabCut "muerde" la silueta (falta el grabado o un
    tramo entero de hoja). Con la hoja ya horizontal: el lomo es una recta y el filo cambia suave, así que en las
    columnas mordidas (alto < 85 % del alto típico de las vecinas) se rellena entre la recta del lomo y el filo
    interpolado desde las columnas sanas. Solo AGREGA píxeles; nunca quita."""
    cols = np.arange(x0, x1 + 1)
    tiene = rm[:, x0:x1 + 1].any(0)
    top = np.where(tiene, np.argmax(rm[:, x0:x1 + 1] > 0, 0), -1).astype(float)
    bot = np.where(tiene, rm.shape[0] - 1 - np.argmax(rm[::-1, x0:x1 + 1] > 0, 0), -1).astype(float)
    alto = np.where(tiene, bot - top, 0)
    L = len(cols)
    ref = np.array([np.median(alto[max(0, i - L // 12):i + L // 12 + 1]) for i in range(L)])
    sanas = tiene & (alto >= 0.85 * ref)
    if sanas.sum() < 0.3 * L:
        return rm
    # lado recto = lomo: el lado cuyo borde se ajusta mejor a una recta en las columnas sanas
    def recta(v):
        c, y = cols[sanas], v[sanas]
        ok = np.ones(len(c), bool)
        for _ in range(5):
            a, b = np.polyfit(c[ok], y[ok], 1)
            ok = np.abs(y - (a * c + b)) < 3
        return a * cols + b, ok.mean()
    rt, ft = recta(top)
    rb, fb = recta(bot)
    lomo_arriba = ft >= fb
    out = rm.copy()
    idx = np.nonzero(sanas)[0]
    for i in np.nonzero(~sanas)[0]:
        # la punta se angosta por diseño: solo se reparan columnas ENTRE columnas sanas y lejos de la punta
        if i < max(idx[0], int(0.2 * L)) or i > idx[-1]:
            continue
        if lomo_arriba:
            y0, y1 = rt[i], np.interp(cols[i], cols[sanas], bot[sanas])
        else:
            y0, y1 = np.interp(cols[i], cols[sanas], top[sanas]), rb[i]
        if y1 > y0:
            out[int(max(0, y0)):int(y1) + 1, cols[i]] = 1
    return out


def _alinear(img: np.ndarray, m: np.ndarray):
    ys, xs = np.nonzero(m)
    pts = np.stack([xs, ys], 1).astype(np.float64)
    c = pts.mean(0)
    ev, evec = np.linalg.eigh(np.cov((pts - c).T))
    ax = evec[:, np.argmax(ev)]
    ang = np.degrees(np.arctan2(ax[1], ax[0]))
    H, W = m.shape
    D = int(np.hypot(H, W))
    M = cv2.getRotationMatrix2D(tuple(c), ang, 1.0)
    M[:, 2] += D / 2 - c
    T = np.vstack([M, [0, 0, 1]])
    ri = cv2.warpAffine(img, M, (D, D), borderValue=(FONDO,) * 3)
    rm = cv2.warpAffine(m, M, (D, D), flags=cv2.INTER_NEAREST)
    gray = cv2.cvtColor(ri, cv2.COLOR_BGR2GRAY)
    inm = rm > 0
    cols = np.nonzero(inm.any(0))[0]
    x0, x1 = cols.min(), cols.max()
    L = x1 - x0

    def oscuro(a, b):
        return ((gray[:, a:b] < UMBRAL_MANGO) & inm[:, a:b]).sum() / max(1, inm[:, a:b].sum())

    if oscuro(x0, x0 + L // 4) > oscuro(x1 - L // 4, x1):        # mango a la izquierda -> 180°
        ri, rm = cv2.rotate(ri, cv2.ROTATE_180), cv2.rotate(rm, cv2.ROTATE_180)
        T = np.array([[-1, 0, D - 1], [0, -1, D - 1], [0, 0, 1]], float) @ T
        gray = cv2.cvtColor(ri, cv2.COLOR_BGR2GRAY)
        inm = rm > 0
        cols = np.nonzero(inm.any(0))[0]
        x0, x1 = cols.min(), cols.max()
        L = x1 - x0
    rm = _reparar_columnas(rm, x0, x1)
    inm = rm > 0
    frac = np.array([((gray[:, x] < UMBRAL_MANGO) & inm[:, x]).sum() / max(1, inm[:, x].sum())
                     for x in range(x0, x1 + 1)])
    sm = np.convolve(frac, np.ones(15) / 15, "same")
    corte = x1
    for i in range(L // 2, L + 1):
        if sm[i] > 0.45:
            corte = x0 + i - int(0.004 * L) - 6
            break
    rm[:, corte:] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats((rm > 0).astype(np.uint8))
    bm = lab == 1 + np.argmax(st[1:, 4])
    ys, xs = np.nonzero(bm)
    bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
    crop = ri[by0:by1 + 1, bx0:bx1 + 1]
    cm = bm[by0:by1 + 1, bx0:bx1 + 1].astype(np.uint8)
    s = min((CW - 2 * MARGEN) / crop.shape[1], (CH - 2 * MARGEN) / crop.shape[0])
    crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    cm = cv2.resize(cm, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST)
    ox, oy = (CW - crop.shape[1]) // 2, (CH - crop.shape[0]) // 2
    T = np.array([[s, 0, ox - s * bx0], [0, s, oy - s * by0], [0, 0, 1]], float) @ T
    lienzo = np.full((CH, CW, 3), FONDO, np.uint8)
    mask = np.zeros((CH, CW), np.uint8)
    lienzo[oy:oy + crop.shape[0], ox:ox + crop.shape[1]] = crop
    mask[oy:oy + crop.shape[0], ox:ox + crop.shape[1]] = cm
    return lienzo, mask, T


def _recortar_borde(lienzo, mask):
    """Descarta ~8 px del contorno, como suavizar_bordes.py del dataset."""
    E = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))  # noqa: E731
    s = cv2.dilate(cv2.erode(mask, E(12)), E(4))
    s = (cv2.GaussianBlur(s.astype(np.float32), (0, 0), 3) > 0.5) & (mask > 0)
    if s.sum() == 0:
        return lienzo, mask > 0
    a = cv2.GaussianBlur(s.astype(np.float32), (3, 3), 0)[..., None]
    return (lienzo * a + FONDO * (1 - a)).astype(np.uint8), s


def _es_lienzo(img: np.ndarray) -> bool:
    return img.shape[:2] in {(CH, CW), (CH // 2, CW // 2)}


def _mascara_de_lienzo(lienzo: np.ndarray) -> np.ndarray:
    """Hoja = lo que se separa del color del fondo (mediana del marco del lienzo), componente mayor."""
    lab = cv2.cvtColor(lienzo, cv2.COLOR_BGR2LAB).astype(np.float32)
    b = 8
    marco = np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3),
                            lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)])
    d = np.linalg.norm(lab - np.median(marco, axis=0), axis=2)
    m = (d > 18).astype(np.uint8)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, k), cv2.MORPH_CLOSE, k)
    n, etiquetas, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return np.ones(lienzo.shape[:2], bool)
    return etiquetas == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))


def preprocesar(img: np.ndarray) -> Preprocesada:
    if _es_lienzo(img):
        s = CW / img.shape[1]
        lienzo = img if s == 1 else cv2.resize(img, (CW, CH), interpolation=cv2.INTER_LINEAR)
        T = np.array([[s, 0, 0], [0, s, 0], [0, 0, 1]], float)
        return Preprocesada(lienzo, _mascara_de_lienzo(lienzo), T, True)
    try:
        lienzo, mask, T = _alinear(img, _silueta(img))
        lienzo, mask = _recortar_borde(lienzo, mask)
        return Preprocesada(lienzo, mask, T, True)
    except (ValueError, cv2.error):
        H, W = img.shape[:2]
        s = min(CW / W, CH / H)
        ox, oy = (CW - W * s) / 2, (CH - H * s) / 2
        T = np.array([[s, 0, ox], [0, s, oy], [0, 0, 1]], float)
        lienzo = cv2.warpAffine(img, T[:2], (CW, CH), borderValue=(FONDO,) * 3)
        mask = cv2.warpAffine(np.ones((H, W), np.uint8), T[:2], (CW, CH), flags=cv2.INTER_NEAREST) > 0
        return Preprocesada(lienzo, mask, T, False)


def caja_a_original(bbox_lienzo, T: np.ndarray, tam_original) -> list:
    """[x, y, w, h] del lienzo -> [x, y, w, h] en la foto original (caja que encierra las 4 esquinas)."""
    x, y, w, h = bbox_lienzo
    esq = np.array([[x, y, 1], [x + w, y, 1], [x, y + h, 1], [x + w, y + h, 1]], float).T
    o = np.linalg.inv(T) @ esq
    W, H = tam_original
    x0, y0 = np.clip(o[0].min(), 0, W), np.clip(o[1].min(), 0, H)
    x1, y1 = np.clip(o[0].max(), 0, W), np.clip(o[1].max(), 0, H)
    return [int(round(x0)), int(round(y0)), int(round(x1 - x0)), int(round(y1 - y0))]
