from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from enderezado_ml.backbones import (
    CallableFeatureExtractor,
    DeterministicPatchBackbone,
    FeatureMap,
    build_backbone_from_metadata,
    describe_backbone,
)
from enderezado_ml.errors import PatchCoreError


def test_deterministic_backbone_shape_and_determinism():
    image = Image.new("RGB", (32, 24), (10, 20, 30))
    backbone = DeterministicPatchBackbone(patch_size=8)

    first = backbone.extract(image)
    second = backbone.extract(image)

    assert first.grid_size == (3, 4)
    assert first.feature_dim == 8
    assert first.features.shape == (3, 4, 8)
    assert first.features.dtype == np.float32
    assert first.flatten().shape == (12, 8)
    assert np.array_equal(first.features, second.features)


def test_deterministic_backbone_rejects_indivisible_image():
    backbone = DeterministicPatchBackbone(patch_size=8)
    image = Image.new("RGB", (30, 24), (10, 20, 30))

    with pytest.raises(PatchCoreError):
        backbone.grid_size(image.size)
    with pytest.raises(PatchCoreError):
        backbone.extract(image)


def test_callable_feature_extractor_accepts_arrays():
    def extractor(image):
        assert image.size == (16, 16)
        return np.zeros((2, 2, 3), dtype=np.float32)

    backbone = CallableFeatureExtractor("custom", extractor)

    feature_map = backbone.extract(Image.new("RGB", (16, 16)))

    assert backbone.name == "custom"
    assert feature_map.grid_size == (2, 2)
    assert feature_map.feature_dim == 3
    assert feature_map.features.dtype == np.float32


def test_feature_map_rejects_invalid_shape():
    with pytest.raises(ValueError):
        FeatureMap(np.zeros((2, 2), dtype=np.float32))


def test_describe_and_rebuild_deterministic_backbone():
    backbone = DeterministicPatchBackbone(patch_size=8)

    metadata = describe_backbone(backbone, feature_dim=8)
    rebuilt = build_backbone_from_metadata(metadata)

    assert metadata == {
        "type": "deterministic-patch",
        "name": "deterministic-patch-v1-p8",
        "feature_dim": 8,
        "patch_size": 8,
    }
    assert isinstance(rebuilt, DeterministicPatchBackbone)
    assert rebuilt.name == backbone.name
    assert rebuilt.patch_size == 8


def test_build_backbone_rejects_injected_backbone():
    with pytest.raises(PatchCoreError):
        build_backbone_from_metadata({"type": "injected", "name": "custom"})
