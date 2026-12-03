# Generación del dataset de PatchCore

Scripts con los que se construyeron las imágenes del dataset a partir de las fotos originales. Se publican para
trazabilidad; **no hace falta ejecutarlos** para reproducir v0.6.1, porque la partición exacta se publica en el
release `dataset-v0.6.1` (verificada imagen por imagen con SHA-256).

| Carpeta | Contenido |
|---|---|
| `1_segmentacion_y_alineacion/` | silueta de la hoja (Lab + GrabCut, polígonos manuales, transferencia de silueta por SIFT + homografía), alineación PCA al lienzo 1024 × 320 |
| `2_mascaras_golpes_reales/` | máscaras de las marcas de impacto del M11-4 (por foto y por consenso) para `ground_truth/` |
| `3_generador_patchcore/generar_dataset.py` | variaciones (perspectiva, escala, brillo) de las fotos buenas, golpes sintéticos y particiones |
| `LEEME_original.md` | notas originales del paquete `PC08_codigo.zip` |

Algunos scripts (`segmentar_poly.py`, `segmentar_truper.py`) tienen rutas de trabajo escritas en el código; se
dejaron sin cambios para no alterar lo que se ejecutó. Hay que ajustarlas antes de correrlos.

Origen de los datos: 83 fotos originales del equipo (inventario con SHA-256 en el paquete de fotos originales); el
dataset de PatchCore usa 34 de ellas, de 5 machetes IMACASA.
