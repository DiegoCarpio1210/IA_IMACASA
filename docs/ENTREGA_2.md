# Complemento técnico de Entrega 2

## Evidencias y limitaciones

La [evaluación existente](../datos-locales/resultados_patchcore/evaluacion_final.json) declara distribuciones descriptivas sin umbral ni decisión OK/DEFECTO. Las clases golpe y golpe_real_m11-4 aparecen sin etiqueta confirmada. No acredita la afirmación histórica de 0 % de falsas alarmas ResNet18 en API_INFERENCIA.md. Esa afirmación queda pendiente de evidencia reproducible.

Las [muestras](../muestras) permiten la demo prevista. Faltan respuestas JSON de una ejecución actual del servicio ResNet18 para OK, DEFECTO y un caso fallido. No se inventa dicho caso. Una causa de fallo a investigar es la segmentación de hoja bajo reflejos, fondos y posiciones distintos. Conservar foto original, respuesta, modelo, umbral y confirmación QA para documentarlo.

El [dataset](../dataset/README.md) contiene originales y derivados. Aumentos y sintéticos no equivalen a piezas independientes. Las divisiones deben agruparse por pieza física, incluyendo todas sus vistas y aumentos.

## CI y versionado

[CI API](../.github/workflows/ci.yml) corre en push de todas las ramas y pull requests. Ejecuta ruff, pytest, construcción y pruebas de contenedor con stub. [CI ML](../.github/workflows/enderezado-ml.yml) filtra cambios en ml/enderezado y su propio workflow, compila, prueba CLI, pytest y construye imagen. Los resultados remotos de esta revisión están PENDIENTES porque no se hizo push. Las pruebas stub no validan PatchCore real.

Antes de liberar, ejecutar el verificador contra Docker con el artefacto ResNet18 y muestras conocidas. Guardar JSON, commit, digest de imagen, configuración sin secretos y SHA-256 de metadata, memory_bank y manifiesto de datos. La metadata actual ya referencia un manifiesto SHA-256. DVC y MLflow son PROPUESTOS.

Trazabilidad completa PARCIALMENTE IMPLEMENTADA. El procedimiento futuro registra por inspección identificador de pieza, modelo de machete, estación, fecha UTC, versión y hash de modelo y dataset, puntaje crudo, umbral, confianza, veredicto y confirmación humana. Conservar originales con permisos y retención acordados.

## Monitoreo y reentrenamiento propuestos

QA confirma etiquetas y audita también piezas OK para encontrar falsos negativos. Revisar mensualmente tasas de error, distribución de puntajes, latencia, fallos de captura y familias de machete. Abrir revisión ante nueva familia, acumulación de casos confirmados o deriva sostenida respecto del conjunto de referencia. Los límites de alarma se fijarán con QA durante el piloto.

Congelar test por pieza física. Entrenar challenger con datos nuevos revisados, comparar con champion por familia y defecto, exigir ausencia de regresión en falsos negativos y cumplimiento de latencia acordada. Ejecutar modo sombra, aprobación QA y promoción versionada. Ante degradación volver al modelo, configuración e imagen previos. Confidence no es probabilidad calibrada. La zona histórica 0,45–0,55 resulta inadecuada para una confianza entre 0,5 y 1. Definir revisión humana con puntaje crudo próximo al umbral y calibrar esa banda con QA.

## Plan PC08 de seis meses propuesto

Se conserva el [plan e informe original](informe/CP1_PC08_definitivo_20261114_sanitizado.md), incluidos costos y estimaciones históricas. Sus costos requieren cotización vigente.

| Mes | Entregable y aceptación |
|---|---|
| 1 | IMACASA asigna operador, QA, piezas, espacio, energía y red. Aprobar tolerancias y protocolo por pieza. |
| 2 | Cabina piloto con cámara superior y perfil, iluminación difusa y posicionamiento fijo. Validar repetibilidad y seguridad con operación. |
| 3 | Dataset revisado y particiones por pieza sin fuga. Modelo y calibración reproducibles por familia. |
| 4 | Edge PC08 en sombra y registro central. Comparar contra inspección humana, latencia y errores acordados. |
| 5 | Piloto asistido, capacitación y mantenimiento de óptica. Ensayar fallo de red, rollback y reinspección. |
| 6 | Aceptación QA documentada y operación supervisada. Producción condicionada a seguridad y métricas acordadas. |

Hardware propuesto incluye cámaras, ópticas, iluminación, soporte/cabina, equipo edge y servidor central. Presupuestar instalación, repuestos, formación y mantenimiento con cotizaciones. Riesgos principales son reflejos, deriva, pocas piezas y pérdida de conectividad. Mitigar mediante iluminación controlada, auditoría QA, adquisición por familia y cola local. PC10/PC12 son expansión opcional posterior.

## Planta e integración propuestas

Reutilizar [arquitectura](ARQUITECTURA.md) y [diagramas](diagramas). Cabina piloto junto a PC08 con operador, soporte estable, cámara superior para superficie y lateral para geometría futura. Captura con pieza detenida y manos fuera del área. El operador recibe veredicto y deriva defectos o dudas a QA, corrección y reinspección con el mismo identificador. Ante fallo continuar inspección manual y registrar incidente. Validar ergonomía, resguardos y manejo de filos con seguridad industrial. La banda automatizada requiere diseño y evaluación posterior. Ningún hardware propuesto se declara instalado.

PC08, PC10 Montaje y PC12 Inyectado tendrán nodos edge independientes, modelos específicos y contrato común, conectados a servidor central para historial, dashboard, registro de modelos y trazabilidad. La integración industrial completa es PROPUESTA.

## Estimación futura de datos

Objetivo inicial de adquisición de 900 piezas sanas, 300 con golpes, 100 con ondulación y 100 con enconchado, total 1.400 piezas y 7.000 imágenes a cinco vistas por pieza. Son estimaciones futuras. Distribuir inicialmente 60/20/20 por pieza para entrenamiento, calibración y prueba, estratificando familia y defecto. PatchCore aprende la normalidad con piezas sanas. QA confirma si la representación y las cinco vistas bastan mediante curvas de aprendizaje y cobertura. Conservar las estimaciones de otros defectos del informe histórico y sus [fuentes](FUENTES_PC08.md). La literatura no garantiza que esta cantidad alcance el desempeño requerido.
