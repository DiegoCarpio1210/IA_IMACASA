"""Servicio de inferencia PC08 Enderezado (Entrega 2). Evoluciona el mock del Checkpoint 1.

GET  /health   sin autenticación -> {"status": "ok"}
GET  /info     con autenticación -> equipo, estación, versión, modo, modelo, timestamp
POST /predict  con autenticación, multipart/form-data campo `file` -> veredicto según el modo

Autenticación: HTTP Basic (`curl -u usuario:clave`). Se acepta además el Bearer del Checkpoint 1.
"""
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from .inference import auth, config, engine as motores, postprocess
from .inference.preprocess import caja_a_original, preprocesar
from .inference.schemas import Detection, Prediction

CFG = config.load()
TIPOS = {"image/jpeg", "image/png", "image/jpg", "application/octet-stream"}
ESTADO = {}


@asynccontextmanager
async def lifespan(app):
    ESTADO["motor"] = motores.crear(CFG)
    yield
    ESTADO.clear()


app = FastAPI(title="PC08 Enderezado · inferencia", version=CFG.version,
              openapi_url=None, docs_url=None, redoc_url=None, lifespan=lifespan)


def usuario(request: Request) -> str:
    return auth.verificar(request, CFG)


@app.get("/health")
def health():
    return {"status": "ok"}


def trazabilidad():
    motor = ESTADO["motor"]
    metadata = getattr(getattr(motor, "_modelo", None), "metadata", {})
    return {
        "model_version": motor.nombre if metadata else None,
        "dataset_manifest_sha256": metadata.get("dataset", {}).get("manifest_sha256"),
    }


@app.get("/info")
def info(_: str = Depends(usuario)):
    return {
        **trazabilidad(),
        "team": CFG.team,
        "station": CFG.station,
        "version": CFG.version,
        "mode": CFG.mode,
        "model": ESTADO["motor"].nombre,
        "threshold": CFG.threshold,
        "thresholds_by_blade_model": getattr(ESTADO["motor"], "modelos", {}),
        "default_blade_model": CFG.modelo_defecto,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/predict")
async def predict(file: UploadFile = File(...), modelo: str | None = Form(None), _: str = Depends(usuario)):
    """`modelo` (opcional, fuera del contrato mínimo): modelo de machete, p. ej. M11-4. Elige el umbral."""
    motor = ESTADO["motor"]
    if modelo and motor.modelos and modelo not in motor.modelos:
        raise HTTPException(422, f"modelo desconocido; usar uno de: {', '.join(sorted(motor.modelos))}")
    if file.content_type not in TIPOS:
        raise HTTPException(415, "Envía una imagen JPG o PNG en el campo file")
    datos = await file.read(int(CFG.max_upload_mb * 1024 * 1024) + 1)
    if len(datos) > CFG.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Imagen mayor a {CFG.max_upload_mb:g} MB")
    img = cv2.imdecode(np.frombuffer(datos, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(422, "No se pudo leer la imagen")

    t0 = time.perf_counter()
    pre = preprocesar(img)                                         # 1. preproceso
    score, mapa = motor.predecir(pre.lienzo, modelo)               # 2. modelo (umbral por modelo de machete)
    defecto = score >= CFG.threshold                               # 3. postproceso
    dets = []
    if CFG.mode in {"b", "c"} and defecto:
        for bb, s in postprocess.regiones(mapa, pre.mascara, CFG.threshold):
            dets.append(Detection(bbox=caja_a_original(bb, pre.T, (img.shape[1], img.shape[0])),
                                  score=round(s, 3), label="golpe" if CFG.mode == "c" else None))
    ms = round((time.perf_counter() - t0) * 1000, 1)

    # Sin modelo (stub) la confianza es 0: el veredicto no sale de ninguna evidencia.
    conf = 0.0 if isinstance(motor, motores.StubEngine) else postprocess.confianza(score, CFG.threshold)
    pred = Prediction(verdict="DEFECTO" if defecto else "OK", confidence=conf, mode=CFG.mode,
                      detections=dets, image_size=[int(img.shape[1]), int(img.shape[0])], inference_ms=ms)
    return JSONResponse({**pred.para_modo(), **trazabilidad()}, headers={"X-Segmentacion": "ok" if pre.segmentada else "fallback"})
