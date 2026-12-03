from __future__ import annotations

import shutil

import pytest

from enderezado_ml.errors import ManifestError
from enderezado_ml.manifest import (
    DEFECT_CLASSES,
    ROLE_DEFECT_CALIBRATION,
    ROLE_TEST_FINAL,
    ROLE_TRAIN_NORMAL,
    load_manifest,
)
from support import make_layout, write_image


def test_manifest_is_derived_from_layout(tmp_path):
    root = make_layout(tmp_path)

    manifest = load_manifest(root)

    assert manifest.summary["total"] == 8
    assert manifest.summary["unique_sha256"] == 8
    assert manifest.summary["by_role"] == {
        ROLE_DEFECT_CALIBRATION: 5,
        ROLE_TEST_FINAL: 1,
        ROLE_TRAIN_NORMAL: 2,
    }
    assert manifest.summary["by_label"] == {"defect": 5, "normal": 3}
    assert manifest.summary["by_format"] == {"PNG": 8}
    assert manifest.summary["train_normal"] == 2
    assert manifest.summary["test_final"] == 1
    assert manifest.summary["defect_calibration"] == 5
    assert manifest.summary["test_groups"] == ["good"]
    assert manifest.summary["defect_classes"] == list(DEFECT_CLASSES)
    assert manifest.summary["max_images_per_group"] is None
    assert manifest.summary["duplicate_counts"] == {
        "total_groups": 0,
        "train_overlaps": 0,
        "validation_test_overlaps": 0,
        "test_internal": 0,
        "calibration_internal": 0,
    }
    assert len(manifest.canonical_sha256) == 64


def test_manifest_marks_opencv_and_patchcore_candidate_methods(tmp_path):
    root = make_layout(tmp_path)

    manifest = load_manifest(root)

    methods = manifest.summary["defect_methods"]
    assert methods["enconchado_real_m11-4"] == "opencv_profile"
    assert methods["ondulacion_real_terceros"] == "opencv_profile"
    assert methods["ondulacion_sintetica_otros"] == "opencv_profile"
    assert methods["golpes_reales_m11-4"] == "patchcore_candidate_unconfirmed"
    assert methods["golpes_sinteticos"] == "patchcore_candidate_unconfirmed"
    assert any("OpenCV/perfil" in warning for warning in manifest.warnings)
    assert any("candidata PatchCore" in warning for warning in manifest.warnings)
    assert any("piece_id" in warning for warning in manifest.warnings)


def test_manifest_ignores_root_files_and_cache_directory(tmp_path):
    root = make_layout(tmp_path)
    (root / "README.md").write_text("histórico", encoding="utf-8")
    (root / "inventory_enderezado.py").write_text("# legado", encoding="utf-8")
    (root / "__pycache__").mkdir()

    manifest = load_manifest(root)

    assert manifest.summary["total"] == 8


def test_manifest_rejects_unknown_root_directory(tmp_path):
    root = make_layout(tmp_path)
    write_image(root / "ENDEREZADO" / "old.png", (200, 10, 10))

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(root)

    assert any("carpeta inesperada" in error for error in excinfo.value.errors)


def test_manifest_rejects_extra_good_subdirectory(tmp_path):
    root = make_layout(tmp_path)
    (root / "good" / "other").mkdir()

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(root)

    assert any("good: carpeta inesperada" in error for error in excinfo.value.errors)


def test_manifest_accepts_nested_train_subdirectory_with_images(tmp_path):
    root = make_layout(tmp_path)
    nested = root / "good" / "train" / "other"
    nested.mkdir()
    write_image(nested / "normal.png", (21, 21, 21))

    manifest = load_manifest(root)

    assert manifest.summary["total"] == 9
    assert manifest.summary["train_normal"] == 3


def test_manifest_accepts_and_preserves_recovered_test_groups(tmp_path):
    root = make_layout(
        tmp_path,
        test_groups={
            "good": ((30, 30, 30),),
            "golpe": ((40, 40, 40),),
            "golpe_real_m11-4": ((50, 50, 50),),
        },
    )

    manifest = load_manifest(root)

    assert manifest.summary["test_groups"] == [
        "golpe",
        "golpe_real_m11-4",
        "good",
    ]
    assert manifest.summary["by_test_group"] == {
        "golpe": 1,
        "golpe_real_m11-4": 1,
        "good": 1,
    }
    labels = {
        row.test_group: row.label
        for row in manifest.rows_for_role(ROLE_TEST_FINAL)
    }
    assert labels["good"] == "normal"
    assert labels["golpe"] == "unlabeled"
    assert labels["golpe_real_m11-4"] == "unlabeled"


def test_manifest_reports_validation_test_duplicates(tmp_path):
    root = make_layout(tmp_path)
    source = root / "defectos_PC08" / "golpes_reales_m11-4" / "sample_0001.png"
    target = root / "good" / "test" / "golpe_real_m11-4" / "dup.png"
    target.parent.mkdir(parents=True)
    shutil.copyfile(source, target)

    manifest = load_manifest(root)

    counts = manifest.summary["duplicate_counts"]
    assert counts["validation_test_overlaps"] == 1
    assert len(manifest.duplicate_groups) == 1
    duplicate = manifest.duplicate_groups[0]
    assert set(duplicate["roles"]) == {
        ROLE_DEFECT_CALIBRATION,
        ROLE_TEST_FINAL,
    }
    assert any(
        "defectos_PC08 y good/test" in warning for warning in manifest.warnings
    )


def test_manifest_rejects_train_overlap(tmp_path):
    root = make_layout(tmp_path)
    source = root / "good" / "train" / "good" / "sample_0001.png"
    target = root / "good" / "test" / "golpe" / "dup.png"
    target.parent.mkdir(parents=True)
    shutil.copyfile(source, target)

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(root)

    assert any("good/train" in error for error in excinfo.value.errors)


def test_manifest_rejects_empty_defect_class(tmp_path):
    root = make_layout(tmp_path)
    defect_dir = root / "defectos_PC08" / "golpes_reales_m11-4"
    for path in defect_dir.iterdir():
        path.unlink()

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(root)

    assert any("no contiene imágenes" in error for error in excinfo.value.errors)


def test_manifest_rejects_max_images_zero(tmp_path):
    root = make_layout(tmp_path)

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(root, max_images=0)

    assert any("max_images" in error for error in excinfo.value.errors)


def test_manifest_rejects_missing_dataset_root(tmp_path):
    missing = tmp_path / "missing"

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(missing)

    assert any("no es un directorio" in error for error in excinfo.value.errors)


def test_manifest_does_not_require_csv_file(tmp_path):
    root = make_layout(tmp_path)

    assert not (root / "manifest.csv").exists()
    manifest = load_manifest(root)
    assert manifest.dataset_root == root.resolve()


def test_manifest_accepts_patchcore_only_prepared_defect_layout(tmp_path):
    root = make_layout(tmp_path)
    for opencv_class in (
        "enconchado_real_m11-4",
        "ondulacion_real_terceros",
        "ondulacion_sintetica_otros",
    ):
        shutil.rmtree(root / "defectos_PC08" / opencv_class)

    manifest = load_manifest(root)

    assert manifest.summary["defect_classes"] == [
        "golpes_reales_m11-4",
        "golpes_sinteticos",
    ]
    assert manifest.summary["defect_calibration"] == 2
    assert not any("OpenCV/perfil" in warning for warning in manifest.warnings)


def test_manifest_rejects_partial_patchcore_defect_layout(tmp_path):
    root = make_layout(tmp_path)
    for defect_class in (
        "enconchado_real_m11-4",
        "ondulacion_real_terceros",
        "ondulacion_sintetica_otros",
        "golpes_sinteticos",
    ):
        shutil.rmtree(root / "defectos_PC08" / defect_class)

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(root)

    assert any("falta la entrada obligatoria 'golpes_sinteticos'" in error for error in excinfo.value.errors)


def test_manifest_rejects_unexpected_dir_in_patchcore_defect_layout(tmp_path):
    root = make_layout(tmp_path)
    for opencv_class in (
        "enconchado_real_m11-4",
        "ondulacion_real_terceros",
        "ondulacion_sintetica_otros",
    ):
        shutil.rmtree(root / "defectos_PC08" / opencv_class)
    write_image(root / "defectos_PC08" / "clase_extra" / "extra.png", (70, 70, 70))

    with pytest.raises(ManifestError) as excinfo:
        load_manifest(root)

    assert any("carpeta inesperada 'clase_extra'" in error for error in excinfo.value.errors)
