from __future__ import annotations

import json
import shutil

import pytest

from enderezado_ml.backbones import DeterministicPatchBackbone
from enderezado_ml.config import PatchCoreConfig, PreprocessConfig
from enderezado_ml.dataset import load_dataset
from enderezado_ml.errors import DatasetError
from enderezado_ml.evaluation import calibrate_patchcore, evaluate_patchcore
from enderezado_ml.train import train_patchcore
from support import make_layout


def build_model(dataset):
    config = PatchCoreConfig(
        preprocess=PreprocessConfig(image_size=(32, 32), resample="nearest"),
        coreset_ratio=1.0,
        random_seed=0,
    )
    return train_patchcore(
        dataset.iter_train_normal_images(),
        DeterministicPatchBackbone(patch_size=8),
        config,
    )


def test_evaluate_summarizes_final_test_groups(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    payload = evaluate_patchcore(model, dataset)

    assert payload["test_groups"]["good"]["count"] == 1
    assert payload["test_groups"]["good"]["known_label"] == "normal"
    assert payload["test_groups"]["good"]["score_summary"]["count"] == 1
    assert payload["excluded_test_groups"] == []
    assert "threshold" not in json.dumps(payload).lower()
    assert "precision" not in json.dumps(payload).lower()
    assert "recall" not in json.dumps(payload).lower()


def test_evaluate_reports_unlabeled_recovered_groups_without_inventing_labels(
    tmp_path,
):
    dataset = load_dataset(
        make_layout(
            tmp_path,
            test_groups={
                "good": ((30, 30, 30),),
                "golpe": ((41, 41, 41),),
            },
        )
    )
    model = build_model(dataset)

    payload = evaluate_patchcore(model, dataset)

    assert payload["test_groups"]["good"]["known_label"] == "normal"
    assert payload["test_groups"]["golpe"]["known_label"] is None
    assert payload["test_groups"]["golpe"]["count"] == 1


def test_evaluate_can_filter_test_groups(tmp_path):
    dataset = load_dataset(
        make_layout(
            tmp_path,
            test_groups={
                "good": ((30, 30, 30),),
                "golpe": ((41, 41, 41),),
            },
        )
    )
    model = build_model(dataset)

    payload = evaluate_patchcore(model, dataset, test_groups=["golpe"])

    assert list(payload["test_groups"]) == ["golpe"]
    assert payload["excluded_test_groups"] == ["good"]


def test_calibrate_uses_only_non_overlapping_calibration_images(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    payload = calibrate_patchcore(
        model,
        dataset,
        defect_classes=["golpes_sinteticos"],
    )

    assert payload["status"] == "ok"
    assert payload["classes"]["golpes_sinteticos"]["available_count"] == 1
    assert payload["classes"]["golpes_sinteticos"]["usable_count"] == 1
    synthetic = payload["classes"]["golpes_sinteticos"]
    assert synthetic["excluded_test_overlap_count"] == 0
    assert "threshold" not in json.dumps(payload).lower()


def test_calibrate_blocks_when_all_class_images_overlap_final_test(tmp_path):
    root = make_layout(tmp_path)
    source = root / "defectos_PC08" / "golpes_sinteticos" / "sample_0001.png"
    target = root / "good" / "test" / "golpe" / "duplicate.png"
    target.parent.mkdir(parents=True)
    shutil.copyfile(source, target)
    dataset = load_dataset(root)
    model = build_model(dataset)

    payload = calibrate_patchcore(
        model,
        dataset,
        defect_classes=["golpes_sinteticos"],
    )

    assert payload["status"] == "blocked"
    assert "SHA-256" in payload["blocked_reason"]
    assert payload["classes"]["golpes_sinteticos"]["excluded_test_overlap_count"] == 1
    assert payload["classes"]["golpes_sinteticos"]["usable_count"] == 0
    assert payload["classes"]["golpes_sinteticos"]["score_summary"]["count"] == 0


def test_calibrate_rejects_opencv_profile_classes(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    with pytest.raises(DatasetError) as excinfo:
        calibrate_patchcore(
            model,
            dataset,
            defect_classes=["ondulacion_real_terceros"],
        )

    assert "OpenCV" in str(excinfo.value)


def test_calibrate_rejects_unknown_class(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    with pytest.raises(DatasetError):
        calibrate_patchcore(model, dataset, defect_classes=["desconocida"])


def test_calibrate_without_selection_is_blocked(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    payload = calibrate_patchcore(model, dataset)

    assert payload["status"] == "blocked"
    assert payload["classes"] == {}


def test_calibrate_rejects_string_instead_of_sequence(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    with pytest.raises(DatasetError):
        calibrate_patchcore(model, dataset, defect_classes="golpes_sinteticos")


def test_evaluate_rejects_unknown_test_group(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    with pytest.raises(DatasetError):
        evaluate_patchcore(model, dataset, test_groups=["desconocido"])


def test_evaluate_rejects_string_instead_of_sequence(tmp_path):
    dataset = load_dataset(make_layout(tmp_path))
    model = build_model(dataset)

    with pytest.raises(DatasetError):
        evaluate_patchcore(model, dataset, test_groups="good")
