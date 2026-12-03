"""Configuración versionada y reproducible de preprocesamiento."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

ALLOWED_RESAMPLE = frozenset({"nearest", "bilinear", "bicubic", "lanczos"})


@dataclass(frozen=True)
class PreprocessConfig:
    """Parámetros deterministas para convertir una imagen a la entrada del modelo."""

    image_size: tuple[int, int] = (256, 256)
    resample: str = "bilinear"
    color_mode: str = "RGB"
    mean: tuple[float, float, float] = (0.485, 0.456, 0.406)
    std: tuple[float, float, float] = (0.229, 0.224, 0.225)
    version: str = "enderezado-preprocess-v1"

    def __post_init__(self) -> None:
        width, height = self.image_size
        if not isinstance(width, int) or not isinstance(height, int):
            raise ValueError("image_size debe contener enteros")
        if width <= 0 or height <= 0:
            raise ValueError("image_size debe ser positivo")
        if self.resample not in ALLOWED_RESAMPLE:
            raise ValueError(f"resample no permitido: {self.resample!r}")
        if self.color_mode != "RGB":
            raise ValueError("color_mode debe ser 'RGB'")
        if len(self.mean) != 3 or len(self.std) != 3:
            raise ValueError("mean y std deben tener tres componentes")
        if any(component <= 0 for component in self.std):
            raise ValueError("std debe ser positivo")
        if not self.version.strip():
            raise ValueError("version no puede estar vacía")

    def as_canonical_dict(self) -> dict[str, object]:
        """Representación estable para calcular el hash de configuración."""

        return {
            "color_mode": self.color_mode,
            "image_size": list(self.image_size),
            "mean": list(self.mean),
            "resample": self.resample,
            "std": list(self.std),
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "PreprocessConfig":
        """Reconstruye la configuración desde metadatos JSON."""

        image_size = data.get("image_size")
        mean = data.get("mean")
        std = data.get("std")
        if not isinstance(image_size, (list, tuple)) or len(image_size) != 2:
            raise ValueError("image_size inválido en metadatos")
        if not isinstance(mean, (list, tuple)) or len(mean) != 3:
            raise ValueError("mean inválido en metadatos")
        if not isinstance(std, (list, tuple)) or len(std) != 3:
            raise ValueError("std inválido en metadatos")
        return cls(
            image_size=(int(image_size[0]), int(image_size[1])),
            resample=str(data["resample"]),
            color_mode=str(data["color_mode"]),
            mean=(float(mean[0]), float(mean[1]), float(mean[2])),
            std=(float(std[0]), float(std[1]), float(std[2])),
            version=str(data["version"]),
        )

    @property
    def config_hash(self) -> str:
        """SHA-256 del JSON canónico de esta configuración."""

        payload = json.dumps(
            self.as_canonical_dict(),
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PatchCoreConfig:
    """Parámetros del banco de parches y de la inferencia PatchCore."""

    preprocess: PreprocessConfig = field(default_factory=PreprocessConfig)
    coreset_ratio: float = 0.1
    random_seed: int = 0
    distance_chunk_size: int = 4096
    version: str = "enderezado-patchcore-v1"

    def __post_init__(self) -> None:
        if not isinstance(self.preprocess, PreprocessConfig):
            raise ValueError("preprocess debe ser PreprocessConfig")
        if isinstance(self.coreset_ratio, bool) or not 0 < float(self.coreset_ratio) <= 1:
            raise ValueError("coreset_ratio debe estar en (0, 1]")
        if (
            isinstance(self.random_seed, bool)
            or not isinstance(self.random_seed, int)
            or self.random_seed < 0
        ):
            raise ValueError("random_seed debe ser un entero no negativo")
        if (
            isinstance(self.distance_chunk_size, bool)
            or not isinstance(self.distance_chunk_size, int)
            or self.distance_chunk_size <= 0
        ):
            raise ValueError("distance_chunk_size debe ser un entero positivo")
        if not self.version.strip():
            raise ValueError("version no puede estar vacía")

    def as_canonical_dict(self) -> dict[str, object]:
        """Representación estable para hash y metadatos del artefacto."""

        return {
            "coreset_ratio": float(self.coreset_ratio),
            "distance_chunk_size": self.distance_chunk_size,
            "preprocess": self.preprocess.as_canonical_dict(),
            "preprocess_config_hash": self.preprocess.config_hash,
            "random_seed": self.random_seed,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "PatchCoreConfig":
        """Reconstruye la configuración desde metadatos JSON."""

        preprocess_data = data.get("preprocess")
        if not isinstance(preprocess_data, dict):
            raise ValueError("preprocess inválido en metadatos")
        return cls(
            preprocess=PreprocessConfig.from_dict(preprocess_data),
            coreset_ratio=float(data["coreset_ratio"]),
            random_seed=int(data["random_seed"]),
            distance_chunk_size=int(data["distance_chunk_size"]),
            version=str(data["version"]),
        )

    @property
    def config_hash(self) -> str:
        """SHA-256 del JSON canónico de esta configuración."""

        payload = json.dumps(
            self.as_canonical_dict(),
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
