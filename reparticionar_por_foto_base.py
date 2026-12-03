"""Corrige la fuga entre calibración y prueba final de los golpes en datos-locales/dataset_patchcore.

Problema: cada foto base de golpe (20 en total) tenía variaciones en defectos_PC08/ (calibración) Y en
good/test/ (prueba final). La prueba final "ya había visto" esos golpes.

Solución: cada foto base va COMPLETA a un solo lado, según piece_id_por_foto_base.csv
(columna particion_nueva). Solo se MUEVEN archivos entre carpetas del dataset preparado; ninguna imagen
se modifica ni se borra. Se verifica el SHA-256 de cada archivo antes de moverlo.

RONDA 2 (3 dic, esta versión del CSV): parte del estado que dejó la ronda 1.
  Problema detectado: la segunda pieza A09-9 (tienda, "A09-9p2") no tenía NINGUNA foto en train/good; el
  modelo marcaba sus hojas buenas como anómalas (47 % de falsas alarmas en esa familia).
  Cambio: la foto base imacasa_A09-9p2_sup_h2 pasa completa a entrenamiento:
    - sus 20 buenas de good/test/good  -> good/train/good/ok_0961 ... ok_0980
    - sus 20 golpes sintéticos de good/test/golpe -> datos-locales/excluidas_base_en_train/
      (no pueden quedar en prueba: son la misma foto que ahora está en train)
  Resultado: train 980 · calibración 140 golpes + 100 buenas · prueba final 100 buenas + 100 golpes
  sintéticos + 50 golpes reales. Cada foto base sigue en un solo lado.
  Después hay que REENTRENAR (el modelo actual no vio esas 20 imágenes).

Ronda 1 (reparto original, ya aplicado):
  golpes reales:      calibración 4 fotos base (40 imágenes)  · prueba final 5 (50)
  golpes sintéticos:  calibración 5 fotos base (100 imágenes) · prueba final 6 (120)
  good/test/good:     100 buenas de las fotos base de calibración -> datos-locales/calibracion_normal/

Uso (desde la raíz del repo):
  python reparticionar_por_foto_base.py                 # simulación: muestra qué movería
  python reparticionar_por_foto_base.py --aplicar       # mueve los archivos
"""
import argparse
import csv
import hashlib
import shutil
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--raiz", default="datos-locales/dataset_patchcore")
ap.add_argument("--csv", default="piece_id_por_foto_base.csv")
ap.add_argument("--aplicar", action="store_true")
a = ap.parse_args()
raiz = Path(a.raiz)
filas = list(csv.DictReader(open(a.csv, encoding="utf-8")))
mover = [f for f in filas if f["image_path"] != f["image_path_nuevo"]]

errores = []
for f in mover:
    src, dst = raiz / f["image_path"], raiz / f["image_path_nuevo"]
    if not src.is_file():
        errores.append(f"no existe {src}")
    elif hashlib.sha256(src.read_bytes()).hexdigest() != f["sha256"]:
        errores.append(f"SHA-256 distinto en {src}")
    elif dst.exists():
        errores.append(f"ya existe {dst}")
if errores:
    sys.exit("No se movió nada:\n  " + "\n  ".join(errores[:20]))

for f in mover:
    src, dst = raiz / f["image_path"], raiz / f["image_path_nuevo"]
    print(("MOVER  " if a.aplicar else "simular") + f"  {f['image_path']}  ->  {f['image_path_nuevo']}  [{f['piece_id']}]")
    if a.aplicar:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))

# Comprobación: ninguna foto base de golpe puede quedar en los dos lados
lado = {}
for f in filas:
    if f["particion_nueva"] != "excluida":
        lado.setdefault(f["piece_id"], set()).add(f["particion_nueva"].replace("calibration_normal", "calibration"))
fuga = [b for b, s in lado.items() if len(s) > 1]
print(f"\n{len(mover)} archivos {'movidos' if a.aplicar else 'por mover'}; fotos base en ambos lados: {len(fuga)}")
if not a.aplicar:
    print("Simulación: no se movió nada. Repetir con --aplicar.")