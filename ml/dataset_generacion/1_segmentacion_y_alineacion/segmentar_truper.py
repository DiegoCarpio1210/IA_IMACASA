import cv2, numpy as np, sys
A='/mnt/user-data/attachments/8140b22f-2972-5fc2-adf4-26489a21d4ef/'
OUT=sys.argv[1]
f=3000/1659
poly=[(768,150),(700,175),(640,230),(600,320),(575,480),(562,800),(556,1300),(550,1700),(546,1960),(552,2212),(695,2212),(692,1960),(700,1700),(720,1300),(745,700),(762,300)]
img=cv2.imread(A+'af2e568f-image.jpg'); H,W=img.shape[:2]; s=0.25
sm=cv2.resize(img,None,fx=s,fy=s); h,w=sm.shape[:2]
P=(np.array(poly,float)*f*s).astype(np.int32)
inside=np.zeros((h,w),np.uint8); cv2.fillPoly(inside,[P],255)
near=cv2.dilate(inside,np.ones((21,21),np.uint8)); core=cv2.erode(inside,np.ones((11,11),np.uint8))
mask=np.full((h,w),cv2.GC_BGD,np.uint8); mask[near>0]=cv2.GC_PR_BGD; mask[inside>0]=cv2.GC_PR_FGD; mask[core>0]=cv2.GC_FGD
bg=np.zeros((1,65));fg=np.zeros((1,65)); cv2.grabCut(sm,mask,None,bg,fg,10,cv2.GC_INIT_WITH_MASK)
m=np.where((mask==1)|(mask==3),255,0).astype(np.uint8)
n,lab,st,_=cv2.connectedComponentsWithStats(m); k=1+np.argmax(st[1:,4]); m=np.where(lab==k,255,0).astype(np.uint8)
cnts,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE); m2=np.zeros_like(m); cv2.drawContours(m2,cnts,-1,255,-1)
M=cv2.resize(m2,(W,H)); a=cv2.GaussianBlur(M,(5,5),0).astype(float)[...,None]/255
cv2.imwrite(f'{OUT}/truper_15868_sup_1.jpg',(img*a+128*(1-a)).astype(np.uint8),[cv2.IMWRITE_JPEG_QUALITY,95]); cv2.imwrite(f'{OUT}/truper_15868_sup_1_mask.png',(M>127).astype(np.uint8)*255)
c,_=cv2.findContours((M>127).astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); chk=img.copy(); cv2.drawContours(chk,c,-1,(0,0,255),8)
cv2.imwrite(f'{OUT}/truper_15868_sup_1_control.jpg',cv2.resize(chk,None,fx=0.2,fy=0.2))
# segunda TRUPER: la limpieza anterior (d3729d7e) -> regenerar mascara desde la imagen limpia (fondo 128 exacto)
im2=cv2.imread('/tmp/claude-0/-home-claude/8140b22f-2972-5fc2-adf4-26489a21d4ef/scratchpad/cmp/limpia_deterministica.jpg')
m3=(np.abs(im2.astype(int)-128).sum(2)>18).astype(np.uint8)*255
n,lab,st,_=cv2.connectedComponentsWithStats(m3); k=1+np.argmax(st[1:,4]); m3=np.where(lab==k,255,0).astype(np.uint8)
m3=cv2.morphologyEx(m3,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
cv2.imwrite(f'{OUT}/truper_15868_sup_2.jpg',im2,[cv2.IMWRITE_JPEG_QUALITY,95]); cv2.imwrite(f'{OUT}/truper_15868_sup_2_mask.png',m3)
print('ok')
