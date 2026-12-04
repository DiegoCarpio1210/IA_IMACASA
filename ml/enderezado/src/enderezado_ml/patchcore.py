"""Núcleo PatchCore: banco de parches, coreset y puntuación de anomalías."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

from . import __version__
from .backbones import FeatureExtractor, FeatureMap, describe_backbone
from .config import PatchCoreConfig, PreprocessConfig
from .errors import ArtifactError, PatchCoreError
from .preprocess import preprocess

ARTIFACT_FORMAT_VERSION = "1"
_SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass(frozen=True)
class NormalImage:
    """Imagen declarada explícitamente como normal por quien llama al entrenamiento."""

    image_id: str
    image: Image.Image
    sha256: str | None = None
    source_path: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.image_id, str) or not self.image_id.strip():
            raise ValueError("image_id no puede estar vacío")
        if not isinstance(self.image, Image.Image):
            raise TypeError("image debe ser una instancia de PIL.Image.Image")
        if self.sha256 is not None and not _SHA256_PATTERN.fullmatch(self.sha256):
            raise ValueError("sha256 debe tener 64 caracteres hexadecimales")
        if self.source_path is not None and (
            not isinstance(self.source_path, str) or not self.source_path.strip()
        ):
            raise ValueError("source_path debe ser una ruta no vacía")

    def source_sha256(self) -> str:
        if self.sha256 is not None:
            return self.sha256.lower()
        return hashlib.sha256(self.image.convert("RGB").tobytes()).hexdigest()


@dataclass(frozen=True, eq=False)
class InferenceResult:
    """Contrato de inferencia con puntuación y mapa de anomalía por parche."""

    anomaly_score: float
    anomaly_map: np.ndarray
    grid_size: tuple[int, int]
    image_size: tuple[int, int]
    image_id: str | None = None

    def __post_init__(self) -> None:
        score = float(self.anomaly_score)
        if not np.isfinite(score):
            raise ValueError("anomaly_score debe ser finito")
        anomaly_map = np.ascontiguousarray(self.anomaly_map, dtype=np.float32)
        if anomaly_map.ndim != 2:
            raise ValueError("anomaly_map debe ser una matriz 2D")
        if tuple(anomaly_map.shape) != tuple(self.grid_size):
            raise ValueError("anomaly_map no coincide con grid_size")
        if not np.isfinite(anomaly_map).all():
            raise ValueError("anomaly_map contiene valores no finitos")
        if self.image_size[0] <= 0 or self.image_size[1] <= 0:
            raise ValueError("image_size debe ser positivo")
        object.__setattr__(self, "anomaly_score", score)
        object.__setattr__(self, "anomaly_map", anomaly_map)

    def to_dict(self) -> dict[str, object]:
        """Representación JSON-serializable del contrato de inferencia."""

        return {
            "image_id": self.image_id,
            "anomaly_score": self.anomaly_score,
            "anomaly_map": self.anomaly_map.tolist(),
            "grid_size": list(self.grid_size),
            "image_size": list(self.image_size),
        }


class PatchCoreModel:
    """Modelo PatchCore mínimo con backbone inyectable y banco en memoria."""

    def __init__(
        self,
        backbone: FeatureExtractor,
        config: PatchCoreConfig | None = None,
    ):
        name = getattr(backbone, "name", None)
        if not isinstance(name, str) or not name.strip():
            raise PatchCoreError("el backbone debe exponer un name no vacío")
        if not callable(getattr(backbone, "extract", None)):
            raise PatchCoreError("el backbone debe implementar extract(image)")
        if config is not None and not isinstance(config, PatchCoreConfig):
            raise PatchCoreError("config debe ser PatchCoreConfig")

        self.backbone = backbone
        self.config = config or PatchCoreConfig()
        self._memory_bank: np.ndarray | None = None
        self._metadata: dict[str, object] | None = None
        self._expected_feature_dim: int | None = None

    @property
    def is_fitted(self) -> bool:
        return self._memory_bank is not None

    @property
    def memory_bank(self) -> np.ndarray:
        self._require_fitted()
        assert self._memory_bank is not None
        view = self._memory_bank.view()
        view.flags.writeable = False
        return view

    @property
    def metadata(self) -> dict[str, object]:
        self._require_fitted()
        assert self._metadata is not None
        return dict(self._metadata)

    def _require_fitted(self) -> None:
        if self._memory_bank is None:
            raise PatchCoreError("el modelo PatchCore no está entrenado")

    def _extract(self, image: Image.Image) -> FeatureMap:
        feature_map = self.backbone.extract(image)
        if not isinstance(feature_map, FeatureMap):
            raise PatchCoreError(
                "el backbone debe devolver una instancia de FeatureMap"
            )
        return feature_map

    def fit(
        self,
        normal_images: Iterable[NormalImage],
        *,
        dataset_provenance: Mapping[str, object] | None = None,
        total_images: int | None = None,
        progress_callback: Callable[[str, str], None] | None = None,
    ) -> "PatchCoreModel":
        """Construye el banco de parches a partir de imágenes normales explícitas.

        No lee archivos, no etiqueta imágenes y no calcula métricas de rendimiento.
        ``dataset_provenance`` se persiste como metadatos trazables cuando el
        llamador lo proporciona.
        """

        def notify(stage: str, message: str) -> None:
            if progress_callback is not None:
                progress_callback(stage, message)

        provenance: dict[str, object] | None = None
        if dataset_provenance is not None:
            if not isinstance(dataset_provenance, Mapping):
                raise PatchCoreError("dataset_provenance debe ser un mapping")
            provenance = dict(dataset_provenance)
            try:
                json.dumps(provenance, ensure_ascii=False, sort_keys=True)
            except (TypeError, ValueError) as exc:
                raise PatchCoreError(
                    "dataset_provenance no es serializable a JSON"
                ) from exc

        try:
            iterator = iter(normal_images)
        except TypeError as exc:
            raise PatchCoreError("normal_images debe ser iterable") from exc

        seen_ids: set[str] = set()
        feature_batches: list[np.ndarray] = []
        source_images: list[dict[str, str]] = []
        grid_size: tuple[int, int] | None = None
        feature_dim: int | None = None
        sample_count = 0

        extract_start = time.perf_counter()
        if total_images is not None and total_images > 0:
            notify(
                "extract",
                f"[3/6] Extrayendo características de {total_images:,} imágenes...",
            )
            extract_interval = max(1, total_images // 10)
        else:
            notify("extract", "[3/6] Extrayendo características de imágenes...")
            extract_interval = 100

        for sample in iterator:
            sample_count += 1
            if not isinstance(sample, NormalImage):
                raise PatchCoreError(
                    "cada elemento debe ser una instancia de NormalImage"
                )
            if sample.image_id in seen_ids:
                raise PatchCoreError(f"image_id duplicado: {sample.image_id!r}")
            seen_ids.add(sample.image_id)

            preprocessed = preprocess(sample.image, self.config.preprocess)
            feature_map = self._extract(preprocessed.image)

            if grid_size is None:
                grid_size = feature_map.grid_size
            elif feature_map.grid_size != grid_size:
                raise PatchCoreError(
                    "todas las imágenes deben producir el mismo grid de parches "
                    f"({grid_size} != {feature_map.grid_size})"
                )

            if feature_dim is None:
                feature_dim = feature_map.feature_dim
            elif feature_map.feature_dim != feature_dim:
                raise PatchCoreError(
                    "todas las imágenes deben producir la misma dimensión de "
                    f"features ({feature_dim} != {feature_map.feature_dim})"
                )

            feature_batches.append(feature_map.flatten())
            source_image = {
                "image_id": sample.image_id,
                "sha256": sample.source_sha256(),
            }
            if sample.source_path is not None:
                source_image["source_path"] = sample.source_path
            source_images.append(source_image)

            if total_images is not None and total_images > 0:
                if (
                    sample_count == 1
                    or sample_count % extract_interval == 0
                    or sample_count == total_images
                ):
                    pct = int(round(min(sample_count, total_images) * 100 / total_images))
                    elapsed = time.perf_counter() - extract_start
                    notify(
                        "extract",
                        f"[3/6] Extrayendo características: {sample_count:,}/{total_images:,} "
                        f"({pct}%) [{elapsed:.2f}s]",
                    )
            elif sample_count == 1 or sample_count % extract_interval == 0:
                elapsed = time.perf_counter() - extract_start
                notify(
                    "extract",
                    f"[3/6] Extrayendo características: {sample_count:,} imágenes "
                    f"[{elapsed:.2f}s]",
                )

        if sample_count == 0:
            raise PatchCoreError("se requiere al menos una imagen normal")

        if total_images is None or total_images <= 0:
            elapsed = time.perf_counter() - extract_start
            notify(
                "extract",
                f"[3/6] Características extraídas de {sample_count:,} imágenes "
                f"[{elapsed:.2f}s]",
            )

        assert feature_dim is not None
        assert grid_size is not None
        declared_dim = getattr(self.backbone, "feature_dim", None)
        if declared_dim is not None and int(declared_dim) != feature_dim:
            raise PatchCoreError(
                "feature_dim del backbone no coincide con los features extraídos "
                f"({declared_dim} != {feature_dim})"
            )

        bank_start = time.perf_counter()
        notify("memory_bank", "[4/6] Construyendo banco de memoria...")
        all_patches = np.concatenate(feature_batches, axis=0)
        if all_patches.shape[0] == 0:
            raise PatchCoreError("el banco de parches quedó vacío")
        bank_elapsed = time.perf_counter() - bank_start
        notify(
            "memory_bank",
            f"[4/6] Banco de memoria construido: {all_patches.shape[0]:,} parches "
            f"[{bank_elapsed:.2f}s]",
        )

        selected_indices = self._select_coreset(
            all_patches,
            progress_callback=progress_callback,
        )
        self._memory_bank = np.ascontiguousarray(
            all_patches[selected_indices],
            dtype=np.float32,
        )
        self._expected_feature_dim = feature_dim
        metadata: dict[str, object] = {
            "artifact_format_version": ARTIFACT_FORMAT_VERSION,
            "module_version": __version__,
            "model_version": self.config.version,
            "backbone": describe_backbone(self.backbone, feature_dim=feature_dim),
            "patchcore_config": self.config.as_canonical_dict(),
            "patchcore_config_hash": self.config.config_hash,
            "preprocess_config": self.config.preprocess.as_canonical_dict(),
            "preprocess_config_hash": self.config.preprocess.config_hash,
            "memory_bank": {
                "shape": list(self._memory_bank.shape),
                "dtype": "float32",
            },
            "source_images": source_images,
            "source_patch_count": int(all_patches.shape[0]),
            "selected_patch_count": int(self._memory_bank.shape[0]),
            "feature_grid_size": list(grid_size),
        }
        if provenance is not None:
            metadata["dataset"] = provenance
        self._metadata = metadata
        return self

    def predict(
        self,
        image: Image.Image,
        image_id: str | None = None,
    ) -> InferenceResult:
        """Calcula la distancia al vecino más cercano por parche."""

        self._require_fitted()
        assert self._memory_bank is not None
        if not isinstance(image, Image.Image):
            raise TypeError("image debe ser una instancia de PIL.Image.Image")

        preprocessed = preprocess(image, self.config.preprocess)
        feature_map = self._extract(preprocessed.image)
        if (
            self._expected_feature_dim is not None
            and feature_map.feature_dim != self._expected_feature_dim
        ):
            raise PatchCoreError(
                "la dimensión de features del backbone no coincide con el artefacto "
                f"({feature_map.feature_dim} != {self._expected_feature_dim})"
            )

        patches = feature_map.flatten()
        local_scores = self._nearest_distances(patches)
        grid_size = feature_map.grid_size
        anomaly_map = local_scores.reshape(grid_size).astype(np.float32, copy=False)
        return InferenceResult(
            anomaly_score=float(np.max(local_scores)),
            anomaly_map=anomaly_map,
            grid_size=grid_size,
            image_size=preprocessed.image.size,
            image_id=image_id,
        )

    def _nearest_distances(self, patches: np.ndarray) -> np.ndarray:
        assert self._memory_bank is not None
        bank = self._memory_bank
        if patches.ndim != 2 or patches.shape[1] != bank.shape[1]:
            raise PatchCoreError(
                "los features de inferencia no coinciden con el banco de memoria"
            )

        bank_squared_norms = np.einsum("ij,ij->i", bank, bank)
        result = np.empty(patches.shape[0], dtype=np.float32)
        chunk_size = self.config.distance_chunk_size
        for start in range(0, patches.shape[0], chunk_size):
            chunk = patches[start : start + chunk_size]
            chunk_squared_norms = np.einsum("ij,ij->i", chunk, chunk)[:, None]
            distances_squared = (
                chunk_squared_norms
                + bank_squared_norms[None, :]
                - 2.0 * (chunk @ bank.T)
            )
            np.maximum(distances_squared, 0.0, out=distances_squared)
            result[start : start + chunk.shape[0]] = np.sqrt(
                distances_squared.min(axis=1)
            )
        return result

    def _select_coreset(
        self,
        features: np.ndarray,
        *,
        progress_callback: Callable[[str, str], None] | None = None,
    ) -> np.ndarray:
        total = features.shape[0]
        target = min(
            total,
            max(1, int(round(total * float(self.config.coreset_ratio)))),
        )
        coreset_start = time.perf_counter()

        def notify_coreset(count: int) -> None:
            if progress_callback is None:
                return
            pct = int(round(count * 100 / target))
            elapsed = time.perf_counter() - coreset_start
            progress_callback(
                "coreset",
                f"[5/6] Seleccionando Coreset: {count:,}/{target:,} ({pct}%) "
                f"[{elapsed:.2f}s]",
            )

        if progress_callback is not None:
            progress_callback(
                "coreset",
                f"[5/6] Iniciando selección de Coreset ({target:,} de {total:,} parches)...",
            )

        if target >= total:
            notify_coreset(total)
            return np.arange(total, dtype=np.int64)

        rng = np.random.default_rng(self.config.random_seed)
        first = int(rng.integers(0, total))

        # Deduplicación exacta por bytes conservando el índice original más bajo
        # por vector único: preserva la selección greedy exacta sin recalcular
        # parches idénticos en cada iteración.
        contiguous = np.array(features, dtype=np.float32, copy=True)
        contiguous[contiguous == 0.0] = 0.0
        row_view = contiguous.view(
            np.dtype((np.void, contiguous.dtype.itemsize * contiguous.shape[1]))
        ).ravel()
        _, unique_first_idx, inverse = np.unique(
            row_view,
            return_index=True,
            return_inverse=True,
        )
        order = np.argsort(unique_first_idx)
        canon_idx = unique_first_idx[order]
        inv_remap = np.empty_like(order)
        inv_remap[order] = np.arange(len(order))
        first_unique = int(inv_remap[inverse[first]])
        unique_count = len(canon_idx)

        work_dtype = (
            np.float64
            if unique_count * contiguous.shape[1] <= 16_000_000
            else np.float32
        )
        unique_features = np.ascontiguousarray(contiguous[canon_idx], dtype=work_dtype)
        feature_norms = np.einsum("ij,ij->i", unique_features, unique_features)
        min_squared_distance = np.empty(unique_count, dtype=work_dtype)
        distance_buffer = np.empty(unique_count, dtype=work_dtype)

        selected = [first]
        self._squared_distances(
            unique_features,
            unique_features[first_unique],
            feature_norms=feature_norms,
            out=min_squared_distance,
        )
        min_squared_distance[first_unique] = -np.inf

        report_every = max(1, target // 10)
        unique_steps = min(target, unique_count)
        for step in range(1, unique_steps):
            u_idx = int(np.argmax(min_squared_distance))
            selected.append(int(canon_idx[u_idx]))
            self._squared_distances(
                unique_features,
                unique_features[u_idx],
                feature_norms=feature_norms,
                out=distance_buffer,
            )
            np.minimum(min_squared_distance, distance_buffer, out=min_squared_distance)
            min_squared_distance[u_idx] = -np.inf
            count = step + 1
            if count % report_every == 0 or count == target:
                notify_coreset(count)

        if len(selected) < target:
            taken = np.zeros(total, dtype=bool)
            taken[selected] = True
            remaining = np.flatnonzero(~taken)[: target - len(selected)]
            selected.extend(int(idx) for idx in remaining)
            notify_coreset(len(selected))
        elif unique_steps == 1:
            notify_coreset(len(selected))

        return np.asarray(selected, dtype=np.int64)

    @staticmethod
    def _squared_distances(
        features: np.ndarray,
        vector: np.ndarray,
        *,
        feature_norms: np.ndarray | None = None,
        out: np.ndarray | None = None,
    ) -> np.ndarray:
        if features.shape[0] == 0:
            return np.empty(0, dtype=features.dtype)
        norms = (
            feature_norms
            if feature_norms is not None
            else np.einsum("ij,ij->i", features, features)
        )
        result = (
            out
            if out is not None
            else np.empty(features.shape[0], dtype=features.dtype)
        )
        np.matmul(features, vector, out=result)
        result *= -2.0
        result += norms
        result += float(np.dot(vector, vector))
        np.maximum(result, 0.0, out=result)
        return result

    def save(self, directory: Path, *, overwrite: bool = False) -> Path:
        """Guarda ``memory_bank.npy`` y ``metadata.json`` de forma atómica.

        Por defecto se niega a reemplazar un artefacto existente para conservar
        la versión anterior hasta que la nueva sea validada.
        """

        self._require_fitted()
        assert self._memory_bank is not None
        assert self._metadata is not None

        directory = Path(directory)
        if directory.exists() and not directory.is_dir():
            raise ArtifactError(f"la ruta del artefacto no es un directorio: {directory}")

        bank_path = directory / "memory_bank.npy"
        metadata_path = directory / "metadata.json"
        if not overwrite and (bank_path.exists() or metadata_path.exists()):
            raise ArtifactError(
                f"ya existe un artefacto en {directory}; use overwrite=True "
                "o una ruta versionada nueva"
            )

        directory.mkdir(parents=True, exist_ok=True)

        metadata = dict(self._metadata)
        metadata["created_at_utc"] = datetime.now(timezone.utc).isoformat()

        temporary_bank = directory / ".memory_bank.npy.tmp"
        temporary_metadata = directory / ".metadata.json.tmp"
        try:
            with temporary_bank.open("wb") as handle:
                np.save(handle, self._memory_bank, allow_pickle=False)
            with temporary_metadata.open("w", encoding="utf-8") as handle:
                json.dump(
                    metadata,
                    handle,
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                )
                handle.write("\n")
            os.replace(temporary_bank, bank_path)
            os.replace(temporary_metadata, metadata_path)
        finally:
            for temporary in (temporary_bank, temporary_metadata):
                if temporary.exists():
                    temporary.unlink()
        return directory

    @classmethod
    def load(
        cls,
        directory: Path,
        backbone: FeatureExtractor,
        *,
        allow_backbone_mismatch: bool = False,
    ) -> "PatchCoreModel":
        """Carga el banco y verifica metadatos, hashes y compatibilidad básica."""

        directory = Path(directory)
        metadata_path = directory / "metadata.json"
        bank_path = directory / "memory_bank.npy"
        if not metadata_path.is_file() or not bank_path.is_file():
            raise ArtifactError(
                f"artefacto incompleto en {directory}: se requieren metadata.json "
                "y memory_bank.npy"
            )

        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ArtifactError(f"metadata.json inválido: {exc}") from exc
        if not isinstance(metadata, dict):
            raise ArtifactError("metadata.json debe contener un objeto")

        if metadata.get("artifact_format_version") != ARTIFACT_FORMAT_VERSION:
            raise ArtifactError("artifact_format_version incompatible")

        patchcore_data = metadata.get("patchcore_config")
        preprocess_data = metadata.get("preprocess_config")
        if not isinstance(patchcore_data, dict) or not isinstance(preprocess_data, dict):
            raise ArtifactError("faltan configuraciones en metadata.json")
        try:
            patchcore_config = PatchCoreConfig.from_dict(patchcore_data)
            preprocess_config = PreprocessConfig.from_dict(preprocess_data)
        except (KeyError, TypeError, ValueError) as exc:
            raise ArtifactError(f"configuración inválida en metadata.json: {exc}") from exc

        if patchcore_config.config_hash != metadata.get("patchcore_config_hash"):
            raise ArtifactError("patchcore_config_hash no coincide")
        if preprocess_config.config_hash != metadata.get("preprocess_config_hash"):
            raise ArtifactError("preprocess_config_hash no coincide")
        if patchcore_config.preprocess != preprocess_config:
            raise ArtifactError("las configuraciones de preprocesamiento no coinciden")

        try:
            memory_bank = np.load(bank_path, allow_pickle=False)
        except (OSError, ValueError) as exc:
            raise ArtifactError(f"memory_bank.npy inválido: {exc}") from exc
        memory_bank = np.asarray(memory_bank, dtype=np.float32)
        if memory_bank.ndim != 2 or memory_bank.shape[0] == 0:
            raise ArtifactError("memory_bank.npy debe ser una matriz 2D no vacía")
        if not np.isfinite(memory_bank).all():
            raise ArtifactError("memory_bank.npy contiene valores no finitos")

        bank_metadata = metadata.get("memory_bank")
        if not isinstance(bank_metadata, dict):
            raise ArtifactError("faltan metadatos del banco de memoria")
        if list(memory_bank.shape) != bank_metadata.get("shape"):
            raise ArtifactError("la forma del banco no coincide con metadata.json")

        backbone_metadata = metadata.get("backbone")
        if not isinstance(backbone_metadata, dict):
            raise ArtifactError("faltan metadatos del backbone")
        expected_name = backbone_metadata.get("name")
        expected_feature_dim = backbone_metadata.get("feature_dim")
        if not isinstance(expected_name, str) or not isinstance(expected_feature_dim, int):
            raise ArtifactError("metadatos del backbone inválidos")
        if not allow_backbone_mismatch and backbone.name != expected_name:
            raise ArtifactError(
                f"backbone incompatible: artefacto {expected_name!r}, "
                f"inyectado {backbone.name!r}"
            )
        if memory_bank.shape[1] != expected_feature_dim:
            raise ArtifactError("la dimensión del banco no coincide con el backbone")

        model = cls(backbone, patchcore_config)
        model._memory_bank = np.ascontiguousarray(memory_bank, dtype=np.float32)
        model._metadata = metadata
        model._expected_feature_dim = expected_feature_dim
        return model
