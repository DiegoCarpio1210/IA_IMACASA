> Exportado el 3 dic. 2026 desde el documento colaborativo del equipo (Claude Docs). Copia en Markdown para que el plan y el presupuesto sean consultables desde el repositorio. No sustituye ni modifica los Word/PDF existentes.

# Inspección automática de calidad en Enderezado

Dec 3, 2026 · @Iván

**Propuesta para IMACASA · Equipo Pimientero AI**

Ingeniería de la Inteligencia Artificial · KEY Institute · Reto IMACASA, entrega final · Estación PC08 Enderezado

Diego Roberto Carpio Flamenco · Julio Roberto Guardado Quijano · Iván Daniel Salguero Esperanza · Alfredo Enmanuel Cortez Martínez

| Para probar el sistema en vivo |  |
| --- | --- |
| Repositorio | [github.com/DiegoCarpio1210/IA\_IMACASA](https://github.com/DiegoCarpio1210/IA_IMACASA) |
| Dirección del servicio | https://january-stature-booted.ngrok-free.dev |
| Usuario / contraseña | pimientero / *(se escribe aquí en la versión entregada al docente)* |
| Interfaz para IMACASA | http://localhost:8080 en el equipo de presentación |

## El problema

En Enderezado, cada machete que sale de Pulido se revisa y corrige a mano en 6 a 8 puestos. Según lo que IMACASA nos comunicó, la planta produce unos 15 000 machetes al día (hasta 20 000 en picos) y cerca del 5 % presenta algún problema: unas **750 piezas al día**. Los golpes, las ondulaciones y el enconchado de la hoja deben detectarse aquí, antes de que la pieza siga hacia el montaje del mango.

Hoy esa revisión depende del ojo de cada operario. Es visual, se hace pieza por pieza mientras las piezas se acumulan en carritos, el criterio puede cambiar entre turnos y no queda registro de qué se encontró ni dónde. Eso tiene dos costos concretos: una pieza con defecto que pasa sin ser vista se descubre en una estación posterior o en el cliente, cuando corregirla cuesta más; y, sin datos, la planta no puede saber qué lote, turno o proceso está generando los defectos para atacar la causa.

## La propuesta

Una estación de inspección que toma una foto del machete y, **en menos de 2 segundos**, muestra en pantalla si la pieza está **OK o tiene un defecto**, y marca dónde está. Cada inspección queda guardada con su foto, fecha y turno, y se consulta en un tablero que muestra cuántas piezas se marcaron, en qué turno y en qué lote. Empezamos por Enderezado (PC08) y la misma plataforma se extiende a Montaje (PC10) e Inyectado (PC12). Por dentro, la decide un modelo de visión por computadora que aprende cómo luce una pieza buena de IMACASA y señala lo que se aparta de ella.

## Ya funciona: dos piezas reales

El sistema ya corre de punta a punta con machetes IMACASA reales. Tomamos fotos de un machete M11-4 sano y del mismo modelo después de golpearlo, y las pasamos por la pantalla que usaría el inspector.

![Machete con golpes: el sistema marca Defecto detectado y encierra las marcas de impacto](../evidencias/modelo/captura_IMG-0005_defecto.jpg)

*Pieza con golpes: veredicto **Defecto detectado** en menos de un segundo, con recuadros sobre las marcas de impacto. El caso queda pendiente para que el supervisor lo confirme.*

![Machete sin defectos: el sistema marca Pieza OK sin recuadros](../evidencias/modelo/captura_IMG-0006_ok.jpg)

*Pieza sana: veredicto **Pieza OK**, sin zonas marcadas.*

Estas fotos muestran **cómo funciona**, no la precisión final: se tomaron con celular, sobre una mesa y con la luz del lugar, con pocas piezas. Con esas condiciones, las piezas sanas quedan cerca del límite de decisión y una pieza que el sistema no ha visto antes puede dar falsas alarmas. Por eso el plan empieza por controlar la foto (cabina con luz fija) y por fotografiar piezas de la planta.

## Cómo se instala en la línea

La estación es una **cabina de inspección** ubicada entre la salida de Pulido y los puestos de Enderezado, en el paso de los carritos, operada por un inspector de calidad.

*(Diagrama «Esquema de la estación de inspección en Enderezado»: ver la versión en línea del documento y [docs/diagramas](../diagramas).)*

- **Dónde:** junto a Enderezado, sin mover ninguna máquina; solo necesita un punto eléctrico y red.
- **Quién la opera:** el inspector de calidad coloca el machete en una guía con tope (siempre en la misma posición) y pisa un pedal. No escribe nada ni maneja la computadora.
- **Cómo ve el resultado:** en una pantalla frente a él aparece la foto, el veredicto en verde (OK) o rojo (Defecto) y un recuadro en la zona sospechosa, en menos de 2 segundos.
- **Qué se hace con él:** la pieza OK sigue a Enderezado. La pieza con defecto va a una bandeja roja y el supervisor la confirma o la descarta desde la misma pantalla o su celular. Su decisión queda registrada y sirve para que el sistema aprenda.
- **Por qué una cabina:** la luz del galpón cambia durante el día. La cabina cerrada da siempre la misma luz y la misma distancia, que es lo que el sistema necesita para ser confiable.

## Plan de implementación: de piloto a línea completa

En 6 meses Enderezado pasa de un piloto en cabina a inspeccionar en la línea, y en los meses 7 a 9 la misma plataforma llega a Montaje e Inyectado. Cada fase cierra con una revisión conjunta: si no se cumple la meta, no se invierte en la siguiente.

| Fase | Cuándo | Qué pasa | Meta para avanzar |
| --- | --- | --- | --- |
| 1. Piloto en cabina | Meses 1–3 | Calidad define por escrito cada defecto; se instala la cabina; se fotografían piezas de la planta; el sistema trabaja en paralelo al inspector, sin decidir | Detecta al menos 9 de cada 10 piezas con defecto y da como máximo 1 falsa alarma por cada 20 piezas sanas |
| 2. Enderezado en producción | Meses 4–6 | La cabina decide con revisión del supervisor; se instala una banda con cámaras para revisar el 100 % de las piezas al ritmo de la línea; tablero de calidad en uso | Coincide con calidad en 95 de cada 100 piezas durante 4 semanas, al ritmo de la línea |
| 3. Línea completa | Meses 7–9 | Cabinas en Montaje e Inyectado con la misma plataforma; capacitación y traspaso al personal de IMACASA | IMACASA acepta la operación |

### Inversión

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

No hay licencias de software ni servicios en la nube: las fotos y el historial se quedan en la planta. El detalle está en el Plan de desarrollo, sección 8.6.

#### Antecedente histórico (versión anterior, reemplazada)

| Concepto | Fase 1 | Fase 2 | Fase 3 | Total |
| --- | --- | --- | --- | --- |
| Equipo de inspección (cámaras, iluminación, computadoras, cabinas o banda), con importación | 6 400 | 24 500 | 12 800 | 43 700 |
| Servidor de la planta (historial y tablero) | 4 000 | — | — | 4 000 |
| Especialista en visión e IA (9 meses) | 6 600 | 6 600 | 6 600 | 19 800 |
| Imprevistos (10 %) | 1 700 | 3 100 | 1 900 | 6 700 |
| **Total en USD** | **18 700** | **34 200** | **21 300** | **74 200** |

Enderezado completo (fases 1 y 2) cuesta unos **US$52 900**; el piloto, que ya permite decidir si seguir, unos **US$18 700**. Si IMACASA ya tiene un servidor en su red, el piloto baja a unos US$14 300. No hay licencias de software ni servicios en la nube que pagar: las fotos y el historial se quedan en la planta. Después del primer año, el mantenimiento estimado es de unos US$4 700 al año en repuestos, más medio tiempo de un especialista para reentrenar el sistema. El detalle de precios y fuentes está en el Plan de desarrollo, sección 8.6.

**Cuándo se paga (cálculo histórico, reemplazado por la recuperación simple de arriba).** Por cada US$1 que IMACASA deje de perder por pieza defectuosa detectada a tiempo, y por cada 100 piezas adicionales detectadas al día, se ahorran unos US$100 diarios. Con ese ritmo, la inversión en Enderezado se recupera en unos 530 días hábiles; si cada pieza que llega mal al cliente cuesta US$5, en unos 106. Este cálculo debe hacerse con el costo real que IMACASA tiene hoy por pieza devuelta o reprocesada.

### Qué necesita aportar IMACASA

- **Piezas:** unas 1 400 de Enderezado para fotografiar (900 sanas de los 3 modelos de machete con más volumen y 500 con golpes, ondulación o enconchado), unas 7 000 fotos en 6 horas de captura repartidas en varias semanas. Las sanas vuelven a la línea; las defectuosas se apartan en los meses 1 y 2. Cada modelo de machete adicional requiere unas 400 piezas más.
- **Personas:** un inspector de calidad que opere la cabina, un supervisor que confirme los defectos y un responsable de informática para la red y los respaldos.
- **Decisiones:** criterios escritos de cada defecto, lista de modelos por volumen, turnos reales y el orden de paso hacia Montaje e Inyectado.
- **Espacio:** acceso a la línea entre Pulido y Enderezado, un punto eléctrico y red interna; en la fase 2, espacio para una banda de unos 2,5 m.

## Qué gana IMACASA

- **El mismo criterio en todos los turnos.** Cada pieza se revisa igual, de día o de noche, y menos piezas con defecto llegan a Montaje o al cliente.
- **Datos para atacar la causa.** Cada defecto queda con foto, fecha, turno y lote. Por primera vez la planta puede ver si las cerca de 750 piezas con problemas diarias vienen de un lote, un turno o un proceso anterior.
- **Una plataforma para toda la línea.** La inversión en servidor, tablero y forma de trabajo se reutiliza en Montaje e Inyectado; cada estación nueva solo suma su cabina.

## Riesgos abiertos

- **Modelos de machete nuevos.** El sistema aprende de piezas sanas; un modelo que nunca vio da falsas alarmas. Lo vimos en las pruebas. Mitigación: fotografiar cada modelo antes de inspeccionarlo y mantener la revisión del supervisor.
- **Criterio de defecto.** Si IMACASA no define por escrito qué golpe u ondulación se rechaza, el sistema aprenderá un criterio difuso. Mitigación: criterios firmados por calidad en el mes 1, antes de fotografiar.
- **Condiciones de la foto.** Fuera de la cabina (otra luz, otra posición) el resultado pierde confianza. Mitigación: la cabina cerrada es parte del sistema, no un accesorio.

*Precios de referencia: cámara industrial de 5 MP [Basler, lista €879](https://www.baslerweb.com/en/shop/acA2440-35uc/); computadora compacta con IA [NVIDIA, US$249](https://blogs.nvidia.com/blog/jetson-generative-ai-supercomputer). Los demás rangos son estimaciones del equipo, no cotizaciones. El detalle técnico está en la pestaña «Anexo técnico».*
