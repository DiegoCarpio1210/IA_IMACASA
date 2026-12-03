"""Machete IMACASA A09-9 usado (foto real con fondo quitado por el usuario).
Se amplía 3x con interpolación Lanczos (no agrega detalle: solo cambia el tamaño en píxeles)
y se separa la hoja del fondo gris con GrabCut."""
import cv2, numpy as np, sys
SRC, OUT = sys.argv[1], sys.argv[2]
img = cv2.imread(SRC); img = cv2.resize(img, None, fx=3, fy=3, interpolation=cv2.INTER_LANCZOS4)
H, W = img.shape[:2]; s = 0.5; sm = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); h, w = sm.shape[:2]
mask = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
mask[:int(0.06*h), :] = cv2.GC_BGD; mask[int(0.95*h):, :] = cv2.GC_BGD; mask[:, :int(0.02*w)] = cv2.GC_BGD
# núcleo seguro de la hoja y del mango
cv2.line(mask, (int(0.10*w), int(0.40*h)), (int(0.84*w), int(0.45*h)), cv2.GC_FGD, 18)
cv2.line(mask, (int(0.20*w), int(0.60*h)), (int(0.75*w), int(0.62*h)), cv2.GC_FGD, 14)
cv2.line(mask, (int(0.90*w), int(0.40*h)), (int(0.99*w), int(0.40*h)), cv2.GC_FGD, 14)
bg = np.zeros((1, 65)); fg = np.zeros((1, 65)); cv2.grabCut(sm, mask, None, bg, fg, 10, cv2.GC_INIT_WITH_MASK)
m = np.where((mask == 1) | (mask == 3), 255, 0).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(m); m = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8) * 255
cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); m2 = np.zeros_like(m); cv2.drawContours(m2, cnts, -1, 255, -1)
M = cv2.resize(m2, (W, H), interpolation=cv2.INTER_LINEAR)
a = cv2.GaussianBlur(M, (5, 5), 0).astype(float)[..., None] / 255
nombre = 'imacasa_A09-9usada_sup_1'
cv2.imwrite(f'{OUT}/{nombre}.jpg', (img * a + 128 * (1 - a)).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 97])
cv2.imwrite(f'{OUT}/{nombre}_mask.png', (M > 127).astype(np.uint8) * 255)
c, _ = cv2.findContours((M > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); chk = img.copy(); cv2.drawContours(chk, c, -1, (0, 0, 255), 4)
cv2.imwrite(f'{OUT}/{nombre}_control.jpg', cv2.resize(chk, None, fx=0.5, fy=0.5))
print('ok', img.shape)
