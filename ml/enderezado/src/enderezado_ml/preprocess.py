"""Preprocesamiento determinista y sin acceso al dataset."""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

from .config import PreprocessConfig

_RESAMPLE_FILTERS = {
    "nearest": Image.Resampling.NEAREST,
    "bilinear": Image.Resampling.BILINEAR,
    "bicubic": Image.Resampling.BICUBIC,
    "lanczos": Image.Resampling.LANCZOS,
}


@dataclass(frozen=True)
class PreprocessedImage:
    """Imagen RGB redimensionada junto con la configuración que la produjo."""

    image: Image.Image
    config: PreprocessConfig
    config_hash: str

    def to_normalized_pixels(self) -> tuple[tuple[float, float, float], ...]:
        """Convierte a píxeles normalizados para inspección o pruebas.

        Esta representación en Python puro se conserva para inspección y
        pruebas; el núcleo PatchCore usa la imagen RGB preprocesada y un
        backbone inyectable.
        """

        mean = self.config.mean
        std = self.config.std
        raw = self.image.tobytes()
        return tuple(
            (
                (raw[index] / 255.0 - mean[0]) / std[0],
                (raw[index + 1] / 255.0 - mean[1]) / std[1],
                (raw[index + 2] / 255.0 - mean[2]) / std[2],
            )
            for index in range(0, len(raw), 3)
        )


def preprocess(
    image: Image.Image,
    config: PreprocessConfig | None = None,
) -> PreprocessedImage:
    """Redimensiona de forma determinista sin modificar la imagen de entrada."""

    active_config = config or PreprocessConfig()
    if not isinstance(image, Image.Image):
        raise TypeError("image debe ser una instancia de PIL.Image.Image")

    rgb = image.convert("RGB") if image.mode != "RGB" else image.copy()
    resized = rgb.resize(
        active_config.image_size,
        resample=_RESAMPLE_FILTERS[active_config.resample],
    )
    return PreprocessedImage(
        image=resized,
        config=active_config,
        config_hash=active_config.config_hash,
    )
