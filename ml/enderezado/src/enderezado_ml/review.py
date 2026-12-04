"""Herramientas de revisión humana de fotografías sin etiquetado automático."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from .audit import DEFAULT_VISUAL_MAX_DISTANCE, hamming_distance, scan_dataset
from .errors import EnderezadoMLError
from .reporting import (
    EVIDENCE_PENDING,
    envelope,
    markdown_table,
    read_csv,
    read_json,
    relative_uri,
    write_csv,
    write_json,
    write_text,
)

REVIEW_TEMPLATE_VERSION = "enderezado-review-v0.1.0"
VALID_REVIEW_LABELS = {"normal", "defectuosa", "dudosa", "descartada", "pendiente"}
VALID_DEFECT_TYPES = {
    "",
    "golpe",
    "enconchado",
    "ondulacion",
    "otra_familia",
    "usada",
    "otro",
}

REVIEW_FIELDS = (
    "image_id",
    "relative_path",
    "role",
    "suggested_label",
    "review_label",
    "defect_type",
    "piece_id",
    "review_status",
    "reviewer",
    "reviewed_at_utc",
    "notes",
    "sha256",
    "visual_hash",
    "width",
    "height",
    "similar_images",
    "visual_compare",
)


class ReviewError(EnderezadoMLError):
    """Error de revisión humana."""


def build_review_rows(audit: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = [dict(row) for row in audit.get("rows", [])]
    hash_to_paths: dict[str, list[str]] = {}
    for row in rows:
        if row.get("visual_hash"):
            hash_to_paths.setdefault(str(row["visual_hash"]), []).append(
                str(row["relative_path"])
            )

    for row in rows:
        suggested = "descartada" if not row.get("readable") else "pendiente"
        visuals = []
        current_hash = row.get("visual_hash")
        if current_hash:
            for other in rows:
                if other["relative_path"] == row["relative_path"] or not other.get(
                    "visual_hash"
                ):
                    continue
                distance = hamming_distance(str(current_hash), str(other["visual_hash"]))
                if distance <= DEFAULT_VISUAL_MAX_DISTANCE:
                    visuals.append((distance, str(other["relative_path"])))
        visuals.sort()
        row.update(
            {
                "suggested_label": suggested,
                "review_label": "pendiente",
                "defect_type": "",
                "piece_id": "",
                "review_status": "pendiente",
                "reviewer": "",
                "reviewed_at_utc": "",
                "notes": "",
                "similar_images": "; ".join(hash_to_paths.get(str(row.get("sha256")), [])),
                "visual_compare": "; ".join(path for _, path in visuals[:5]),
            }
        )
    return rows


def create_review_template(
    dataset_root: Path,
    output_csv: Path,
    *,
    output_json: Path | None = None,
    source: str | None = None,
) -> dict[str, str]:
    audit = scan_dataset(dataset_root)
    rows = build_review_rows(audit)
    output_csv = Path(output_csv)
    write_csv(output_csv, REVIEW_FIELDS, rows)
    json_path = output_json or output_csv.with_suffix(".json")
    write_json(
        json_path,
        envelope(
            "review_template",
            {
                "template_version": REVIEW_TEMPLATE_VERSION,
                "dataset_root": str(Path(dataset_root).resolve()),
                "rows": rows,
                "labels": sorted(VALID_REVIEW_LABELS),
                "defect_types": sorted(item for item in VALID_DEFECT_TYPES if item),
                "instructions": [
                    "No etiquetar automáticamente si hay duda.",
                    "Marcar defectuosa solo con evidencia visual clara.",
                    "Usar review_status=pendiente para casos dudosos.",
                    "Identificar piece_id cuando exista en la bitácora de planta.",
                ],
            },
            evidence=EVIDENCE_PENDING,
            source=source,
            note="Plantilla para revisión humana. No contiene etiquetas confirmadas.",
        ),
    )
    return {"review_csv": str(output_csv), "review_json": str(json_path)}


def write_review_html(
    review_source: Path,
    dataset_root: Path,
    output_html: Path,
) -> Path:
    review_source = Path(review_source)
    dataset_root = Path(dataset_root).resolve()
    if review_source.suffix.lower() == ".json":
        payload = read_json(review_source)
        rows = payload.get("data", {}).get("rows", [])
    else:
        rows = read_csv(review_source)

    output_html = Path(output_html)
    output_html.parent.mkdir(parents=True, exist_ok=True)
    cards = []
    for row in rows:
        image_path = dataset_root / str(row.get("relative_path", ""))
        src = relative_uri(image_path, output_html.parent)
        cards.append(
            "\n".join(
                [
                    "<article class='card'>",
                    f"<h3>{_escape(row.get('image_id'))}</h3>",
                    f"<p><b>Ruta:</b> {_escape(row.get('relative_path'))}</p>",
                    f"<p><b>Tamaño:</b> {_escape(row.get('width'))}x{_escape(row.get('height'))} "
                    f"| <b>Hash:</b> {_escape(row.get('sha256'))}</p>",
                    f"<p><b>Rol:</b> {_escape(row.get('role'))} | "
                    f"<b>Sugerencia:</b> {_escape(row.get('suggested_label'))}</p>",
                    f"<p><b>Similares:</b> {_escape(row.get('visual_compare') or row.get('similar_images') or 'N/A')}</p>",
                    f"<img loading='lazy' src='{src}' alt='{_escape(row.get('image_id'))}'/>",
                    "<p class='hint'>Completar en CSV/JSON: review_label, defect_type, piece_id, review_status, notes.</p>",
                    "</article>",
                ]
            )
        )

    html_doc = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Revisión humana ENDEREZADO</title>
<style>
body {{ font-family: sans-serif; margin: 20px; background: #f6f7f9; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 16px; }}
.card {{ background: #fff; border: 1px solid #ddd; padding: 12px; border-radius: 8px; }}
img {{ width: 100%; height: auto; border: 1px solid #ccc; background: #fff; }}
.hint {{ color: #555; font-size: 12px; }}
code {{ background: #eef; padding: 2px 4px; }}
</style>
</head>
<body>
<h1>Revisión humana ENDEREZADO</h1>
<p>Plantilla: <code>{_escape(str(review_source))}</code>. No usar etiquetas automáticas como verdad. Los casos dudosos deben quedar pendientes.</p>
<div class="grid">
{''.join(cards)}
</div>
</body>
</html>
"""
    return write_text(output_html, html_doc)


def load_review_decisions(path: Path) -> list[dict[str, Any]]:
    path = Path(path)
    if path.suffix.lower() == ".json":
        payload = read_json(path)
        data = payload.get("data", payload)
        rows = data.get("rows", data)
        if not isinstance(rows, list):
            raise ReviewError("El JSON de revisión debe contener data.rows")
        return [dict(row) for row in rows]
    return [dict(row) for row in read_csv(path)]


def validate_review_rows(rows: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=2):
        image_id = str(row.get("image_id", "")).strip()
        if not image_id:
            errors.append(f"fila {index}: image_id vacío")
            continue
        if image_id in seen:
            errors.append(f"fila {index}: image_id duplicado {image_id}")
        seen.add(image_id)
        label = str(row.get("review_label", "pendiente")).strip().lower() or "pendiente"
        status = str(row.get("review_status", "pendiente")).strip().lower() or "pendiente"
        defect = str(row.get("defect_type", "")).strip().lower()
        if label not in VALID_REVIEW_LABELS:
            errors.append(f"{image_id}: review_label inválida {label}")
        if status not in {"pendiente", "revisada", "bloqueada"}:
            errors.append(f"{image_id}: review_status inválido {status}")
        if defect not in VALID_DEFECT_TYPES:
            errors.append(f"{image_id}: defect_type inválido {defect}")
        if label == "defectuosa" and not defect:
            errors.append(f"{image_id}: defectuosa sin defect_type")
        if label == "dudosa" and status == "revisada":
            errors.append(f"{image_id}: dudosa no puede quedar revisada sin decisión")
    return errors


def apply_review_decisions(
    dataset_root: Path,
    decisions_path: Path,
    output_dir: Path,
    *,
    source: str | None = None,
) -> dict[str, Any]:
    audit = scan_dataset(dataset_root)
    decisions = load_review_decisions(decisions_path)
    errors = validate_review_rows(decisions)
    if errors:
        raise ReviewError("; ".join(errors[:20]))

    by_id = {str(row.get("image_id")): row for row in decisions}
    merged = []
    for row in audit["rows"]:
        decision = by_id.get(row["image_id"], {})
        merged.append(
            {
                **row,
                "review_label": str(decision.get("review_label", "pendiente")).lower()
                or "pendiente",
                "defect_type": str(decision.get("defect_type", "")).lower(),
                "piece_id": str(decision.get("piece_id", "")).strip(),
                "review_status": str(
                    decision.get("review_status", "pendiente")
                ).lower()
                or "pendiente",
                "reviewer": str(decision.get("reviewer", "")).strip(),
                "reviewed_at_utc": str(decision.get("reviewed_at_utc", "")).strip(),
                "notes": str(decision.get("notes", "")).strip(),
            }
        )

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "review_decisions.csv", REVIEW_FIELDS, merged)
    write_json(
        output_dir / "review_decisions.json",
        envelope(
            "review_decisions",
            {
                "dataset_root": str(Path(dataset_root).resolve()),
                "decisions_source": str(Path(decisions_path).resolve()),
                "rows": merged,
            },
            evidence=EVIDENCE_PENDING,
            source=source,
            note="Las decisiones humanas pendientes no deben usarse como aprobación industrial.",
        ),
    )
    summary = {
        "total": len(merged),
        "pendientes": sum(1 for row in merged if row["review_status"] == "pendiente"),
        "revisadas": sum(1 for row in merged if row["review_status"] == "revisada"),
        "bloqueadas": sum(1 for row in merged if row["review_status"] == "bloqueada"),
        "dudosas": sum(1 for row in merged if row["review_label"] == "dudosa"),
    }
    write_text(
        output_dir / "review_summary.md",
        "# Resumen de revisión humana\n\n"
        + markdown_table(("campo", "valor"), [{"campo": k, "valor": v} for k, v in summary.items()])
        + "\n",
    )
    return summary


def _escape(value: Any) -> str:
    import html

    return html.escape("" if value is None else str(value))
