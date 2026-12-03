# Código PC08 Enderezado

Python 3.10+, `opencv-python`, `numpy`, `scipy` (solo `perfil_ondulacion.py`). No se usa IA generativa en ningún paso: los píxeles de la hoja nunca se redibujan.

## 1. Segmentación y alineación (`1_segmentacion_y_alineacion/`)

| Script | Qué hace |
|---|---|
| `segmentar_poly.py`, `segmentar_truper.py`, `segmentar_usada.py` | Fotos del piso y de tienda (A09-9, A06-9, F10, TRUPER, usada): contorno trazado a mano + GrabCut |
| `segmentar_mesa.py` | Fotos del M11-4 sobre la mesa blanca: semilla por color (Lab) + GrabCut + relleno hasta la recta del lomo; contorno a mano en la foto con residuo de ladrillo |
| `transferir_silueta.py` | Pasa la silueta de una foto bien segmentada a otras del mismo machete (SIFT + homografía RANSAC) |
| `alinear.py` | Gira la hoja a horizontal, con la punta a la izquierda; quita el mango y la centra en 1024 × 320 con fondo gris 128 |
| `suavizar_bordes.py` | Descarta una franja de ~8 px del contorno, donde la segmentación no es confiable |

```bash
python segmentar_mesa.py fotos/ seg/
python transferir_silueta.py seg/ m114_caraA_ok_02 m114_caraA_ok_01 m114_caraA_ok_03   # opcional
python alinear.py seg/ alineadas/
python suavizar_bordes.py alineadas/
```

## 2. Máscaras de los golpes reales (`2_mascaras_golpes_reales/`)

| Script | Qué hace |
|---|---|
| `mascara_marcas.py` | Por foto: rayón = más claro que el acero de alrededor y poco saturado; residuo = tono naranja |
| `mascara_consenso.py` | Cara A: zona marcada en al menos 2 fotos, sin el grabado. Una máscara común para el mismo estado físico |
| `mascara_por_foto.py` | Cara B: máscara propia de cada foto, porque las fotos se tomaron en diagonal |

```bash
python mascara_marcas.py alineadas/ gt_por_foto/
python mascara_consenso.py alineadas/ gt_por_foto/ gt_real/          # cara A
python mascara_por_foto.py alineadas/ gt_por_foto/ gt_real/          # cara B
```

## 3. Generador del dataset PatchCore (`3_generador_patchcore/generar_dataset.py`)

Toma las bases alineadas (`bases_reales/` del dataset, con `gt_real/`) y genera variaciones de captura: rotación ±3°, escala, desplazamiento, perspectiva leve, brillo, contraste, gamma, balance de blancos, sombras, bandas de reflejo, ruido, desenfoque y JPEG. También agrega los golpes sintéticos, como relieve con luz rasante, y sus máscaras. Las fases 1 a 5 están documentadas en el código. Cada fase nueva conserva idénticas las imágenes de las anteriores.

```bash
python generar_dataset.py --base dataset_pc08_patchcore_v5/bases_reales --salida dataset_nuevo --semilla 2026
```

## 4. Métodos de perfil (`4_metodo_perfil/`)

| Script | Defecto | Regla |
|---|---|---|
| `perfil_ondulacion.py` | Ondulación (ondas alternadas en el lomo) | Amplitud del lomo sobre un polinomio de grado 2 ≥ 0,12 × ancho de hoja **y** ≥ 3 crestas/valles |
| `detectar_ondulacion.py` | Ondulación en foto de terceros | Misma idea sobre el borde, trazado fila por fila |
| `perfil_enconchado.py` | Enconchado (punta levantada) | Franja clara hoja-mesa ≥ 0,6 % del largo **y** pendiente < −4 (crece hacia la punta) |
| `medir_separacion.py` | Enconchado (figura del informe) | Mide la franja columna por columna en una foto y la grafica |

```bash
python perfil_enconchado.py medir foto_perfil.jpg
python perfil_enconchado.py set --positivas pos/ --control ctl/ --salida set_enconchado --n 60 --n_control 8
python perfil_ondulacion.py --gemini carpeta_gemini --control carpeta_bases --salida set_perfil
```
