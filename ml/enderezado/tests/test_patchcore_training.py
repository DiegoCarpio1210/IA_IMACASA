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


def _reference_select_coreset(
    features: np.ndarray,
    *,
    coreset_ratio: float,
    random_seed: int,
) -> np.ndarray:
    total = features.shape[0]
    target = min(total, max(1, int(round(total * float(coreset_ratio)))))
    if target >= total:
        return np.arange(total, dtype=np.int64)

    rng = np.random.default_rng(random_seed)
    selected = [int(rng.integers(0, total))]
    available = np.ones(total, dtype=bool)
    available[selected[0]] = False
    diff = features - features[selected[0]]
    min_sq = np.einsum("ij,ij->i", diff, diff)
    min_sq[~available] = -np.inf

    for _ in range(1, target):
        idx = int(np.argmax(min_sq))
        selected.append(idx)
        available[idx] = False
        diff = features - features[idx]
        new_sq = np.einsum("ij,ij->i", diff, diff)
        min_sq = np.minimum(min_sq, new_sq)
        min_sq[~available] = -np.inf
    return np.asarray(selected, dtype=np.int64)


def test_squared_distances_matches_naive_formula():
    rng = np.random.default_rng(11)
    features = rng.random((120, 8), dtype=np.float32)
    vector = rng.random(8, dtype=np.float32)

    expected = np.sum((features - vector) ** 2, axis=1)
    actual = PatchCoreModel._squared_distances(features, vector)

    assert np.allclose(actual, expected, atol=1e-6)


@pytest.mark.parametrize("seed", [0, 7])
def test_optimized_coreset_matches_reference_implementation(seed):
    rng = np.random.default_rng(42)
    random_features = rng.random((240, 8), dtype=np.float32)
    duplicated_features = np.repeat(rng.random((12, 8), dtype=np.float32), 10, axis=0)
    rng.shuffle(duplicated_features)

    backbone = DeterministicPatchBackbone(patch_size=8)
    for features, ratio in (
        (random_features, 0.15),
        (duplicated_features, 0.2),
        (duplicated_features, 0.05),
    ):
        model = PatchCoreModel(
            backbone,
            make_config(coreset_ratio=ratio, random_seed=seed),
        )
        expected = _reference_select_coreset(
            features,
            coreset_ratio=ratio,
            random_seed=seed,
        )
        actual = model._select_coreset(features)
        assert np.array_equal(actual, expected)


def test_optimized_coreset_matches_reference_on_backbone_features():
    backbone = DeterministicPatchBackbone(patch_size=8)
    rng = np.random.default_rng(123)
    batches = []
    for _ in range(10):
        arr = np.full((64, 64, 3), 120, dtype=np.uint8)
        arr[16:48, 8:56] = rng.integers(80, 200, size=(32, 48, 3), dtype=np.uint8)
        batches.append(backbone.extract(Image.fromarray(arr)).flatten())
    features = np.concatenate(batches, axis=0)

    model = PatchCoreModel(backbone, make_config(coreset_ratio=0.1, random_seed=0))
    expected = _reference_select_coreset(features, coreset_ratio=0.1, random_seed=0)
    actual = model._select_coreset(features)

    assert np.array_equal(actual, expected)


def test_fit_emits_bounded_stage_progress_messages():
    backbone = DeterministicPatchBackbone(patch_size=8)
    images = [make_normal(f"n-{idx}", (80 + idx, 90, 100)) for idx in range(15)]
    events: list[tuple[str, str]] = []

    train_patchcore(
        images,
        backbone,
        make_config(coreset_ratio=0.2, random_seed=0),
        total_images=len(images),
        progress_callback=lambda stage, msg: events.append((stage, msg)),
    )

    stages = [stage for stage, _ in events]
    messages = [msg for _, msg in events]
    assert "extract" in stages
    assert "memory_bank" in stages
    assert "coreset" in stages
    assert any("[3/6] Extrayendo características: 15/15 (100%)" in m for m in messages)
    assert any("[4/6] Banco de memoria construido: 240 parches" in m for m in messages)
    assert any("[5/6] Seleccionando Coreset: 48/48 (100%)" in m for m in messages)
    assert len(events) < 35
