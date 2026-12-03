import csv
import importlib.util
import json
from pathlib import Path

from PIL import Image


def load_module():
    module_path = Path(__file__).resolve().parents[1] / "dataset" / "inventory_enderezado.py"
    spec = importlib.util.spec_from_file_location("inventory_enderezado", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def create_image(path: Path, size=(32, 24), color=(120, 10, 10), fmt="JPEG"):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color=color).save(path, format=fmt)


def test_build_inventory_creates_expected_rows(tmp_path):
    mod = load_module()
    repo = tmp_path / "repo"
    dataset = repo / "dataset" / "ENDEREZADO"
    create_image(dataset / "entrenamiento" / "a.jpg", color=(1, 2, 3))
    create_image(dataset / "validacion" / "b.jpg", color=(4, 5, 6))
    create_image(dataset / "prueba" / "c.jpg", color=(7, 8, 9))

    rows, report = mod.build_inventory(dataset, repo_root=repo)

    assert len(rows) == 3
    assert report["total_images"] == 3
    assert report["readable_images"] == 3
    assert report["counts_by_split"] == {"entrenamiento": 1, "prueba": 1, "validacion": 1}
    assert report["duplicate_sha256_groups"] == []
    for row in rows:
        assert row["piece_id"] == ""
        assert row["defect_class"] == ""
        assert row["view"] == ""
        assert row["source"] == ""
        assert row["verified"] == "false"
        assert row["image_path"].startswith("dataset/ENDEREZADO/")


def test_build_inventory_detects_duplicates(tmp_path):
    mod = load_module()
    repo = tmp_path / "repo"
    dataset = repo / "dataset" / "ENDEREZADO"
    create_image(dataset / "entrenamiento" / "a.jpg", color=(10, 20, 30))
    create_image(dataset / "prueba" / "b.jpg", color=(10, 20, 30))

    rows, report = mod.build_inventory(dataset, repo_root=repo)

    assert len(rows) == 2
    assert rows[0]["sha256"] == rows[1]["sha256"]
    assert report["duplicate_image_count"] == 2
    assert len(report["duplicate_sha256_groups"]) == 1


def test_build_inventory_marks_unreadable_file(tmp_path):
    mod = load_module()
    repo = tmp_path / "repo"
    dataset = repo / "dataset" / "ENDEREZADO"
    bad = dataset / "entrenamiento" / "bad.jpg"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"not-an-image")

    rows, report = mod.build_inventory(dataset, repo_root=repo)

    assert len(rows) == 1
    assert rows[0]["width"] == ""
    assert rows[0]["height"] == ""
    assert rows[0]["verified"] == "false"
    assert report["readable_images"] == 0
    assert report["unreadable_images"] == ["dataset/ENDEREZADO/entrenamiento/bad.jpg"]
    assert report["errors"][0]["image_path"] == "dataset/ENDEREZADO/entrenamiento/bad.jpg"


def test_write_csv_has_required_columns(tmp_path):
    mod = load_module()
    repo = tmp_path / "repo"
    dataset = repo / "dataset" / "ENDEREZADO"
    create_image(dataset / "entrenamiento" / "a.jpg")
    rows, report = mod.build_inventory(dataset, repo_root=repo)
    csv_path = tmp_path / "inventario.csv"
    json_path = tmp_path / "reporte.json"

    mod.write_csv(rows, csv_path)
    mod.write_report(report, json_path)

    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == mod.CSV_FIELDS
        output_rows = list(reader)
    assert len(output_rows) == 1
    assert output_rows[0]["verified"] == "false"
    assert output_rows[0]["piece_id"] == ""

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["scope"] == "ENDEREZADO"
    assert payload["total_images"] == 1
