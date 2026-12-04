#!/usr/bin/env python3
"""Inventario reproducible del dataset ENDEREZADO.

Solo lectura: no mueve, renombra ni elimina imágenes.
No inventa piece_id, defect_class, view ni source.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, UnidentifiedImageError

CSV_FIELDS = [
    "image_id",
    "image_path",
    "original_split",
    "width",
    "height",
    "file_size",
    "sha256",
    "piece_id",
    "defect_class",
    "view",
    "source",
    "verified",
]
ALLOWED_SPLITS = {"entrenamiento", "validacion", "prueba"}


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_image(path: Path) -> dict:
    result = {
        "width": None,
        "height": None,
        "format": None,
        "mode": None,
        "readable": False,
        "error": None,
    }
    try:
        with Image.open(path) as image:
            result["width"], result["height"] = image.size
            result["format"] = image.format
            result["mode"] = image.mode
            image.verify()
        with Image.open(path) as image:
            image.load()
        result["readable"] = True
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def iter_image_files(dataset_root: Path) -> list[Path]:
    if not dataset_root.exists():
        raise FileNotFoundError(f"No existe la carpeta de dataset: {dataset_root}")
    return sorted(
        path for path in dataset_root.rglob("*") if path.is_file() and not path.name.startswith(".")
    )


def relative_posix(path: Path, base: Path) -> str:
    return path.relative_to(base).as_posix()


def build_inventory(dataset_root: Path, repo_root: Path | None = None) -> tuple[list[dict], dict]:
    repo_root = repo_root or dataset_root.parents[1]
    files = iter_image_files(dataset_root)
    rows = []
    errors = []
    split_counts = {}
    format_counts = {}
    dimension_counts = {}

    for path in files:
        rel_to_dataset = path.relative_to(dataset_root)
        original_split = rel_to_dataset.parts[0] if len(rel_to_dataset.parts) > 1 else "unknown"
        split_counts[original_split] = split_counts.get(original_split, 0) + 1

        image_info = inspect_image(path)
        file_size = path.stat().st_size
        sha256 = sha256_file(path)
        image_path = relative_posix(path, repo_root)
        image_id = Path(image_path).stem

        if image_info["readable"]:
            fmt = image_info["format"] or "UNKNOWN"
            format_counts[fmt] = format_counts.get(fmt, 0) + 1
            dim_key = f"{image_info['width']}x{image_info['height']}"
            dimension_counts[dim_key] = dimension_counts.get(dim_key, 0) + 1
        else:
            errors.append({"image_path": image_path, "error": image_info["error"]})

        rows.append(
            {
                "image_id": image_id,
                "image_path": image_path,
                "original_split": original_split,
                "width": image_info["width"] if image_info["width"] is not None else "",
                "height": image_info["height"] if image_info["height"] is not None else "",
                "file_size": file_size,
                "sha256": sha256,
                "piece_id": "",
                "defect_class": "",
                "view": "",
                "source": "",
                "verified": "false",
                "_format": image_info["format"],
                "_readable": image_info["readable"],
            }
        )

    rows.sort(key=lambda row: row["image_path"])
    duplicates = {}
    for row in rows:
        duplicates.setdefault(row["sha256"], []).append(row["image_path"])
    duplicate_groups = [
        {"sha256": sha, "count": len(paths), "image_paths": sorted(paths)}
        for sha, paths in sorted(duplicates.items())
        if len(paths) > 1
    ]

    unknown_splits = sorted(split for split in split_counts if split not in ALLOWED_SPLITS)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_root": relative_posix(dataset_root, repo_root),
        "scope": "ENDEREZADO",
        "total_images": len(rows),
        "readable_images": sum(1 for row in rows if row["_readable"]),
        "unreadable_images": [row["image_path"] for row in rows if not row["_readable"]],
        "total_bytes": sum(int(row["file_size"]) for row in rows),
        "counts_by_split": dict(sorted(split_counts.items())),
        "unknown_splits": unknown_splits,
        "formats": dict(sorted(format_counts.items())),
        "dimensions": dict(sorted(dimension_counts.items())),
        "duplicate_sha256_groups": duplicate_groups,
        "duplicate_image_count": sum(group["count"] for group in duplicate_groups),
        "errors": errors,
        "warnings": [
            "Las carpetas entrenamiento/validacion/prueba son la partición actual en disco y no se consideran validadas.",
            "piece_id, defect_class, view y source quedan vacíos hasta verificación humana.",
            "verified=false en todas las filas: no se asignaron etiquetas ni identidades de pieza.",
        ],
    }
    return rows, report


def write_csv(rows: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row[field] for field in CSV_FIELDS})


def write_report(report: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inventaria imágenes ENDEREZADO sin modificarlas.")
    parser.add_argument(
        "--dataset-root",
        type=Path,
        default=Path(__file__).resolve().parent / "ENDEREZADO",
        help="Carpeta raíz del dataset ENDEREZADO.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Raíz del repositorio para rutas relativas.",
    )
    parser.add_argument(
        "--csv-out",
        type=Path,
        default=None,
        help="Ruta de salida CSV. Por defecto: <dataset-root>/inventario.csv",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Ruta de salida JSON. Por defecto: <dataset-root>/inventario_reporte.json",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dataset_root = args.dataset_root.resolve()
    repo_root = args.repo_root.resolve()
    csv_out = (args.csv_out or dataset_root / "inventario.csv").resolve()
    json_out = (args.json_out or dataset_root / "inventario_reporte.json").resolve()

    rows, report = build_inventory(dataset_root, repo_root=repo_root)
    write_csv(rows, csv_out)
    write_report(report, json_out)

    print(f"Inventario generado: {csv_out}")
    print(f"Reporte generado: {json_out}")
    print(f"Total imágenes: {report['total_images']}")
    print(f"Duplicados SHA256: {report['duplicate_image_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
