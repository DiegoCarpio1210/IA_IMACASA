"""Detección cualitativa de ondulación en una silueta a contraluz.
1) Segmenta la hoja (fondo claro). 2) Toma el borde izquierdo/superior desde la punta.
3) Línea base = borde suavizado (escala grande). 4) Desviación perpendicular = ondas.
5) Cuenta crestas/valles y compara con un tramo del mismo borde que se ve recto."""
import cv2, numpy as np, sys
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
D=sys.argv[1]; im=cv2.imread(D+'/ondulacion_real_tercero_01_recorte.png'); g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
m=(cv2.GaussianBlur(g,(5,5),0)<190).astype(np.uint8)
n,lab,st,_=cv2.connectedComponentsWithStats(m); m=(lab==1+np.argmax(st[1:,4])).astype(np.uint8)
c=max(cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0],key=len)[:,0,:].astype(float)
# tramo: desde la punta (punto más alto) bajando por el lado izquierdo hasta y=520
i0=np.argmin(c[:,1]); c=np.roll(c,-i0,0)
lado=c if c[len(c)//4,0]<c[0,0] else c[::-1]        # recorrer hacia la izquierda
fin=np.argmax(lado[:,1]>=520); tr=lado[:fin]
tr=tr[tr[:,1]>12]                                    # evitar el borde superior del recorte
# remuestrear por longitud de arco (1 px)
s=np.r_[0,np.cumsum(np.hypot(*np.diff(tr,axis=0).T))]; L=s[-1]; u=np.arange(0,L,1.0)
P=np.c_[np.interp(u,s,tr[:,0]),np.interp(u,s,tr[:,1])]
base=np.c_[gaussian_filter1d(P[:,0],40,mode='nearest'),gaussian_filter1d(P[:,1],40,mode='nearest')]
t=np.gradient(base,axis=0); t/=np.linalg.norm(t,axis=1)[:,None]; nrm=np.c_[-t[:,1],t[:,0]]
dev=((P-base)*nrm).sum(1); dev=gaussian_filter1d(dev,1.5)
dev[:15]=0; dev[-15:]=0
pk,_=find_peaks(dev,prominence=2.0,distance=12); vl,_=find_peaks(-dev,prominence=2.0,distance=12)
y=P[:,1]; sup=y<240; inf=y>=300
amp=lambda sel: (dev[sel].max()-dev[sel].min())/2
print(f'largo del borde analizado: {L:.0f} px')
print(f'crestas: {len(pk)}  valles: {len(vl)}')
print(f'tramo superior (y<240): amplitud ±{amp(sup):.1f} px | crestas {np.sum(sup[pk])} valles {np.sum(sup[vl])}')
print(f'tramo inferior (y>=300): amplitud ±{amp(inf):.1f} px | crestas {np.sum(inf[pk])} valles {np.sum(inf[vl])}')
if np.sum(sup[pk])>=2: print('periodo aprox (px a lo largo del borde):', round(float(np.mean(np.diff(u[pk][sup[pk]]))),1))
# figura
fig,ax=plt.subplots(1,2,figsize=(11,6.5),gridspec_kw={'width_ratios':[1,1.6]})
ax[0].imshow(cv2.cvtColor(im,cv2.COLOR_BGR2RGB)); ax[0].plot(P[:,0],P[:,1],color='#d62728',lw=1.6,label='borde detectado')
ax[0].plot(base[:,0],base[:,1],'--',color='#1f77b4',lw=1.4,label='línea base suavizada')
ax[0].scatter(P[pk,0],P[pk,1],s=30,color='#ff7f0e',zorder=3,label='crestas'); ax[0].scatter(P[vl,0],P[vl,1],s=30,color='#2ca02c',zorder=3,label='valles')
ax[0].set_axis_off(); ax[0].legend(loc='lower right',fontsize=8); ax[0].set_title('Silueta a contraluz')
ax[1].plot(u,dev,color='#333'); ax[1].axhline(0,color='#999',lw=0.8)
ax[1].scatter(u[pk],dev[pk],color='#ff7f0e',zorder=3); ax[1].scatter(u[vl],dev[vl],color='#2ca02c',zorder=3)
cut=u[np.argmax(y>=240)]; ax[1].axvspan(0,cut,color='#ffbf80',alpha=0.25,label='tramo ondulado (cerca de la punta)')
cut2=u[np.argmax(y>=300)]; ax[1].axvspan(cut2,u[-1],color='#9ecae1',alpha=0.3,label='tramo recto (referencia)')
ax[1].set_xlabel('posición a lo largo del borde desde la punta (px)'); ax[1].set_ylabel('desviación respecto a la línea base (px)')
ax[1].set_title('Perfil de desviación del borde'); ax[1].legend(fontsize=8)
fig.suptitle('Prueba cualitativa: detección de ondulación en foto real de terceros (sin escala en mm)',fontsize=11)
fig.tight_layout(); fig.savefig(D+'/prueba_ondulacion_resultado.png',dpi=150)
ref=(u>=cut2)&(u<=u[-1]-60)
print(f'tramo recto sin los últimos 60 px (borde del recorte): amplitud ±{(dev[ref].max()-dev[ref].min())/2:.1f} px, desviación típica {dev[ref].std():.2f} px')
ond=u<cut; print(f'tramo ondulado: desviación típica {dev[ond].std():.2f} px')
