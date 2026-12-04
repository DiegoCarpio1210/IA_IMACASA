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
