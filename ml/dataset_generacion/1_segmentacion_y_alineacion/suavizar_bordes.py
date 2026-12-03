"""Elimina restos de piso pegados al contorno: erosiona la máscara (radio 12 px del lienzo) y la
recupera parcialmente (radio 4 px). Resultado: se descarta una franja de ~8 px del borde, donde la
segmentación no es confiable. Nunca agrega píxeles; el interior de la hoja no se modifica."""
import cv2, numpy as np, glob, sys
B=sys.argv[1]
E=lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1))
for f in sorted(glob.glob(f'{B}/*_mask.png')):
    m=(cv2.imread(f,0)>127).astype(np.uint8); img=cv2.imread(f[:-9]+'.png')
    s=cv2.dilate(cv2.erode(m,E(12)),E(4)); s=(cv2.GaussianBlur(s.astype(np.float32),(0,0),3)>0.5)&(m>0)
    n,lab,st,_=cv2.connectedComponentsWithStats(s.astype(np.uint8)); s=lab==(1+np.argmax(st[1:,4]))
    a=cv2.GaussianBlur(s.astype(np.float32),(3,3),0)[...,None]
    cv2.imwrite(f[:-9]+'.png',(img*a+128*(1-a)).astype(np.uint8)); cv2.imwrite(f,s.astype(np.uint8)*255)
print('ok')
