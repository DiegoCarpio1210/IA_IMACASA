## Estado vigente (3 dic. 2026) — leer primero

Esta sección resume el estado actual. Los párrafos posteriores se conservan como registro histórico; donde digan que el modelo ResNet18 o los releases están pendientes, ya quedaron superados.

| Tema | Estado | Evidencia |
|---|---|---|
| API Docker con modelo real PatchCore ResNet18 v0.6.1 (modo b) | Implementado y verificado localmente; túnel público APROBADO el 3 dic. (commit f13ae27) | [cierre del modelo](docs/CIERRE_MODELO_V061.md), [JSON reales](docs/evidencias/modelo) |
| Releases versionados del modelo y del dataset con SHA-256 | Publicados y verificados | releases `modelo-v0.6.1` y `dataset-v0.6.1`, [integridad](docs/evidencias/cierre-20261203/release-integrity.json) |
| Trazabilidad por inspección (modelo, manifiesto del dataset, tiempo) | Implementada y verificada | [trazabilidad](docs/evidencias/cierre-20261203/trazabilidad-real.json) |
| CI (ruff, pytest, imagen Docker, humo con validación JSON) | Implementado y aprobado en emulación local (ruff, 36 + 90 pruebas). Ejecución remota en GitHub Actions: PENDIENTE de confirmar | [ci.yml](.github/workflows/ci.yml), [ML](.github/workflows/enderezado-ml.yml) |
| Champion/challenger, monitoreo, rollback, despliegue sin cortes, DVC/MLflow | Propuesto y documentado | [operación](docs/ENTREGA_2.md#monitoreo-y-reentrenamiento-propuestos), [despliegue](docs/DESPLIEGUE_SIN_CORTES.md) |
| Plan de 6 meses (+ meses 7–9 para PC10/PC12), planta, datos y presupuesto | Propuesto y documentado | [reporte ejecutivo](docs/informe_final/REPORTE_EJECUTIVO.md), [plan y presupuesto detallado](docs/informe_final/PLAN_DESARROLLO.md#86-presupuesto-detallado) |

Presupuesto vigente (PDF definitivo, plan sección 8.6): F1 US$20 321,40; F2 US$48 734,40; PC08 completo US$69 056; expansión opcional PC10/PC12 ≈ US$21 300; programa ≈ US$90 356; operación anual US$18 200 (mantenimiento 5 000 + especialista a medio tiempo 13 200); recuperación simple 10,2 años a US$1/pieza y 0,65 años a US$5/pieza; ≈ US$1,65/pieza para recuperar en 3 años. Incluye el desglose original de equipo (cabina US$6 374, banda US$24 504) más almacenamiento, volteo, seguridad, cómputo y adaptación de banda, antes de contingencias. *Histórico, reemplazado:* US$52 900 (PC08) y US$74 200 (9 meses).

Limitaciones que se mantienen: 5 machetes IMACASA físicos; las 90 imágenes de golpes reales son aumentos de 9 fotografías originales de un solo machete (M11-4), sin independencia estadística; separación por foto original, no por machete físico (la separación por pieza es requisito de producción); la confianza no es probabilidad.

## Integración vigente del modelo v0.6.1

La rama del responsable `feature/modelo-v061-evidencias` está integrada localmente. [Ficha del modelo](docs/MODELO_V0.6.1.md), [evidencias reales aportadas](docs/evidencias/modelo), [reproducción y límites](docs/CIERRE_MODELO_V061.md). Estas evidencias sustituyen el estado previo de ausencia de documentación. La reproducción local ResNet18 sigue pendiente porque GitHub no devuelve releases publicados modelo-v0.6.1 ni dataset-v0.6.1. Los párrafos anteriores sobre faltantes se conservan como registro histórico.

# Pimientero AI — Entrega 2

KEY Institute · IMACASA · G2 · PC08 Enderezado.

Diego Roberto Carpio Flamenco, Julio Roberto Guardado Quijano, Iván Daniel Salguero Esperanza y Alfredo Enmanuel Cortez Martínez.

Inspección visual de anomalías superficiales y golpes mediante API PatchCore. Modo b entrega veredicto y localización. Modo a omite localización y modo c exige etiquetas de defecto que el detector de anomalías no garantiza. Ondulación y enconchado geométricos siguen PENDIENTES en la API.

## Estado de entrega

IMPLEMENTADO el servicio, autenticación, preprocesamiento, contrato, UI y workflows. PENDIENTE validar la entrega ResNet18 real. El artefacto configurado `enderezado-patchcore-v0.6.1-resnet18` no está en los archivos rastreados. El artefacto disponible `enderezado-patchcore-preparado-v1` usa características deterministas y no sustituye silenciosamente al modelo ResNet18. Docker selecciona PatchCore y falla si falta el artefacto.

## Instalación y demostración

Clonar el repositorio e instalar Docker Desktop. Ejecutar `powershell -ExecutionPolicy Bypass -File preparar.ps1`, configurar localmente `ENGINE=patchcore` y obtener del responsable el artefacto ResNet18 completo con su SHA-256 y calibración. No existe una descarga verificada en esta entrega. Conservar credenciales fuera de Git.

Ejecutar `docker compose up -d --build api ui` y `python verificar.py http://localhost:8080`. La API escucha en 8000 y la UI en 8080. El verificador exige modelo real, veredictos de las muestras, cajas, autenticación e imagen inválida. Para pruebas aisladas se conserva `ENGINE=stub`, que no acredita la demo.

[Contrato y pipeline](docs/API_INFERENCIA.md) · [Arquitectura](docs/ARQUITECTURA.md) · [Muestras OK](muestras/ok) · [Muestras DEFECTO](muestras/defecto) · [Evidencias históricas](docs/INDICE_EVIDENCIAS.md).

`GET /health` es público y devuelve 200 con `{"status":"ok"}`. `/info` requiere Basic o Bearer y devuelve equipo, estación, versión, modo, modelo y timestamp. `/predict` requiere autenticación y multipart `file`. Devuelve `verdict`, `confidence`, `mode`, `detections`, `image_size`, `inference_ms`. Cada caja usa `[x,y,w,h]` en píxeles originales y `score`, sin `label` en modo b.

## Evaluación y operación

[Matriz de los ocho criterios](docs/MATRIZ_RUBRICA_ENTREGA_FINAL.md) · [Complemento técnico, plan y limitaciones](docs/ENTREGA_2.md) · [Blue/green y rollback](docs/DESPLIEGUE_SIN_CORTES.md).

[Informe y plan históricos](docs/informe/CP1_PC08_definitivo_20261114_sanitizado.md) · [Documentos originales](docs/informe/README.md) · [README anterior íntegro](historico/pre-cierre/README.md).

La confianza expresa distancia al umbral, no probabilidad calibrada. Las métricas históricas no equivalen a validación industrial ni a una ejecución actual. No se declara cumplimiento del 100 %.

## Cierre de infraestructura

[Responsables, integración del artefacto, persistencia, respaldos y operación](docs/INTEGRACION_MODELO_Y_OPERACION.md). Modelo real PENDIENTE DEL RESPONSABLE DEL MODELO. Docker, túnel y aceptación industrial PENDIENTES DE VALIDACIÓN EXTERNA. Las pruebas stub solo acreditan infraestructura y contrato.

## Validación real posterior a publicación de releases

[Resultados vigentes y reproducción](docs/CIERRE_MODELO_V061.md#validación-local-real-de-los-releases-publicados). Releases y hashes verificados, smoke ResNet18 APROBADO, Docker PatchCore, endpoints, dashboard y persistencia comprobados localmente. Las notas anteriores de releases ausentes quedan como históricas. Trazabilidad completa por versión de modelo/dataset y túnel continúan pendientes.

## Trazabilidad persistente verificada

Las inspecciones nuevas del dashboard guardan `model_version` (identidad del artefacto cargado), `dataset_manifest_sha256` (metadata del modelo cargado) e `inference_ms` (respuesta de esa misma inferencia). La API incluye los dos identificadores en /info y /predict, evitando consultar otra versión entre predicción y registro. La migración SQLite añade columnas anulables y conserva registros anteriores sin inventar metadatos retrospectivos. [Evidencia real tras reinicio](docs/evidencias/cierre-20261203/trazabilidad-real.json).

Versionado mediante releases y SHA-256 verificados. La [política de reentrenamiento, champion/challenger y monitoreo](docs/ENTREGA_2.md#monitoreo-y-reentrenamiento-propuestos) y el [rollback](docs/DESPLIEGUE_SIN_CORTES.md) son procedimientos propuestos y documentados, sin automatización industrial acreditada. Se mantienen las limitaciones del modo b y de independencia por pieza descritas arriba.
