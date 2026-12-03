"""Une las piezas que YA existen en enderezado_ml para fijar el umbral y medir la prueba final.

Ya contamos con
  - metrics.evaluate_labeled_scores  (AUROC, AP, matriz de confusión, candidato Youden)
  - calibration.propose_threshold    (propuesta de umbral a partir de esas métricas)
Este script solo hace:
  1. puntúa calibración y prueba final con el artefacto (model.predict);
  2. calibración -> evaluate_labeled_scores -> propose_threshold("youden_j");
  3. prueba final -> evaluate_labeled_scores con ESE umbral fijo (la prueba no participa en elegirlo).

Calibración  = datos-locales/calibracion_normal/ (buenas) + defectos_PC08/golpes_* (golpes)
Prueba final = good/test/good (buenas) + good/test/golpe y good/test/golpe_real_m11-4 (golpes)

Uso (desde la raíz del repo, con PYTHONPATH = ml/enderezado/src):
  python umbral_y_metricas.py --artifact ml/enderezado/artifacts/enderezado-patchcore-v0.6.0-resnet18
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from enderezado_ml.calibration import propose_threshold
from enderezado_ml.cli import _load_artifact_model
from enderezado_ml.io.mpo import load_frame0
from enderezado_ml.metrics import SCORE_FIELDS, evaluate_labeled_scores

ap = argparse.ArgumentParser()
ap.add_argument("--artifact", required=True, type=Path)
ap.add_argument("--dataset-root", default="datos-locales/dataset_patchcore", type=Path)
ap.add_argument("--calibracion-normal", default="datos-locales/calibracion_normal", type=Path)
ap.add_argument("--salida", default="datos-locales/resultados_patchcore", type=Path)
a = ap.parse_args()

modelo = _load_artifact_model(a.artifact)
R = a.dataset_root
CONJUNTOS = {
    "calibracion": [("normal", "", a.calibracion_normal),
                    ("defectuosa", "golpe_real", R / "defectos_PC08/golpes_reales_m11-4"),
                    ("defectuosa", "golpe_sintetico", R / "defectos_PC08/golpes_sinteticos")],
    "prueba_final": [("normal", "", R / "good/test/good"),
                     ("defectuosa", "golpe_real", R / "good/test/golpe_real_m11-4"),
                     ("defectuosa", "golpe_sintetico", R / "good/test/golpe")],
}

registros = {}
for conjunto, grupos in CONJUNTOS.items():
    filas = []
    for etiqueta, tipo, carpeta in grupos:
        archivos = sorted(p for p in carpeta.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".mpo"})
        if not archivos:
            sys.exit(f"No hay imágenes en {carpeta}")
        for i, p in enumerate(archivos, 1):
            r = modelo.predict(load_frame0(p), image_id=p.name)
            filas.append({"image_id": p.name, "relative_path": p.as_posix(), "review_label": etiqueta,
                          "label": etiqueta, "defect_type": tipo, "piece_id": "", "score": float(r.anomaly_score),
                          "artifact": a.artifact.name, "sha256": ""})
            print(f"\r{conjunto:13s} {tipo or 'normal':16s} {i}/{len(archivos)}", end="", file=sys.stderr)
        print(file=sys.stderr)
    registros[conjunto] = filas

# 1) Umbral: solo con calibración
met_cal = evaluate_labeled_scores(registros["calibracion"], bootstrap_samples=500)
propuesta = propose_threshold(met_cal, objective="youden_j")
umbral = propuesta["threshold"]


# 2) Prueba final con ese umbral fijo, en total y por tipo de golpe
def evaluar(filas):
    m = evaluate_labeled_scores(filas, thresholds=[umbral], bootstrap_samples=500)
    c = m["threshold_metrics"][0]
    return {"n": m["count"], "AUROC": m["roc_auc"], "AP": m["average_precision"], "umbral": umbral,
            "recall_TPR": c.get("tpr"), "falsas_alarmas_FPR": c.get("fpr"), "precision": c.get("precision"),
            "matriz": {k: c.get(k) for k in ("tp", "fp", "tn", "fn")}, "bootstrap": m.get("bootstrap")}


prueba = registros["prueba_final"]
buenas = [f for f in prueba if f["label"] == "normal"]
resultado = {
    "artifact": str(a.artifact),
    "umbral_propuesto": propuesta,
    "calibracion": {"AUROC": met_cal["roc_auc"], "AP": met_cal["average_precision"],
                    "candidato_youden": met_cal["candidates"].get("youden_j")},
    "prueba_final": {
        "golpes_todos": evaluar(prueba),
        "golpes_reales": evaluar(buenas + [f for f in prueba if f["defect_type"] == "golpe_real"]),
        "golpes_sinteticos": evaluar(buenas + [f for f in prueba if f["defect_type"] == "golpe_sintetico"]),
    },
}

a.salida.mkdir(parents=True, exist_ok=True)
n = a.artifact.name
(a.salida / f"umbral_y_metricas_{n}.json").write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
for conjunto, filas in registros.items():
    with open(a.salida / f"scores_{conjunto}_{n}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(SCORE_FIELDS)); w.writeheader(); w.writerows(filas)

f = lambda v: "  -  " if v is None else f"{v:.3f}"  # noqa: E731
print(f"\nUmbral propuesto (Youden, solo con calibración): {umbral:.4f}   AUROC calibración: {f(met_cal['roc_auc'])}")
print(f"{'prueba final':20s} {'AUROC':>6s} {'recall':>7s} {'FPR':>6s} {'precisión':>9s}")
for k, v in resultado["prueba_final"].items():
    print(f"{k:20s} {f(v['AUROC']):>6s} {f(v['recall_TPR']):>7s} {f(v['falsas_alarmas_FPR']):>6s} {f(v['precision']):>9s}")