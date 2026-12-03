"""Propuesta de umbral descriptiva; nunca promociona un modelo a producción."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from .errors import CalibrationError
from .reporting import (
    EVIDENCE_PENDING,
    canonical_sha256,
    envelope,
    markdown_table,
    utc_now,
    write_json,
    write_text,
)

CALIBRATION_TOOL_VERSION = "enderezado-threshold-proposal-v0.1.0"
VALID_OBJECTIVES = ("youden_j", "fpr_at_tpr")


def propose_threshold(
    metrics_payload: Mapping[str, Any],
    *,
    objective: str = "youden_j",
    approved_by: str | None = None,
    approval_note: str | None = None,
) -> dict[str, Any]:
    if objective not in VALID_OBJECTIVES:
        raise CalibrationError(f"objective no válido: {objective}")
    if metrics_payload.get("status") != "ok":
        raise CalibrationError(
            str(
                metrics_payload.get("blocked_reason")
                or "Las métricas no tienen etiquetas humanas suficientes."
            )
        )
    candidate = metrics_payload.get("candidates", {}).get(objective)
    if not isinstance(candidate, dict) or candidate.get("threshold") is None:
        raise CalibrationError(
            f"no hay candidato de umbral para el objetivo {objective}"
        )
    if objective == "fpr_at_tpr" and not candidate.get("meets_max_fpr", False):
        raise CalibrationError(
            "el candidato FPR@TPR no cumple el FPR máximo solicitado"
        )

    threshold = float(candidate["threshold"])
    payload: dict[str, Any] = {
        "tool_version": CALIBRATION_TOOL_VERSION,
        "status": "proposed",
        "objective": objective,
        "threshold": threshold,
        "threshold_direction": "score >= threshold => defectuosa",
        "candidate": candidate,
        "source_metrics_sha256": canonical_sha256(dict(metrics_payload)),
        "approval": {
            "declared_by": approved_by or None,
            "note": approval_note or None,
            "recorded_at_utc": utc_now() if approved_by else None,
        },
        "production_ready": False,
        "requires_human_approval": True,
        "warnings": [
            "Umbral propuesto sobre datos revisados, no validado industrialmente.",
            "No se autoriza uso productivo sin evidencia independiente y aprobación registrada.",
        ],
        "note": (
            "La propuesta de umbral es descriptiva. No sustituye validación "
            "industrial, revisión humana ni registro formal de aprobación."
        ),
    }
    return payload


def write_calibration_report(
    payload: Mapping[str, Any],
    output_dir: Path,
    *,
    source: str | None = None,
) -> dict[str, str]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        output_dir / "threshold_proposal.json",
        envelope(
            "threshold_proposal",
            payload,
            evidence=EVIDENCE_PENDING,
            source=source,
        ),
    )
    candidate = payload.get("candidate", {})
    rows = [
        {"campo": key, "valor": value}
        for key, value in sorted(candidate.items())
        if key != "metrics"
    ]
    write_text(
        output_dir / "threshold_proposal.md",
        "# Propuesta de umbral\n\n"
        + markdown_table(("campo", "valor"), rows)
        + "\n\n"
        + f"- Objetivo: `{payload.get('objective')}`\n"
        + f"- Umbral propuesto: `{payload.get('threshold')}`\n"
        + f"- Producción: `{payload.get('production_ready')}`\n"
        + "\n## Advertencias\n\n"
        + "\n".join(f"- {item}" for item in payload.get("warnings", []))
        + "\n",
    )
    return {
        "proposal": str(output_dir / "threshold_proposal.json"),
        "summary": str(output_dir / "threshold_proposal.md"),
    }
