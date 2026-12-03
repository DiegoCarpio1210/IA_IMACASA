"""Cara B: las fotos limpias se tomaron en diagonal (perspectiva distinta), así que la zona dañada no cae
en el mismo lugar del lienzo y el consenso entre fotos no sirve. Se usa la máscara de CADA foto
(mascara_marcas.py), cerrada y rellenada para que sea una región continua.
Uso: python mascara_por_foto.py <alineadas> <gt_por_foto> <salida>"""
import cv2, numpy as np, glob, os, sys, json
A, G, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True); info = {}
for f in sorted(glob.glob(f'{G}/*.png')):
    n = os.path.basename(f)[:-4]; z = (cv2.imread(f, 0) > 0).astype(np.uint8)
    z = cv2.morphologyEx(z, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (61, 61)))
    cn, _ = cv2.findContours(z, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); z = np.zeros_like(z)
    cv2.drawContours(z, [c for c in cn if cv2.contourArea(c) > 3000], -1, 1, -1)
    hoja = cv2.imread(f'{A}/{n}_mask.png', 0) > 127
    z = (z.astype(bool) & cv2.erode(hoja.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)).astype(np.uint8)
    cv2.imwrite(f'{OUT}/{n}.png', z * 255); ys, xs = np.nonzero(z)
    info[n] = {'bbox_xywh': [int(xs.min()), int(ys.min()), int(np.ptp(xs) + 1), int(np.ptp(ys) + 1)], 'frac_hoja': round(float(z.sum() / hoja.sum()), 3)}
    print(n, info[n])
json.dump(info, open(f'{OUT}/bboxes.json', 'w'), indent=1)
