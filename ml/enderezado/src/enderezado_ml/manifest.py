"""Contrato fail-closed del dataset ENDEREZADO basado en carpetas."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .errors import ManifestError
from .io.validate import inspect_image

LAYOUT_VERSION = "enderezado-layout-v3"
TRAIN_ROOT_RELATIVE = "good/train"
TEST_ROOT_RELATIVE = "good/test"
DEFECT_ROOT_RELATIVE = "defectos_PC08"
TEST_NORMAL_GROUP = "good"

ROLE_TRAIN_NORMAL = "train_normal"
ROLE_TEST_FINAL = "test_final"
ROLE_DEFECT_CALIBRATION = "defect_calibration"

LABEL_NORMAL = "normal"
LABEL_DEFECT = "defect"
LABEL_UNLABELED = "unlabeled"

DEFECT_CLASSES = (
    "enconchado_real_m11-4",
    "golpes_reales_m11-4",
    "golpes_sinteticos",
    "ondulacion_real_terceros",
    "ondulacion_sintetica_otros",
)

OPENCV_DEFECT_CLASSES = frozenset(
    {
        "enconchado_real_m11-4",
        "ondulacion_real_terceros",
        "ondulacion_sintetica_otros",
    }
)
PATCHCORE_CANDIDATE_DEFECT_CLASSES = frozenset(
    {
        "golpes_reales_m11-4",
        "golpes_sinteticos",
    }
)
DEFECT_METHODS = {
    "enconchado_real_m11-4": "opencv_profile",
    "golpes_reales_m11-4": "patchcore_candidate_unconfirmed",
    "golpes_sinteticos": "patchcore_candidate_unconfirmed",
    "ondulacion_real_terceros": "opencv_profile",
    "ondulacion_sintetica_otros": "opencv_profile",
}

IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".mpo", ".png"})


@dataclass(frozen=True)
class ManifestRow:
    """Imagen validada y su rol dentro del dataset."""

    image_id: str
    image_path: str
    sha256: str
    file_size: int
    format: str
    width: int
    height: int
    n_frames: int
    role: str
    label: str
    defect_class: str | None
    test_group: str | None
    method: str | None


@dataclass(frozen=True)
class Manifest:
    """Manifiesto derivado del layout actual y resumen de solo lectura."""

    dataset_root: Path
    rows: tuple[ManifestRow, ...]
    summary: dict[str, object]
    canonical_sha256: str
    warnings: tuple[str, ...]
    duplicate_groups: tuple[dict[str, object], ...]
    layout_version: str = LAYOUT_VERSION

    def rows_for_role(self, role: str) -> tuple[ManifestRow, ...]:
        return tuple(row for row in self.rows if row.role == role)


def _require_directory(path: Path, label: str, errors: list[str]) -> bool:
    if not path.is_dir():
        errors.append(f"falta el directorio {label}: {path}")
        return False
    return True


def _validate_children(
    path: Path,
    expected: frozenset[str],
    label: str,
    errors: list[str],
) -> None:
    if not path.is_dir():
        return
    names = {entry.name for entry in path.iterdir()}
    for name in sorted(expected - names):
        errors.append(f"{label}: falta la entrada obligatoria {name!r}")
    for name in sorted(names - expected):
        kind = "carpeta" if (path / name).is_dir() else "archivo"
        errors.append(f"{label}: {kind} inesperada {name!r}")


def _validate_root(root: Path, errors: list[str]) -> None:
    allowed_directories = {"__pycache__", DEFECT_ROOT_RELATIVE, "good"}
    for entry in sorted(root.iterdir(), key=lambda item: item.name):
        if entry.is_dir() and entry.name not in allowed_directories:
            errors.append(
                f"dataset_root: carpeta inesperada {entry.name!r}; "
                "no mezclar datasets de otros procesos"
            )


def _collect_image_files(
    directory: Path,
    label: str,
    *,
    recursive: bool,
    errors: list[str],
) -> list[Path]:
    if not directory.is_dir():
        errors.append(f"falta el directorio {label}: {directory}")
        return []
    iterator = directory.rglob("*") if recursive else directory.iterdir()
    files: list[Path] = []
    for entry in sorted(iterator, key=lambda item: item.as_posix()):
        if entry.is_dir():
            continue
        if not entry.is_file():
            errors.append(f"{label}: entrada no regular {entry.name!r}")
        elif entry.suffix.lower() not in IMAGE_EXTENSIONS:
            errors.append(
                f"{label}: extensión no permitida {entry.name!r}; "
                f"usar {', '.join(sorted(IMAGE_EXTENSIONS))}"
            )
        else:
            files.append(entry)
    if not files:
        errors.append(f"{label}: no contiene imágenes")
    return files


def _test_group(test_root: Path, path: Path) -> str:
    relative = path.relative_to(test_root)
    if len(relative.parts) <= 1:
        return "(root)"
    return relative.parts[0]


def _validate_layout(
    root: Path,
    *,
    max_images: int | None,
    errors: list[str],
) -> tuple[list[Path], list[tuple[str, Path]], dict[str, list[Path]]]:
    _validate_root(root, errors)

    train_files: list[Path] = []
    test_files: list[tuple[str, Path]] = []
    defect_files: dict[str, list[Path]] = {
        defect_class: [] for defect_class in DEFECT_CLASSES
    }

    good_root = root / "good"
    if _require_directory(good_root, "good", errors):
        _validate_children(good_root, frozenset({"train", "test"}), "good", errors)
        train_root = good_root / "train"
        if _require_directory(train_root, TRAIN_ROOT_RELATIVE, errors):
            train_files = _collect_image_files(
                train_root,
                TRAIN_ROOT_RELATIVE,
                recursive=True,
                errors=errors,
            )
            if max_images is not None:
                train_files = train_files[:max_images]
        test_root = good_root / "test"
        if _require_directory(test_root, TEST_ROOT_RELATIVE, errors):
            raw_test_files = _collect_image_files(
                test_root,
                TEST_ROOT_RELATIVE,
                recursive=True,
                errors=errors,
            )
            grouped: dict[str, list[Path]] = defaultdict(list)
            for path in raw_test_files:
                grouped[_test_group(test_root, path)].append(path)
            if max_images is not None:
                grouped = {
                    group: paths[:max_images]
                    for group, paths in grouped.items()
                }
            for group in sorted(grouped):
                test_files.extend((group, path) for path in grouped[group])

    defect_root = root / DEFECT_ROOT_RELATIVE
    if _require_directory(defect_root, DEFECT_ROOT_RELATIVE, errors):
        defect_children = {entry.name for entry in defect_root.iterdir()}
        if defect_children == PATCHCORE_CANDIDATE_DEFECT_CLASSES:
            expected_defects = PATCHCORE_CANDIDATE_DEFECT_CLASSES
            active_defect_classes = tuple(sorted(PATCHCORE_CANDIDATE_DEFECT_CLASSES))
        else:
            expected_defects = frozenset(DEFECT_CLASSES)
            active_defect_classes = DEFECT_CLASSES
        _validate_children(
            defect_root,
            expected_defects,
            DEFECT_ROOT_RELATIVE,
            errors,
        )
        for defect_class in active_defect_classes:
            relative = f"{DEFECT_ROOT_RELATIVE}/{defect_class}"
            files = _collect_image_files(
                defect_root / defect_class,
                relative,
                recursive=True,
                errors=errors,
            )
            if max_images is not None:
                files = files[:max_images]
            defect_files[defect_class] = files

    return train_files, test_files, defect_files


def _base_warnings(present_classes: list[str]) -> list[str]:
    warnings = [
        "No hay piece_id ni metadato equivalente; no se puede verificar fuga por pieza.",
        (
            "Todo good/test es prueba final: no debe usarse para entrenar ni "
            "para calibrar el umbral."
        ),
    ]
    present = set(present_classes)
    for defect_class in sorted(OPENCV_DEFECT_CLASSES & present):
        warnings.append(
            f"{defect_class}: reservada al método OpenCV/perfil; "
            "no es una clase calibrable/evaluable por PatchCore."
        )
    for defect_class in sorted(PATCHCORE_CANDIDATE_DEFECT_CLASSES & present):
        warnings.append(
            f"{defect_class}: candidata PatchCore sin confirmación explícita; "
            "requiere seleccionarla manualmente para calibración descriptiva."
        )
    return warnings


def _duplicate_groups(
    rows: list[ManifestRow],
    errors: list[str],
) -> tuple[dict[str, object], ...]:
    by_sha: dict[str, list[ManifestRow]] = defaultdict(list)
    for row in rows:
        by_sha[row.sha256].append(row)

    groups: list[dict[str, object]] = []
    for sha256, items in sorted(by_sha.items()):
        if len(items) < 2:
            continue
        roles = sorted({item.role for item in items})
        group = {
            "sha256": sha256,
            "roles": roles,
            "paths": sorted(item.image_path for item in items),
        }
        groups.append(group)
        if ROLE_TRAIN_NORMAL in roles and len(roles) > 1:
            errors.append(
                "duplicado exacto entre good/train y otro conjunto: "
                + ", ".join(str(path) for path in group["paths"])
            )
    return tuple(groups)


def _duplicate_counts(
    duplicate_groups: tuple[dict[str, object], ...],
) -> dict[str, int]:
    counts = {
        "total_groups": len(duplicate_groups),
        "train_overlaps": 0,
        "validation_test_overlaps": 0,
        "test_internal": 0,
        "calibration_internal": 0,
    }
    for group in duplicate_groups:
        roles = set(group["roles"])
        if ROLE_TRAIN_NORMAL in roles and len(roles) > 1:
            counts["train_overlaps"] += 1
        if ROLE_DEFECT_CALIBRATION in roles and ROLE_TEST_FINAL in roles:
            counts["validation_test_overlaps"] += 1
        if roles == {ROLE_TEST_FINAL}:
            counts["test_internal"] += 1
        if roles == {ROLE_DEFECT_CALIBRATION}:
            counts["calibration_internal"] += 1
    return counts


def _duplicate_warnings(
    duplicate_counts: dict[str, int],
) -> list[str]:
    warnings: list[str] = []
    if duplicate_counts["validation_test_overlaps"]:
        warnings.append(
            "Hay "
            f"{duplicate_counts['validation_test_overlaps']} grupos de imágenes "
            "idénticas entre defectos_PC08 y good/test; se excluirán de la "
            "calibración para no reutilizar la prueba final."
        )
    if duplicate_counts["test_internal"]:
        warnings.append(
            "Hay "
            f"{duplicate_counts['test_internal']} grupos de imágenes idénticas "
            "dentro de good/test."
        )
    if duplicate_counts["calibration_internal"]:
        warnings.append(
            "Hay "
            f"{duplicate_counts['calibration_internal']} grupos de imágenes "
            "idénticas dentro de defectos_PC08."
        )
    return warnings


def build_manifest(
    dataset_root: Path,
    *,
    max_images: int | None = None,
) -> Manifest:
    """Valida el layout y construye un manifiesto derivado, sin etiquetas inventadas."""

    root = Path(dataset_root).resolve()
    if not root.is_dir():
        raise ManifestError([f"dataset_root no es un directorio: {root}"])
    if max_images is not None and (
        isinstance(max_images, bool)
        or not isinstance(max_images, int)
        or max_images <= 0
    ):
        raise ManifestError(["max_images debe ser un entero positivo"])

    errors: list[str] = []
    train_files, test_files, defect_files = _validate_layout(
        root,
        max_images=max_images,
        errors=errors,
    )
    if errors:
        raise ManifestError(errors)

    rows: list[ManifestRow] = []

    def add_file(
        path: Path,
        *,
        role: str,
        label: str,
        defect_class: str | None,
        test_group: str | None,
        method: str | None,
    ) -> None:
        image_path = path.relative_to(root).as_posix()
        info = inspect_image(path)
        if not info.readable:
            errors.append(f"{image_path}: {info.error or 'imagen ilegible'}")
            return
        rows.append(
            ManifestRow(
                image_id=image_path,
                image_path=image_path,
                sha256=info.sha256,
                file_size=info.file_size,
                format=str(info.format or ""),
                width=int(info.width or 0),
                height=int(info.height or 0),
                n_frames=int(info.n_frames or 1),
                role=role,
                label=label,
                defect_class=defect_class,
                test_group=test_group,
                method=method,
            )
        )

    for path in train_files:
        add_file(
            path,
            role=ROLE_TRAIN_NORMAL,
            label=LABEL_NORMAL,
            defect_class=None,
            test_group=None,
            method=None,
        )

    for group, path in test_files:
        add_file(
            path,
            role=ROLE_TEST_FINAL,
            label=(LABEL_NORMAL if group == TEST_NORMAL_GROUP else LABEL_UNLABELED),
            defect_class=None,
            test_group=group,
            method=None,
        )

    for defect_class in DEFECT_CLASSES:
        for path in defect_files[defect_class]:
            add_file(
                path,
                role=ROLE_DEFECT_CALIBRATION,
                label=LABEL_DEFECT,
                defect_class=defect_class,
                test_group=None,
                method=DEFECT_METHODS[defect_class],
            )

    if errors:
        raise ManifestError(errors)

    duplicate_groups = _duplicate_groups(rows, errors)
    if errors:
        raise ManifestError(errors)
    duplicate_counts = _duplicate_counts(duplicate_groups)

    by_role = Counter(row.role for row in rows)
    by_label = Counter(row.label for row in rows)
    by_format = Counter(row.format for row in rows)
    by_defect_class = Counter(
        row.defect_class for row in rows if row.defect_class is not None
    )
    by_test_group = Counter(
        row.test_group for row in rows if row.test_group is not None
    )
    present_classes = [
        defect_class
        for defect_class in DEFECT_CLASSES
        if by_defect_class.get(defect_class, 0) > 0
    ]
    summary: dict[str, object] = {
        "total": len(rows),
        "unique_sha256": len({row.sha256 for row in rows}),
        "by_role": dict(sorted(by_role.items())),
        "by_label": dict(sorted(by_label.items())),
        "by_format": dict(sorted(by_format.items())),
        "by_defect_class": dict(sorted(by_defect_class.items())),
        "by_test_group": dict(sorted(by_test_group.items())),
        "defect_classes": present_classes,
        "defect_methods": {
            defect_class: DEFECT_METHODS[defect_class]
            for defect_class in present_classes
        },
        "test_groups": sorted(by_test_group),
        "train_normal": by_role.get(ROLE_TRAIN_NORMAL, 0),
        "test_final": by_role.get(ROLE_TEST_FINAL, 0),
        "defect_calibration": by_role.get(ROLE_DEFECT_CALIBRATION, 0),
        "duplicate_counts": duplicate_counts,
        "max_images_per_group": max_images,
    }

    canonical_rows = [
        {
            "defect_class": row.defect_class,
            "image_id": row.image_id,
            "label": row.label,
            "method": row.method,
            "role": row.role,
            "sha256": row.sha256,
            "test_group": row.test_group,
        }
        for row in rows
    ]
    canonical_payload = {
        "layout_version": LAYOUT_VERSION,
        "rows": canonical_rows,
    }
    canonical_sha256 = hashlib.sha256(
        json.dumps(
            canonical_payload,
            ensure_ascii=True,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    warnings = _base_warnings(present_classes)
    warnings.extend(_duplicate_warnings(duplicate_counts))

    return Manifest(
        dataset_root=root,
        rows=tuple(rows),
        summary=summary,
        canonical_sha256=canonical_sha256,
        warnings=tuple(warnings),
        duplicate_groups=duplicate_groups,
    )


def load_manifest(
    dataset_root: Path,
    *,
    max_images: int | None = None,
) -> Manifest:
    """Alias público para construir el manifiesto desde el layout."""

    return build_manifest(dataset_root, max_images=max_images)
