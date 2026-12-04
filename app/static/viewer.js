'use strict';
(()=>{
 const el=id=>document.getElementById(id),svg=el('inspectionSvg'),object=el('inspectionObject'),marker=el('defectMarker'),boxes=el('modelBoxes');
 const NS='http://www.w3.org/2000/svg';
 const guides={
 'Golpes': [449,161,94,65,'Superficie de la hoja','Explorar la irregularidad superficial. La profundidad y el límite de rechazo requieren validación instrumental o captura apropiada.'],
 'Huellas': [340,163,110,55,'Marca superficial por definir','El significado industrial de «huellas» está pendiente. Esta zona es únicamente un ejemplo de navegación.'],
 'Poros': [520,162,70,48,'Detalle superficial','Revisar pequeños puntos o discontinuidades. Hace falta definir el tamaño mínimo de interés y la resolución de captura.'],
 'Ondulado del lomo': [440,125,230,35,'Lomo de la hoja','Comparar el contorno con una referencia geométrica. La vista y la tolerancia necesarias están pendientes.'],
 'Enconchados': [380,160,130,65,'Zona ilustrativa por definir','No se ha confirmado la definición de enconchado en IMACASA. No interpretar este dibujo como un ejemplo validado del defecto.'],
 'Torcido': [430,158,390,100,'Geometría de la hoja','Una vista superior no permite comprobar toda la deformación fuera del plano. Se debe justificar una captura especial o un instrumento.'],
 'Mal pulido': [475,158,160,65,'Acabado de superficie','Comparar textura y reflejos con iluminación controlada. La apariencia visual no equivale a medir rugosidad.'],
 'Hoja ampollada/quemada': [570,157,100,65,'Superficie y apariencia','Separar señales visibles de ampollado o coloración de las propiedades del material. La imagen no certifica el tratamiento térmico.'],
 'Largo fuera de tolerancia':[420,157,520,105,'Longitud de hoja','Se requiere escala calibrada, perspectiva controlada y tolerancia especificada. El esquema no permite medir milímetros.'],
 'Ancho fuera de tolerancia':[600,157,80,100,'Ancho de hoja','Definir dónde medir, calibración y tolerancia. No medir sobre este esquema.'],
 'Espesor fuera de medida':[440,157,190,70,'Espesor no observable aquí','Una vista superior no mide el espesor. Se necesita una captura de perfil adecuada o un instrumento.'],
 'Mal acabado':[450,160,170,70,'Acabado','Señal ilustrativa; requiere ejemplos y criterios aprobados.'],
 'Mal ajuste':[175,163,65,75,'Unión del mango y hoja','Inspeccionar el ajuste desde vistas apropiadas. Este dibujo no representa una medición.'],
 'Mal remachado':[144,162,35,35,'Remache','Inspeccionar posición y apariencia. La integridad de la unión no se certifica con este dibujo.'],
 'Remaches con óxido':[85,165,35,35,'Remache','La marca señala una región de ejemplo; no representa óxido real.'],
 'Desface de cacha':[150,163,80,75,'Alineación de cacha','Conservar la estación de origen: el mismo tipo de defecto puede registrarse en PC10 y PC12.'],
 'Dimensiones fuera de especificación':[120,165,145,70,'Geometría de cacha','Definir dimensiones, referencias y tolerancias antes de proponer medición.'],
 'Mal inyectado':[108,165,95,55,'Superficie de cacha','Investigar huellas, color, humedad y líneas de flujo según ejemplos reales.'],
 'Pollera tapada':[65,165,45,55,'Región pendiente de confirmar','La ubicación exacta de la pollera y su criterio deben confirmarse con la empresa.'],
 'Óxido en hoja':[530,166,110,60,'Superficie de hoja','Explorar variaciones de apariencia con condiciones de iluminación controladas.'],
 'Mal desbarbado':[155,180,65,40,'Borde de cacha','Señal ilustrativa de borde. Se requieren ejemplos reales para definir rebaba y criterio de rechazo.']
 };

 // Centro y largo aproximado de la pieza dibujada, para girarla sin que se salga del recuadro.
 const OBJECT={PC08:{c:[425,155],len:540},other:{c:[370,160],len:650}};
 let zoom=1,cx=380,cy=165,angle=0,event=undefined,visible=true,drag=null,zone=null;
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
 function shape(){return event&&event.station!=='PC08'?OBJECT.other:OBJECT.PC08;}
 function draw(){
  cx=clamp(cx,-100,860);cy=clamp(cy,-100,430);
  svg.setAttribute('viewBox',`${cx-380/zoom} ${cy-165/zoom} ${760/zoom} ${330/zoom}`);
  const s=shape(),[ox,oy]=s.c,scale=angle%180===0?1:Math.min(1,300/s.len);
  object.setAttribute('transform',`translate(${ox} ${oy}) rotate(${angle}) scale(${scale.toFixed(3)}) translate(${-ox} ${-oy})`);
  el('zoomValue').textContent=Math.round(zoom*100)+' %';el('zoomIn').disabled=zoom>=5;el('zoomOut').disabled=zoom<=1;
 }
 function reset(){zoom=1;cx=380;cy=165;angle=0;draw();}
 function changeZoom(factor){
  // Al empezar a acercar con una zona marcada, se centra en ella para no perderla de vista.
  if(zoom===1&&factor>1&&zone&&visible&&angle===0)[cx,cy]=zone;
  zoom=clamp(zoom*factor,1,5);if(zoom===1){cx=380;cy=165;}draw();
 }
 function applyMarker(){const real=!!(event&&event.origin==='MODELO');marker.toggleAttribute('hidden',real||!zone||!visible);boxes.toggleAttribute('hidden',!real||!visible);el('toggleMarker').textContent=visible?'Ocultar zona':'Mostrar zona';el('toggleMarker').setAttribute('aria-pressed',String(visible));}
 function focus(){if(!zone)return;angle=0;[cx,cy]=zone;zoom=clamp(Math.min(600/(zone[2]+80),250/(zone[3]+50)),1,5);visible=true;applyMarker();draw();}
 el('zoomIn').onclick=()=>changeZoom(1.3);el('zoomOut').onclick=()=>changeZoom(1/1.3);el('resetView').onclick=reset;el('focusDefect').onclick=focus;
 el('rotateView').onclick=()=>{angle=(angle+90)%360;[cx,cy]=shape().c;draw();};
 el('toggleMarker').onclick=()=>{visible=!visible;applyMarker();};
 // Rueda: acerca hacia el punto donde está el cursor.
 svg.addEventListener('wheel',e=>{
  e.preventDefault();const box=svg.getBoundingClientRect();const rx=(e.clientX-box.left)/box.width,ry=(e.clientY-box.top)/box.height;
  const px=cx-380/zoom+rx*760/zoom,py=cy-165/zoom+ry*330/zoom;
  zoom=clamp(zoom*(e.deltaY<0?1.15:1/1.15),1,5);
  if(zoom===1){cx=380;cy=165;}else{cx=px-(rx-.5)*760/zoom;cy=py-(ry-.5)*330/zoom;}
  draw();
 },{passive:false});
 svg.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,cx,cy};svg.setPointerCapture(e.pointerId);svg.classList.add('dragging');});
 svg.addEventListener('pointermove',e=>{if(!drag)return;const scale=Math.min(svg.clientWidth/(760/zoom),svg.clientHeight/(330/zoom));cx=drag.cx-(e.clientX-drag.x)/scale;cy=drag.cy-(e.clientY-drag.y)/scale;draw();});
 for(const name of ['pointerup','pointercancel','lostpointercapture'])svg.addEventListener(name,()=>{drag=null;svg.classList.remove('dragging');});
 svg.addEventListener('dblclick',focus);
 svg.addEventListener('keydown',e=>{if(!['+','=','-','0','ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;e.preventDefault();if(['+','='].includes(e.key))changeZoom(1.3);else if(e.key==='-')changeZoom(1/1.3);else if(e.key==='0')reset();else{cx+=({'ArrowLeft':-30,'ArrowRight':30}[e.key]||0)/zoom;cy+=({'ArrowUp':-30,'ArrowDown':30}[e.key]||0)/zoom;draw();}});
 function placeMarker(defect){
  const [x,y,w,h]=zone,box=el('markerBox'),tag=el('markerTag'),text=el('markerText');
  box.setAttribute('x',x-w/2);box.setAttribute('y',y-h/2);box.setAttribute('width',w);box.setAttribute('height',h);
  text.textContent=defect;const tagWidth=Math.max(60,defect.length*6.4+16),tagX=clamp(x-w/2,4,756-tagWidth),tagY=Math.max(4,y-h/2-22);
  tag.setAttribute('x',tagX);tag.setAttribute('y',tagY);tag.setAttribute('width',tagWidth);
  text.setAttribute('x',tagX+8);text.setAttribute('y',tagY+12.5);
 }
 // Cajas del modelo: vienen en píxeles de la foto original; la foto se dibuja ajustada (meet) en 760 x 330.
 function modelBoxes(next){
  boxes.replaceChildren();
  let dets=[],size=null;
  try{dets=JSON.parse(next.detections||'[]')||[];size=JSON.parse(next.image_size||'null');}catch{dets=[];}
  if(!dets.length||!size)return null;
  const [W,H]=size,s=Math.min(760/W,330/H),ox=(760-W*s)/2,oy=(330-H*s)/2;
  let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
  for(const d of dets){
   const [bx,by,bw,bh]=d.bbox,x=ox+bx*s,y=oy+by*s,w=Math.max(bw*s,4),h=Math.max(bh*s,4);
   const r=document.createElementNS(NS,'rect');
   for(const [k,v] of Object.entries({x,y,width:w,height:h,rx:3,fill:'rgba(251,173,101,.15)',stroke:'#fbad65','stroke-width':2}))r.setAttribute(k,v);
   const t=document.createElementNS(NS,'title');t.textContent='Anomalía '+(d.score*100).toFixed(0)+' %';r.append(t);boxes.append(r);
   x0=Math.min(x0,x);y0=Math.min(y0,y);x1=Math.max(x1,x+w);y1=Math.max(y1,y+h);
  }
  return [(x0+x1)/2,(y0+y1)/2,x1-x0,y1-y0,'Zonas detectadas por el modelo','PatchCore marcó estas zonas como las más distintas de las piezas buenas que aprendió. Confírmalo con la pieza física.'];
 }
 window.inspector={applyMarker,update(next){
  if(event!==undefined&&event?.id===next?.id)return;
  event=next;const real=!!(next&&next.origin==='MODELO');
  zone=real?modelBoxes(next):(next&&next.defect!=='Sin defecto'?guides[next.defect]:null);if(!real)boxes.replaceChildren();reset();visible=true;
  const image=real?{id:next.image_id,source:'MODELO',url:'/ui/images/'+next.id}:window.syntheticInspectionImage(next);const frame=el('eventImage');
  el('schemeScale').toggleAttribute('hidden',real);
  el('frameSource').textContent=real?'FOTO REAL':'IMAGEN SIMULADA';el('frameFoot').textContent=real?'MODELO PATCHCORE':'FUENTE SINTÉTICA';
  el('zoneNote').textContent=real?'Zonas marcadas por el modelo PatchCore; requieren confirmación del supervisor.':'Zona orientativa para la demostración; no la detectó un modelo de IA.';
  frame.toggleAttribute('hidden',!image);el('imageEmpty').toggleAttribute('hidden',!!image);
  if(image){frame.setAttribute('href',image.url);frame.dataset.eventId=String(next.id);frame.dataset.imageId=image.id;frame.dataset.source=image.source;svg.setAttribute('aria-label',real?`Foto ${image.id} analizada por el modelo`:`Imagen simulada ${image.id}; no es una captura real de IMACASA`);}
  else{frame.removeAttribute('href');delete frame.dataset.eventId;delete frame.dataset.imageId;delete frame.dataset.source;}
  el('focusDefect').disabled=!zone;el('toggleMarker').disabled=!zone;
  el('zoneTitle').textContent=zone?zone[4]:(next?'Pieza sin defecto':'Sin inspección');
  el('zoneGuide').textContent=zone?zone[5]:(real?'El modelo no marcó zonas: la pieza se parece a las buenas que aprendió.':next?'No hay una zona señalada. Puedes acercar y desplazar la pieza para explorarla.':'Genera un caso para ver la pieza y su zona de atención.');
  if(zone&&!real)placeMarker(next.defect);
  applyMarker();
 }};
 draw();
})();
