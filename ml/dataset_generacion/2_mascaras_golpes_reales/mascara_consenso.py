"""Ground truth común: todas las fotos son del MISMO estado físico de la hoja, así que la zona dañada
es la misma en coordenadas de la hoja alineada. Se toma el consenso (píxel marcado en >= 2 fotos),
se excluye el grabado (x >= X_GRABADO) y se rellena; luego se recorta con la silueta de cada foto.
Uso: python mascara_consenso.py <alineadas> <gt_por_foto> <salida>"""
import cv2, numpy as np, glob, os, sys, json
A, G, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
X_GRABADO = int(sys.argv[4]) if len(sys.argv) > 4 else 735   # la cara B no tiene grabado: pasar 1024
ms = {os.path.basename(f)[:-4]: cv2.imread(f, 0) > 0 for f in sorted(glob.glob(f'{G}/*.png'))}
c = (np.sum(list(ms.values()), 0) >= 2).astype(np.uint8); c[:, X_GRABADO:] = 0
c = cv2.morphologyEx(c, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))
cn, _ = cv2.findContours(c, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); c = np.zeros_like(c)
cn = [x for x in cn if cv2.contourArea(x) > 3000]; cv2.drawContours(c, cn, -1, 1, -1)
info = {}
for n in ms:
    hoja = cv2.imread(f'{A}/{n}_mask.png', 0) > 127
    z = (c.astype(bool) & cv2.erode(hoja.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)).astype(np.uint8)
    cv2.imwrite(f'{OUT}/{n}.png', z * 255)
    ys, xs = np.nonzero(z); info[n] = {'bbox_xywh': [int(xs.min()), int(ys.min()), int(np.ptp(xs) + 1), int(np.ptp(ys) + 1)],
                                       'frac_hoja': round(float(z.sum() / hoja.sum()), 3)}
    print(n, info[n])
json.dump(info, open(f'{OUT}/bboxes.json', 'w'), indent=1)
