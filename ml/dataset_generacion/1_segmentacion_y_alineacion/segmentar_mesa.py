"""Segmenta la hoja (con mango) sobre la mesa blanca, sin IA generativa.
Uso: python segmentar_mesa.py <carpeta_fotos> <salida>
Semilla por diferencia de color con la mesa (Lab) -> GrabCut -> componente mayor -> relleno."""
import cv2, numpy as np, sys, glob, os
SRC, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True)
# Contorno aproximado trazado a mano (px de la foto original) para fotos donde el color no basta
POLY = {'caraA_residuo_1306': [(25,1205),(1000,1276),(2200,1296),(3200,1314),(4000,1288),(4000,1705),(3211,1695),(2667,1778),(2222,1828),(1778,1866),(1333,1890),(1000,1870),(667,1812),(400,1696),(222,1590),(133,1488),(67,1334)]}

def rellenar_lomo(m):
    """El lomo del M11-4 es recto. Donde el grabado o un reflejo claro 'muerden' la silueta desde el lomo,
    se rellena hasta la recta del lomo (ajuste robusto). Solo agrega píxeles entre el lomo y la silueta."""
    ys, xs = np.nonzero(m); pts = np.stack([xs, ys], 1).astype(float); c = pts.mean(0)
    ev, evec = np.linalg.eigh(np.cov((pts - c).T)); ax = evec[:, np.argmax(ev)]; ang = np.degrees(np.arctan2(ax[1], ax[0]))
    H, W = m.shape; R = cv2.getRotationMatrix2D(tuple(c), ang, 1.0); r = cv2.warpAffine(m, R, (W, H), flags=cv2.INTER_NEAREST)
    cols = np.nonzero(r.any(0))[0]; top = np.array([np.argmax(r[:, x]) for x in cols], float)
    bot = np.array([H - 1 - np.argmax(r[::-1, x]) for x in cols], float)
    alto = bot - top; L = len(cols)
    sel = np.arange(L // 10, L - L // 10)
    def recta(t):   # ajuste robusto; devuelve recta y fracción de columnas pegadas a ella
        ok = sel.copy()
        for _ in range(6):
            a, b = np.polyfit(cols[ok], t[ok], 1); ok = sel[np.abs(t[sel] - (a * cols[sel] + b)) < 3]
        return a, b, len(ok) / len(sel)
    # el lomo es el lado recto: el que más columnas pega a una recta
    at, bt, ft = recta(top); ab, bb, fb = recta(H - 1 - bot)
    flip = fb > ft
    if flip:
        r = r[::-1].copy(); top, bot = H - 1 - bot, H - 1 - top; a, b = ab, bb
    else: a, b = at, bt
    linea = a * cols + b
    for i, x in enumerate(cols):
        if top[i] > linea[i] + 2 and linea[i] < bot[i]: r[int(max(0, linea[i])):int(top[i]) + 1, x] = 1
    if flip: r = r[::-1].copy()
    Ri = cv2.invertAffineTransform(R); return cv2.warpAffine(r, Ri, (W, H), flags=cv2.INTER_NEAREST)

for f in sorted(glob.glob(f'{SRC}/*.jpg')):
    n = os.path.splitext(os.path.basename(f))[0]; img = cv2.imread(f)
    s = 0.25; sm = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(cv2.GaussianBlur(sm, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    bg = cv2.medianBlur(cv2.resize(lab, None, fx=1/8, fy=1/8).astype(np.uint8), 5).astype(np.float32)
    bg = cv2.resize(bg, (lab.shape[1], lab.shape[0]))
    d = np.sqrt(((lab - np.median(lab.reshape(-1, 3), 0)) ** 2 * [1, 2.5, 2.5]).sum(2))
    fg = (d > 28).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    # entre los componentes grandes, la hoja es el menos saturado (acero gris; la bolsa de papel es café)
    k, labs, st, _ = cv2.connectedComponentsWithStats(fg); cr = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128)
    cand = [i for i in range(1, k) if st[i, 4] > 0.2 * st[1:, 4].max()]
    fg = (labs == min(cand, key=lambda i: cr[labs == i].mean())).astype(np.uint8)
    if n in POLY:   # la semilla es el contorno a mano (el residuo de ladrillo confunde el color)
        fg = np.zeros(fg.shape, np.uint8); cv2.fillPoly(fg, [(np.array(POLY[n]) * s).astype(np.int32)], 1)
    gc = np.full(fg.shape, cv2.GC_PR_BGD, np.uint8)
    gc[cv2.dilate(fg, np.ones((25, 25), np.uint8)) == 0] = cv2.GC_BGD
    gc[cv2.erode(fg, np.ones((9, 9), np.uint8)) > 0] = cv2.GC_FGD
    gc[(fg > 0) & (gc != cv2.GC_FGD)] = cv2.GC_PR_FGD
    b1 = np.zeros((1, 65)); b2 = np.zeros((1, 65))
    cv2.grabCut(sm, gc, None, b1, b2, 5, cv2.GC_INIT_WITH_MASK)
    m = np.isin(gc, [cv2.GC_FGD, cv2.GC_PR_FGD]).astype(np.uint8)
    if n in POLY:   # el contorno a mano también limita: nada fuera de él es hoja
        pm = np.zeros_like(m); cv2.fillPoly(pm, [(np.array(POLY[n]) * s).astype(np.int32)], 1); m &= pm
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))   # quita hilos de las rayas de la mesa
    k, labs, st, _ = cv2.connectedComponentsWithStats(m); m = (labs == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    cn, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); m = np.zeros_like(m); cv2.drawContours(m, cn, -1, 1, -1)
    m = rellenar_lomo(m)
    m = cv2.resize(m * 255, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    m = (cv2.GaussianBlur(m, (9, 9), 0) > 127).astype(np.uint8) * 255
    cv2.imwrite(f'{OUT}/{n}.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 97]); cv2.imwrite(f'{OUT}/{n}_mask.png', m)
    pv = img.copy(); cn, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(pv, cn, -1, (0, 0, 255), 6); cv2.imwrite(f'{OUT}/prev_{n}.jpg', cv2.resize(pv, None, fx=0.25, fy=0.25))
    print(n, 'area', int((m > 0).sum()))
