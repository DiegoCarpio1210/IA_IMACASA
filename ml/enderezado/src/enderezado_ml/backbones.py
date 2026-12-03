"""Backbones de características configurables e inyectables.

Esta etapa no incluye un backbone preentrenado ni descarga pesos. El modelo
PatchCore recibe cualquier objeto que implemente ``FeatureExtractor``; se
incluye un extractor determinista basado en parches para desarrollo y pruebas.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Callable, Protocol, runtime_checkable

import numpy as np
from PIL import Image

from .errors import PatchCoreError

_DETERMINISTIC_NAME_PATTERN = re.compile(
    r"^deterministic-patch-v1-p(?P<patch_size>[1-9][0-9]*)$"
)


@dataclass(frozen=True, eq=False)
class FeatureMap:
    """Mapa espacial de características con forma ``(alto, ancho, dimensión)``."""

    features: np.ndarray

    def __post_init__(self) -> None:
        if not isinstance(self.features, np.ndarray):
            raise TypeError("features debe ser un arreglo NumPy")
        if self.features.ndim != 3:
            raise ValueError("features debe tener forma (alto, ancho, dimensión)")
        height, width, dimension = self.features.shape
        if height <= 0 or width <= 0 or dimension <= 0:
            raise ValueError(f"forma de features inválida: {self.features.shape}")
        array = np.ascontiguousarray(self.features, dtype=np.float32)
        if not np.isfinite(array).all():
            raise ValueError("features contiene valores no finitos")
        object.__setattr__(self, "features", array)

    @property
    def grid_size(self) -> tuple[int, int]:
        return int(self.features.shape[0]), int(self.features.shape[1])

    @property
    def feature_dim(self) -> int:
        return int(self.features.shape[2])

    def flatten(self) -> np.ndarray:
        """Devuelve los parches como ``(alto * ancho, dimensión)`` float32."""

        return self.features.reshape(-1, self.feature_dim)


@runtime_checkable
class FeatureExtractor(Protocol):
    """Contrato mínimo que debe cumplir cualquier backbone inyectado."""

    @property
    def name(self) -> str:
        ...

    def extract(self, image: Image.Image) -> FeatureMap:
        ...


class DeterministicPatchBackbone:
    """Extractor sintético determinista para pruebas, sin pesos aprendidos.

    Calcula ocho estadísticas por parche RGB: media, desviación estándar y
    gradientes horizontales/verticales. No es un backbone industrial; existe
    para validar el núcleo de PatchCore sin descargar modelos ni usar el dataset.
    """

    def __init__(self, patch_size: int = 8):
        if (
            isinstance(patch_size, bool)
            or not isinstance(patch_size, int)
            or patch_size < 2
        ):
            raise ValueError("patch_size debe ser un entero mayor o igual a 2")
        self._patch_size = patch_size

    @property
    def name(self) -> str:
        return f"deterministic-patch-v1-p{self._patch_size}"

    @property
    def patch_size(self) -> int:
        return self._patch_size

    @property
    def feature_dim(self) -> int:
        return 8

    def grid_size(self, image_size: tuple[int, int]) -> tuple[int, int]:
        width, height = image_size
        if width <= 0 or height <= 0:
            raise ValueError("image_size debe ser positivo")
        if width % self._patch_size or height % self._patch_size:
            raise PatchCoreError(
                f"image_size {image_size} no es divisible por patch_size "
                f"{self._patch_size}"
            )
        return height // self._patch_size, width // self._patch_size

    def extract(self, image: Image.Image) -> FeatureMap:
        if not isinstance(image, Image.Image):
            raise TypeError("image debe ser una instancia de PIL.Image.Image")

        rgb = image.convert("RGB") if image.mode != "RGB" else image
        array = np.asarray(rgb, dtype=np.float32) / 255.0
        if array.ndim != 3 or array.shape[2] != 3:
            raise PatchCoreError(f"forma de imagen RGB inesperada: {array.shape}")

        height, width, _ = array.shape
        if height % self._patch_size or width % self._patch_size:
            raise PatchCoreError(
                f"la imagen {width}x{height} no es divisible por patch_size "
                f"{self._patch_size}"
            )

        grid_height = height // self._patch_size
        grid_width = width // self._patch_size
        patches = (
            array.reshape(
                grid_height,
                self._patch_size,
                grid_width,
                self._patch_size,
                3,
            )
            .transpose(0, 2, 1, 3, 4)
            .reshape(grid_height * grid_width, self._patch_size * self._patch_size, 3)
        )

        means = patches.mean(axis=1)
        standard_deviations = patches.std(axis=1)
        gray = patches.mean(axis=2).reshape(
            grid_height * grid_width,
            self._patch_size,
            self._patch_size,
        )
        gradient_x = np.abs(np.diff(gray, axis=1)).mean(axis=(1, 2))
        gradient_y = np.abs(np.diff(gray, axis=2)).mean(axis=(1, 2))

        features = np.concatenate(
            (
                means,
                standard_deviations,
                gradient_x[:, None],
                gradient_y[:, None],
            ),
            axis=1,
        ).reshape(grid_height, grid_width, self.feature_dim)
        return FeatureMap(features)


class CallableFeatureExtractor:
    """Adaptador para inyectar cualquier extractor que devuelva un FeatureMap."""

    def __init__(
        self,
        name: str,
        extractor: Callable[[Image.Image], FeatureMap | np.ndarray],
    ):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("name no puede estar vacío")
        if not callable(extractor):
            raise TypeError("extractor debe ser invocable")
        self._name = name
        self._extractor = extractor

    @property
    def name(self) -> str:
        return self._name

    def extract(self, image: Image.Image) -> FeatureMap:
        result = self._extractor(image)
        if isinstance(result, FeatureMap):
            return result
        return FeatureMap(np.asarray(result, dtype=np.float32))


def describe_backbone(
    backbone: FeatureExtractor,
    *,
    feature_dim: int | None = None,
) -> dict[str, object]:
    """Describe el backbone para persistirlo en metadatos del artefacto."""

    name = getattr(backbone, "name", None)
    if not isinstance(name, str) or not name.strip():
        raise PatchCoreError("el backbone debe exponer un name no vacío")

    describe = getattr(backbone, "describe", None)
    if callable(describe):  # p. ej. TorchvisionBackbone: guarda arch, proj_dim y seed
        return dict(describe())

    if isinstance(backbone, DeterministicPatchBackbone):
        return {
            "type": "deterministic-patch",
            "name": backbone.name,
            "feature_dim": int(backbone.feature_dim),
            "patch_size": int(backbone.patch_size),
        }

    declared_dim = getattr(backbone, "feature_dim", feature_dim)
    resolved_dim = feature_dim if feature_dim is not None else declared_dim
    if resolved_dim is not None and (
        isinstance(resolved_dim, bool)
        or not isinstance(resolved_dim, int)
        or resolved_dim <= 0
    ):
        raise PatchCoreError("feature_dim del backbone no es válido")
    return {
        "type": "injected",
        "name": name,
        "feature_dim": int(resolved_dim) if resolved_dim is not None else None,
    }


def build_backbone_from_metadata(
    metadata: Mapping[str, object],
) -> FeatureExtractor:
    """Reconstruye un backbone serializable a partir de ``metadata.json``.

    Los backbones inyectados con ``CallableFeatureExtractor`` no son
    reconstruibles desde un artefacto; para ellos el llamador debe construir e
    inyectar el backbone explícitamente mediante ``PatchCoreModel.load``.
    """

    if not isinstance(metadata, Mapping):
        raise PatchCoreError("metadatos de backbone inválidos")

    backbone_type = metadata.get("type")
    name = metadata.get("name")
    if backbone_type == "torchvision":
        from .torchvision_backbone import TorchvisionBackbone  # import perezoso: torch es opcional

        backbone = TorchvisionBackbone(
            str(metadata.get("arch")),
            proj_dim=int(metadata.get("proj_dim")),
            seed=int(metadata.get("seed")),
        )
        if backbone.name != name:
            raise PatchCoreError(
                f"nombre de backbone inconsistente: {name!r} != {backbone.name!r}"
            )
        return backbone
    match = _DETERMINISTIC_NAME_PATTERN.fullmatch(name) if isinstance(name, str) else None
    if backbone_type not in (None, "deterministic-patch"):
        raise PatchCoreError(
            f"tipo de backbone no reconstruible desde el artefacto: {backbone_type!r}"
        )
    if backbone_type is None and match is None:
        raise PatchCoreError(
            "el artefacto no contiene suficiente información para reconstruir el backbone"
        )

    patch_size = metadata.get("patch_size")
    if patch_size is None and match is not None:
        patch_size = int(match.group("patch_size"))
    if (
        isinstance(patch_size, bool)
        or not isinstance(patch_size, int)
        or patch_size < 2
    ):
        raise PatchCoreError("patch_size inválido en metadatos del backbone")

    backbone = DeterministicPatchBackbone(patch_size=patch_size)
    if isinstance(name, str) and name != backbone.name:
        raise PatchCoreError(
            f"nombre de backbone inconsistente: {name!r} != {backbone.name!r}"
        )
    return backbone
