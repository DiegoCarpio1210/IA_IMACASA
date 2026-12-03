from __future__ import annotations

import json

import numpy as np
import pytest
from PIL import Image

from enderezado_ml.backbones import DeterministicPatchBackbone
from enderezado_ml.config import PatchCoreConfig, PreprocessConfig
from enderezado_ml.errors import ArtifactError
from enderezado_ml.patchcore import NormalImage, PatchCoreModel
from enderezado_ml.train import train_patchcore


def make_config() -> PatchCoreConfig:
    return PatchCoreConfig(
        preprocess=PreprocessConfig(image_size=(32, 32), resample="nearest"),
        coreset_ratio=0.5,
        random_seed=0,
    )


def build_model():
    backbone = DeterministicPatchBackbone(patch_size=8)
    image = Image.new("RGB", (32, 32), (100, 100, 100))
    model = train_patchcore(
        [NormalImage("normal-1", image)],
        backbone,
        make_config(),
    )
    return model, backbone, image


def test_save_and_load_roundtrip(tmp_path):
    model, backbone, image = build_model()
    before = model.predict(image)
    directory = tmp_path / "artifact"

    returned = model.save(directory)

    assert returned == directory
    assert (directory / "memory_bank.npy").is_file()
    metadata_payload = json.loads(
        (directory / "metadata.json").read_text(encoding="utf-8")
    )
    assert metadata_payload["artifact_format_version"] == "1"
    assert metadata_payload["source_patch_count"] == 16
    assert metadata_payload["selected_patch_count"] == 8
    assert metadata_payload["created_at_utc"]

    loaded = PatchCoreModel.load(directory, backbone)
    after = loaded.predict(image)

    assert loaded.is_fitted is True
    assert after.anomaly_score == pytest.approx(before.anomaly_score, abs=1e-6)
    assert np.allclose(after.anomaly_map, before.anomaly_map)
    assert loaded.metadata["source_images"] == model.metadata["source_images"]


def test_load_rejects_incompatible_backbone(tmp_path):
    model, _, _ = build_model()
    directory = model.save(tmp_path / "artifact")
    other_backbone = DeterministicPatchBackbone(patch_size=4)

    with pytest.raises(ArtifactError):
        PatchCoreModel.load(directory, other_backbone)


def test_load_rejects_tampered_metadata(tmp_path):
    model, backbone, _ = build_model()
    directory = model.save(tmp_path / "artifact")
    metadata_path = directory / "metadata.json"
    payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    payload["patchcore_config_hash"] = "0" * 64
    metadata_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ArtifactError):
        PatchCoreModel.load(directory, backbone)


def test_load_rejects_missing_artifact(tmp_path):
    backbone = DeterministicPatchBackbone(patch_size=8)

    with pytest.raises(ArtifactError):
        PatchCoreModel.load(tmp_path / "missing", backbone)


def test_save_refuses_implicit_overwrite(tmp_path):
    model, _, _ = build_model()
    directory = model.save(tmp_path / "artifact")

    with pytest.raises(ArtifactError):
        model.save(directory)

    model.save(directory, overwrite=True)
    assert (directory / "metadata.json").is_file()
