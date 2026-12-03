"""Transfiere la silueta de una foto bien segmentada (plantilla) a otra foto del MISMO machete.
Puntos SIFT solo dentro de la hoja de la plantilla -> homografía RANSAC -> se deforma la máscara.
Se usa cuando la hoja, cerca del mango, tiene el mismo color que la mesa y el color no alcanza.
Uso: python transferir_silueta.py <carpeta_seg> <plantilla> <foto1> [foto2 ...]"""
import cv2, numpy as np, sys
D, T = sys.argv[1], sys.argv[2]; s = 0.5
ti = cv2.imread(f'{D}/{T}.jpg', 0); tm = cv2.imread(f'{D}/{T}_mask.png', 0)
sift = cv2.SIFT_create(6000)
zona = cv2.resize(cv2.dilate(tm, np.ones((41, 41), np.uint8)), None, fx=s, fy=s)
kt, dt = sift.detectAndCompute(cv2.resize(ti, None, fx=s, fy=s), zona)
for n in sys.argv[3:]:
    im = cv2.imread(f'{D}/{n}.jpg', 0); k, d = sift.detectAndCompute(cv2.resize(im, None, fx=s, fy=s), None)
    mt = [a for a, b in cv2.BFMatcher().knnMatch(dt, d, k=2) if a.distance < 0.75 * b.distance]
    src = np.float32([kt[m.queryIdx].pt for m in mt]) / s; dst = np.float32([k[m.trainIdx].pt for m in mt]) / s
    Hm, inl = cv2.findHomography(src, dst, cv2.RANSAC, 6.0)
    m = cv2.warpPerspective(tm, Hm, (im.shape[1], im.shape[0]), flags=cv2.INTER_LINEAR)
    cv2.imwrite(f'{D}/{n}_mask.png', ((m > 127) * 255).astype(np.uint8))
    print(n, 'coincidencias', len(mt), 'inliers', int(inl.sum()))
