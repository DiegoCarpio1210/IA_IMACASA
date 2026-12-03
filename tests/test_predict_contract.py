"""Pruebas del contrato de la Entrega 2: /health, /info y /predict con autenticación Basic."""
import base64
import importlib
import os
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

os.environ.update(API_USER="docente", API_PASSWORD="clave-solo-pruebas", API_TOKEN="test-only-token",
                  ENGINE="stub", MODE="b")
MUESTRAS = Path(__file__).resolve().parents[1] / "muestras"


def basic(u="docente", p="clave-solo-pruebas"):
    return {"Authorization": "Basic " + base64.b64encode(f"{u}:{p}".encode()).decode()}


@pytest.fixture(scope="module")
def client():
    from app import api
    importlib.reload(api)
    with TestClient(api.app) as c:
        yield c


def jpg(w=800, h=600):
    img = np.full((h, w, 3), 230, np.uint8)
    cv2.rectangle(img, (100, 250), (650, 330), (150, 150, 150), -1)      # "hoja"
    cv2.rectangle(img, (650, 255), (760, 325), (20, 20, 20), -1)         # "mango"
    return cv2.imencode(".jpg", img)[1].tobytes()


def test_health_sin_auth(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@pytest.mark.parametrize("headers", [{}, basic(p="mala"), basic(u="otro"), {"Authorization": "Basic %%%"},
                                     {"Authorization": "Bearer malo"}])
def test_info_y_predict_rechazan_sin_credenciales(client, headers):
    assert client.get("/info", headers=headers).status_code == 401
    r = client.post("/predict", headers=headers, files={"file": ("m.jpg", jpg(), "image/jpeg")})
    assert r.status_code == 401
    assert r.headers["www-authenticate"].startswith("Basic")


def test_info_con_basic(client):
    r = client.get("/info", headers=basic())
    assert r.status_code == 200
    b = r.json()
    assert {"team", "station", "version", "mode", "model", "timestamp"} <= b.keys()
    assert b["mode"] in {"a", "b", "c"} and "PC08" in b["station"]


def test_bearer_heredado_sigue_funcionando(client):
    assert client.get("/info", headers={"Authorization": "Bearer test-only-token"}).status_code == 200


def validar_contrato(b, w, h, modo="b"):
    assert b["verdict"] in {"OK", "DEFECTO"}
    assert 0.0 <= b["confidence"] <= 1.0
    assert b["mode"] == modo
    assert b["image_size"] == [w, h]
    assert isinstance(b["inference_ms"], (int, float)) and b["inference_ms"] >= 0
    if modo == "a":
        assert "detections" not in b
    else:
        assert isinstance(b["detections"], list)
        for d in b["detections"]:
            assert len(d["bbox"]) == 4 and all(isinstance(v, int) for v in d["bbox"])
            x, y, bw, bh = d["bbox"]
            assert 0 <= x <= w and 0 <= y <= h and bw >= 0 and bh >= 0
            assert 0.0 <= d["score"] <= 1.0
            assert ("label" in d) == (modo == "c")


def test_predict_contrato(client):
    r = client.post("/predict", headers=basic(), files={"file": ("m.jpg", jpg(), "image/jpeg")})
    assert r.status_code == 200, r.text
    validar_contrato(r.json(), 800, 600)


@pytest.mark.parametrize("ruta", sorted(MUESTRAS.glob("*/*.jpg")), ids=lambda p: p.name)
def test_predict_con_muestras_del_repo(client, ruta):
    """Las mismas fotos que usará el docente desde el repositorio."""
    r = client.post("/predict", headers=basic(), files={"file": (ruta.name, ruta.read_bytes(), "image/jpeg")})
    assert r.status_code == 200, r.text
    img = cv2.imread(str(ruta))
    validar_contrato(r.json(), img.shape[1], img.shape[0])


def test_predict_errores(client):
    assert client.post("/predict", headers=basic()).status_code == 422                        # sin archivo
    r = client.post("/predict", headers=basic(), files={"file": ("x.txt", b"hola", "text/plain")})
    assert r.status_code == 415
    r = client.post("/predict", headers=basic(), files={"file": ("x.jpg", b"no-es-imagen", "image/jpeg")})
    assert r.status_code == 422
