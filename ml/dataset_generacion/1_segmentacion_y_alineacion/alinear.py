"""Uso: python alinear.py <carpeta_limpias> <salida> [umbral_mango=75]
Alinea cada hoja en orientación canónica: eje largo horizontal, punta a la izquierda,
mango a la derecha (rotación rígida, sin espejo), quita el mango y la centra en un lienzo fijo."""
import cv2, numpy as np, sys, glob, os, json
SRC, OUT = sys.argv[1], sys.argv[2]
OSC = int(sys.argv[3]) if len(sys.argv) > 3 else 75   # umbral de gris del mango (bajar si la hoja es oscura)
CW, CH, MARGIN, BG = 1024, 320, 24, 128
def rot(img, M, size, border):
    return cv2.warpAffine(img, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=border)
info={}
for f in sorted(glob.glob(f'{SRC}/*_mask.png')):
    name=os.path.basename(f)[:-9]; img=cv2.imread(f'{SRC}/{name}.jpg'); m=cv2.imread(f,0)
    ys,xs=np.nonzero(m>127); pts=np.stack([xs,ys],1).astype(np.float64); c=pts.mean(0)
    ev,evec=np.linalg.eigh(np.cov((pts-c).T)); ax=evec[:,np.argmax(ev)]; ang=np.degrees(np.arctan2(ax[1],ax[0]))
    H,W=m.shape; D_=int(np.hypot(H,W)); M=cv2.getRotationMatrix2D(tuple(c),ang,1.0); M[:,2]+= (D_/2-c)
    ri=rot(img,M,(D_,D_),(BG,BG,BG)); rm=rot(m,M,(D_,D_),0)
    gray=cv2.cvtColor(ri,cv2.COLOR_BGR2GRAY); inm=rm>127
    cols=np.nonzero(inm.any(0))[0]; x0,x1=cols.min(),cols.max(); L=x1-x0
    dark=lambda a,b: ((gray[:,a:b]<OSC)&inm[:,a:b]).sum()/max(1,inm[:,a:b].sum())
    if dark(x0,x0+L//4)>dark(x1-L//4,x1):          # mango a la izquierda -> girar 180°
        ri=cv2.rotate(ri,cv2.ROTATE_180); rm=cv2.rotate(rm,cv2.ROTATE_180); gray=cv2.cvtColor(ri,cv2.COLOR_BGR2GRAY); inm=rm>127
        cols=np.nonzero(inm.any(0))[0]; x0,x1=cols.min(),cols.max(); L=x1-x0
    # cortar el mango: primera columna (desde la mitad hacia la derecha) donde >45 % de la pieza es oscura
    frac=np.array([((gray[:,x]<OSC)&inm[:,x]).sum()/max(1,inm[:,x].sum()) for x in range(x0,x1+1)])
    sm=np.convolve(frac,np.ones(15)/15,'same'); cut=x1
    for i in range(L//2,L+1):
        if sm[i]>0.45: cut=x0+i-int(0.004*L)-6; break
    rm[:,cut:]=0
    n,lab,st,_=cv2.connectedComponentsWithStats((rm>127).astype(np.uint8)); k=1+np.argmax(st[1:,4]); bm=(lab==k)
    ys,xs=np.nonzero(bm); bx0,bx1,by0,by1=xs.min(),xs.max(),ys.min(),ys.max()
    crop=ri[by0:by1+1,bx0:bx1+1].copy(); cm=bm[by0:by1+1,bx0:bx1+1]
    a=cv2.GaussianBlur(cm.astype(np.float32),(5,5),0)[...,None]; crop=(crop*a+BG*(1-a)).astype(np.uint8)
    s=min((CW-2*MARGIN)/crop.shape[1],(CH-2*MARGIN)/crop.shape[0])
    crop=cv2.resize(crop,None,fx=s,fy=s,interpolation=cv2.INTER_AREA); cmr=cv2.resize(cm.astype(np.uint8)*255,(crop.shape[1],crop.shape[0]),interpolation=cv2.INTER_NEAREST)
    can=np.full((CH,CW,3),BG,np.uint8); cmk=np.zeros((CH,CW),np.uint8)
    ox=(CW-crop.shape[1])//2; oy=(CH-crop.shape[0])//2
    can[oy:oy+crop.shape[0],ox:ox+crop.shape[1]]=crop; cmk[oy:oy+crop.shape[0],ox:ox+crop.shape[1]]=cmr
    cv2.imwrite(f'{OUT}/{name}.png',can); cv2.imwrite(f'{OUT}/{name}_mask.png',cmk)
    info[name]={'escala_px_original_por_px':round(1/s,3),'largo_hoja_px_original':int(bx1-bx0)}
    print(name,'escala',round(s,4),'lienzo',crop.shape)
json.dump(info,open(f'{OUT}/info.json','w'),indent=1)
