"""Prueba de humo del artefacto definitivo, sin API ni Docker y sin cambiar nada del modelo.

Usa exactamente el mismo camino que /predict (preprocess -> PatchCoreEngine -> postprocess) sobre las
4 fotos de muestras/ y comprueba:
  1. que el artefacto es ResNet18 (metadata.json -> backbone.name contiene "resnet18"),
  2. que golpe_01/02 salen DEFECTO con al menos 1 caja y ok_01/02 salen OK sin cajas.

Uso (desde la raíz del repo, con torch y torchvision instalados):
  set PYTHONPATH=ml/enderezado/src        (PowerShell: $env:PYTHONPATH = "ml/enderezado/src")
  python scripts/smoke_artefacto.py ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18
  python scripts/smoke_artefacto.py <ruta> --json salida.json      # guarda las respuestas
  python scripts/smoke_artefacto.py <ruta> --solo-cargar            # solo comprueba la carga

Sale con código 0 si todo coincide, 1 si algo falla.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from app.inference import postprocess  # noqa: E402
from app.inference.engine import PatchCoreEngine  # noqa: E402
from app.inference.preprocess import caja_a_original, preprocesar  # noqa: E402

UMBRALES = {"M11-4": 1.697, "A09-9": 1.807, "A09-9p2": 2.392}   # los de compose.yaml, sin cambios
ESPERADO = {
    "muestras/defecto/m11-4_caraA_golpe_01.jpg": "DEFECTO",
    "muestras/defecto/m11-4_caraA_golpe_02.jpg": "DEFECTO",
    "muestras/ok/m11-4_caraA_ok_01.jpg": "OK",
    "muestras/ok/m11-4_caraA_ok_02.jpg": "OK",
}
UMBRAL_NORMALIZADO = 0.5


def predecir(motor, ruta: Path) -> dict:
    img = cv2.imread(str(ruta), cv2.IMREAD_COLOR)
    t0 = time.perf_counter()
    pre = preprocesar(img)
    score, mapa = motor.predecir(pre.lienzo, None)
    defecto = score >= UMBRAL_NORMALIZADO
    dets = []
    if defecto:
        for bb, s in postprocess.regiones(mapa, pre.mascara, UMBRAL_NORMALIZADO):
            dets.append({"bbox": caja_a_original(bb, pre.T, (img.shape[1], img.shape[0])), "score": round(s, 3)})
    return {"verdict": "DEFECTO" if defecto else "OK",
            "confidence": postprocess.confianza(score, UMBRAL_NORMALIZADO), "mode": "b",
            "detections": dets, "image_size": [int(img.shape[1]), int(img.shape[0])],
            "inference_ms": round((time.perf_counter() - t0) * 1000, 1),
            "anomaly_score_normalizado": round(float(score), 4), "segmentacion": "ok" if pre.segmentada else "fallback"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("artefacto")
    ap.add_argument("--json", help="guardar las respuestas en este archivo")
    ap.add_argument("--solo-cargar", action="store_true")
    ap.add_argument("--sin-verificar", action="store_true", help="no comprobar backbone ni veredictos")
    a = ap.parse_args()

    meta = json.loads((Path(a.artefacto) / "metadata.json").read_text(encoding="utf-8"))
    backbone = meta.get("backbone", {}).get("name", "?")
    print(f"artefacto: {Path(a.artefacto).name} · backbone: {backbone}")
    print(f"manifest_sha256: {meta.get('dataset', {}).get('manifest_sha256', '?')}")
    fallos = []
    if not a.sin_verificar and "resnet18" not in backbone:
        fallos.append(f"el backbone no es ResNet18: {backbone}")

    motor = PatchCoreEngine(a.artefacto, UMBRALES, "M11-4")
    print("carga: ok")
    if a.solo_cargar:
        return 1 if fallos else 0

    salida = {}
    for rel, esperado in ESPERADO.items():
        r = predecir(motor, RAIZ / rel)
        salida[rel] = r
        ok = r["verdict"] == esperado and (bool(r["detections"]) == (esperado == "DEFECTO"))
        print(f"{rel}: {r['verdict']} conf={r['confidence']} cajas={len(r['detections'])} "
              f"{r['inference_ms']} ms {'OK' if ok else '<< NO COINCIDE'}")
        if not ok and not a.sin_verificar:
            fallos.append(f"{rel}: esperado {esperado}, obtenido {r['verdict']} con {len(r['detections'])} cajas")
    if a.json:
        Path(a.json).write_text(json.dumps({"artefacto": Path(a.artefacto).name, "backbone": backbone,
                                            "resultados": salida}, indent=2, ensure_ascii=False), encoding="utf-8")
    for f in fallos:
        print("FALLO:", f)
    print("APROBADO" if not fallos else "NO APROBADO")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
