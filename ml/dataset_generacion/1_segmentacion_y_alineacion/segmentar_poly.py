"""Segmentación asistida: polígono aproximado dibujado a mano + GrabCut para ajustar el borde.
No redibuja píxeles: solo decide qué píxeles son pieza y cuáles fondo."""
import cv2, numpy as np, sys
A='/mnt/user-data/attachments/8140b22f-2972-5fc2-adf4-26489a21d4ef/'
OUT=sys.argv[1]
H_=4000/2212; V_=2.0
cfg={
 'imacasa_A09-9_sup_h1':('e1040262',H_,[(270,775),(1560,800),(2150,770),(2175,850),(2150,1045),(1900,1045),(1740,965),(1555,955),(1300,995),(1100,1030),(780,1055),(480,1000),(320,880)]),
 'imacasa_A09-9_sup_h2':('d4ef7a78',H_,[(232,780),(1525,800),(2145,765),(2160,850),(2150,1040),(1850,1040),(1700,960),(1520,945),(1300,985),(1000,1022),(780,1062),(480,1002),(295,860)]),
 'imacasa_A09-9_sup_v1':('06e461cd',V_,[(1075,0),(1222,0),(1228,335),(1218,390),(1208,750),(1175,1000),(1085,1255),(985,1405),(885,1468),(878,1440),(955,1130),(1015,850),(1060,360)]),
 'imacasa_A09-9_sup_v2':('25be795c',V_,[(1075,0),(1222,0),(1228,335),(1218,390),(1208,750),(1175,1000),(1085,1255),(985,1405),(885,1468),(878,1440),(955,1130),(1015,850),(1060,360)]),
 'imacasa_A06-9_sup_1':('0bb5f4b1',H_,[(325,812),(1712,900),(2211,890),(2211,1115),(2000,1050),(1712,1050),(1500,1065),(1200,1072),(900,1055),(600,1015),(415,925)]),
 'imacasa_A06-9_sup_2':('7bab4908',H_,[(240,795),(1742,905),(2185,920),(2195,1125),(1975,1130),(1740,1050),(1500,1065),(1150,1075),(800,1045),(500,995),(325,880)]),
}
for name,(fid,f,poly) in cfg.items():
    img=cv2.imread(A+fid+'-image.jpg'); H,W=img.shape[:2]; s=0.25
    sm=cv2.resize(img,None,fx=s,fy=s); h,w=sm.shape[:2]
    P=(np.array(poly,float)*f*s).astype(np.int32)
    inside=np.zeros((h,w),np.uint8); cv2.fillPoly(inside,[P],255)
    near=cv2.dilate(inside,np.ones((25,25),np.uint8)); core=cv2.erode(inside,np.ones((13,13),np.uint8))
    mask=np.full((h,w),cv2.GC_BGD,np.uint8); mask[near>0]=cv2.GC_PR_BGD; mask[inside>0]=cv2.GC_PR_FGD; mask[core>0]=cv2.GC_FGD
    bg=np.zeros((1,65));fg=np.zeros((1,65)); cv2.grabCut(sm,mask,None,bg,fg,10,cv2.GC_INIT_WITH_MASK)
    m=np.where((mask==1)|(mask==3),255,0).astype(np.uint8)
    n,lab,st,_=cv2.connectedComponentsWithStats(m); k=1+np.argmax(st[1:,4]); m=np.where(lab==k,255,0).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    cnts,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE); m2=np.zeros_like(m); cv2.drawContours(m2,cnts,-1,255,-1)
    M=cv2.resize(m2,(W,H),interpolation=cv2.INTER_LINEAR)
    a=cv2.GaussianBlur(M,(5,5),0).astype(float)[...,None]/255
    out=(img*a+np.full_like(img,128)*(1-a)).astype(np.uint8)
    cv2.imwrite(f'{OUT}/{name}.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,95]); cv2.imwrite(f'{OUT}/{name}_mask.png',(M>127).astype(np.uint8)*255)
    # vista de control: contorno sobre la foto original
    c,_=cv2.findContours((M>127).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); chk=img.copy(); cv2.drawContours(chk,c,-1,(0,0,255),6)
    cv2.imwrite(f'{OUT}/{name}_control.jpg',cv2.resize(chk,None,fx=0.25,fy=0.25))
    print(name,'ok')
