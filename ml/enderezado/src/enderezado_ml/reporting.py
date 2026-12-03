"""Utilidades comunes de reportes y evidencias del módulo ENDEREZADO."""

from __future__ import annotations

import hashlib
import html
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping
from urllib.parse import quote

TOOL_VERSION = "0.6.0"
EVIDENCE_SCHEMA = "enderezado-evidence-v1"
EVIDENCE_REAL = "REAL"
EVIDENCE_SYNTHETIC = "SINTÉTICA"
EVIDENCE_PENDING = "PENDIENTE"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonical_sha256(payload: Any) -> str:
    text = json.dumps(
        payload,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def envelope(
    kind: str,
    payload: Mapping[str, Any],
    *,
    evidence: str,
    source: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    if evidence not in {EVIDENCE_REAL, EVIDENCE_SYNTHETIC, EVIDENCE_PENDING}:
        raise ValueError(f"evidence no válida: {evidence}")
    data = dict(payload)
    return {
        "schema_version": EVIDENCE_SCHEMA,
        "tool_version": TOOL_VERSION,
        "generated_at_utc": utc_now(),
        "evidence": evidence,
        "kind": kind,
        "source": source,
        "note": note,
        "data_sha256": canonical_sha256(data),
        "data": data,
    }


def write_json(path: Path, payload: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    text = json.dumps(
        payload,
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
        default=str,
    )
    temporary.write_text(text + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_text(path: Path, text: str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_csv(
    path: Path,
    fieldnames: Iterable[str],
    rows: Iterable[Mapping[str, Any]],
) -> Path:
    import csv

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    names = list(fieldnames)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=names, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({name: _csv_value(row.get(name)) for name in names})
    return path


def read_csv(path: Path) -> list[dict[str, str]]:
    import csv

    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _csv_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=True, sort_keys=True, default=str)
    return value


def markdown_table(
    headers: Iterable[str],
    rows: Iterable[Mapping[str, Any]],
) -> str:
    names = list(headers)
    lines = [
        "| " + " | ".join(str(name) for name in names) + " |",
        "|" + "|".join("---" for _ in names) + "|",
    ]
    for row in rows:
        cells = [str(_csv_value(row.get(name))) for name in names]
        cells = [cell.replace("|", "\\|").replace("\n", " ") for cell in cells]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def svg_histogram(
    values: Iterable[float],
    *,
    title: str,
    bins: int = 20,
    width: int = 640,
    height: int = 240,
) -> str:
    numeric = [float(value) for value in values if math.isfinite(float(value))]
    safe_title = html.escape(title)
    if not numeric:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}"><rect width="100%" height="100%" fill="#fff"/>'
            f'<text x="20" y="40" font-family="sans-serif" font-size="16">'
            f"{safe_title}</text>"
            f'<text x="20" y="70" font-family="sans-serif" font-size="12">'
            f"Sin datos</text></svg>"
        )

    low = min(numeric)
    high = max(numeric)
    if low == high:
        high = low + 1.0
    count = max(1, min(bins, len(numeric)))
    bucket = [0] * count
    for value in numeric:
        index = min(count - 1, int((value - low) / (high - low) * count))
        bucket[index] += 1
    maximum = max(bucket) or 1

    left = 48
    right = 16
    top = 52
    bottom = 44
    plot_width = width - left - right
    plot_height = height - top - bottom
    bar_width = plot_width / count
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{left}" y="28" font-family="sans-serif" font-size="16">'
        f"{safe_title}</text>",
        f'<text x="{left}" y="{height - 12}" font-family="sans-serif" '
        f'font-size="11">{html.escape(str(round(low, 6)))}</text>',
        f'<text x="{width - right}" y="{height - 12}" text-anchor="end" '
        f'font-family="sans-serif" font-size="11">'
        f'{html.escape(str(round(high, 6)))}</text>',
    ]
    for index, value in enumerate(bucket):
        bar_height = value / maximum * plot_height
        x = left + index * bar_width
        y = top + plot_height - bar_height
        parts.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{bar_width:.2f}" '
            f'height="{bar_height:.2f}" fill="#4472c4"/>'
        )
        if value:
            parts.append(
                f'<text x="{x + bar_width / 2:.2f}" y="{y - 3:.2f}" '
                f'text-anchor="middle" font-family="sans-serif" '
                f'font-size="10">{value}</text>'
            )
    parts.append("</svg>")
    return "\n".join(parts)


def relative_uri(target: Path, start: Path) -> str:
    target = Path(target).resolve()
    start = Path(start).resolve()
    try:
        relative = os.path.relpath(target, start)
    except ValueError:
        return target.as_uri()
    parts = [quote(part) for part in Path(relative).parts]
    return "/".join(parts)
