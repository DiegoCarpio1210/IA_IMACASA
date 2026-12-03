"""Lectura explícita del frame 0 de imágenes MPO y equivalentes."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps

from ..errors import ImageValidationError
from .validate import validate_image


def load_frame0(path: Path) -> Image.Image:
    """Devuelve el frame 0 en RGB, con orientación EXIF aplicada.

    Los frames adicionales de un MPO (por ejemplo el segundo sensor) nunca se
    devuelven. La imagen resultante es una copia independiente del archivo.
    """

    info = validate_image(path)
    if info.n_frames is None or info.n_frames < 1:
        raise ImageValidationError(f"{path}: no contiene frames legibles")

    with Image.open(path) as image:
        image.seek(0)
        image.load()
        frame = ImageOps.exif_transpose(image)
        if frame is image:
            frame = image.copy()
        rgb = frame.convert("RGB")

    return rgb
