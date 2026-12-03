"""CLI del módulo ENDEREZADO para validar dataset, entrenar, evaluar e inferir."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .backbones import DeterministicPatchBackbone, build_backbone_from_metadata

BACKBONES = ("deterministic", "resnet18", "wide_resnet50_2")
from .config import PatchCoreConfig, PreprocessConfig
from .dataset import load_dataset
from .errors import EnderezadoMLError
from .evaluation import calibrate_patchcore, evaluate_patchcore
from .infer import infer
from .io.mpo import load_frame0
from .manifest import OPENCV_DEFECT_CLASSES, TEST_NORMAL_GROUP
from .patchcore import PatchCoreModel
from .train import train_patchcore


class CLIError(Exception):
    """Error de uso o de entrada controlado por la CLI."""


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CLIError(message)


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("debe ser un entero") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("debe ser mayor que cero")
    return parsed


def _non_negative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("debe ser un entero") from exc
    if parsed < 0:
        raise argparse.ArgumentTypeError("debe ser mayor o igual a cero")
    return parsed


def _patch_size(value: str) -> int:
    parsed = _positive_int(value)
    if parsed < 2:
        raise argparse.ArgumentTypeError("debe ser mayor o igual a 2")
    return parsed


def _coreset_ratio(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("debe ser un número") from exc
    if not 0 < parsed <= 1:
        raise argparse.ArgumentTypeError("debe estar en el intervalo (0, 1]")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="python -m enderezado_ml",
        description=(
            "Herramientas ENDEREZADO. No aplica umbrales ni emite decisiones "
            "OK/DEFECTO sin validación industrial."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser(
        "validate-dataset",
        help="valida layout, imágenes, SHA-256 y lectura frame 0",
    )
    _add_dataset_arguments(validate_parser, include_max_images=True)
    validate_parser.set_defaults(handler=_handle_validate_dataset)

    train_parser = subparsers.add_parser(
        "train",
        help="entrena PatchCore solo con good/train",
    )
    _add_dataset_arguments(train_parser, include_max_images=True)
    train_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="directorio nuevo del artefacto; no se sobrescribe sin --overwrite",
    )
    train_parser.add_argument(
        "--image-size",
        type=_positive_int,
        nargs=2,
        metavar=("WIDTH", "HEIGHT"),
        default=(256, 256),
        help=(
            "tamaño de preprocesamiento (por defecto: 256 256). Para el modelo "
            "real usar 512 160: misma proporción que la hoja alineada de 1024 x 320"
        ),
    )
    train_parser.add_argument(
        "--backbone",
        choices=BACKBONES,
        default="deterministic",
        help=(
            "extractor de características: deterministic (por defecto, solo pruebas "
            "y CI) o resnet18 / wide_resnet50_2 (preentrenados en ImageNet, para el "
            "modelo real)"
        ),
    )
    train_parser.add_argument(
        "--proj-dim",
        type=_positive_int,
        default=128,
        help="dimensión de la proyección aleatoria del backbone torchvision (por defecto: 128)",
    )
    train_parser.add_argument(
        "--patch-size",
        type=_patch_size,
        default=8,
        help="tamaño de parche del backbone determinista (por defecto: 8)",
    )
    train_parser.add_argument(
        "--coreset-ratio",
        type=_coreset_ratio,
        default=0.1,
        help="fracción del banco de parches a conservar (por defecto: 0.1)",
    )
    train_parser.add_argument(
        "--random-seed",
        type=_non_negative_int,
        default=0,
        help="semilla del coreset (por defecto: 0)",
    )
    train_parser.add_argument(
        "--distance-chunk-size",
        type=_positive_int,
        default=4096,
        help="tamaño de bloque para distancias (por defecto: 4096)",
    )
    train_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="reemplaza un artefacto existente; usar solo con una versión nueva",
    )
    train_parser.set_defaults(handler=_handle_train)

    evaluate_parser = subparsers.add_parser(
        "evaluate",
        help="resume scores de la prueba final good/test por grupo",
    )
    evaluate_parser.add_argument(
        "--artifact",
        type=Path,
        required=True,
        help="directorio con memory_bank.npy y metadata.json",
    )
    _add_dataset_arguments(evaluate_parser, include_max_images=False)
    evaluate_parser.add_argument(
        "--test-group",
        action="append",
        default=None,
        metavar="GROUP",
        help=(
            "grupo de good/test a evaluar; repetir para varios. "
            "Por defecto se evalúan todos los grupos."
        ),
    )
    evaluate_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="archivo JSON opcional para guardar el resultado",
    )
    evaluate_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="permite reemplazar el archivo indicado en --output",
    )
    evaluate_parser.set_defaults(handler=_handle_evaluate)

    calibrate_parser = subparsers.add_parser(
        "calibrate",
        help="resume scores de calibración sin reutilizar imágenes de good/test",
    )
    calibrate_parser.add_argument(
        "--artifact",
        type=Path,
        required=True,
        help="directorio con memory_bank.npy y metadata.json",
    )
    _add_dataset_arguments(calibrate_parser, include_max_images=False)
    calibrate_parser.add_argument(
        "--defect-class",
        action="append",
        default=[],
        required=True,
        metavar="CLASS",
        help=(
            "clase candidata PatchCore a calibrar; repetir para varias. "
            "Las clases OpenCV/perfil se rechazan."
        ),
    )
    calibrate_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="archivo JSON opcional para guardar el resultado",
    )
    calibrate_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="permite reemplazar el archivo indicado en --output",
    )
    calibrate_parser.set_defaults(handler=_handle_calibrate)

    infer_parser = subparsers.add_parser(
        "infer",
        help="calcula anomaly_score y anomaly_map de una imagen",
    )
    infer_parser.add_argument(
        "--artifact",
        type=Path,
        required=True,
        help="directorio con memory_bank.npy y metadata.json",
    )
    infer_parser.add_argument(
        "--image",
        type=Path,
        required=True,
        help="imagen MPO/JPEG/PNG; para MPO se usa únicamente frame 0",
    )
    infer_parser.add_argument(
        "--image-id",
        default=None,
        help="identificador opcional de la imagen de consulta",
    )
    infer_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="archivo JSON opcional para guardar el resultado",
    )
    infer_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="permite reemplazar el archivo indicado en --output",
    )
    infer_parser.set_defaults(handler=_handle_infer)

    return parser


def _add_dataset_arguments(
    parser: argparse.ArgumentParser,
    *,
    include_max_images: bool,
) -> None:
    parser.add_argument(
        "--dataset-root",
        type=Path,
        default=Path("dataset"),
        help="raíz del dataset ENDEREZADO (por defecto: dataset)",
    )
    if include_max_images:
        parser.add_argument(
            "--max-images",
            type=_positive_int,
            default=None,
            help=(
                "límite por grupo para smoke tests; no usar para el modelo final"
            ),
        )


def _defect_class_status(dataset) -> list[dict[str, object]]:
    return [
        {
            "name": defect_class,
            "method": dataset.defect_methods.get(defect_class),
            "patchcore_evaluable": defect_class not in OPENCV_DEFECT_CLASSES,
        }
        for defect_class in dataset.defect_classes
    ]


def _test_group_status(dataset) -> list[dict[str, object]]:
    return [
        {
            "name": group,
            "images": len(dataset.rows_for_test_group(group)),
            "known_label": "normal" if group == TEST_NORMAL_GROUP else None,
        }
        for group in dataset.test_groups
    ]


def _handle_validate_dataset(args: argparse.Namespace) -> int:
    dataset = load_dataset(args.dataset_root, max_images=args.max_images)
    dataset.validate_images()
    duplicate_counts = dataset.manifest.summary.get("duplicate_counts", {})
    duplicate_warning = bool(
        isinstance(duplicate_counts, dict)
        and (
            duplicate_counts.get("validation_test_overlaps")
            or duplicate_counts.get("test_internal")
            or duplicate_counts.get("calibration_internal")
        )
    )
    payload = {
        "status": "ok_with_warnings" if duplicate_warning else "ok",
        "dataset_root": str(dataset.dataset_root),
        "layout_version": dataset.manifest.layout_version,
        "defect_class_status": _defect_class_status(dataset),
        "test_group_status": _test_group_status(dataset),
        "duplicate_counts": duplicate_counts,
        "duplicates": list(dataset.manifest.duplicate_groups),
        "provenance": dataset.provenance,
    }
    print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False))
    return 0


def _emit_progress(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _handle_train(args: argparse.Namespace) -> int:
    width, height = args.image_size
    # resnet: layer2 reduce 8 veces; el determinista usa --patch-size
    divisor = args.patch_size if args.backbone == "deterministic" else 8
    if width % divisor or height % divisor:
        raise CLIError(
            f"--image-size {width}x{height} debe ser divisible por {divisor}"
        )

    total_start = time.perf_counter()
    stage_ref = {"label": "[1/6] Cargando dataset"}
    stage_names = {
        "extract": "[3/6] Extracción de características",
        "memory_bank": "[4/6] Construcción del banco de memoria",
        "coreset": "[5/6] Selección de Coreset",
    }

    def on_progress(stage_key: str, message: str) -> None:
        if stage_key in stage_names:
            stage_ref["label"] = stage_names[stage_key]
        _emit_progress(message)

    try:
        t0 = time.perf_counter()
        _emit_progress("[1/6] Cargando dataset...")
        dataset = load_dataset(args.dataset_root, max_images=args.max_images)
        _emit_progress(
            f"[1/6] Dataset cargado: {dataset.train_image_count:,} imágenes "
            f"[{time.perf_counter() - t0:.2f}s]"
        )

        stage_ref["label"] = "[2/6] Configurando modelo y preparando entrada"
        t1 = time.perf_counter()
        _emit_progress(
            f"[2/6] Imágenes listas para entrenamiento: "
            f"{dataset.train_image_count:,}/{dataset.train_image_count:,} (100%)"
        )
        config = PatchCoreConfig(
            preprocess=PreprocessConfig(
                image_size=(width, height),
                resample="bilinear",
            ),
            coreset_ratio=args.coreset_ratio,
            random_seed=args.random_seed,
            distance_chunk_size=args.distance_chunk_size,
        )
        if args.backbone == "deterministic":
            backbone = DeterministicPatchBackbone(patch_size=args.patch_size)
        else:
            from .torchvision_backbone import TorchvisionBackbone

            backbone = TorchvisionBackbone(
                args.backbone,
                proj_dim=args.proj_dim,
                seed=args.random_seed,
            )
        _emit_progress(
            f"[2/6] Configuración lista ({backbone.name}) "
            f"[{time.perf_counter() - t1:.2f}s]"
        )

        model = train_patchcore(
            dataset.iter_train_normal_images(),
            backbone,
            config,
            dataset_provenance=dataset.provenance,
            total_images=dataset.train_image_count,
            progress_callback=on_progress,
        )

        stage_ref["label"] = "[6/6] Guardando modelo y artefactos"
        t6 = time.perf_counter()
        _emit_progress("[6/6] Guardando modelo y artefactos...")
        artifact = model.save(args.output, overwrite=args.overwrite)
        _emit_progress(
            f"[6/6] Modelo y artefactos guardados en {artifact} "
            f"[{time.perf_counter() - t6:.2f}s]"
        )
        _emit_progress(
            f"ENTRENAMIENTO COMPLETADO. [Tiempo total: {time.perf_counter() - total_start:.2f}s]"
        )
    except (CLIError, EnderezadoMLError, OSError, TypeError, ValueError) as exc:
        _emit_progress(f"[ERROR en etapa {stage_ref['label']}] {exc}")
        raise

    summary = {
        "status": "artifact_saved",
        "artifact": str(artifact),
        "module_version": __version__,
        "dataset_root": str(dataset.dataset_root),
        "images": dataset.train_image_count,
        "test_images": dataset.test_image_count,
        "test_groups": list(dataset.test_groups),
        "defect_calibration_images": dataset.defect_image_count,
        "defect_classes": list(dataset.defect_classes),
        "dataset_manifest_sha256": dataset.manifest.canonical_sha256,
        "duplicate_counts": dataset.manifest.summary.get("duplicate_counts"),
        "source_patch_count": model.metadata["source_patch_count"],
        "selected_patch_count": model.metadata["selected_patch_count"],
        "backbone": model.metadata["backbone"],
        "artifact_format_version": model.metadata["artifact_format_version"],
        "warning": (
            "Entrenamiento de integración sin métricas industriales ni umbral "
            "operativo. good/train fue la única fuente; good/test y "
            "defectos_PC08 no se usaron para entrenar. Revisar el artefacto "
            "antes de cualquier uso productivo."
        ),
    }
    print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False))
    return 0


def _read_artifact_metadata(artifact: Path) -> dict[str, object]:
    metadata_path = artifact / "metadata.json"
    if not metadata_path.is_file():
        raise CLIError(f"no existe {metadata_path}")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CLIError(f"metadata.json inválido: {exc}") from exc
    if not isinstance(metadata, dict):
        raise CLIError("metadata.json debe contener un objeto")
    return metadata


def _load_artifact_model(artifact: Path) -> PatchCoreModel:
    metadata = _read_artifact_metadata(artifact)
    backbone_metadata = metadata.get("backbone")
    if not isinstance(backbone_metadata, dict):
        raise CLIError("el artefacto no contiene metadatos de backbone")
    try:
        backbone = build_backbone_from_metadata(backbone_metadata)
        return PatchCoreModel.load(artifact, backbone)
    except EnderezadoMLError as exc:
        raise CLIError(str(exc)) from exc


def _write_json_output(text: str, output: Path | None, *, overwrite: bool) -> None:
    if output is None:
        return
    if output.exists() and not overwrite:
        raise CLIError(
            f"ya existe {output}; use --overwrite o elija otra ruta"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text + "\n", encoding="utf-8")


def _handle_evaluate(args: argparse.Namespace) -> int:
    if args.output is not None and args.output.exists() and not args.overwrite:
        raise CLIError(
            f"ya existe {args.output}; use --overwrite o elija otra ruta"
        )

    model = _load_artifact_model(args.artifact)
    dataset = load_dataset(args.dataset_root)
    payload = evaluate_patchcore(
        model,
        dataset,
        test_groups=args.test_group,
    )
    payload["artifact"] = str(args.artifact)
    payload["module_version"] = __version__
    payload["dataset_root"] = str(dataset.dataset_root)
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False)
    print(text)
    _write_json_output(text, args.output, overwrite=args.overwrite)
    return 0


def _handle_calibrate(args: argparse.Namespace) -> int:
    if args.output is not None and args.output.exists() and not args.overwrite:
        raise CLIError(
            f"ya existe {args.output}; use --overwrite o elija otra ruta"
        )

    model = _load_artifact_model(args.artifact)
    dataset = load_dataset(args.dataset_root)
    payload = calibrate_patchcore(
        model,
        dataset,
        defect_classes=args.defect_class,
    )
    payload["artifact"] = str(args.artifact)
    payload["module_version"] = __version__
    payload["dataset_root"] = str(dataset.dataset_root)
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False)
    print(text)
    _write_json_output(text, args.output, overwrite=args.overwrite)
    return 0


def _handle_infer(args: argparse.Namespace) -> int:
    if args.output is not None and args.output.exists() and not args.overwrite:
        raise CLIError(
            f"ya existe {args.output}; use --overwrite o elija otra ruta"
        )

    model = _load_artifact_model(args.artifact)
    image = load_frame0(args.image)
    image_id = args.image_id or args.image.name
    result = infer(model, image, image_id=image_id)
    payload = result.to_dict()
    payload["artifact"] = str(args.artifact)
    payload["note"] = (
        "anomaly_score y anomaly_map no son una decisión OK/DEFECTO; "
        "no hay umbral industrial calibrado."
    )
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False)
    print(text)
    _write_json_output(text, args.output, overwrite=args.overwrite)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
        return args.handler(args)
    except CLIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except EnderezadoMLError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (OSError, TypeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
