# Modelos

Aquí va el modelo exportado de PatchCore: `patchcore_pc08.pt` (Anomalib, `export_type="torch"`).

- **No se sube a Git** por su tamaño. Se versiona con DVC o se publica como *release* del repositorio.
  Cada versión se identifica por su SHA-256 y por la versión del dataset con que se entrenó
  (`dataset_pc08_patchcore_v5`).
- Compose monta esta carpeta en el contenedor (`./models:/app/models:ro`). Para usar el modelo:
  `ENGINE=patchcore` en `.env` y construir la imagen con PyTorch: `docker build --target ml`.
- Sin modelo, la API corre con `ENGINE=stub`: cumple el contrato pero responde siempre "OK"
  y `/info` lo declara como "stub (sin modelo entrenado)".
