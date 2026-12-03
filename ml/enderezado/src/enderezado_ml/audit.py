"""Auditoría reproducible del dataset: inventario, duplicados y fugas."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from .errors import EnderezadoMLError
from .io.validate import inspect_image
from .manifest import DEFECT_CLASSES, IMAGE_EXTENSIONS, LAYOUT_VERSION, build_manifest
from .reporting import (
    EVIDENCE_REAL,
    envelope,
    markdown_table,
    svg_histogram,
    write_csv,
    write_json,
    write_text,
)

AUDIT_TOOL_VERSION = "enderezado-dataset-audit-v0.1.0"
VISUAL_HASH_BITS = 256
DEFAULT_VISUAL_MAX_DISTANCE = 8
DEFAULT_MAX_VISUAL_PAIRS = 10000

INVENTORY_FIELDS = (
    "image_id",
    "relative_path",
    "role",
    "label",
    "defect_class",
    "test_group",
    "sha256",
    "visual_hash",
    "format",
    "width",
    "height",
    "n_frames",
    "file_size",
    "readable",
    "issue",
    "expected_path",
)


class AuditError(EnderezadoMLError):
    """La auditoría del dataset no puede completarse."""


def _classify(relative: str) -> dict[str, Any]:
    parts = Path(relative).parts
    if len(parts) >= 3 and parts[0] == "good" and parts[1] == "train":
        return {
            "role": "train_normal",
            "label": "normal",
            "defect_class": None,
            "test_group": None,
            "expected_path": True,
        }
    if len(parts) >= 3 and parts[0] == "good" and parts[1] == "test":
        group = parts[2]
        return {
            "role": "test_final",
            "label": "normal" if group == "good" else "unlabeled",
            "defect_class": None,
            "test_group": group,
            "expected_path": True,
        }
    if len(parts) >= 3 and parts[0] == "defectos_PC08" and parts[1] in DEFECT_CLASSES:
        return {
            "role": "defect_calibration",
            "label": "defect",
            "defect_class": parts[1],
            "test_group": None,
            "expected_path": True,
        }
    return {
        "role": "unexpected",
        "label": "unlabeled",
        "defect_class": None,
        "test_group": None,
        "expected_path": False,
    }


def visual_hash(path: Path) -> str:
    """Hash perceptual promedio de 16x16 bits sobre el frame 0."""

    with Image.open(path) as image:
        image.seek(0)
        image.load()
        oriented = ImageOps.exif_transpose(image)
        gray = oriented.convert("L").resize((16, 16), Image.Resampling.LANCZOS)
        values = list(gray.getdata())
    mean = sum(values) / len(values)
    bits = "".join("1" if value >= mean else "0" for value in values)
    return format(int(bits, 2), "064x")


def hamming_distance(first: str, second: str) -> int:
    return (int(first, 16) ^ int(second, 16)).bit_count()


def _structure_errors(root: Path) -> list[str]:
    errors: list[str] = []
    expected = [
        root / "good" / "train",
        root / "good" / "test",
        root / "defectos_PC08",
    ]
    expected.extend(root / "defectos_PC08" / name for name in DEFECT_CLASSES)
    for directory in expected:
        if not directory.is_dir():
            errors.append(f"falta directorio obligatorio: {directory.relative_to(root).as_posix()}")
    allowed_root = {"good", "defectos_PC08", "__pycache__"}
    for entry in sorted(root.iterdir(), key=lambda item: item.name):
        if entry.is_dir() and entry.name not in allowed_root:
            errors.append(f"directorio inesperado en la raíz: {entry.name}")
    return errors


def scan_dataset(root: Path) -> dict[str, Any]:
    root = Path(root).resolve()
    if not root.is_dir():
        raise AuditError(f"dataset_root no es un directorio: {root}")

    rows: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*"), key=lambda item: item.as_posix()):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if Path(relative).suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        classified = _classify(relative)
        info = inspect_image(path)
        row = dict(classified)
        row.update(
            {
                "image_id": relative,
                "relative_path": relative,
                "sha256": info.sha256,
                "format": info.format,
                "width": info.width,
                "height": info.height,
                "n_frames": info.n_frames,
                "file_size": info.file_size,
                "readable": info.readable,
                "issue": None if info.readable else (info.error or "ilegible"),
                "visual_hash": None,
            }
        )
        if info.readable:
            try:
                row["visual_hash"] = visual_hash(path)
            except (OSError, ValueError) as exc:
                row["readable"] = False
                row["issue"] = f"{type(exc).__name__}: {exc}"
        rows.append(row)

    by_sha: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["sha256"]:
            by_sha[row["sha256"]].append(row)
    exact_duplicates = []
    for sha256, items in sorted(by_sha.items()):
        if len(items) < 2:
            continue
        exact_duplicates.append(
            {
                "sha256": sha256,
                "count": len(items),
                "roles": sorted({item["role"] for item in items}),
                "paths": sorted(item["relative_path"] for item in items),
            }
        )

    hashed_rows = [row for row in rows if row["visual_hash"]]
    visual_pairs: list[dict[str, Any]] = []
    for first, second in combinations(hashed_rows, 2):
        distance = hamming_distance(first["visual_hash"], second["visual_hash"])
        if distance == 0 or distance > DEFAULT_VISUAL_MAX_DISTANCE:
            continue
        visual_pairs.append(
            {
                "distance": distance,
                "exact_sha256": first["sha256"] == second["sha256"],
                "roles": sorted({first["role"], second["role"]}),
                "paths": sorted([first["relative_path"], second["relative_path"]]),
                "sha256": sorted([first["sha256"], second["sha256"]]),
            }
        )
    visual_pairs.sort(
        key=lambda item: (
            item["distance"],
            item["paths"][0],
            item["paths"][-1],
        )
    )

    counts = {
        "total": len(rows),
        "readable": sum(1 for row in rows if row["readable"]),
        "unreadable": sum(1 for row in rows if not row["readable"]),
        "by_role": dict(sorted(Counter(row["role"] for row in rows).items())),
        "by_label": dict(sorted(Counter(row["label"] for row in rows).items())),
        "by_defect_class": dict(
            sorted(
                Counter(
                    row["defect_class"]
                    for row in rows
                    if row["defect_class"] is not None
                ).items()
            )
        ),
        "by_test_group": dict(
            sorted(
                Counter(
                    row["test_group"]
                    for row in rows
                    if row["test_group"] is not None
                ).items()
            )
        ),
        "by_format": dict(sorted(Counter(str(row["format"]) for row in rows).items())),
        "unique_sha256": len({row["sha256"] for row in rows if row["sha256"]}),
        "unique_visual_hash": len(
            {row["visual_hash"] for row in rows if row["visual_hash"]}
        ),
        "exact_duplicate_groups": len(exact_duplicates),
        "visual_candidate_pairs": len(visual_pairs),
    }

    exact_cross_split: dict[str, int] = defaultdict(int)
    for group in exact_duplicates:
        roles = group["roles"]
        if len(roles) > 1:
            exact_cross_split["/".join(roles)] += 1
        if "train_normal" in roles and len(roles) > 1:
            exact_cross_split["train_overlap"] += 1
        if "defect_calibration" in roles and "test_final" in roles:
            exact_cross_split["calibration_test_overlap"] += 1

    visual_cross_split: dict[str, int] = defaultdict(int)
    for pair in visual_pairs[:DEFAULT_MAX_VISUAL_PAIRS]:
        if len(pair["roles"]) > 1:
            visual_cross_split["/".join(pair["roles"])] += 1

    warnings = [
        "Hash perceptual es una señal de revisión, no una etiqueta ni prueba de identidad.",
        "No se ha verificado piece_id; la fuga por pieza física sigue pendiente.",
    ]
    if counts["unreadable"]:
        warnings.append(f"Hay {counts['unreadable']} imágenes corruptas o ilegibles.")
    if exact_cross_split.get("calibration_test_overlap"):
        warnings.append(
            "Hay duplicados exactos entre calibración y prueba final; no reutilizar "
            "como evidencia independiente."
        )

    manifest_payload: dict[str, Any]
    try:
        manifest = build_manifest(root)
        manifest_payload = {
            "status": "ok",
            "layout_version": manifest.layout_version,
            "manifest_sha256": manifest.canonical_sha256,
            "summary": manifest.summary,
            "warnings": list(manifest.warnings),
        }
    except EnderezadoMLError as exc:
        manifest_payload = {
            "status": "blocked",
            "reason": str(exc),
            "layout_version": LAYOUT_VERSION,
        }

    return {
        "tool_version": AUDIT_TOOL_VERSION,
        "dataset_root": str(root),
        "counts": counts,
        "structure_errors": _structure_errors(root),
        "rows": rows,
        "exact_duplicates": exact_duplicates,
        "visual_duplicates": visual_pairs[:DEFAULT_MAX_VISUAL_PAIRS],
        "visual_pairs_truncated": len(visual_pairs) > DEFAULT_MAX_VISUAL_PAIRS,
        "visual_hash_method": "average-hash-16x16-frame0-lanczos",
        "visual_max_hamming_distance": DEFAULT_VISUAL_MAX_DISTANCE,
        "leakage": {
            "exact_cross_split": dict(sorted(exact_cross_split.items())),
            "visual_cross_split": dict(sorted(visual_cross_split.items())),
            "piece_id_available": False,
            "status": "review_required",
        },
        "warnings": warnings,
        "manifest": manifest_payload,
    }


def write_audit_report(
    audit: dict[str, Any],
    output_dir: Path,
    *,
    evidence: str = EVIDENCE_REAL,
    source: str | None = None,
) -> dict[str, str]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = audit["rows"]
    write_csv(output_dir / "inventory.csv", INVENTORY_FIELDS, rows)
    write_json(
        output_dir / "inventory.json",
        envelope(
            "dataset_inventory",
            {"rows": rows, "counts": audit["counts"]},
            evidence=evidence,
            source=source,
        ),
    )
    write_csv(
        output_dir / "duplicates_exact.csv",
        ("sha256", "count", "roles", "paths"),
        audit["exact_duplicates"],
    )
    write_json(
        output_dir / "duplicates_exact.json",
        envelope(
            "exact_duplicates",
            {"groups": audit["exact_duplicates"]},
            evidence=evidence,
            source=source,
        ),
    )
    write_csv(
        output_dir / "duplicates_visual.csv",
        ("distance", "exact_sha256", "roles", "paths", "sha256"),
        audit["visual_duplicates"],
    )
    write_json(
        output_dir / "duplicates_visual.json",
        envelope(
            "visual_duplicates",
            {
                "method": audit["visual_hash_method"],
                "max_hamming_distance": audit["visual_max_hamming_distance"],
                "truncated": audit["visual_pairs_truncated"],
                "pairs": audit["visual_duplicates"],
            },
            evidence=evidence,
            source=source,
            note="Candidatos a revisión humana; no son etiquetas automáticas.",
        ),
    )
    write_json(
        output_dir / "leakage_report.json",
        envelope(
            "dataset_leakage",
            {
                "exact_cross_split": audit["leakage"]["exact_cross_split"],
                "visual_cross_split": audit["leakage"]["visual_cross_split"],
                "piece_id_available": False,
                "status": audit["leakage"]["status"],
            },
            evidence=evidence,
            source=source,
        ),
    )
    write_json(
        output_dir / "dataset_manifest.json",
        envelope(
            "dataset_manifest",
            audit["manifest"],
            evidence=evidence,
            source=source,
        ),
    )
    write_json(
        output_dir / "audit_summary.json",
        envelope(
            "dataset_audit_summary",
            {
                "tool_version": audit["tool_version"],
                "dataset_root": audit["dataset_root"],
                "counts": audit["counts"],
                "structure_errors": audit["structure_errors"],
                "warnings": audit["warnings"],
                "manifest_status": audit["manifest"]["status"],
            },
            evidence=evidence,
            source=source,
        ),
    )

    summary_rows = [
        {"campo": key, "valor": value}
        for key, value in sorted(audit["counts"].items())
    ]
    lines = [
        "# Auditoría del dataset",
        "",
        f"- Dataset: `{audit['dataset_root']}`",
        f"- Estado del manifiesto: `{audit['manifest']['status']}`",
        f"- Hash perceptual: `{audit['visual_hash_method']}`",
        "",
        "## Conteos",
        "",
        markdown_table(("campo", "valor"), summary_rows),
        "",
        "## Advertencias",
        "",
    ]
    lines.extend(f"- {warning}" for warning in audit["warnings"])
    lines.extend(
        [
            "",
            "## Errores de estructura",
            "",
        ]
    )
    lines.extend(
        f"- {error}" if audit["structure_errors"] else "- Ninguno"
        for error in audit["structure_errors"]
    )
    write_text(output_dir / "audit_summary.md", "\n".join(lines) + "\n")

    scores = [
        float(row["width"] or 0)
        for row in rows
        if row["readable"] and row["width"]
    ]
    if scores:
        svg = svg_histogram(scores, title="Distribución de ancho de imagen")
        write_text(output_dir / "image_width_histogram.svg", svg)

    return {
        "inventory_csv": str(output_dir / "inventory.csv"),
        "inventory_json": str(output_dir / "inventory.json"),
        "duplicates_exact_csv": str(output_dir / "duplicates_exact.csv"),
        "duplicates_visual_csv": str(output_dir / "duplicates_visual.csv"),
        "leakage_report": str(output_dir / "leakage_report.json"),
        "audit_summary": str(output_dir / "audit_summary.json"),
    }
