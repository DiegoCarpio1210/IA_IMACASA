> Exportado el 3 dic. 2026 desde el documento colaborativo del equipo (Claude Docs). Copia en Markdown para que el plan y el presupuesto sean consultables desde el repositorio. No sustituye ni modifica los Word/PDF existentes.

# PC08 Enderezado · Entrega 2 · Plan de desarrollo

Dec 3, 2026 · @Iván

Este plan acompaña al Reporte ejecutivo y tiene el detalle para que IMACASA, o el proveedor que elija, pueda ejecutar el proyecto. Cada sección responde a una parte de la guía del reto; el código y las instrucciones para correrlo están en el repositorio.

## 1. Alcance del detector: modo b

Declaramos el **modo b (detección y localización)**: la API responde OK o DEFECTO y, si hay defecto, las cajas de las zonas anómalas, sin nombrar la clase.

Los tres defectos del piloto de PC08 no se ven igual, y eso decide el alcance:

| Defecto | Dónde se ve | Método | Datos que tenemos |
| --- | --- | --- | --- |
| Golpes / abolladuras | Cara superior de la hoja | PatchCore (detección de anomalías) | 90 imágenes de golpes reales del M11-4 (aumentos derivados de 9 fotografías originales; no son 90 observaciones independientes) y 220 golpes sintéticos, solo para calibrar y probar |
| Ondulación | Perfil del lomo | Geométrico con OpenCV (separación hoja–regla) | 62 fotos de terceros y 66 sintéticas |
| Enconchado | Perfil, hoja curvada a un lado | Geométrico con OpenCV | 61 vistas de una sola pieza doblada a mano |

**Por qué b y no c.** Para clasificar hace falta un detector supervisado (por ejemplo YOLO) con cientos de ejemplos etiquetados por clase. Solo tenemos golpes reales de una pieza y un enconchado provocado a mano, así que prometer clases sería inflar el resultado.

**Por qué b y no a.** PatchCore no solo da un puntaje global: compara cada parche de la imagen con la memoria de piezas buenas y produce un mapa de anomalía. Las zonas del mapa sobre el umbral se convierten en cajas sin datos etiquetados adicionales. Lo comprobamos en el demo: las cajas caen sobre las marcas de impacto reales (sección 3).

**Límite que declaramos.** El modelo aprende solo piezas buenas vistas desde arriba. Una foto de perfil (ondulación o enconchado) sale DEFECTO por ser distinta a lo aprendido, no porque el modelo reconozca ese defecto. Por eso el perfil se mide con el método geométrico y no con esta API.

## 2. Servicio de inferencia en Docker

El mock del Checkpoint 1 evolucionó a un servicio FastAPI que corre el modelo real dentro de Docker y se publica en una URL fija.

| Endpoint | Autenticación | Respuesta verificada |
| --- | --- | --- |
| `GET /health` | ninguna | 200 `{"status":"ok"}` |
| `GET /info` | HTTP Basic | 401 sin credenciales; 200 con equipo, estación, versión, modo, modelo, umbrales y timestamp |
| `POST /predict` | HTTP Basic | 200 con veredicto; 401 sin credenciales; 415 si no es JPG/PNG; 413 si pasa de 15 MB; 422 si no es una imagen legible |

`/predict` recibe la foto en `multipart/form-data`, campo `file`, y acepta un campo opcional `modelo` (`M11-4`, `A09-9` o `A09-9p2`) para usar el umbral calibrado de ese modelo de machete. Las cajas se devuelven en píxeles de la foto enviada: `[x, y, w, h]` desde la esquina superior izquierda.

**Componentes del servicio**

- **Imagen Docker** en tres etapas: `base` (API sin modelo), `test` (pruebas) y `ml` (PyTorch CPU y pesos de ResNet18 descargados al construir, para no depender de internet al arrancar). El artefacto del modelo se monta como volumen de solo lectura.
- **Autenticación:** HTTP Basic con comparación en tiempo constante. Las credenciales viven en el `.env`, que nunca se sube al repositorio.
- **Túnel fijo:** un contenedor de ngrok con dominio estático gratuito apunta al servicio `api`. La URL no cambia al reiniciar y Docker lo levanta solo con `restart: unless-stopped`.
- **Interfaz web:** la del Checkpoint 1 (login por roles, historial e indicadores) ahora tiene la tarjeta **Analizar foto con el modelo**. Reenvía la foto a `/predict` con las credenciales del servidor, dibuja las cajas sobre la foto y guarda el caso en el historial con origen «Modelo PatchCore» para que el supervisor lo confirme o lo descarte.
- **Verificación:** `verificar.py <URL>` repite las pruebas del docente (200/401/200, `/predict` con las muestras, 401 sin credenciales y 422 con un archivo que no es imagen). Pasó en local y por la URL pública el 3 de diciembre de 2026, a unos 0,5 s por foto.

## 3. Demo del modelo de visión

El demo ilustra el mecanismo completo de punta a punta: detecta los golpes reales del machete de prueba y marca su ubicación, pero falla con piezas que no vio en entrenamiento.

### 3.1 Pipeline de inferencia

1. **Validación:** tipo de archivo, tamaño (≤ 15 MB) y lectura de la imagen.
2. **Preproceso:** se separa la hoja de la mesa (diferencia de color en espacio Lab, regiones cerradas por bordes y GrabCut \[7\]), se gira al eje largo con la punta a la izquierda, se corta el mango y se coloca en un lienzo de 1024 × 320 con fondo gris. Se guarda la transformación para devolver las cajas en la foto original. Si la imagen ya es un lienzo del dataset, se usa tal cual.
3. **Modelo:** PatchCore \[5\] extrae características de ResNet18 \[6\] (capas 2 y 3, proyectadas a 128 dimensiones) y mide la distancia de cada parche al parche bueno más cercano de su memoria. El puntaje de la pieza es la mayor distancia; el conjunto de distancias forma el mapa de anomalía.
4. **Postproceso:** el puntaje se divide entre 2 × el umbral calibrado del modelo de machete, así 0,5 es exactamente el umbral. Si lo supera, el veredicto es DEFECTO y las zonas del mapa sobre el umbral, dentro de la hoja y de al menos 150 px², se vuelven cajas.
5. **Respuesta:** JSON del contrato en modo b, con el tiempo de inferencia.

### 3.2 Datos y entrenamiento

- **Fotos propias:** 83 fotos originales tomadas por el equipo de machetes M11-4, A09-9 (dos piezas) y F10 sobre mesa, sin iluminación controlada. El M11-4 se golpeó con un ladrillo para tener golpes reales.
- **Dataset PatchCore:** 980 lienzos buenos para entrenar (variaciones de ángulo, escala y brillo de las fotos buenas), 100 buenas y 140 con golpe para calibrar el umbral, y una prueba final separada **por foto base** para que ninguna foto original aparezca en dos conjuntos.
- **Modelo:** PatchCore v0.6.1 con ResNet18 preentrenado en ImageNet; entrada de 512 × 160; coreset de 0,3 % de los parches. Entrenado con el módulo `ml/enderezado` del repositorio.

### 3.3 Resultados

| Evaluación | Golpes detectados | Falsas alarmas | AUROC |
| --- | --- | --- | --- |
| Umbral único (Youden en calibración) | 96,7 % | 40 % | 0,872 |
| Umbral por modelo de machete | 92,3 % | 0 % | M11-4: 1,000 reales / 0,991 sintéticos |
| A través de la API, sin indicar modelo (40 fotos por carpeta) | 100 % reales, 92,5 % sintéticos | 17,5 % | — |

La diferencia entre la primera y la segunda fila es el hallazgo principal: cada modelo de machete tiene su propio nivel de «normalidad», y un umbral único confunde una pieza buena de un modelo con una defectuosa de otro.

### 3.4 Ejemplos reales corriendo el servicio

**Caso con defecto** (`muestras/defecto/m11-4_caraA_golpe_01.jpg`): DEFECTO, confianza 0,61, 5 cajas, unos 560 ms. Las cajas caen sobre las marcas de impacto cerca de la punta y junto al grabado; ninguna cae en el fondo ni en el mango.

![Interfaz: foto del M11-4 con 5 cajas sobre las marcas de impacto, veredicto Defecto detectado, confianza 61 %](../evidencias/modelo/captura_IMG-0005_defecto.jpg)

*Figura: caso IMG-0005 analizado desde la interfaz con el modelo real.*

Respuesta real de `/predict` para esa foto (modelo v0.6.1, 3 dic. 2026, `docs/evidencias/modelo/golpe_01.json`):

```json
{"verdict":"DEFECTO","confidence":0.611,"mode":"b","detections":[{"bbox":[156,770,389,178],"score":0.61},{"bbox":[1012,741,216,175],"score":0.595},{"bbox":[912,864,99,93],"score":0.526},{"bbox":[1390,933,91,20],"score":0.521},{"bbox":[773,926,38,35],"score":0.508}],"image_size":[2000,1500],"inference_ms":651.4}
```

Las cajas están en píxeles de la foto enviada (2000 × 1500): `[x, y, ancho, alto]` desde la esquina superior izquierda. La primera, la de mayor anomalía, cubre la zona de impactos cerca de la punta.

**Caso OK** (`muestras/ok/m11-4_caraA_ok_01.jpg`): OK, confianza 0,56, sin cajas, unos 530 ms.

![Interfaz: foto del M11-4 sin cajas, veredicto Pieza OK, confianza 57 %](../evidencias/modelo/captura_IMG-0006_ok.jpg)

*Figura: caso IMG-0006, pieza OK; el modelo no marca zonas.*

### 3.5 Caso donde el demo falla

Con una pieza que el modelo no vio en entrenamiento, el demo da falsas alarmas: la segunda A09-9, comprada en tienda y sin fotos en el entrenamiento, tuvo **47 % de falsas alarmas** (19 de 40 fotos buenas marcadas DEFECTO), contra 3 % en el M11-4, que sí estaba en el entrenamiento.

**Por qué falla.** PatchCore no aprende qué es un golpe: aprende cómo se ven las piezas buenas que conoce. Otra pieza del mismo modelo trae otro acabado, otros reflejos y otra posición del grabado, y todo eso le parece anomalía. Con pocas imágenes y sin luz controlada, esa variación pesa más que el defecto.

**Cómo lo comprobamos.** Al pasar las fotos buenas de esa pieza al entrenamiento (v0.6.1), sus falsas alarmas bajaron a 0 %, pero el rendimiento en las otras fotos no mejoró (AUROC 0,940 → 0,927 en la foto base que estaba en ambas pruebas). El problema era la pieza no vista, no el modelo.

**Otros fallos observados:**

- Machetes Truper y piezas usadas: 20 de 20 marcadas DEFECTO; son familias que el modelo nunca vio.
- Fotos de perfil (ondulación y enconchado): 100 % DEFECTO por ser imágenes distintas, no porque el modelo reconozca esos defectos.
- Margen estrecho en las piezas OK: las fotos OK de prueba quedan con confianza de 0,51–0,56, cerca del umbral. Otra mesa, otra luz u otra cámara pueden cambiar el veredicto.

**Consecuencia para planta:** cada modelo de machete nuevo necesita sus fotos de referencia buenas antes de inspeccionarse, y la captura debe ser controlada (cabina, sección 4).

## 4. Esquema de implementación en planta

Proponemos empezar con una **cabina de inspección fija** junto a los puestos de Enderezado, operada por QA, y pasar después a la banda indexada con cámaras propuesta en el Checkpoint 1.

La cabina va primero porque el demo mostró que el mayor riesgo es la captura: con luz y fondo distintos, las piezas OK quedan cerca del umbral. Una cabina fija la luz, la distancia y la posición, y se instala sin tocar la línea.

| Pregunta | Respuesta para el piloto |
| --- | --- |
| ¿Quién la opera? | Inspector de QA del área de cuchillos, un turno al inicio |
| ¿Dónde? | Entre la salida de Pulido y los 6–8 puestos de Enderezado, en el paso de los carritos |
| ¿Con qué dispositivo? | Cabina opaca con cámara cenital global shutter de 5 MP, luz difusa y luz rasante, nodo edge con el servicio Docker y un monitor de 15–22" |
| ¿Cómo se captura? | QA apoya el machete en una cuna con tope y regla de escala, con el grabado hacia arriba, y pulsa un pedal o botón; el disparo es automático |
| ¿Cómo se muestra el veredicto? | En el monitor: foto, OK en verde o DEFECTO en rojo, y cajas sobre las zonas sospechosas, en menos de 2 s |
| ¿Cómo se conecta con el servicio? | El nodo edge corre la misma imagen Docker (`/predict`) en la red local; la interfaz web guarda cada caso en el historial con su foto |

*(Diagrama «Esquema de la cabina piloto en PC08 · propuesta del equipo»: ver la versión en línea del documento y [docs/diagramas](../diagramas).)*

La línea discontinua es el registro: todos los casos, OK o DEFECTO, quedan en el historial con su foto; las decisiones del supervisor vuelven como etiquetas.

**Flujo de una pieza**

1. QA toma el machete del carrito, lo coloca en la cuna y elige el modelo de machete en la pantalla (o lo deja fijo para el lote).
2. La cámara captura con luz difusa y luego con luz rasante, que resalta los relieves de los golpes.
3. El nodo edge llama a `/predict` y el monitor muestra el veredicto.
4. **OK:** la pieza sigue a Enderezado. **DEFECTO:** va a una bandeja roja y el caso queda pendiente en el historial; el supervisor lo confirma o lo descarta desde la interfaz, y esa decisión es la etiqueta que alimenta el reentrenamiento (sección 5).
5. El perfil (ondulación y enconchado) se mide en una segunda posición de la cabina, con contraluz y vista lateral, mediante el método geométrico.

**Ergonomía.** Cuna a la altura del codo (unos 95–105 cm) para trabajar de pie sin agacharse; abertura frontal amplia para meter el machete con una mano; tope que evita colocar la pieza al revés; monitor a la altura de los ojos; pedal para tener las manos libres. La cabina opaca evita que la luz del galpón cambie el resultado y protege los ojos de la luz rasante.

**Cadencia.** Con unos 10 s por pieza (colocar, capturar, retirar), un inspector revisa unas 360 piezas por hora. Es muestreo para el piloto, no el 100 % de los 15 000 machetes diarios comunicados; el 100 % requiere la banda indexada de la fase de producción (sección 8).

## 5. Prácticas de MLOps

El CI, el versionado por huella SHA-256 y el registro de modelos ya están implementados; DVC, MLflow y el monitoreo en planta quedan como plan con criterios concretos.

### 5.1 CI/CD

Cada push a GitHub corre dos flujos de GitHub Actions:

| Flujo | Pasos | Archivo |
| --- | --- | --- |
| CI del servicio | `ruff` (linter) → `pytest` (contrato de `/health`, `/info` y `/predict`, preproceso, interfaz y roles) → construcción de la imagen y pruebas dentro de ella → prueba de humo del contenedor (200/401/200 y un `/predict`) | `.github/workflows/ci.yml` |
| CI del módulo de ML | compilación, prueba de la línea de comandos, 90 pruebas del entrenamiento y la evaluación, y construcción de su imagen | `.github/workflows/enderezado-ml.yml` |

Un cambio solo se une a `main` con el CI en verde. El CI usa el motor sin modelo (`ENGINE=stub`) para no depender del artefacto; el modelo real se prueba con `verificar.py` antes de cada despliegue.

**Desplegar sin tumbar el servicio (azul/verde).** La versión nueva arranca en otro contenedor y puerto mientras la actual sigue respondiendo. Solo si pasa `verificar.py` (contrato, muestras, 401 y 422) recibe el tráfico; la imagen anterior queda etiquetada para volver atrás con un comando. En el demo, con un solo contenedor tras el túnel, el cambio deja la API sin responder unos 20–40 s mientras carga el modelo; en planta se elimina con dos réplicas detrás de un proxy que solo envía tráfico a la que pasa `/health`. El procedimiento está en `docs/DESPLIEGUE_SIN_CORTES.md`.

### 5.2 Versionado y reproducibilidad

- **Datos:** cada entrenamiento genera un manifiesto con la ruta, el rol (entrenamiento, calibración, prueba) y el SHA-256 de cada imagen. Su huella (`manifest_sha256`) queda en el `metadata.json` del modelo, junto con las huellas de la configuración de preproceso y de PatchCore.
- **Modelos:** cada artefacto se publica como *release* (`modelo-v0.6.1`) con el SHA-256 del zip. El registro del módulo de ML es de solo agregar y anota cada modelo como registrado, aprobado, rechazado o revertido.
- **Trazabilidad de un veredicto:** `/info` indica el artefacto en servicio, y cada caso guardado en la interfaz lleva su fecha y el modelo de machete; el `metadata.json` lleva al manifiesto exacto de datos. Así, dado un veredicto, se sabe con qué datos y qué modelo se produjo. Pendiente: guardar también el nombre del artefacto en cada caso, para no depender de la fecha del despliegue.
- **Plan:** pasar las imágenes a DVC con almacenamiento remoto (el manifiesto actual ya cumple ese papel) y registrar métricas y artefactos en MLflow desde el mes 3, cuando haya varios modelos de machete.

### 5.3 Política de reentrenamiento

**Disparadores** (el primero que se cumpla):

- Llega un modelo de machete nuevo a la línea: no se inspecciona con PatchCore hasta tener al menos 50 piezas buenas fotografiadas (el caso que falla, sección 3.5).
- Se acumulan 200 casos nuevos confirmados por el supervisor para un modelo de machete.
- Deriva: la mediana semanal del puntaje de las piezas OK sube más de 15 % sobre su línea base, o más del 20 % de las piezas cae en la zona de duda (confianza 0,45–0,55).
- Calendario: revisión trimestral aunque no se cumpla lo anterior.

**Datos y humano en el bucle.** Cada DEFECTO queda pendiente en la interfaz; el supervisor lo confirma o lo descarta, y esa decisión es la etiqueta. Un DEFECTO descartado es una pieza buena que el modelo no conocía y entra al entrenamiento como normal. Para evitar fuga de datos, todas las fotos de una misma pieza física van al mismo conjunto, y el conjunto de prueba se congela y nunca se usa para entrenar.

**Compuerta champion/challenger.** El modelo nuevo (challenger) reemplaza al de producción (champion) solo si, en el conjunto de prueba fijo:

1. detecta al menos los mismos golpes que el champion;
2. no tiene más falsas alarmas;
3. ningún modelo de machete empeora más de 2 puntos en ninguna de las dos medidas; y
4. pasa una semana en modo sombra (analiza las mismas piezas sin decidir) sin más desacuerdos con el supervisor que el champion.

Si falla, se rechaza y queda registrado. **Rollback:** volver al release anterior y a sus umbrales con el procedimiento azul/verde, en minutos.

**Monitoreo.** Por cada pieza se registra puntaje, confianza, veredicto, modelo de machete, versión del modelo, si la segmentación funcionó y tiempo de inferencia. Un tablero por turno muestra la tasa de DEFECTO, el porcentaje en zona de duda enviado a revisión manual, el porcentaje de DEFECTO descartados por el supervisor (falsas alarmas reales) y la tasa de segmentación fallida. Si la tasa de descartes supera el doble de su línea base durante dos turnos, se alerta y se revisa la captura antes de pensar en reentrenar.

## 6. Datos para una versión de producción

Para el piloto de tres defectos y tres modelos de machete estimamos unas 1 400 piezas físicas y unas 7 000 imágenes; la cifra depende sobre todo de cuántos modelos de machete se inspeccionen.

**Qué cambió desde el Checkpoint 1.** Allí estimamos 600 piezas (300 sanas y 100 por cada defecto) con 6 fotos por pieza, 3 600 en total \[18\]. El demo mostró que la normalidad de un modelo de machete no sirve para otro, así que ahora pedimos 300 piezas sanas por modelo y 100 piezas con golpes por modelo. Mantenemos las 6 fotos por pieza sana (2 laterales y 4 superiores con distinta luz) y la separación por pieza física.

**Referencias de magnitud.** MVTec AD, el banco de pruebas estándar de detección de anomalías, entrena con 60 a 391 imágenes buenas por categoría (3 629 en total, 15 categorías) \[1\]. Para detección supervisada, Ultralytics recomienda al menos 1 500 imágenes y 10 000 instancias etiquetadas por clase \[2\]. Nuestro demo confirmó que en PatchCore cada modelo de machete es una «categoría» distinta: la normalidad de uno no sirve para otro.

**Reglas de conteo.** Una pieza buena fotografiada en todas las vistas sirve como ejemplo OK para todos los defectos, así que las piezas OK no se suman por defecto. Las piezas defectuosas sí son distintas por defecto. La separación se hace **por pieza física** y por día de captura, nunca por foto; las variaciones generadas por computadora no cuentan como datos nuevos.

| Defecto | OK (piezas) | Con defecto (piezas) | Split | Argumento |
| --- | --- | --- | --- | --- |
| Golpes / abolladuras | 300 por modelo de machete | 100 por modelo | OK: 70/15/15; defectos solo en validación y prueba (50/50) | Detección de anomalías: entrena solo con buenas, como MVTec AD (60–391 por categoría); subimos a 300 por la variación de acabado y reflejos que vimos entre piezas del mismo modelo |
| Ondulación del lomo | las mismas | 100 en total | Sin entrenamiento: 50 % calibración del umbral, 50 % prueba | Método geométrico: solo hay que fijar la tolerancia del perfil por modelo, no aprender una apariencia |
| Enconchado | las mismas | 100 en total | 50/50 calibración y prueba | Igual que ondulación; defecto grande y visible de perfil |
| Torcido | las mismas | 60 | 50/50 | Geométrico; requiere vista lateral y la tolerancia oficial de IMACASA |
| Mal pulido | las mismas | 150 | OK 70/15/15; defectos 50/50 | Anomalía de textura; alta variación de acabado entre lotes |
| Hoja ampollada / quemada | las mismas | 100 | OK 70/15/15; defectos 50/50 | Anomalía de color; muy visible, pero debe separarse del óxido y la suciedad |
| Huellas | las mismas | 300 (≈ 1 500 imágenes) | 70/15/15 | Solo si se pide clasificarlas (modo c): detector supervisado; defecto pequeño y de significado aún no definido por IMACASA |
| Poros | las mismas | 300 (≈ 1 500 imágenes) | 70/15/15 | Defecto pequeño: peor caso; exige mayor resolución y muchas instancias para un detector supervisado \[2\] |

**Conversión a machetes y fotos para el piloto** (golpes, ondulación y enconchado; tres modelos de machete):

| Grupo | Piezas | Fotos por pieza | Imágenes |
| --- | --- | --- | --- |
| Buenas (3 modelos × 300) | 900 | 6 (2 caras × 2 luces + 2 laterales) | 5 400 |
| Con golpes (3 modelos × 100) | 300 | 4 (2 caras × 2 luces) | 1 200 |
| Con ondulación | 100 | 2 laterales | 200 |
| Con enconchado | 100 | 2 laterales | 200 |
| **Total** | **1 400** |  | **7 000** |

Con la cabina (unos 15 s por pieza con todas las vistas) son unas 6 horas de captura efectiva, repartidas en varias semanas para cubrir lotes, turnos y días distintos. Las piezas defectuosas no se fabrican: se apartan de la revisión normal de Enderezado durante los meses 1–2. Cada modelo de machete adicional suma unas 400 piezas (300 buenas y 100 con golpes).

## 7. Arquitectura e integración de PC08, PC10 y PC12

Las tres estaciones comparten un mismo servicio y una misma plataforma: cada una corre en su nodo edge la imagen Docker con su propio modelo, y todas reportan a un servidor central de historial, tablero y registro de modelos.

*(Diagrama «Arquitectura de las tres estaciones · propuesta del equipo»: ver la versión en línea del documento y [docs/diagramas](../diagramas).)*

El registro de modelos solo publica en los nodos una versión que pasó la compuerta champion/challenger, con el despliegue azul/verde de la sección 5.

| Capa | Qué hace | Compartido o por estación |
| --- | --- | --- |
| Captura | Cabina o banda con cámara e iluminación propias de cada defecto | Por estación |
| Nodo edge | Corre la imagen Docker con `/health`, `/info` y `/predict`; decide en la línea aunque falle la red | Misma imagen; artefacto y umbrales por estación |
| Contrato | Mismo JSON de `/predict` (veredicto, confianza, modo, cajas, tamaño, tiempo) y un campo `station` | Compartido |
| Servidor central | Interfaz web con roles, historial de inspecciones, tablero por estación y turno, revisión del supervisor | Compartido |
| Registro de modelos y datos | Releases por estación (`pc08-modelo-v0.6.1`, `pc10-…`), manifiestos SHA-256 y compuerta champion/challenger | Compartido, con historial por estación |
| CI/CD | Mismo flujo: linter, pruebas del contrato, imagen y despliegue azul/verde | Compartido |

**Flujo de una pieza.** El machete pasa por PC08 (Enderezado) y después por PC10 (Montaje) o PC12 (Inyectado) según el tipo de mango, orden que IMACASA debe confirmar. Cada estación registra su veredicto con el mismo identificador de lote, así el tablero central muestra en qué estación aparece cada defecto y no solo cuántos hay.

**Qué cambia por estación.** PC08 mide superficie (PatchCore) y perfil (geometría). PC10 necesitaría mediciones dimensionales (largo, ancho, alineación de cacha) y revisión de remaches; PC12, la superficie de la cacha inyectada y el desbarbado. El servicio, el contrato, la interfaz y el ciclo de reentrenamiento son los mismos; cambian la captura, el modelo y los umbrales.

**Por qué edge y no nube.** El veredicto debe salir en menos de 2 s en la línea aunque falle internet, y las fotos de producción no salen de la planta. El servidor central puede vivir en la red local de IMACASA; solo el respaldo de datos y modelos iría a la nube, si la empresa lo aprueba.

## 8. Plan de desarrollo: 6 meses para Enderezado y 3 más para la línea

### 8.1 Fases y entregables

El plan lleva el demo a un piloto en cabina en el mes 3, a inspección del 100 % en Enderezado en el mes 6 y a Montaje e Inyectado en el mes 9, con una compuerta de decisión al final de cada mes clave.

| Mes | Fase | Entregables | Compuerta para seguir |
| --- | --- | --- | --- |
| 1 | Preparación | Criterios de golpe, ondulación y enconchado firmados por calidad; tolerancias; 3 modelos de machete elegidos; compra e instalación de la cabina | IMACASA aprueba criterios y modelos |
| 2 | Captura de datos | 1 400 piezas fotografiadas (sección 6) con su etiqueta de calidad; manifiesto versionado; pedido de la banda (entrega de 6 a 8 semanas) | Conjunto de prueba congelado, separado por pieza |
| 3 | Piloto en sombra | Modelo por modelo de machete y método de perfil calibrados; la cabina analiza en paralelo al inspector, sin decidir | Golpes detectados ≥ 90 % y falsas alarmas ≤ 5 % en la prueba congelada |
| 4 | Piloto asistido | La cabina decide en un turno con revisión del supervisor; tablero y monitoreo activos; primer reentrenamiento | Desacuerdo con calidad ≤ 5 % durante 4 semanas |
| 5 | Banda en Enderezado | Banda indexada con cámara superior y dos laterales (propuesta del Checkpoint 1); servicio en dos computadoras; prueba en paralelo con la cabina | La banda iguala a la cabina y sostiene el ritmo de la línea (31 a 45 piezas por minuto) |
| 6 | Producción y traspaso | Inspección del 100 % en Enderezado; la cabina queda para revisar piezas marcadas; manual de operación; capacitación a calidad e informática | IMACASA acepta la operación de Enderezado |
| 7 | Montaje e Inyectado: preparación | Criterios de defectos de PC10 y PC12; dos cabinas instaladas con la misma plataforma | Criterios firmados |
| 8 | Montaje e Inyectado: datos | Fotografía de piezas buenas y defectuosas de cada estación; modelos y umbrales propios | Prueba congelada por estación |
| 9 | Línea completa | Piloto asistido en PC10 y PC12; tablero único de las tres estaciones; traspaso final | Mismas metas que en Enderezado |

**De demo a piloto a producción.** El demo (hoy) prueba el flujo completo con fotos de mesa. El piloto (meses 3–4) prueba la calidad con captura controlada y un humano que decide. Producción (meses 5–6) quita al humano del camino normal y lo deja solo en los casos dudosos y en los DEFECTO.

### 8.2 Hardware recomendado

| Componente | Recomendación | Precio de referencia (USD) |
| --- | --- | --- |
| Cámara | Industrial de área, obturador global, 5 MP, USB3 (Basler ace acA2440-35uc) | 899 \[9\] |
| Óptica | Lente C-mount 12 mm para 5 MP (Basler C23-1224-5M); 8–16 mm según el largo de la hoja | 136 \[10\] |
| Luz rasante y difusa | Barra LED blanca difusa de 250 mm, 24 V | 104 c/u \[11\] |
| Contraluz para el perfil | Panel LED blanco de 300 × 300 mm | C$1 925 ≈ 1 400 \[12\] |
| Cómputo en la estación | Jetson Orin Nano Super, 67 TOPS, 8 GB | 249 \[4\] |
| Respaldo eléctrico | UPS de 1 500 VA | 262 \[13\] |
| Servidor de la planta | Servidor torre Dell PowerEdge T160 (o un servidor existente de IMACASA) | desde 3 349 \[14\] |
| Banda de inspección | Banda de 30 cm × 2,4 m (Dorner 2200), base para el indexado | 8 399 \[15\] |
| Monitor, pedal, carcasa, cableado y estructura de cabina | Compra y fabricación local | 1 150, estimado |

Las marcas son ejemplos de la categoría que cumple lo necesario; cualquier equivalente sirve. Los precios son de lista en Estados Unidos o Canadá (dic. 2026); el presupuesto de la sección 8.6 agrega flete e impuestos de importación. El cómputo en la estación debe confirmarse en el mes 4 midiendo el tiempo real a 45 piezas por minuto; si no alcanza, se usa una computadora compacta con tarjeta gráfica (unos US$1 500).

### 8.3 Refinamiento del modelo e infraestructura

- **Modelo:** un umbral y una memoria por modelo de machete (ya implementado para tres); probar backbones más grandes (Wide ResNet-50) con la captura controlada; fusionar las vistas de luz difusa y rasante; pasar al modo c solo cuando haya cientos de golpes, huellas y poros etiquetados por clase.
- **Perfil:** llevar el método geométrico de ondulación y enconchado al mismo servicio, como segundo motor de `/predict`, con tolerancias por modelo.
- **Infraestructura:** edge con Docker en cada estación; servidor central en la red local; GitHub Actions para CI/CD; DVC para imágenes y MLflow para métricas y modelos; respaldo diario de la base de datos y de los artefactos.

### 8.4 Qué necesitamos de IMACASA

- Acceso a la línea entre Pulido y Enderezado, un punto eléctrico y red local para la cabina.
- Unas 1 400 piezas para fotografiar (las buenas se devuelven al flujo) y apartar las defectuosas durante 2 meses.
- Un inspector de QA que etiquete y un supervisor que confirme los DEFECTO.
- Criterios y tolerancias escritos por defecto, y la lista de modelos de machete por volumen.
- Datos de caudal real por turno en PC08 y el orden de paso hacia PC10 y PC12.
- Un responsable de TI para la red, los respaldos y el traspaso.

### 8.5 Riesgos y mitigaciones

| Riesgo | Efecto | Mitigación |
| --- | --- | --- |
| Modelo de machete nuevo o no visto | Falsas alarmas altas (47 % en el demo) | Fotos de referencia obligatorias antes de inspeccionar; disparador de reentrenamiento |
| Luz, reflejos o posición variables | Piezas OK cerca del umbral | Cabina opaca, cuna con tope, calibración de cámara |
| Pocas piezas defectuosas | No se puede calibrar ni probar | Apartar defectos durante la captura; golpes sintéticos solo como apoyo |
| Criterio de defecto ambiguo | Etiquetas contradictorias | Criterios firmados por QA; doble revisión de casos dudosos |
| QA confía de más en el sistema | Defectos que pasan | Modo sombra primero; los DEFECTO siempre van a revisión humana |
| Falla de red o del nodo | Línea sin inspección | Decisión en el edge; repuesto del nodo; procedimiento manual de respaldo |
| Deriva por desgaste de luces o cambio de proveedor | Pérdida de calidad silenciosa | Monitoreo de puntajes y descartes; alerta y revisión de captura |

### 8.6 Presupuesto detallado

> Cifras vigentes tomadas del PDF definitivo aprobado (3 dic. 2026). Las cifras anteriores se conservan más abajo como **antecedente histórico** y ya no rigen.

| Partida | Fase 1 (meses 1–3) | Fase 2 (meses 4–6) |
| --- | ---: | ---: |
| Equipo de la cabina piloto sin servidor (desglose original abajo) | 6 374,00 | — |
| Equipo de la banda (desglose original abajo) | — | 24 504,00 |
| Servidor de la planta | 4 000,00 | — |
| Almacenamiento | 1 500,00 | — |
| Volteo de la pieza | — | 3 500,00 |
| Seguridad | — | 2 500,00 |
| Cómputo adicional | — | 2 200,00 |
| Adaptación de la banda | — | 5 000,00 |
| Especialista en visión e IA (3 meses × 2 200) | 6 600,00 | 6 600,00 |
| Subtotal antes de contingencias | 18 474,00 | 44 304,00 |
| Contingencias (10 %) | 1 847,40 | 4 430,40 |
| **Total** | **20 321,40** | **48 734,40** |

| Concepto | USD |
| --- | ---: |
| PC08 completo (F1 + F2) | 69 055,80 (≈ 69 056) |
| Expansión opcional PC10/PC12 (meses 7–9) | ≈ 21 300 |
| Programa completo estimado | ≈ 90 356 |
| Mantenimiento anual | 5 000 |
| Especialista a medio tiempo (anual) | 13 200 |
| Operación anual | 18 200 |
| Recuperación simple a US$1 por pieza | 10,2 años |
| Recuperación simple a US$5 por pieza | 0,65 años |
| Pérdida evitada necesaria para recuperar en 3 años | ≈ US$1,65 por pieza |

#### Antecedente histórico (versión anterior, reemplazada por el PDF definitivo)

El programa completo costaba unos **US$74 200** en 9 meses; Enderezado solo (meses 1–6), unos **US$52 900**. El desglose de equipo de esta versión (cabina US$6 374, banda US$24 504) sigue vigente dentro de la tabla anterior.

**Supuestos:** precios de lista de la sección 8.2; 20 % sobre el equipo importado por flete, seguro, IVA de 13 % y aranceles (0 % para bienes de origen estadounidense bajo CAFTA-DR; promedio de 0,7–3,2 % para equipo de cómputo y electrónico) \[16\]; especialista en visión e IA con salario de unos US$1 700 al mes, nivel alto del rango de ingenieros de software en El Salvador \[17\], más 30 % de cargas y prestaciones (supuesto); 10 % de imprevistos. Las partidas marcadas «est.» son estimaciones del equipo.

| Partida | Detalle | USD |
| --- | --- | --- |
| **Fase 1: cabina piloto en Enderezado (meses 1–3)** |  |  |
| Cámaras y lentes | 2 juegos: cenital y lateral (2 × 1 035) | 2 070 |
| Iluminación | 4 barras LED (416) y 1 contraluz (1 400) | 1 816 |
| Cómputo y respaldo | Jetson (249), accesorios (150, est.), UPS (262) | 661 |
| Cabina y puesto | Estructura, cuna con tope, monitor, pedal, cableado (1 000, est.) | 1 000 |
| Importación | 20 % sobre cámaras, lentes, iluminación y Jetson (4 135) | 827 |
| Servidor de la planta | PowerEdge T160 con importación (se omite si IMACASA ya tiene uno) | 4 000 |
| Especialista | 3 meses × 2 200 | 6 600 |
| **Subtotal fase 1** |  | **16 974** |
| **Fase 2: banda en Enderezado (meses 4–6)** |  |  |
| Banda | Dorner 2200, 30 cm × 2,4 m | 8 399 |
| Cámaras y lentes | 3 juegos: superior y dos laterales (3 × 1 035) | 3 105 |
| Iluminación | 4 barras (416) y 2 contraluces (2 800) | 3 216 |
| Cómputo | 2 computadoras de estación para tener respaldo (498) y accesorios (300, est.) | 798 |
| Indexado y sensores | Sensor de presencia y controlador de la banda (est.) | 1 500 |
| Integración en planta | Montaje mecánico y eléctrico por integrador local (est.) | 4 000 |
| Puesto | UPS (262) y monitor (120, est.) | 382 |
| Importación | 20 % sobre banda, cámaras, iluminación y cómputo (15 518) | 3 104 |
| Especialista | 3 meses × 2 200 | 6 600 |
| **Subtotal fase 2** |  | **31 104** |
| **Fase 3: Montaje e Inyectado (meses 7–9)** |  |  |
| Dos cabinas | Igual que la de la fase 1, sin servidor (2 × 6 374) | 12 748 |
| Especialista | 3 meses × 2 200 | 6 600 |
| **Subtotal fase 3** |  | **19 348** |
| **Subtotal del programa** |  | **67 426** |
| Imprevistos | 10 % | 6 743 |
| **Total del programa** |  | **74 169** |

**Costos que no son desembolso:** horas del inspector y del supervisor de calidad (captura de unas 6 horas y revisión de unas 7 000 fotos, unas 20 horas), del responsable de informática y el apartado temporal de piezas defectuosas. **Costo anual después del traspaso (histórico; vigente: mantenimiento US$5 000 y operación US$18 200 al año):** repuestos y mantenimiento (unos US$4 700, el 10 % del equipo) y medio tiempo de un especialista para reentrenar (unos US$13 200).

## Referencias

&#91;1\] P. Bergmann, M. Fauser, D. Sattlegger y C. Steger, «MVTec AD — A comprehensive real-world dataset for unsupervised anomaly detection», en *Proc. IEEE/CVF CVPR*, 2019, pp. 9592–9600. [En línea](https://openaccess.thecvf.com/content_CVPR_2019/papers/Bergmann_MVTec_AD_--_A_Comprehensive_Real-World_Dataset_for_Unsupervised_Anomaly_CVPR_2019_paper.pdf)

&#91;2\] Ultralytics, «Tips for best training results», documentación de YOLOv5. [En línea](https://docs.ultralytics.com/yolov5/tutorials/tips_for_best_training_results). Consultado: 3 dic. 2026.

&#91;3\] Basler AG, «Basler ace U acA2440-35uc», tienda en línea. [En línea](https://www.baslerweb.com/en/shop/acA2440-35uc/). Consultado: 3 dic. 2026.

&#91;4\] NVIDIA, «NVIDIA unveils its most affordable generative AI supercomputer», blog de NVIDIA, dic. 2024. [En línea](https://blogs.nvidia.com/blog/jetson-generative-ai-supercomputer). Consultado: 3 dic. 2026.

&#91;5\] K. Roth, L. Pemula, J. Zepeda, B. Schölkopf, T. Brox y P. Gehler, «Towards total recall in industrial anomaly detection», en *Proc. IEEE/CVF CVPR*, 2022, pp. 14318–14328.

&#91;6\] K. He, X. Zhang, S. Ren y J. Sun, «Deep residual learning for image recognition», en *Proc. IEEE CVPR*, 2016, pp. 770–778.

&#91;7\] C. Rother, V. Kolmogorov y A. Blake, «‘GrabCut’: Interactive foreground extraction using iterated graph cuts», *ACM Trans. Graph.*, vol. 23, n.º 3, pp. 309–314, 2004.

&#91;8\] Pimientero AI G2, «IA\_IMACASA», repositorio GitHub, 2026. [En línea](https://github.com/DiegoCarpio1210/IA_IMACASA)

&#91;9\] Machine Vision Store, «Basler Ace U acA2440-35uc», catálogo, US$899. [En línea](https://machinevisionstore.com/catalog/details/1681). Consultado: 3 dic. 2026.

&#91;10\] Machine Vision Store, «Basler C23-1224-5M», catálogo, US$136. [En línea](https://machinevisionstore.com/catalog/details/16833). Consultado: 3 dic. 2026.

&#91;11\] DigiKey, «Machine Vision Lighting», catálogo (barras LED blancas difusas, US$87–125). [En línea](https://www.digikey.com/en/products/filter/machine-vision-lighting/826). Consultado: 3 dic. 2026.

&#91;12\] Edmund Optics, «300 x 300 High Power LED Backlight», C$1 925 (precio consultado en la variante azul de la serie; la blanca es del mismo catálogo). [En línea](https://www.edmundoptics.ca/p/blue-300-x-300-high-power-led-backlight/49410/). Consultado: 3 dic. 2026.

&#91;13\] CDW, «APC Back-UPS Pro 1500VA (BN1500M2)», US$261,99. [En línea](https://www.cdw.com/product/apc-back-ups-pro-bn-1500va-10-outlet/5507684). Consultado: 3 dic. 2026.

&#91;14\] Dell Technologies, «PowerEdge T160», desde US$3 349. [En línea](https://www.dell.com/en-us/shop/ipovw/poweredge-t160). Consultado: 3 dic. 2026.

&#91;15\] Global Industrial, «Dorner 2200 Series conveyor, 12 in × 8 ft», US$8 399. [En línea](https://www.globalindustrial.com/p/2200-series-small-med-parts-hndl-conveyor-std-belt-8-x-12-80-lb-cap-6-36-fpm). Consultado: 3 dic. 2026.

&#91;16\] International Trade Administration, «El Salvador — Import Tariffs», U.S. Department of Commerce. [En línea](https://www.trade.gov/knowledge-product/el-salvador-import-tariffs). Consultado: 3 dic. 2026.

&#91;17\] Paylab, «Software Engineer — salarios en El Salvador» (montos en colones, convertidos a 8,75 colones por dólar). [En línea](https://paylab.com/sv/salaryinfo/information-technology/software-engineer?lang=en). Consultado: 3 dic. 2026.

&#91;18\] Pimientero AI G2, «Checkpoint 01: inspección visual propuesta antes de Enderezado», KEY Institute, 14 nov. 2026.

## Anexos (en el repositorio)

- **A.** `docs/API_INFERENCIA.md`: contrato, ejecución, resultados y límites de la API.
- **B.** `docs/DESPLIEGUE_SIN_CORTES.md`: despliegue azul/verde y rollback.
- **C.** `.github/workflows/ci.yml` y `enderezado-ml.yml`: flujos de CI.
- **D.** `models/README.md`: versión en servicio, huellas y publicación de modelos.
- **E.** `ml/enderezado/`: entrenamiento, calibración, evaluación y registro de modelos.
- **F.** Informe del Checkpoint 1 (`docs/informe/`): visita a IMACASA, contexto de producción y propuesta de banda.
