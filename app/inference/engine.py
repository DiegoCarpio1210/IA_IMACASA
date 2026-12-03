"""Motores de inferencia. Reciben el lienzo preprocesado (BGR 320 x 1024) y el modelo de machete, y devuelven
(puntaje normalizado, mapa de anomalía 320 x 1024 normalizado). Normalizado = puntaje_crudo / (2 x umbral del
modelo de machete): así 0,5 es exactamente el umbral de ese modelo y la API usa THRESHOLD=0.5 para todos.

- StubEngine: SIN modelo. Sirve para levantar la API, el Docker, el CI y las pruebas de contrato sin PatchCore.
  Siempre responde "sin anomalía". /info lo declara.
- PatchCoreEngine: carga el artefacto del módulo ml/enderezado (enderezado_ml, de Alfredo):
  memory_bank.npy + metadata.json, con backbone ResNet18 (torchvision). Usa un UMBRAL POR MODELO DE MACHETE
  fijado con calibración (UMBRALES en .env), porque un umbral único da muchas falsas alarmas entre familias.
  Las importaciones de torch/enderezado_ml son perezosas: la imagen sin modelo no las necesita.
"""
from pathlib import Path

import numpy as np


class StubEngine:
    nombre = "stub (sin modelo entrenado)"
    modelos: dict = {}

    def predecir(self, lienzo: np.ndarray, modelo: str | None = None):
        return 0.0, np.zeros(lienzo.shape[:2], np.float32)


class PatchCoreEngine:
    def __init__(self, ruta: str, umbrales: dict, modelo_defecto: str):
        try:
            from enderezado_ml.cli import _load_artifact_model  # noqa: PLC0415  (import perezoso a propósito)
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("ENGINE=patchcore requiere ml/enderezado/src en PYTHONPATH y torch instalado") from e
        if not umbrales:
            raise RuntimeError("ENGINE=patchcore requiere UMBRALES (p. ej. M11-4=1.697,A09-9=1.807)")
        if modelo_defecto not in umbrales:
            raise RuntimeError(f"MODELO_DEFECTO={modelo_defecto!r} no está en UMBRALES")
        self._modelo = _load_artifact_model(Path(ruta))
        self.modelos = dict(umbrales)
        self.modelo_defecto = modelo_defecto
        self.nombre = f"PatchCore · {self._modelo.metadata['backbone']['name']} · {Path(ruta).name}"

    def umbral(self, modelo: str | None) -> float:
        m = modelo or self.modelo_defecto
        if m not in self.modelos:
            raise KeyError(m)
        return float(self.modelos[m])

    def predecir(self, lienzo: np.ndarray, modelo: str | None = None):
        import cv2  # noqa: PLC0415
        from PIL import Image  # noqa: PLC0415

        t = self.umbral(modelo)
        r = self._modelo.predict(Image.fromarray(cv2.cvtColor(lienzo, cv2.COLOR_BGR2RGB)))
        # mapa por parche (p. ej. 20 x 64) -> tamaño del lienzo, para recortar con la máscara de la hoja
        mapa = cv2.resize(np.asarray(r.anomaly_map, np.float32), (lienzo.shape[1], lienzo.shape[0]),
                          interpolation=cv2.INTER_LINEAR)
        return float(np.clip(r.anomaly_score / (2 * t), 0, 1)), np.clip(mapa / (2 * t), 0, 1)


def crear(cfg):
    if cfg.engine == "patchcore":
        return PatchCoreEngine(cfg.model_path, cfg.umbrales, cfg.modelo_defecto)
    return StubEngine()
