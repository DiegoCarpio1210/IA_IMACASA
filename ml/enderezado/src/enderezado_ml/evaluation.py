"""Calibración descriptiva y evaluación final de scores PatchCore, sin umbral."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

import numpy as np

from .dataset import EnderezadoDataset
from .errors import DatasetError
from .manifest import (
    OPENCV_DEFECT_CLASSES,
    PATCHCORE_CANDIDATE_DEFECT_CLASSES,
    TEST_NORMAL_GROUP,
)
from .patchcore import PatchCoreModel


def _score_summary(scores: Sequence[float]) -> dict[str, object]:
    values = np.asarray(scores, dtype=np.float64)
    if values.size == 0:
        return {
            "count": 0,
            "min": None,
            "mean": None,
            "p50": None,
            "p95": None,
            "max": None,
        }
    return {
        "count": int(values.size),
        "min": float(np.min(values)),
        "mean": float(np.mean(values)),
        "p50": float(np.percentile(values, 50)),
        "p95": float(np.percentile(values, 95)),
        "max": float(np.max(values)),
    }


def _requested_defect_classes(
    dataset: EnderezadoDataset,
    defect_classes: Sequence[str],
) -> tuple[str, ...]:
    if isinstance(defect_classes, (str, bytes)):
        raise DatasetError("defect_classes debe ser una secuencia de clases")
    requested = tuple(dict.fromkeys(str(item) for item in defect_classes))
    available = set(dataset.defect_classes)
    unknown = sorted(set(requested) - available)
    if unknown:
        raise DatasetError("clases de defecto desconocidas: " + ", ".join(unknown))
    opencv_classes = sorted(set(requested) & OPENCV_DEFECT_CLASSES)
    if opencv_classes:
        raise DatasetError(
            "clases reservadas a OpenCV/perfil, no calibrables/evaluables por "
            "PatchCore: "
            + ", ".join(opencv_classes)
        )
    unsupported = sorted(set(requested) - PATCHCORE_CANDIDATE_DEFECT_CLASSES)
    if unsupported:
        raise DatasetError(
            "clases sin método PatchCore confirmado: " + ", ".join(unsupported)
        )
    return requested


def calibrate_patchcore(
    model: PatchCoreModel,
    dataset: EnderezadoDataset,
    *,
    defect_classes: Sequence[str] = (),
) -> dict[str, object]:
    """Resume defectos de calibración sin reutilizar imágenes de good/test.

    No calcula umbrales ni métricas binarias. Cualquier imagen de
    ``defectos_PC08`` cuyo SHA-256 también exista en ``good/test`` se excluye
    para no calibrar con la misma imagen que luego se reporta como prueba final.
    """

    requested = _requested_defect_classes(dataset, defect_classes)
    test_sha256 = dataset.test_sha256
    scores: dict[str, list[float]] = defaultdict(list)
    excluded_images: dict[str, list[str]] = defaultdict(list)

    for row in dataset.defect_rows:
        defect_class = row.defect_class
        if defect_class not in requested:
            continue
        if row.sha256 in test_sha256:
            excluded_images[defect_class].append(row.image_path)
            continue
        image = dataset.load_row_image(row)
        scores[defect_class].append(
            model.predict(image, image_id=row.image_id).anomaly_score
        )

    classes_payload: dict[str, object] = {}
    total_usable = 0
    for defect_class in requested:
        class_rows = [
            row for row in dataset.defect_rows if row.defect_class == defect_class
        ]
        excluded = sorted(excluded_images.get(defect_class, []))
        class_scores = scores.get(defect_class, [])
        total_usable += len(class_scores)
        classes_payload[defect_class] = {
            "available_count": len(class_rows),
            "excluded_test_overlap_count": len(excluded),
            "excluded_test_overlap_images": excluded,
            "usable_count": len(class_scores),
            "score_summary": _score_summary(class_scores),
            "method": dataset.defect_methods.get(defect_class),
        }

    if not requested:
        status = "blocked"
        blocked_reason = (
            "No se seleccionó ninguna clase candidata PatchCore para calibrar."
        )
    elif total_usable == 0:
        status = "blocked"
        blocked_reason = (
            "Todas las imágenes de las clases seleccionadas coinciden por "
            "SHA-256 con good/test y no pueden reutilizarse para calibrar."
        )
    else:
        status = "ok"
        blocked_reason = None

    payload: dict[str, object] = {
        "status": status,
        "blocked_reason": blocked_reason,
        "defect_classes": list(requested),
        "classes": classes_payload,
        "excluded_defect_classes": sorted(
            set(dataset.defect_classes) - set(requested)
        ),
        "dataset_manifest_sha256": dataset.manifest.canonical_sha256,
        "duplicate_counts": dataset.manifest.summary.get("duplicate_counts"),
        "note": (
            "Distribuciones descriptivas de calibración; no hay umbral "
            "calibrado ni decisión OK/DEFECTO. Las imágenes duplicadas en "
            "good/test se excluyeron por SHA-256."
        ),
    }
    return payload


def evaluate_patchcore(
    model: PatchCoreModel,
    dataset: EnderezadoDataset,
    *,
    test_groups: Sequence[str] | None = None,
) -> dict[str, object]:
    """Resume scores de la prueba final ``good/test`` por grupo.

    No calcula umbrales, métricas binarias ni emite OK/DEFECTO. Los grupos sin
    etiqueta explícita se reportan como no etiquetados para no inventar clases.
    """

    requested = dataset.select_test_groups(test_groups)
    scores: dict[str, list[float]] = defaultdict(list)
    for row, image in dataset.iter_test_images(test_groups):
        assert row.test_group is not None
        scores[row.test_group].append(
            model.predict(image, image_id=row.image_id).anomaly_score
        )

    groups_payload: dict[str, object] = {}
    for group in sorted(requested):
        group_scores = scores.get(group, [])
        groups_payload[group] = {
            "count": len(group_scores),
            "known_label": (
                "normal" if group == TEST_NORMAL_GROUP else None
            ),
            "score_summary": _score_summary(group_scores),
        }

    payload: dict[str, object] = {
        "status": "ok",
        "test_groups": groups_payload,
        "requested_test_groups": sorted(requested),
        "excluded_test_groups": sorted(set(dataset.test_groups) - requested),
        "dataset_manifest_sha256": dataset.manifest.canonical_sha256,
        "duplicate_counts": dataset.manifest.summary.get("duplicate_counts"),
        "note": (
            "Distribuciones descriptivas de anomaly_score sobre good/test; "
            "no hay umbral calibrado ni decisión OK/DEFECTO. Los grupos "
            "recuperados sin etiqueta explícita se reportan como no etiquetados."
        ),
    }
    return payload
