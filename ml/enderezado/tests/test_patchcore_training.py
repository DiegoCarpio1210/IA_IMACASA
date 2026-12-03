from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from enderezado_ml.backbones import DeterministicPatchBackbone
from enderezado_ml.config import PatchCoreConfig, PreprocessConfig
from enderezado_ml.errors import PatchCoreError
from enderezado_ml.patchcore import NormalImage, PatchCoreModel
from enderezado_ml.train import train_patchcore


def make_config(**overrides) -> PatchCoreConfig:
    values = {
        "preprocess": PreprocessConfig(image_size=(32, 32), resample="nearest"),
        "coreset_ratio": 1.0,
        "random_seed": 0,
    }
    values.update(overrides)
    return PatchCoreConfig(**values)


def make_normal(image_id: str, color=(100, 100, 100)) -> NormalImage:
    return NormalImage(image_id, Image.new("RGB", (32, 32), color))


def test_fit_builds_bank_and_metadata():
    backbone = DeterministicPatchBackbone(patch_size=8)
    model = train_patchcore(
        [make_normal("normal-1"), make_normal("normal-2", (110, 110, 110))],
        backbone,
        make_config(),
    )

    assert isinstance(model, PatchCoreModel)
    assert model.is_fitted is True
    assert model.memory_bank.shape == (32, 8)
    assert model.memory_bank.dtype == np.float32

    metadata = model.metadata
    assert metadata["source_patch_count"] == 32
    assert metadata["selected_patch_count"] == 32
    assert metadata["feature_grid_size"] == [4, 4]
    assert metadata["backbone"]["name"] == backbone.name
    assert metadata["backbone"]["feature_dim"] == 8
    assert [item["image_id"] for item in metadata["source_images"]] == [
        "normal-1",
        "normal-2",
    ]


def test_fit_requires_explicit_normal_images():
    backbone = DeterministicPatchBackbone(patch_size=8)

    with pytest.raises(PatchCoreError):
        train_patchcore([], backbone, make_config())


def test_fit_rejects_duplicate_image_ids():
    backbone = DeterministicPatchBackbone(patch_size=8)

    with pytest.raises(PatchCoreError):
        train_patchcore(
            [make_normal("same-id"), make_normal("same-id", (120, 120, 120))],
            backbone,
            make_config(),
        )


def test_coreset_is_deterministic_and_reduces_bank():
    backbone = DeterministicPatchBackbone(patch_size=8)
    images = [make_normal("a"), make_normal("b", (110, 110, 110))]
    config = make_config(coreset_ratio=0.25)

    first = train_patchcore(images, backbone, config)
    second = train_patchcore(images, backbone, config)

    assert first.memory_bank.shape == (8, 8)
    assert np.array_equal(first.memory_bank, second.memory_bank)


def test_predict_scores_anomalous_patch_higher():
    backbone = DeterministicPatchBackbone(patch_size=8)
    normal_image = Image.new("RGB", (32, 32), (100, 100, 100))
    model = train_patchcore(
        [NormalImage("normal", normal_image)],
        backbone,
        make_config(),
    )

    anomalous_image = normal_image.copy()
    for x in range(8):
        for y in range(8):
            anomalous_image.putpixel((x, y), (255, 255, 255))

    normal_result = model.predict(normal_image)
    anomalous_result = model.predict(anomalous_image)

    assert normal_result.grid_size == (4, 4)
    assert normal_result.anomaly_map.shape == (4, 4)
    assert normal_result.anomaly_map.dtype == np.float32
    assert anomalous_result.anomaly_score > normal_result.anomaly_score
    assert tuple(np.unravel_index(anomalous_result.anomaly_map.argmax(), (4, 4))) == (
        0,
        0,
    )


def test_predict_before_fit_fails():
    model = PatchCoreModel(DeterministicPatchBackbone(patch_size=8), make_config())

    with pytest.raises(PatchCoreError):
        model.predict(Image.new("RGB", (32, 32)))


@pytest.mark.parametrize(
    "overrides",
    [
        {"coreset_ratio": 0.0},
        {"random_seed": -1},
        {"distance_chunk_size": 0},
        {"version": " "},
    ],
)
def test_patchcore_config_rejects_invalid_values(overrides):
    with pytest.raises(ValueError):
        PatchCoreConfig(**overrides)
