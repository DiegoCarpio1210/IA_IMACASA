"""Métricas binarias descriptivas sobrescores con etiqueta humana confirmada."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .errors import MetricsError
from .reporting import (
    EVIDENCE_REAL,
    canonical_sha256,
    envelope,
    write_csv,
    write_json,
)

METRICS_TOOL_VERSION = "enderezado-metrics-v0.1.0"
SCORE_FIELDS = (
    "image_id",
    "relative_path",
    "review_label",
    "label",
    "defect_type",
    "piece_id",
    "score",
    "artifact",
    "sha256",
)


def _normalize_label(value: Any) -> str | None:
    text = str(value or "").strip().lower()
    if text in {"defectuosa", "defect", "defecto"}:
        return "defect"
    if text in {"normal", "good"}:
        return "normal"
    return None


def evaluate_labeled_scores(
    records: Sequence[Mapping[str, Any]],
    *,
    thresholds: Sequence[float] | None = None,
    target_tpr: float = 0.95,
    max_fpr: float = 0.05,
    bootstrap_samples: int = 0,
    seed: int = 0,
) -> dict[str, Any]:
    """Calcula métricas descriptivas; no declara umbral industrial ni aprobación."""

    if not 0 < target_tpr <= 1:
        raise MetricsError("target_tpr debe estar en (0, 1]")
    if not 0 <= max_fpr <= 1:
        raise MetricsError("max_fpr debe estar en [0, 1]")
    if bootstrap_samples < 0:
        raise MetricsError("bootstrap_samples no puede ser negativo")

    cleaned: list[dict[str, Any]] = []
    rejected: list[str] = []
    for index, record in enumerate(records, start=1):
        label = _normalize_label(record.get("label", record.get("review_label")))
        try:
            score = float(record["score"])
        except (KeyError, TypeError, ValueError):
            rejected.append(f"fila {index}: score no numérico")
            continue
        if not np.isfinite(score):
            rejected.append(f"fila {index}: score no finito")
            continue
        if label is None:
            rejected.append(f"fila {index}: etiqueta no confirmada")
            continue
        cleaned.append({**dict(record), "label": label, "score": score})

    labels = np.array([1 if row["label"] == "defect" else 0 for row in cleaned], dtype=np.int8)
    scores = np.array([row["score"] for row in cleaned], dtype=np.float64)
    positive = int(labels.sum())
    negative = int(labels.size - positive)
    by_label = dict(sorted(Counter(row["label"] for row in cleaned).items()))

    payload: dict[str, Any] = {
        "tool_version": METRICS_TOOL_VERSION,
        "status": "ok" if positive and negative else "blocked",
        "blocked_reason": (
            None
            if positive and negative
            else "Se requieren imágenes normales y defectuosas revisadas por una persona."
        ),
        "count": int(labels.size),
        "by_label": by_label,
        "rejected_records": rejected,
        "roc_auc": None,
        "average_precision": None,
        "target_tpr": target_tpr,
        "max_fpr": max_fpr,
        "threshold_metrics": [],
        "candidates": {},
        "bootstrap": {},
        "production_ready": False,
        "note": (
            "Métricas descriptivas calculadas solo con etiquetas humanas confirmadas. "
            "No constituyen validación industrial ni autorizan producción."
        ),
    }
    if payload["status"] == "blocked":
        return payload

    payload["roc_auc"] = roc_auc(labels, scores)
    payload["average_precision"] = average_precision(labels, scores)

    requested = list(thresholds) if thresholds else []
    if not requested:
        requested = [float(value) for value in np.unique(scores)]
        requested.extend(
            [float(np.min(scores) - 1e-12), float(np.max(scores) + 1e-12)]
        )
    unique_thresholds = sorted(set(float(value) for value in requested))
    payload["threshold_metrics"] = [
        confusion_metrics(labels, scores, threshold)
        for threshold in unique_thresholds
    ]

    youden_candidates = [
        row for row in payload["threshold_metrics"] if row["youden_j"] is not None
    ]
    if youden_candidates:
        best = max(
            youden_candidates,
            key=lambda row: (row["youden_j"], row["threshold"], -row["fpr"]),
        )
        payload["candidates"]["youden_j"] = {
            "threshold": best["threshold"],
            "youden_j": best["youden_j"],
            "metrics": best,
        }

    tpr_candidates = [
        row
        for row in payload["threshold_metrics"]
        if row["tpr"] is not None and row["tpr"] >= target_tpr
    ]
    if tpr_candidates:
        best_tpr = min(
            tpr_candidates,
            key=lambda row: (row["fpr"], -row["threshold"]),
        )
        payload["candidates"]["fpr_at_tpr"] = {
            "threshold": best_tpr["threshold"],
            "target_tpr": target_tpr,
            "max_fpr": max_fpr,
            "meets_max_fpr": best_tpr["fpr"] <= max_fpr,
            "metrics": best_tpr,
        }
    else:
        payload["candidates"]["fpr_at_tpr"] = {
            "threshold": None,
            "target_tpr": target_tpr,
            "max_fpr": max_fpr,
            "meets_max_fpr": False,
            "reason": "Ningún umbral alcanza el TPR objetivo.",
        }

    if bootstrap_samples:
        payload["bootstrap"] = bootstrap_intervals(
            labels,
            scores,
            samples=bootstrap_samples,
            seed=seed,
        )

    payload["data_sha256"] = canonical_sha256(
        {
            "records": [
                {"label": row["label"], "score": row["score"]} for row in cleaned
            ],
            "thresholds": unique_thresholds,
        }
    )
    return payload


def roc_auc(labels: Sequence[int], scores: Sequence[float]) -> float | None:
    y = np.asarray(labels, dtype=np.int8)
    s = np.asarray(scores, dtype=np.float64)
    positive = int(y.sum())
    negative = int(y.size - positive)
    if not positive or not negative:
        return None
    order = np.argsort(s, kind="mergesort")
    ordered_scores = s[order]
    ordered_labels = y[order]
    ranks = np.empty(ordered_scores.size, dtype=np.float64)
    start = 0
    while start < ordered_scores.size:
        stop = start + 1
        while stop < ordered_scores.size and ordered_scores[stop] == ordered_scores[start]:
            stop += 1
        ranks[start:stop] = (start + 1 + stop) / 2.0
        start = stop
    positive_rank_sum = float(ranks[ordered_labels == 1].sum())
    return float(
        (positive_rank_sum - positive * (positive + 1) / 2.0)
        / (positive * negative)
    )


def average_precision(labels: Sequence[int], scores: Sequence[float]) -> float | None:
    y = np.asarray(labels, dtype=np.int8)
    s = np.asarray(scores, dtype=np.float64)
    positive = int(y.sum())
    if not positive:
        return None
    order = np.argsort(-s, kind="mergesort")
    ordered_labels = y[order]
    true_positive = np.cumsum(ordered_labels)
    rank = np.arange(1, ordered_labels.size + 1, dtype=np.float64)
    precision = true_positive / rank
    recall = true_positive / positive
    previous_recall = np.concatenate(([0.0], recall[:-1]))
    return float(np.sum((recall - previous_recall) * precision))


def confusion_metrics(
    labels: Sequence[int],
    scores: Sequence[float],
    threshold: float,
) -> dict[str, Any]:
    y = np.asarray(labels, dtype=np.int8)
    s = np.asarray(scores, dtype=np.float64)
    predicted = (s >= float(threshold)).astype(np.int8)
    true_positive = int(np.sum((y == 1) & (predicted == 1)))
    false_positive = int(np.sum((y == 0) & (predicted == 1)))
    true_negative = int(np.sum((y == 0) & (predicted == 0)))
    false_negative = int(np.sum((y == 1) & (predicted == 0)))
    tpr = true_positive / (true_positive + false_negative) if true_positive + false_negative else None
    fpr = false_positive / (false_positive + true_negative) if false_positive + true_negative else None
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else None
    specificity = true_negative / (true_negative + false_positive) if true_negative + false_positive else None
    f1 = (
        2 * precision * tpr / (precision + tpr)
        if precision is not None and tpr is not None and precision + tpr
        else None
    )
    youden = tpr - fpr if tpr is not None and fpr is not None else None
    return {
        "threshold": float(threshold),
        "tp": true_positive,
        "fp": false_positive,
        "tn": true_negative,
        "fn": false_negative,
        "tpr": tpr,
        "fpr": fpr,
        "precision": precision,
        "specificity": specificity,
        "f1": f1,
        "youden_j": youden,
        "balanced_accuracy": (tpr + specificity) / 2 if tpr is not None and specificity is not None else None,
    }


def bootstrap_intervals(
    labels: Sequence[int],
    scores: Sequence[float],
    *,
    samples: int,
    seed: int = 0,
) -> dict[str, Any]:
    y = np.asarray(labels, dtype=np.int8)
    s = np.asarray(scores, dtype=np.float64)
    if samples <= 0 or y.size < 2:
        return {}
    rng = np.random.default_rng(seed)
    roc_values: list[float] = []
    ap_values: list[float] = []
    for _ in range(samples):
        indices = rng.integers(0, y.size, size=y.size)
        sample_labels = y[indices]
        sample_scores = s[indices]
        if len(np.unique(sample_labels)) < 2:
            continue
        roc_value = roc_auc(sample_labels, sample_scores)
        ap_value = average_precision(sample_labels, sample_scores)
        if roc_value is not None:
            roc_values.append(roc_value)
        if ap_value is not None:
            ap_values.append(ap_value)
    return {
        "samples": samples,
        "valid_samples": len(roc_values),
        "seed": seed,
        "roc_auc_ci95": _percentiles(roc_values),
        "average_precision_ci95": _percentiles(ap_values),
    }


def _percentiles(values: Sequence[float]) -> dict[str, float | None]:
    if not values:
        return {"low": None, "median": None, "high": None}
    array = np.asarray(values, dtype=np.float64)
    low, median, high = np.percentile(array, [2.5, 50, 97.5])
    return {
        "low": float(low),
        "median": float(median),
        "high": float(high),
    }


def write_metrics_report(
    payload: Mapping[str, Any],
    output_dir: Path,
    *,
    evidence: str = EVIDENCE_REAL,
    source: str | None = None,
) -> dict[str, str]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        output_dir / "metrics.json",
        envelope("binary_metrics", payload, evidence=evidence, source=source),
    )
    write_csv(
        output_dir / "threshold_metrics.csv",
        (
            "threshold",
            "tp",
            "fp",
            "tn",
            "fn",
            "tpr",
            "fpr",
            "precision",
            "specificity",
            "f1",
            "youden_j",
        ),
        payload.get("threshold_metrics", []),
    )
    return {
        "metrics": str(output_dir / "metrics.json"),
        "threshold_metrics": str(output_dir / "threshold_metrics.csv"),
    }
