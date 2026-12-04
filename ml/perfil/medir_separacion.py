"""Mide, columna por columna, la franja clara entre la hoja y la línea oscura de apoyo/sombra
en una foto de perfil (hoja acostada, celular a la altura de la mesa).
Si la hoja estuviera recta y apoyada, no habría franja clara; si la punta está levantada
(enconchado), la franja crece hacia la punta.
Uso: python medir_separacion.py <foto> <salida_figura.png>"""
import cv2, numpy as np, sys, json
img = cv2.imread(sys.argv[1]); g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
Y0, Y1, OSCURO = 190, 280, 150      # banda vertical donde está la hoja en esta foto; umbral de gris
res = []
for x in range(70, 560, 10):
    col = g[Y0:Y1, x]; d = np.where(col < OSCURO)[0]
    if len(d): res.append((x, int((col[d[0]:d[-1] + 1] >= OSCURO).sum()), int(Y0 + d[0]), int(Y0 + d[-1])))
json.dump([{"x": x, "separacion_px": s} for x, s, _, _ in res], open("separacion.json", "w"), indent=1)
# figura: recorte ampliado + marcas + gráfico
y0, y1, x0, x1 = 170, 270, 30, 733; k = 3
fig = cv2.resize(img[y0:y1, x0:x1], None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST)
for x, s, ya, yb in res:
    if s > 0: cv2.line(fig, ((x - x0) * k, (ya - y0) * k), ((x - x0) * k, (yb - y0) * k), (0, 0, 255), 2)
H = 260; W = fig.shape[1]; gr = np.full((H, W, 3), 255, np.uint8); m = max(s for _, s, _, _ in res)
pts = [(int((x - x0) * k), int(H - 30 - s / m * (H - 70))) for x, s, _, _ in res]
cv2.line(gr, (0, H - 30), (W, H - 30), (150, 150, 150), 1)
for p, q in zip(pts, pts[1:]): cv2.line(gr, p, q, (0, 0, 200), 3)
cv2.putText(gr, "separacion hoja-apoyo (px): crece hacia la punta (izquierda). Max %d px" % m, (20, 30), 0, 0.8, (0, 0, 0), 2)
cv2.putText(gr, "punta", (10, H - 8), 0, 0.7, (0, 0, 0), 2); cv2.putText(gr, "hacia el mango", (W - 210, H - 8), 0, 0.7, (0, 0, 0), 2)
cv2.imwrite(sys.argv[2], np.vstack([fig, gr])); print(res)
