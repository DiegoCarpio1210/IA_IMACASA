# Detector geométrico de perfil (prueba de concepto)

Mide ondulación y enconchado en fotos de **perfil** de la hoja. Es independiente de PatchCore y **no está integrado
en la API** (`/predict` solo cubre golpes vistos desde arriba).

| Script | Qué hace |
|---|---|
| `perfil_enconchado.py` | Silueta de la hoja (umbral adaptativo), separación hoja–línea de apoyo hacia la punta y pendiente. Modos `medir` (una foto) y `set` (carpeta) |
| `medir_separacion.py` | Mide la separación hoja–regla en la foto real de enconchado del M11-4 (crece hasta ~7 px hacia la punta) |
| `perfil_ondulacion.py`, `detectar_ondulacion.py` | Perfil del lomo y detección de ondulación |

Estado honesto:

- Enconchado: 61/61 vistas detectadas y 0/72 falsas alarmas en controles, pero los umbrales
  (`UMBRAL_FRANJA_REL=0.006`, `UMBRAL_PENDIENTE=-4.0`) **se calibraron con esos mismos datos**: no es una evaluación
  independiente. La única pieza enconchada real es el M11-4 doblado a mano.
- Ondulación: sin evaluación propia documentada.
- Para producción hace falta una vista lateral con contraluz y las tolerancias oficiales de IMACASA.

Requisitos: `opencv-python-headless` y `numpy` (los de `requirements.txt`). Uso: `python perfil_enconchado.py medir foto1.jpg foto2.jpg` (una o varias fotos) o
`python perfil_enconchado.py set --positivas <carpeta> ...` (ver `--help`); `python medir_separacion.py <foto> <salida.jpg>`.
`detectar_ondulacion.py` espera una carpeta con `ondulacion_real_tercero_01_recorte.png` (imagen de terceros, no incluida).
