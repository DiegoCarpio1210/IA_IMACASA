from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from enderezado_ml.cli import main
from support import make_layout, write_image


def train_command(root: Path, artifact: Path) -> list[str]:
    return [
        "train",
        "--dataset-root",
        str(root),
        "--output",
        str(artifact),
        "--image-size",
        "32",
        "32",
        "--patch-size",
        "8",
        "--coreset-ratio",
        "1.0",
        "--random-seed",
        "0",
    ]


def test_cli_train_infer_and_evaluate_synthetic_contract(tmp_path, capsys):
    root = make_layout(tmp_path / "dataset")
    artifact = tmp_path / "artifact"

    assert main(train_command(root, artifact)) == 0
    train_summary = json.loads(capsys.readouterr().out)
    assert train_summary["status"] == "artifact_saved"
    assert train_summary["images"] == 2
    assert train_summary["test_images"] == 1
    assert train_summary["test_groups"] == ["good"]
    assert train_summary["defect_calibration_images"] == 5
    assert "pieces" not in train_summary
    assert "threshold" not in json.dumps(train_summary).lower()

    metadata = json.loads((artifact / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["artifact_format_version"] == "1"
    assert metadata["module_version"] == "0.5.0"
    assert metadata["created_at_utc"]
    assert metadata["backbone"]["type"] == "deterministic-patch"
    assert metadata["dataset"]["selected_images"] == 2
    assert metadata["dataset"]["test_final_images"] == 1
    assert metadata["dataset"]["test_groups"] == ["good"]
    assert metadata["dataset"]["defect_calibration_images"] == 5
    assert metadata["dataset"]["frame_index"] == 0
    assert metadata["dataset"]["normal_only"] is True
    assert "pieces" not in metadata["dataset"]
    assert all("source_path" in item for item in metadata["source_images"])

    normal_image = root / "good" / "train" / "good" / "sample_0001.png"
    assert main(
        ["infer", "--artifact", str(artifact), "--image", str(normal_image)]
    ) == 0
    normal_payload = json.loads(capsys.readouterr().out)
    assert normal_payload["image_id"] == "sample_0001.png"
    assert normal_payload["anomaly_map"]
    assert normal_payload["grid_size"] == [4, 4]
    assert "threshold" not in normal_payload
    assert "precision" not in normal_payload

    anomalous_image = write_image(
        tmp_path / "synthetic-anomaly.png",
        (255, 255, 255),
    )
    output = tmp_path / "inference.json"
    assert main(
        [
            "infer",
            "--artifact",
            str(artifact),
            "--image",
            str(anomalous_image),
            "--output",
            str(output),
        ]
    ) == 0
    anomalous_payload = json.loads(capsys.readouterr().out)
    assert anomalous_payload["anomaly_score"] > normal_payload["anomaly_score"]
    assert json.loads(output.read_text(encoding="utf-8")) == anomalous_payload

    assert main(
        [
            "evaluate",
            "--artifact",
            str(artifact),
            "--dataset-root",
            str(root),
        ]
    ) == 0
    evaluate_payload = json.loads(capsys.readouterr().out)
    assert evaluate_payload["test_groups"]["good"]["count"] == 1
    assert evaluate_payload["test_groups"]["good"]["known_label"] == "normal"
    assert evaluate_payload["artifact"] == str(artifact)
    assert "threshold" not in json.dumps(evaluate_payload).lower()

    assert main(
        [
            "calibrate",
            "--artifact",
            str(artifact),
            "--dataset-root",
            str(root),
            "--defect-class",
            "golpes_sinteticos",
        ]
    ) == 0
    calibrate_payload = json.loads(capsys.readouterr().out)
    assert calibrate_payload["status"] == "ok"
    assert calibrate_payload["classes"]["golpes_sinteticos"]["usable_count"] == 1
    assert "threshold" not in json.dumps(calibrate_payload).lower()


def test_cli_validate_dataset_does_not_train(tmp_path, capsys):
    root = make_layout(tmp_path)

    assert main(
        [
            "validate-dataset",
            "--dataset-root",
            str(root),
        ]
    ) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "ok"
    assert payload["layout_version"] == "enderezado-layout-v3"
    assert payload["provenance"]["selected_images"] == 2
    assert payload["test_group_status"] == [
        {"images": 1, "known_label": "normal", "name": "good"}
    ]
    assert not (tmp_path / "artifact").exists()
    statuses = {
        item["name"]: item["patchcore_evaluable"]
        for item in payload["defect_class_status"]
    }
    assert statuses["golpes_sinteticos"] is True
    assert statuses["ondulacion_real_terceros"] is False


def test_cli_calibrate_rejects_opencv_profile_class(tmp_path, capsys):
    root = make_layout(tmp_path / "dataset")
    artifact = tmp_path / "artifact"
    assert main(train_command(root, artifact)) == 0
    capsys.readouterr()

    assert main(
        [
            "calibrate",
            "--artifact",
            str(artifact),
            "--dataset-root",
            str(root),
            "--defect-class",
            "ondulacion_real_terceros",
        ]
    ) == 2
    assert "OpenCV" in capsys.readouterr().err


def test_cli_rejects_image_size_not_divisible_by_patch(tmp_path, capsys):
    root = make_layout(tmp_path)
    command = train_command(root, tmp_path / "artifact")
    index = command.index("--image-size")
    command[index + 1 : index + 3] = ["30", "32"]

    assert main(command) == 2
    assert "divisible" in capsys.readouterr().err


def test_cli_infer_rejects_missing_artifact(tmp_path, capsys):
    image = tmp_path / "image.png"
    Image.new("RGB", (32, 32), (90, 90, 90)).save(image, format="PNG")

    assert main(
        [
            "infer",
            "--artifact",
            str(tmp_path / "missing-artifact"),
            "--image",
            str(image),
        ]
    ) == 2
    assert "metadata.json" in capsys.readouterr().err


def test_cli_train_emits_progress_stages_to_stderr_and_keeps_stdout_json(tmp_path, capsys):
    root = make_layout(tmp_path / "dataset")
    artifact = tmp_path / "artifact"

    assert main(train_command(root, artifact)) == 0
    captured = capsys.readouterr()
    summary = json.loads(captured.out)
    assert summary["status"] == "artifact_saved"
    for marker in (
        "[1/6] Cargando dataset...",
        "[2/6] Imágenes listas para entrenamiento:",
        "[3/6] Extrayendo características:",
        "[4/6] Construyendo banco de memoria...",
        "[5/6] Seleccionando Coreset:",
        "[6/6] Guardando modelo y artefactos...",
        "ENTRENAMIENTO COMPLETADO.",
    ):
        assert marker in captured.err


def test_cli_train_reports_stage_on_error(tmp_path, capsys):
    root = make_layout(tmp_path / "dataset")
    artifact = tmp_path / "artifact"
    assert main(train_command(root, artifact)) == 0
    capsys.readouterr()

    # Re-run without --overwrite fails at stage [6/6]
    assert main(train_command(root, artifact)) == 2
    err = capsys.readouterr().err
    assert "[ERROR en etapa [6/6] Guardando modelo y artefactos]" in err
