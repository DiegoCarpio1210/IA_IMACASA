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
