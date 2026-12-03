"""Entrenamiento exploratorio de PatchCore con imágenes normales explícitas."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from .backbones import FeatureExtractor
from .config import PatchCoreConfig
from .patchcore import NormalImage, PatchCoreModel


def train_patchcore(
    normal_images: Iterable[NormalImage],
    backbone: FeatureExtractor,
    config: PatchCoreConfig | None = None,
    *,
    dataset_provenance: Mapping[str, object] | None = None,
    total_images: int | None = None,
    progress_callback: Callable[[str, str], None] | None = None,
) -> PatchCoreModel:
    """Ajusta el banco de parches sin leer archivos ni calcular métricas.

    ``normal_images`` es la fuente de verdad: quien llama debe haber verificado
    que esas imágenes son normales. Esta función no infiere etiquetas desde
    carpetas, nombres ni manifiestos.
    """

    model = PatchCoreModel(backbone=backbone, config=config)
    return model.fit(
        normal_images,
        dataset_provenance=dataset_provenance,
        total_images=total_images,
        progress_callback=progress_callback,
    )
