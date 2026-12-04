# Matriz de rúbrica — Entrega 2

Estados usados según evidencia real. Los puntos indican ponderación oficial, no calificación obtenida.

| Criterio | Puntos | Estado | Evidencia y prueba | Resultado y pendiente |
|---|---:|---|---|---|
| Servicio Docker | 20 | PARCIALMENTE IMPLEMENTADO | [API](API_INFERENCIA.md), [pruebas](evidencias/cierre-20261203/api-tests.txt) | 34 pruebas API aprobadas. Docker daemon inactivo. Falta validar contenedor real y túnel. |
| Demo visión | 15 | PARCIALMENTE IMPLEMENTADO | [Muestras](../muestras), [evaluación histórica](../datos-locales/resultados_patchcore/evaluacion_final.json) | Modo b implementado. Falta artefacto ResNet18 configurado, JSON OK/DEFECTO y caso fallido real. |
| MLOps | 20 | PARCIALMENTE IMPLEMENTADO | [CI](../.github/workflows/ci.yml), [ML](../.github/workflows/enderezado-ml.yml), [pruebas ML](evidencias/cierre-20261203/ml-tests.txt), [operación](ENTREGA_2.md) | 90 pruebas ML y linter aprobados. CI usa stub. Ejecuciones remotas no verificadas. Blue/green, DVC y MLflow PROPUESTOS. |
| Plan desarrollo | 15 | PROPUESTO | [Informe conservado](informe/CP1_PC08_definitivo_20261114_sanitizado.md), [complemento](ENTREGA_2.md) | Seis meses PC08 con entregables. Costos históricos pendientes de cotización y aceptación industrial. |
| Implementación planta | 10 | PROPUESTO | [Diagramas](diagramas), [complemento](ENTREGA_2.md) | Cabina, operador, captura, revisión, corrección y fallos documentados. Hardware no instalado. |
| Estimación datos | 10 | PROPUESTO | [Estimación y particiones](ENTREGA_2.md), [fuentes](FUENTES_PC08.md) | 1.400 piezas y 7.000 imágenes futuras. Adquisición y suficiencia empírica pendientes. |
| Integración estaciones | 5 | PROPUESTO | [Arquitectura](ARQUITECTURA.md), [complemento](ENTREGA_2.md) | PC08/PC10/PC12 con edge y servidor central documentados. Integración física pendiente. |
| Calidad reporte/repositorio | 5 | PARCIALMENTE IMPLEMENTADO | [README](../README.md), [conservación](evidencias/cierre-20261203/conservacion.json), [lint](evidencias/cierre-20261203/lint.txt) | Integración local y antecedentes preservados. No se declara entrega definitiva mientras falten verificaciones reales. |
| Total | 100 | PENDIENTE de evaluación | Evidencias enlazadas | No se afirma 100 % de cumplimiento. |

## Verificación reproducible

API ejecutada con `python -m pytest tests -q -p no:cacheprovider`. ML con `python -m pytest ml/enderezado/tests -q -p no:cacheprovider`. Linter con `ruff check .`. Entorno local Python 3.13, diferente de CI 3.12/3.11. Las dependencias de API son las fijadas en requirements-dev.txt. ML se probó con NumPy 2.2.6/Pillow 11 del entorno API, sin afirmar reproducción exacta del entorno ML fijado.

Modelo de entrega PENDIENTE por ausencia de `enderezado-patchcore-v0.6.1-resnet18`. Docker intentado mediante `docker info`, sin daemon disponible. No se ejecutó entrenamiento. No se hizo push ni se lanzaron workflows remotos. Las pruebas existentes permanecen intactas.

## Cierre de infraestructura

[Responsables, integración del artefacto, persistencia, respaldos y operación](INTEGRACION_MODELO_Y_OPERACION.md). Modelo real PENDIENTE DEL RESPONSABLE DEL MODELO. Docker, túnel y aceptación industrial PENDIENTES DE VALIDACIÓN EXTERNA. Las pruebas stub solo acreditan infraestructura y contrato.

Verificación posterior a 29f45bd realizada el 2026-12-03. Aprobadas 23 pruebas de contrato, autenticación, validación, UI y persistencia SQLite temporal, con stub explícito. Linter aprobado. Compose validado con `docker compose --env-file .env.example config --quiet`, sin consultar secretos reales. Verificador compilado sin errores, pendiente de ejecución contra servicio real. Sin enlaces relativos rotos en README y docs/*.md. No se verificaron anclas ni URLs externas. Sin cambios a modelo, datos, dependencias ML, Word o PDF. Sin archivos eliminados frente a a456d26. Todas las ramas conservadas. [Salida de pruebas](evidencias/cierre-20261203/infra-tests.txt).

## Verificaciones finales de infraestructura desde 13d98ff

Docker Desktop está instalado en `%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe`. No se encontraron procesos Docker Desktop/backend activos. `docker version` fuera del aislamiento falla porque no existe el pipe `dockerDesktopLinuxEngine`. Construcción, arranque API/UI stub, endpoints mediante contenedor y persistencia tras reinicio quedan PENDIENTES por motor apagado. No se crearon ni modificaron bases o volúmenes. Las pruebas locales anteriores no sustituyen estas verificaciones.

No existe `.env` en esta copia. Túnel público PENDIENTE, sin URL activa ni credenciales locales comprobables. Cloudflare rápido no exige token, pero requiere UI operativa y conectividad. No se publicaron secretos.

Comprobados 251 enlaces locales en README y docs/*.md, todos con destino existente. En este conjunto hay cero enlaces con fragmento `#`, por lo que no hay anclas enlazadas que validar. No se afirma validación de URLs externas ni de otros documentos históricos.

Revisión estática de ambos workflows completada. CI API usa Python 3.12, instala requirements-dev, ejecuta ruff y pytest, construye target test y runtime, y prueba runtime con ENGINE=stub. CI ML usa Python 3.11 y filtros limitados a ml/enderezado y su workflow. Ninguno demuestra despliegue industrial ni validación ResNet18 de la entrega. La prueba de humo usa curl sin -f en predict y no valida su JSON, y el bucle health no exige éxito explícito al agotarse. La suite pytest proporciona comprobación adicional de contrato. Hallazgos registrados sin modificar workflows ni modelo. No se ejecutó GitHub Actions.

Comparación previa a esta anotación contra 13d98ff sin cambios. Sin eliminaciones contra a456d26 ni diferencias Word/PDF. Modelo, datasets, configuración ML e historial intactos. Sin push.

Acción manual necesaria para desbloquear Docker: abrir Docker Desktop desde Inicio, aceptar/completar su inicialización si lo solicita, seleccionar contenedores Linux y esperar a que indique que el motor está en ejecución. En PowerShell ejecutar `docker version` y confirmar que aparece la sección Server. Si Docker informa que falta WSL 2 o virtualización, completar el requisito que muestre Docker y reiniciar Windows cuando lo solicite. Después se podrán ejecutar las pruebas con proyecto Compose y volumen exclusivos de prueba, sin usar el historial existente ni cambiar producción.

## Docker aislado verificado después de 67019c2

Motor Linux Docker 29.9.3 operativo. Construida imagen runtime `imacasa-infra:67019c2`, sin target ML. API/UI ejecutadas en proyecto exclusivo `imacasa-infra-67019c2`, puertos locales 18000/18080 y volumen `imacasa-infra-67019c2_test-history`, con ENGINE=stub explícito y credenciales aleatorias temporales fuera del repositorio. Producción PatchCore intacta.

[Resultado real Docker stub](evidencias/cierre-20261203/docker-stub.json). Health 200, info anónimo y clave incorrecta 401, info autenticado 200 con stub declarado, predict anónimo 401, predict autenticado 200 y contrato modo b aprobado, imagen inválida 422, interfaz estática 200. Login y creación de evento de prueba aprobados. Reiniciados API/UI y comprobados sesión vigente y respuesta completa de eventos idéntica, con SHA-256 registrado. Ninguna base existente fue utilizada.

CI complementado para exigir HTTP 200 y validar estructura JSON de predict con `tests/check_smoke_json.py`, usado también contra la respuesta Docker real. Versión anterior del workflow conservada en `historico/pre-docker-67019c2/ci.yml`. Linter del validador aprobado. GitHub Actions remoto no ejecutado, sin push.

Servicio Docker queda IMPLEMENTADO Y VERIFICADO para infraestructura stub; demo ResNet18 sigue PENDIENTE DEL RESPONSABLE DEL MODELO. MLOps incorpora comprobación de contrato en humo y mantiene pendiente ejecución remota. Túnel sigue pendiente porque no hay .env ni configuración pública autorizada disponible en esta copia. Los otros criterios conservan sus estados anteriores.

Sin cambios al modelo, datasets, umbrales, algoritmos, dependencias ML, Word ni PDF. Sin archivos eliminados contra a456d26. Contenedores y volumen de pruebas se conservan, sin borrados. La configuración temporal contiene únicamente credenciales de prueba y no se incorpora a Git.

## Estado vigente después de integrar la rama del modelo

| Criterio | Puntos | Estado y evidencia nueva | Pendiente |
|---|---:|---|---|
| Servicio Docker | 20 | Infraestructura stub VERIFICADA, implementación PatchCore conservada | Reproducción Docker real al publicarse artefacto |
| Demo visión | 15 | Evidencias reales del responsable incorporadas, JSON OK/DEFECTO/fallo validados estructuralmente | Reproducción local ResNet18 |
| MLOps | 20 | Workflows y verificador conservados, 90 pruebas oficiales y smoke aportados por responsable | Releases, hashes del ZIP/banco y correspondencia manifiesto del cargador |
| Plan desarrollo | 15 | PROPUESTO Y DOCUMENTADO, seis meses PC08 | Cotizaciones y aceptación IMACASA |
| Implementación planta | 10 | PROPUESTO Y DOCUMENTADO | Piloto y validación industrial |
| Estimación datos | 10 | PROPUESTA DOCUMENTADA, limitaciones de aumentos aclaradas | Datos independientes por pieza |
| Integración estaciones | 5 | PROPUESTA DOCUMENTADA PC08/PC10/PC12 | Integración física |
| Calidad reporte/repositorio | 5 | Integración sin conflictos, índice y README complementados, linter y enlaces locales aprobados | Reproducción final, túnel y revisión antes del push |
| Total | 100 | Ponderación oficial, sin atribuir calificación | Evaluación académica |

[Detalle vigente y reproducción](CIERRE_MODELO_V061.md). GitHub Releases devolvió `[]`; modelo-v0.6.1 y dataset-v0.6.1 no estaban disponibles durante esta comprobación. No se inventaron ejecuciones locales del modelo. Las 80 imágenes aumentadas no son 80 observaciones independientes y el 3,8 % no garantiza desempeño industrial.

Integración aditiva de 46 archivos. Sin modificaciones ni eliminaciones de archivos previamente rastreados durante el merge. Las únicas modificaciones posteriores son complementos de documentación. Ramas originales y respaldo preintegración conservados. Sin cambios a Word/PDF, modelo, datos, umbrales o dependencias, sin entrenamientos ni push.

## Resultado vigente de integración real

Servicio Docker IMPLEMENTADO Y VERIFICADO localmente con PatchCore ResNet18, salvo túnel pendiente. Demo VERIFICADA sobre muestras OK/DEFECTO y fallo conocido, sin garantía industrial. MLOps con releases, hashes, loader y smoke verificados, CI remoto y automatización de despliegue pendientes. Plan (15), planta (10), datos (10) e integración de estaciones (5) conservan estado PROPUESTO Y DOCUMENTADO. Calidad (5) actualizada con evidencia local reproducible. Pesos oficiales de servicio (20), demo (15) y MLOps (20) se mantienen, sin atribuir calificación.

[Detalle de pruebas y límites](CIERRE_MODELO_V061.md#validación-local-real-de-los-releases-publicados). Sin pruebas ejecutadas fallidas. Trazabilidad parcial porque los eventos no persisten versión de modelo/dataset ni tiempo de inferencia. Sin cambios al modelo ni Word/PDF, sin eliminaciones ni push.

## Actualización de trazabilidad persistente

Implementadas tres columnas anulables mediante migración aditiva e idempotente. La respuesta de la misma inferencia proporciona identidad del modelo cargado, SHA-256 del manifiesto del dataset y tiempo de inferencia. Se persisten en eventos nuevos sin completar artificialmente registros antiguos. Los clientes con servicio anterior pueden conservar valores nulos de identidad sin perder el evento.

[Prueba real](evidencias/cierre-20261203/trazabilidad-real.json) aprobada con ResNet18 y volumen aislado existente. Un registro previo conserva todos sus campos. Una nueva inspección del dashboard conserva los tres campos tras reiniciar API/UI. [Pruebas afectadas](evidencias/cierre-20261203/trazabilidad-tests.txt), 25 aprobadas, y linter aprobado. Se corrigió una referencia obsoleta en la nueva prueba unitaria causada por recarga del módulo API durante la suite. No se modificaron pruebas anteriores ni modelo.

El proyecto de prueba actualizado es imacasa-trace-v061, puertos 38000/38080. Reutiliza únicamente el volumen aislado imacasa-real-v061_test-history. Los contenedores anteriores quedaron detenidos y conservados. No se borraron volúmenes ni bases. Identidad del modelo usa la identificación entregada por el motor, sin versión inventada; el dataset usa su hash verificable. Monitoreo industrial, champion/challenger y rollback automatizado siguen propuestos.
