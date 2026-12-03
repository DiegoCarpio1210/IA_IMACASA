"""Configuración por variables de entorno (nunca credenciales en el código)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    api_user: str
    api_password: str
    api_token: str          # Bearer heredado del Checkpoint 1 (lo usa la UI); opcional
    engine: str             # "stub" (sin modelo) o "patchcore"
    model_path: str
    mode: str               # alcance declarado: "a", "b" o "c"
    threshold: float        # puntaje de anomalía normalizado a partir del cual hay DEFECTO
    max_upload_mb: float
    umbrales: dict          # umbral crudo por modelo de machete (calibración); solo ENGINE=patchcore
    modelo_defecto: str     # modelo de machete si la petición no indica uno
    version: str = "2.0.0"
    team: str = "Pimientero AI · G2"
    station: str = "PC08 Enderezado"


def _umbrales(texto: str) -> dict:
    """"M11-4=1.697,A09-9=1.807" -> {"M11-4": 1.697, "A09-9": 1.807}"""
    out = {}
    for par in filter(None, (x.strip() for x in texto.split(","))):
        k, _, v = par.partition("=")
        out[k.strip()] = float(v)
    return out


def load() -> Config:
    cfg = Config(
        api_user=os.environ.get("API_USER", ""),
        api_password=os.environ.get("API_PASSWORD", ""),
        api_token=os.environ.get("API_TOKEN", ""),
        engine=os.environ.get("ENGINE", "stub").lower(),
        model_path=os.environ.get("MODEL_PATH", "ml/enderezado/artifacts/enderezado-patchcore-v0.6.1-resnet18"),
        mode=os.environ.get("MODE", "b").lower(),
        threshold=float(os.environ.get("THRESHOLD", "0.5")),
        max_upload_mb=float(os.environ.get("MAX_UPLOAD_MB", "15")),
        umbrales=_umbrales(os.environ.get("UMBRALES", "")),
        modelo_defecto=os.environ.get("MODELO_DEFECTO", "M11-4"),
    )
    if not (cfg.api_user and cfg.api_password) and not cfg.api_token:
        raise RuntimeError("Configura API_USER y API_PASSWORD (o API_TOKEN) antes de iniciar")
    if cfg.mode not in {"a", "b", "c"}:
        raise RuntimeError("MODE debe ser a, b o c")
    if cfg.engine not in {"stub", "patchcore"}:
        raise RuntimeError("ENGINE debe ser stub o patchcore")
    return cfg
