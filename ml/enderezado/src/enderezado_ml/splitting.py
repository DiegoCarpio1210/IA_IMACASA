"""Separación determinista y trazable de train, calibración y prueba final."""

from __future__ import annotations

import random
from collections import defaultdict
from pathlib import Path
from typing import Any

from .dataset import load_dataset
from .errors import EnderezadoMLError
from .manifest import PATCHCORE_CANDIDATE_DEFECT_CLASSES
from .reporting import (
    EVIDENCE_REAL,
    canonical_sha256,
    envelope,
    markdown_table,
    read_csv,
    write_csv,
    write_json,
    write_text,
)

SPLIT_TOOL_VERSION = "enderezado-split-v0.1.0"


class SplitError(EnderezadoMLError):
    """La separación no puede realizarse de forma segura."""


def _piece_metadata(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    mapping: dict[str, str] = {}
    for row in read_csv(path):
        key = str(row.get("relative_path") or row.get("image_id") or "").strip()
        piece = str(row.get("piece_id") or "").strip()
        if key and piece:
            mapping[key] = piece
    return mapping


def _row_payload(row: Any, piece: str) -> dict[str, Any]:
    return {
        "image_id": row.image_id,
        "image_path": row.image_path,
        "role": row.role,
        "label": row.label,
        "defect_class": row.defect_class or "",
        "test_group": row.test_group or "",
        "sha256": row.sha256,
        "piece_id": piece,
    }


def _partition_hash(rows: list[dict[str, Any]]) -> str:
    payload = [{key: row[key] for key in sorted(row)} for row in rows]
    return canonical_sha256(payload)


def make_splits(
    dataset_root: Path,
    output_dir: Path,
    *,
    seed: int = 0,
    piece_metadata_path: Path | None = None,
    calibration_defect_classes: tuple[str, ...] | None = None,
    calibration_fraction: float = 0.5,
    min_calibration_per_class: int = 10,
    evidence: str = EVIDENCE_REAL,
    source: str | None = None,
) -> dict[str, Any]:
    if not 0 < calibration_fraction < 1:
        raise SplitError("calibration_fraction debe estar en (0, 1)")
    if min_calibration_per_class < 0:
        raise SplitError("min_calibration_per_class no puede ser negativo")

    dataset = load_dataset(dataset_root)
    pieces = _piece_metadata(piece_metadata_path)
    train_sha = {row.sha256 for row in dataset.train_rows}
    test_sha = dataset.test_sha256
    requested_classes = tuple(
        dict.fromkeys(calibration_defect_classes or tuple(sorted(PATCHCORE_CANDIDATE_DEFECT_CLASSES)))
    )
    unknown = sorted(set(requested_classes) - set(dataset.defect_classes))
    if unknown:
        raise SplitError("clases desconocidas: " + ", ".join(unknown))

    train_rows = [
        _row_payload(row, pieces.get(row.image_path, ""))
        for row in dataset.train_rows
    ]
    test_rows = [
        _row_payload(row, pieces.get(row.image_path, ""))
        for row in dataset.test_rows
    ]
    random.Random(seed).shuffle(train_rows)
    random.Random(seed + 1).shuffle(test_rows)

    by_class: dict[str, list[Any]] = defaultdict(list)
    for row in dataset.defect_rows:
        if row.defect_class not in requested_classes:
            continue
        if row.sha256 in test_sha or row.sha256 in train_sha:
            continue
        by_class[str(row.defect_class)].append(row)

    calibration_rows: list[dict[str, Any]] = []
    holdout_rows: list[dict[str, Any]] = []
    blocked: dict[str, str] = {}
    for defect_class in requested_classes:
        rows = list(by_class.get(defect_class, []))
        rows.sort(key=lambda item: item.image_path)
        random.Random(seed + 2).shuffle(rows)
        usable = len(rows)
        if usable < min_calibration_per_class:
            blocked[defect_class] = (
                f"solo {usable} imágenes independientes; se requieren al menos "
                f"{min_calibration_per_class}"
            )
            continue
        size = max(1, int(round(usable * calibration_fraction)))
        for row in rows[:size]:
            calibration_rows.append(_row_payload(row, pieces.get(row.image_path, "")))
        for row in rows[size:]:
            holdout_rows.append(_row_payload(row, pieces.get(row.image_path, "")))

    random.Random(seed + 3).shuffle(calibration_rows)
    random.Random(seed + 4).shuffle(holdout_rows)

    piece_sets = {
        "train": {row["piece_id"] for row in train_rows if row["piece_id"]},
        "calibration": {
            row["piece_id"] for row in calibration_rows if row["piece_id"]
        },
        "test": {row["piece_id"] for row in test_rows if row["piece_id"]},
    }
    piece_overlaps: dict[str, list[str]] = {}
    names = list(piece_sets)
    for index, left in enumerate(names):
        for right in names[index + 1 :]:
            overlap = sorted(piece_sets[left] & piece_sets[right])
            if overlap:
                piece_overlaps[f"{left}/{right}"] = overlap

    warnings: list[str] = []
    if not pieces:
        warnings.append(
            "No hay piece_id: no se puede descartar fuga por pieza física; revisión humana pendiente."
        )
    if piece_overlaps:
        warnings.append(
            "Hay piece_id repetidos entre particiones; la separación queda bloqueada para uso productivo."
        )
    if blocked:
        warnings.append(
            "Hay clases sin suficiente material independiente para calibración; no se forzó la separación."
        )

    sha_sets = {
        "train": {row["sha256"] for row in train_rows},
        "calibration": {row["sha256"] for row in calibration_rows},
        "test": {row["sha256"] for row in test_rows},
    }
    sha_overlaps: dict[str, list[str]] = {}
    for index, left in enumerate(names):
        for right in names[index + 1 :]:
            overlap = sorted(sha_sets[left] & sha_sets[right])
            if overlap:
                sha_overlaps[f"{left}/{right}"] = overlap
    if sha_overlaps:
        raise SplitError("hay SHA-256 duplicados entre particiones: " + ", ".join(sha_overlaps))

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    fields = (
        "image_id",
        "image_path",
        "role",
        "label",
        "defect_class",
        "test_group",
        "sha256",
        "piece_id",
    )
    write_csv(output_dir / "train_normal.csv", fields, train_rows)
    write_csv(output_dir / "test_final.csv", fields, test_rows)
    write_csv(output_dir / "calibration.csv", fields, calibration_rows)
    write_csv(output_dir / "calibration_holdout.csv", fields, holdout_rows)

    partitions = {
        "train_normal": {
            "count": len(train_rows),
            "sha256": _partition_hash(train_rows),
        },
        "calibration": {
            "count": len(calibration_rows),
            "sha256": _partition_hash(calibration_rows),
        },
        "calibration_holdout": {
            "count": len(holdout_rows),
            "sha256": _partition_hash(holdout_rows),
        },
        "test_final": {
            "count": len(test_rows),
            "sha256": _partition_hash(test_rows),
        },
    }
    summary = {
        "tool_version": SPLIT_TOOL_VERSION,
        "dataset_root": str(Path(dataset_root).resolve()),
        "seed": seed,
        "calibration_defect_classes": list(requested_classes),
        "calibration_fraction": calibration_fraction,
        "min_calibration_per_class": min_calibration_per_class,
        "status": "blocked" if blocked or piece_overlaps else "ok",
        "calibration_status": "blocked" if blocked else "ok",
        "blocked_reasons": blocked,
        "partitions": partitions,
        "piece_id_available": bool(pieces),
        "sha_overlaps": sha_overlaps,
        "piece_overlaps": piece_overlaps,
        "warnings": warnings,
        "dataset_manifest_sha256": dataset.manifest.canonical_sha256,
    }
    write_json(
        output_dir / "split_manifest.json",
        envelope("split_manifest", summary, evidence=evidence, source=source),
    )
    write_json(
        output_dir / "leakage_report.json",
        envelope(
            "split_leakage",
            {
                "sha_overlaps": sha_overlaps,
                "piece_overlaps": piece_overlaps,
                "piece_id_available": bool(pieces),
                "status": "review_required" if not pieces else ("blocked" if piece_overlaps else "ok"),
            },
            evidence=evidence,
            source=source,
        ),
    )
    write_text(
        output_dir / "split_summary.md",
        "# Separación reproducible\n\n"
        + markdown_table(
            ("partición", "imágenes", "sha256"),
            [
                {
                    "partición": name,
                    "imágenes": value["count"],
                    "sha256": value["sha256"],
                }
                for name, value in partitions.items()
            ],
        )
        + "\n\n## Advertencias\n\n"
        + ("\n".join(f"- {item}" for item in warnings) or "- Ninguna")
        + "\n",
    )
    return summary
