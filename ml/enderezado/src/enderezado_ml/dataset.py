"""Carga del dataset ENDEREZADO a partir del layout validado por carpetas."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .errors import DatasetError
from .io.mpo import load_frame0
from .manifest import (
    LABEL_NORMAL,
    ROLE_DEFECT_CALIBRATION,
    ROLE_TEST_FINAL,
    ROLE_TRAIN_NORMAL,
    Manifest,
    ManifestRow,
    build_manifest,
)
from .patchcore import NormalImage

DATASET_LOADER_VERSION = "enderezado-layout-dataset-v3"


@dataclass(frozen=True)
class EnderezadoDataset:
    """Vista validada del dataset y su procedencia para artefactos."""

    manifest: Manifest
    max_images: int | None = None

    @property
    def dataset_root(self) -> Path:
        return self.manifest.dataset_root

    @property
    def train_rows(self) -> tuple[ManifestRow, ...]:
        return self.manifest.rows_for_role(ROLE_TRAIN_NORMAL)

    @property
    def test_rows(self) -> tuple[ManifestRow, ...]:
        return self.manifest.rows_for_role(ROLE_TEST_FINAL)

    @property
    def defect_rows(self) -> tuple[ManifestRow, ...]:
        return self.manifest.rows_for_role(ROLE_DEFECT_CALIBRATION)

    @property
    def train_image_count(self) -> int:
        return len(self.train_rows)

    @property
    def test_image_count(self) -> int:
        return len(self.test_rows)

    @property
    def defect_image_count(self) -> int:
        return len(self.defect_rows)

    @property
    def test_groups(self) -> tuple[str, ...]:
        groups = self.manifest.summary.get("test_groups", [])
        if not isinstance(groups, list):
            return ()
        return tuple(str(item) for item in groups)

    @property
    def defect_classes(self) -> tuple[str, ...]:
        summary_classes = self.manifest.summary.get("defect_classes", [])
        if not isinstance(summary_classes, list):
            return ()
        return tuple(str(item) for item in summary_classes)

    @property
    def defect_methods(self) -> dict[str, str]:
        methods = self.manifest.summary.get("defect_methods", {})
        if not isinstance(methods, dict):
            return {}
        return {str(key): str(value) for key, value in methods.items()}

    @property
    def test_sha256(self) -> frozenset[str]:
        """Hashes reservados por la prueba final; no reutilizables en calibración."""

        return frozenset(row.sha256 for row in self.test_rows)

    @property
    def provenance(self) -> dict[str, object]:
        """Metadatos suficientes para auditar el origen del entrenamiento."""

        return {
            "loader_version": DATASET_LOADER_VERSION,
            "dataset_root": str(self.dataset_root),
            "layout_version": self.manifest.layout_version,
            "manifest_sha256": self.manifest.canonical_sha256,
            "selected_split": "train",
            "selected_label": LABEL_NORMAL,
            "selected_role": ROLE_TRAIN_NORMAL,
            "selected_images": self.train_image_count,
            "test_final_images": self.test_image_count,
            "test_groups": list(self.test_groups),
            "defect_calibration_images": self.defect_image_count,
            "defect_classes": list(self.defect_classes),
            "defect_methods": self.defect_methods,
            "frame_index": 0,
            "normal_only": True,
            "max_images_per_group": self.max_images,
            "manifest_summary": self.manifest.summary,
            "warnings": list(self.manifest.warnings),
        }

    def rows_for_test_group(self, group: str) -> tuple[ManifestRow, ...]:
        return tuple(row for row in self.test_rows if row.test_group == group)

    def iter_train_normal_images(self) -> Iterator[NormalImage]:
        """Carga frame 0 de todas las imágenes normales bajo ``good/train``."""

        for row in self.train_rows:
            yield NormalImage(
                image_id=row.image_id,
                image=self.load_row_image(row),
                sha256=row.sha256,
                source_path=row.image_path,
            )

    def iter_test_images(
        self,
        test_groups: Sequence[str] | None = None,
    ) -> Iterator[tuple[ManifestRow, Image.Image]]:
        """Carga frame 0 de la prueba final, opcionalmente filtrada por grupo."""

        requested = self.select_test_groups(test_groups)
        for row in self.test_rows:
            if row.test_group in requested:
                yield row, self.load_row_image(row)

    def iter_defect_images(
        self,
        defect_classes: Sequence[str] | None = None,
        *,
        exclude_sha256: frozenset[str] | None = None,
    ) -> Iterator[tuple[ManifestRow, Image.Image]]:
        """Carga defectos de calibración, sin usarlos para entrenar."""

        requested = self._select_defect_classes(defect_classes)
        excluded = exclude_sha256 or frozenset()
        for row in self.defect_rows:
            if row.defect_class not in requested:
                continue
            if row.sha256 in excluded:
                continue
            yield row, self.load_row_image(row)

    def validate_images(self) -> None:
        """Fuerza la lectura completa y la carga del frame 0 de todo el dataset."""

        for row in self.manifest.rows:
            self.load_row_image(row)

    def load_row_image(self, row: ManifestRow) -> Image.Image:
        path = self._resolve_image_path(row)
        return load_frame0(path)

    def select_test_groups(
        self,
        test_groups: Sequence[str] | None,
    ) -> frozenset[str]:
        available = frozenset(self.test_groups)
        if test_groups is None:
            return available
        if isinstance(test_groups, (str, bytes)):
            raise DatasetError("test_groups debe ser una secuencia de grupos")
        requested = frozenset(str(item) for item in test_groups)
        unknown = sorted(requested - available)
        if unknown:
            raise DatasetError(
                "grupos de good/test desconocidos: " + ", ".join(unknown)
            )
        return requested

    def _select_defect_classes(
        self,
        defect_classes: Sequence[str] | None,
    ) -> frozenset[str]:
        available = frozenset(self.defect_classes)
        if defect_classes is None:
            return available
        if isinstance(defect_classes, (str, bytes)):
            raise DatasetError("defect_classes debe ser una secuencia de clases")
        requested = frozenset(str(item) for item in defect_classes)
        unknown = sorted(requested - available)
        if unknown:
            raise DatasetError(
                "clases de defecto desconocidas: " + ", ".join(unknown)
            )
        return requested

    def _resolve_image_path(self, row: ManifestRow) -> Path:
        candidate = (self.dataset_root / row.image_path).resolve()
        try:
            candidate.relative_to(self.dataset_root)
        except ValueError as exc:
            raise DatasetError(
                f"{row.image_id}: image_path escapa de dataset_root"
            ) from exc
        if not candidate.is_file():
            raise DatasetError(
                f"{row.image_id}: no existe el archivo {row.image_path!r}"
            )
        return candidate


def load_dataset(
    dataset_root: Path,
    *,
    max_images: int | None = None,
) -> EnderezadoDataset:
    """Valida el layout y exige al menos una imagen normal de entrenamiento."""

    manifest = build_manifest(dataset_root, max_images=max_images)
    dataset = EnderezadoDataset(manifest=manifest, max_images=max_images)
    if not dataset.train_rows:
        raise DatasetError(
            "good/train no contiene imágenes normales para entrenar"
        )
    return dataset
