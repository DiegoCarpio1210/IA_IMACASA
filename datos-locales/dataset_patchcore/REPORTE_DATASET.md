# Reporte de Preparación del Dataset — ENDEREZADO (PatchCore)

- **Dataset original conservado intacto**: `dataset/` (2,029 archivos sin eliminar ni modificar).
- **Dataset preparado para PatchCore**: `datos-locales/dataset_patchcore/`.

## 1. Resumen general

| Métrica | Cantidad |
|---|---:|
| Archivos originales revisados (`dataset/`) | 2029 |
| Imágenes corruptas / ilegibles | 0 |
| Copias duplicadas exactas excluidas (SHA-256) | 310 |
| Imágenes excluidas por método OpenCV/perfil (no PatchCore) | 189 |
| Imágenes `unlabeled` excluidas temporalmente (pendientes de revisión) | 40 |
| **Imágenes válidas en dataset preparado PatchCore** | **1490** |

## 2. Imágenes excluidas y motivos

| Motivo de exclusión | Cantidad | Detalle |
|---|---:|---|
| Corruptas / no abren | 0 | Todas las 2,029 imágenes abrieron y decodificaron el frame 0 correctamente. |
| Duplicados exactos SHA-256 (se conservó 1 copia) | 310 | 220 copias en `good/test/golpe/` (idénticas a `golpes_sinteticos/`) y 90 copias en `good/test/golpe_real_m11-4/` (idénticas a `golpes_reales_m11-4/`). |
| Reservadas a OpenCV/perfil (no PatchCore superficial) | 189 | `enconchado_real_m11-4` (61), `ondulacion_real_terceros` (62) y `ondulacion_sintetica_otros` (66). |
| Fuera de familia (`otra_familia_truper`) | 20 | Marca TRUPER; etiquetada `unlabeled` y excluida temporalmente. |
| Pieza usada (`usada_imacasa`) | 20 | Pieza usada/desgastada; etiquetada `unlabeled` y excluida temporalmente. |

## 3. Duplicados encontrados

- Grupos exactos por SHA-256: **310** (620 archivos involucrados -> 310 únicos conservados, 310 copias excluidas).
  - `defectos_PC08/golpes_sinteticos/` ↔ `good/test/golpe/`: 220 duplicados exactos.
  - `defectos_PC08/golpes_reales_m11-4/` ↔ `good/test/golpe_real_m11-4/`: 90 duplicados exactos.
- Duplicados entre `good/train/` y otras particiones: **0**.
- En `golpes_sinteticos` se detectaron 4 pares visuales cercanos (distancia Hamming ≤ 2); cada par se mantuvo unido dentro de la misma partición (calibración o prueba final).

## 4. Cantidad de imágenes por etiqueta

| Etiqueta | Únicas totales (sin duplicados) | Válidas en dataset preparado PatchCore |
|---|---:|---:|
| `normal` | 1180 | 1180 |
| `golpe_real` | 90 | 90 |
| `golpe_sintetico` | 220 | 220 |
| `unlabeled` | 229 | 0 (excluidas temporalmente / OpenCV) |

## 5. Particiones preparadas para PatchCore

| Partición | Carpeta en `datos-locales/dataset_patchcore/` | Etiqueta | Cantidad |
|---|---|---|---:|
| Entrenamiento (`train`) | `good/train/good/` | `normal` | 960 |
| Calibración (`calibration`) | `defectos_PC08/golpes_reales_m11-4/` | `golpe_real` | 45 |
| Calibración (`calibration`) | `defectos_PC08/golpes_sinteticos/` | `golpe_sintetico` | 110 |
| Prueba final (`test_final`) | `good/test/good/` | `normal` | 220 |
| Prueba final (`test_final`) | `good/test/golpe_real_m11-4/` | `golpe_real` | 45 |
| Prueba final (`test_final`) | `good/test/golpe/` | `golpe_sintetico` | 110 |
| **Total preparado** | | | **1490** |

## 6. Imágenes pendientes de revisión y `piece_id`

- **Imágenes excluidas pendientes de revisión humana**: **40** (`otra_familia_truper`: 20, `usada_imacasa`: 20). Ver `pendientes_revision.csv`.
- **`piece_id` pendiente**: **1490** de 1490 imágenes válidas PatchCore tienen `piece_id=pendiente` porque el dataset original no incluye identificador de pieza física ni bitácora.
- Solo las 189 imágenes OpenCV/perfil excluidas tenían identificador de pieza origen en el nombre (`piece_enconchado_m11-4_01`, `piece_ondulacion_tercero_01`, `piece_ondulacion_otros_01..03`).
- **Advertencia metodológica**: por inspección visual, `good/train/good` y `good/test/good` comparten los mismos modelos de hoja (`A09-9`, `F10`, `M11-4`) con variaciones de iluminación/encuadre; sin `piece_id` de planta no se puede descartar fuga por pieza física entre particiones ni aprobar umbrales industriales.

## Archivos generados en esta carpeta

- `inventario_dataset.csv`: inventario completo de las 2,029 imágenes originales.
- `excluidas_y_pendientes.csv`: detalle de las 539 entradas excluidas (duplicados, OpenCV/perfil y pendientes).
- `pendientes_revision.csv`: las 40 imágenes `unlabeled` pendientes de decisión humana.
- `REPORTE_DATASET.md`: este reporte resumen.
