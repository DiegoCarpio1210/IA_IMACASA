"""Contrato de inferencia para el modelo PatchCore."""

from __future__ import annotations

from PIL import Image

from .patchcore import InferenceResult, PatchCoreModel


def infer(
    model: PatchCoreModel,
    image: Image.Image,
    image_id: str | None = None,
) -> InferenceResult:
    """Devuelve ``anomaly_score`` y ``anomaly_map`` sin aplicar umbrales."""

    return model.predict(image, image_id=image_id)
