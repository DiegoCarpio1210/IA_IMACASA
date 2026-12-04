# Integración académica v0.6.1

Integrados 46 archivos nuevos sin conflictos desde la rama del responsable, preservando versiones anteriores y código sin cambios. El respaldo local es `backup/pre-modelo-v061-52d2419`. El modelo determinista preparado-v1 y sus resultados son históricos y permanecen intactos. La referencia prevista para la entrega es PatchCore v0.6.1 con ResNet18.

## Evidencia aportada y reproducción pendiente

Se incorporan [info real](evidencias/modelo/info.json), [OK](evidencias/modelo/ok_01.json), [DEFECTO](evidencias/modelo/golpe_01.json), [caso fallido](evidencias/modelo/falla_usada.json), [smoke del responsable](evidencias/modelo/smoke_v0.6.1.json), [pruebas ML](evidencias/modelo/pruebas_ml_90.txt), capturas y resultados experimentales. Sus JSON de predicción pasan el validador local de estructura modo b y límites de cajas. Esto valida los archivos recibidos, sin atribuir sus ejecuciones a esta máquina.

La consulta de GitHub Releases devolvió lista vacía. Faltan los archivos descargables de `modelo-v0.6.1` y `dataset-v0.6.1`. Por ello quedan pendientes descarga, SHA-256 del ZIP y banco de memoria, correspondencia con el manifiesto usado por el cargador, smoke local y arranque Docker PatchCore. No se construye una imagen ML pesada sin el artefacto necesario para ejecutar la prueba.

## Procedimiento cuando se publiquen

Descargar los assets a una carpeta nueva, comprobar [SHA-256 esperados](evidencias/modelo/SHA256_modelo_v0.6.1.txt) y extraer primero en staging vacío. Revisar nombres y rutas antes de copiar. No sobrescribir `datos-locales/dataset_patchcore` existente. Comparar archivos y acordar una ruta aislada de reproducción cuando haya colisiones.

El modelo debe quedar en `ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18/` con metadata.json y memory_bank.npy. Comparar el `dataset.manifest_sha256` de metadata, valor `5fd23b8c5e2edd8de024c57e8d24b356ec6e85e94427237c889dcb889e5997c2`, con el manifiesto efectivo leído por el cargador. No asumir que el CSV de publicación sea el mismo manifiesto ni que su hash sea intercambiable.

Seguir los comandos y dependencias existentes en [ficha](MODELO_V0.6.1.md). Ejecutar `scripts/smoke_artefacto.py` con el artefacto definitivo. Construir target ml y levantar API/UI en proyecto aislado, con credenciales privadas temporales y volumen nuevo, ENGINE=patchcore y artefacto montado de solo lectura. Ejecutar `verificar.py`, comprobar UI, registrar JSON reales y verificar igualdad de eventos después del reinicio. Conservar todos los archivos y volúmenes. El túnel permanece pendiente al no existir configuración pública disponible en esta copia.

## Interpretación estadística obligatoria

Las 80 imágenes sanas aumentadas proceden de cuatro fotos originales y no constituyen 80 observaciones independientes. El límite del 3,8 % citado en la ficha se conserva como cálculo histórico bajo un supuesto de independencia que estos datos no satisfacen. No es un intervalo válido para garantizar desempeño industrial. Cero falsas alarmas en esos aumentos es un resultado descriptivo del conjunto evaluado. Se requiere evaluación por piezas físicas independientes y familias no vistas para estimar generalización. La separación por foto tampoco evita compartir piezas entre entrenamiento y prueba.

No se modificaron modelo, umbrales, algoritmos ni dependencias. Los scripts de generación y geometría recibidos se conservaron sin ejecutarlos.

La metadata aportada coincide con el SHA-256 esperado `56cf1bf...` al reconstruir sus finales de línea CRLF. El blob Git normalizado LF tiene SHA-256 `d38384dbf3d7603778353e56542f6834106ca4c3d5ca0cbbcf6b790e26e8b6bc`. Esto explica la diferencia de representación, pero el artefacto descargado deberá verificarse byte a byte contra su checksum original sin normalización.

## Validación local real de los releases publicados

Estado vigente que supera el bloqueo histórico de releases. Ambos tags apuntan a f13ae27e07db285dda63d7a3e7982a043b2d47e6, ya integrado. Descargas verificadas byte a byte antes de extraer.

- [Modelo](https://github.com/DiegoCarpio1210/IA_IMACASA/releases/tag/modelo-v0.6.1), ZIP SHA-256 `9cd4cbcf2a82aa6266e5c5d7148a6e87af2270dea25f5b7b48b43c8824846ca6`.
- [Dataset](https://github.com/DiegoCarpio1210/IA_IMACASA/releases/tag/dataset-v0.6.1), ZIP SHA-256 `886449077065cc6636f075e51cd10076c9df39f87d287bc2d0f0eeb18c18eebd`.

[Integridad](evidencias/cierre-20261203/release-integrity.json). Banco y metadata coinciden con hashes originales. Verificadas 1.490 imágenes por manifiesto. Particiones incluyen 980 train, 140 calibration, 100 calibration_normal, 250 test_final y 20 excluidas. Loader existente carga la carpeta aislada y produce el mismo manifest_sha256 del modelo. Cinco piezas físicas, con separación por foto base, sin afirmar independencia por pieza. Los aumentos y el límite histórico 3,8 % mantienen las limitaciones ya explicadas.

[Smoke real](evidencias/cierre-20261203/smoke-real.txt) APROBADO, ejecutado con el comando solicitado dentro de la imagen ML y repositorio montado de solo lectura. Dos DEFECTO con 5/4 cajas, dos OK sin cajas. Tiempos observados 651,5–831,8 ms. Sin recalibración.

[Docker/API/dashboard](evidencias/cierre-20261203/docker-real.json) con imagen imacasa-real:v061, proyecto aislado imacasa-real-v061 y puertos 28000/28080. /info identifica ResNet18 v0.6.1. Health 200, info sin credenciales/clave incorrecta 401 y autenticado 200. Predict sin credenciales 401, autenticado 200, imagen inválida 422. Contrato modo b y cajas originales validados. [Casos reales](evidencias/cierre-20261203/casos-real.json) OK, DEFECTO y fallo conocido de machete usado reproducido como DEFECTO. [Dos imágenes del test release](evidencias/cierre-20261203/dataset-api-real.json) procesadas por API con contrato válido, sin convertir su resultado individual en una métrica de precisión.

Dashboard sirve interfaz, autentica, llama la API real mediante /ui/inspect y registra evento con origin MODELO, resultado, confianza, cajas, dimensiones, modelo de machete y foto. Tras reiniciar API/UI se conserva sesión y respuesta completa de eventos con hash idéntico. La versión de artefacto y dataset no se guardan por evento en el esquema actual, y inference_ms se devuelve sin persistirse. Trazabilidad completa sigue PARCIAL.

Reproducción realizada con Dockerfile existente target ml, torch 2.5.1+cpu, torchvision 0.20.1+cpu y Pillow 13.0.0, sin cambiar dependencias. Dataset extraído fuera del checkout para evitar colisiones, modelo nuevo en la ruta prevista ignorada por Git. Configuración de prueba privada fuera del repositorio, ENGINE=patchcore, artefacto de solo lectura, volumen exclusivo. No se eliminaron contenedores ni volúmenes. Linter aprobado. No se repitieron suites stub/ML anteriores sin cambios. Túnel pendiente por falta de configuración autorizada disponible. No se ejecutó CI remoto.
