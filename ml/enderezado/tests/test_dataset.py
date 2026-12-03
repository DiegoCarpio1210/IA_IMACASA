from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from enderezado_ml.dataset import load_dataset
from enderezado_ml.errors import DatasetError, ManifestError
from enderezado_ml.manifest import (
    DEFECT_CLASSES,
    ROLE_DEFECT_CALIBRATION,
    ROLE_TEST_FINAL,
    ROLE_TRAIN_NORMAL,
)
from support import make_layout, write_image


def test_loads_layout_and_selects_train_normal_only(tmp_path):
    root = make_layout(tmp_path)

    dataset = load_dataset(root)

    assert dataset.train_image_count == 2
    assert dataset.test_image_count == 1
    assert dataset.defect_image_count == len(DEFECT_CLASSES)
    assert dataset.test_groups == ("good",)
    assert dataset.defect_classes == DEFECT_CLASSES
    assert dataset.defect_methods["golpes_sinteticos"] == (
        "patchcore_candidate_unconfirmed"
    )
    assert dataset.defect_methods["ondulacion_real_terceros"] == "opencv_profile"

    assert {row.role for row in dataset.train_rows} == {ROLE_TRAIN_NORMAL}
    assert {row.role for row in dataset.test_rows} == {ROLE_TEST_FINAL}
    assert {row.role for row in dataset.defect_rows} == {ROLE_DEFECT_CALIBRATION}
    assert all(row.label == "normal" for row in dataset.train_rows)
    assert all(row.label == "normal" for row in dataset.test_rows)
    assert all(row.label == "defect" for row in dataset.defect_rows)

    image_ids = [image.image_id for image in dataset.iter_train_normal_images()]
    assert len(image_ids) == 2
    assert all(image_id.startswith("good/train/good/") for image_id in image_ids)
    assert all(
        image.source_path and image.source_path.startswith("good/train/good/")
        for image in dataset.iter_train_normal_images()
    )

    provenance = dataset.provenance
    assert provenance["layout_version"] == "enderezado-layout-v3"
    assert provenance["selected_split"] == "train"
    assert provenance["selected_label"] == "normal"
    assert provenance["selected_images"] == 2
    assert provenance["test_final_images"] == 1
    assert provenance["test_groups"] == ["good"]
    assert provenance["defect_calibration_images"] == len(DEFECT_CLASSES)
    assert provenance["frame_index"] == 0
    assert provenance["normal_only"] is True
    assert "pieces" not in provenance
    assert provenance["manifest_summary"]["train_normal"] == 2
    assert any("piece_id" in warning for warning in provenance["warnings"])

    dataset.validate_images()


def test_accepts_recovered_test_groups_without_labels(tmp_path):
    root = make_layout(
        tmp_path,
        test_groups={
            "good": ((30, 30, 30),),
            "golpe": ((40, 40, 40),),
            "usada_imacasa": ((50, 50, 50),),
        },
    )

    dataset = load_dataset(root)

    assert dataset.test_groups == ("golpe", "good", "usada_imacasa")
    assert dataset.test_image_count == 3
    rows = {row.test_group: row for row in dataset.test_rows}
    assert rows["good"].label == "normal"
    assert rows["golpe"].label == "unlabeled"
    assert rows["usada_imacasa"].label == "unlabeled"
    assert len(list(dataset.iter_test_images(["golpe"]))) == 1


def test_max_images_limits_each_group(tmp_path):
    root = make_layout(
        tmp_path,
        test_groups={
            "good": ((30, 30, 30), (31, 31, 31)),
            "golpe": ((40, 40, 40), (41, 41, 41)),
        },
    )

    dataset = load_dataset(root, max_images=1)

    assert dataset.train_image_count == 1
    assert dataset.test_image_count == 2
    assert dataset.defect_image_count == len(DEFECT_CLASSES)
    assert dataset.provenance["max_images_per_group"] == 1


def test_iter_defect_images_requires_explicit_classes(tmp_path):
    root = make_layout(tmp_path)
    dataset = load_dataset(root)

    selected = list(dataset.iter_defect_images(["golpes_sinteticos"]))

    assert len(selected) == 1
    row, image = selected[0]
    assert row.defect_class == "golpes_sinteticos"
    assert image.size == (32, 32)

    with pytest.raises(DatasetError):
        list(dataset.iter_defect_images(["clase-inexistente"]))


def test_rejects_missing_defect_class_directory(tmp_path):
    root = make_layout(tmp_path)
    shutil.rmtree(root / "defectos_PC08" / "golpes_sinteticos")

    with pytest.raises(ManifestError) as excinfo:
        load_dataset(root)

    assert any("falta la entrada obligatoria" in error for error in excinfo.value.errors)


def test_rejects_extra_defect_class_directory(tmp_path):
    root = make_layout(tmp_path)
    write_image(root / "defectos_PC08" / "clase_extra" / "extra.png", (99, 99, 99))

    with pytest.raises(ManifestError) as excinfo:
        load_dataset(root)

    assert any("carpeta inesperada" in error for error in excinfo.value.errors)


def test_rejects_unsupported_extension(tmp_path):
    root = make_layout(tmp_path)
    (root / "good" / "train" / "good" / "not-image.txt").write_text(
        "texto",
        encoding="utf-8",
    )

    with pytest.raises(ManifestError) as excinfo:
        load_dataset(root)

    assert any("extensión no permitida" in error for error in excinfo.value.errors)


def test_rejects_train_test_duplicate_sha256(tmp_path):
    root = make_layout(tmp_path)
    source = root / "good" / "train" / "good" / "sample_0001.png"
    shutil.copyfile(source, root / "good" / "test" / "good" / "duplicate.png")

    with pytest.raises(ManifestError) as excinfo:
        load_dataset(root)

    assert any(
        "duplicado exacto entre good/train" in error
        for error in excinfo.value.errors
    )


def test_reports_validation_test_duplicate_without_blocking_training(tmp_path):
    root = make_layout(tmp_path)
    source = root / "defectos_PC08" / "golpes_sinteticos" / "sample_0001.png"
    target = root / "good" / "test" / "golpe" / "duplicate.png"
    target.parent.mkdir(parents=True)
    shutil.copyfile(source, target)

    dataset = load_dataset(root)

    duplicate_counts = dataset.manifest.summary["duplicate_counts"]
    assert duplicate_counts["validation_test_overlaps"] == 1
    assert duplicate_counts["train_overlaps"] == 0
    assert any(
        "defectos_PC08 y good/test" in warning
        for warning in dataset.manifest.warnings
    )
    duplicate = dataset.manifest.duplicate_groups[0]
    assert set(duplicate["roles"]) == {
        ROLE_DEFECT_CALIBRATION,
        ROLE_TEST_FINAL,
    }


def test_rejects_unreadable_image(tmp_path):
    root = make_layout(tmp_path)
    (root / "good" / "train" / "good" / "broken.png").write_bytes(b"not-an-image")

    with pytest.raises(ManifestError) as excinfo:
        load_dataset(root)

    assert any("broken.png" in error for error in excinfo.value.errors)


def test_rejects_empty_train_normal_directory(tmp_path):
    root = make_layout(tmp_path)
    train_dir = root / "good" / "train" / "good"
    for path in train_dir.iterdir():
        path.unlink()

    with pytest.raises(ManifestError) as excinfo:
        load_dataset(root)

    assert any("no contiene imágenes" in error for error in excinfo.value.errors)


def test_accepts_nested_train_directory(tmp_path):
    root = make_layout(tmp_path)
    nested = root / "good" / "train" / "good" / "nested"
    nested.mkdir()
    write_image(nested / "extra.png", (21, 21, 21))

    dataset = load_dataset(root)

    assert dataset.train_image_count == 3
    assert any(
        row.image_path == "good/train/good/nested/extra.png"
        for row in dataset.train_rows
    )


def test_rejects_missing_test_directory(tmp_path):
    root = make_layout(tmp_path)
    shutil.rmtree(root / "good" / "test")

    with pytest.raises(ManifestError) as excinfo:
        load_dataset(root)

    assert any("falta la entrada obligatoria" in error for error in excinfo.value.errors)


def test_canonical_manifest_hash_is_stable(tmp_path):
    root = make_layout(tmp_path)

    first = load_dataset(root)
    second = load_dataset(root)

    assert first.manifest.canonical_sha256 == second.manifest.canonical_sha256
    assert len(first.manifest.canonical_sha256) == 64
