"""Máscara de la zona con marcas de impacto (rayones blancos y residuo de ladrillo) en hojas alineadas.
Uso: python mascara_marcas.py <carpeta_alineadas> <salida_ground_truth>
Rayón = píxel más claro que el acero de alrededor (mediana 41 px) y poco saturado; residuo = tono naranja.
Los píxeles se agrupan (cierre morfológico) en una o pocas zonas; se descartan zonas chicas."""
import cv2, numpy as np, glob, os, sys, json
SRC, OUT = sys.argv[1], sys.argv[2]; os.makedirs(OUT, exist_ok=True); info = {}
for f in sorted(glob.glob(f'{SRC}/*_mask.png')):
    n = os.path.basename(f)[:-9]; img = cv2.imread(f'{SRC}/{n}.png'); hoja = cv2.imread(f, 0) > 127
    dentro = cv2.erode(hoja.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32); L = lab[..., 0]
    Lf = L.copy(); Lf[~hoja] = np.median(L[hoja])
    fondo = cv2.medianBlur(Lf.astype(np.uint8), 41).astype(np.float32)
    raya = (L - fondo > 9) & (np.hypot(lab[..., 1] - 128, lab[..., 2] - 128) < 14)
    ladrillo = (lab[..., 1] > 140) & (lab[..., 2] > 140)
    p = ((raya | ladrillo) & dentro).astype(np.uint8)
    p = cv2.morphologyEx(p, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    z = cv2.morphologyEx(p, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (45, 45)))
    k, lb, st, _ = cv2.connectedComponentsWithStats(z); z = np.zeros_like(z)
    for i in range(1, k):
        if st[i, 4] > 1500: z[lb == i] = 1
    z &= hoja.astype(np.uint8)
    cv2.imwrite(f'{OUT}/{n}.png', z * 255)
    ys, xs = np.nonzero(z); bb = [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)]
    info[n] = {'bbox_xywh': bb, 'area_marcas_frac_hoja': round(z.sum() / hoja.sum(), 3)}
    print(n, info[n])
json.dump(info, open(f'{OUT}/bboxes.json', 'w'), indent=1)
