"""Validación y huellas SHA-256 de archivos de imagen."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from ..errors import ImageValidationError

SUPPORTED_FORMATS = frozenset({"MPO", "JPEG", "PNG"})
MAX_PIXELS = 100_000_000
SHA256_HEX_LENGTH = 64


@dataclass(frozen=True)
class ImageInfo:
    """Metadatos verificables de un archivo de imagen."""

    path: Path
    sha256: str
    file_size: int
    format: str | None
    width: int | None
    height: int | None
    mode: str | None
    n_frames: int | None
    readable: bool
    error: str | None


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Calcula el SHA-256 del archivo sin cargarlo completo en memoria."""

    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_image(path: Path) -> ImageInfo:
    """Inspecciona una imagen sin lanzar excepciones por contenido inválido."""

    path = Path(path)
    if not path.is_file():
        return ImageInfo(
            path=path,
            sha256="",
            file_size=0,
            format=None,
            width=None,
            height=None,
            mode=None,
            n_frames=None,
            readable=False,
            error="no es un archivo regular",
        )

    try:
        file_size = path.stat().st_size
        sha256 = sha256_file(path)
    except OSError as exc:
        return ImageInfo(
            path=path,
            sha256="",
            file_size=0,
            format=None,
            width=None,
            height=None,
            mode=None,
            n_frames=None,
            readable=False,
            error=f"{type(exc).__name__}: {exc}",
        )

    image_format: str | None = None
    width: int | None = None
    height: int | None = None
    mode: str | None = None
    n_frames: int | None = None

    try:
        with Image.open(path) as image:
            image_format = image.format
            width, height = image.size
            mode = image.mode
            n_frames = getattr(image, "n_frames", 1)

            if image_format not in SUPPORTED_FORMATS:
                raise ImageValidationError(f"formato no permitido: {image_format!r}")
            if width <= 0 or height <= 0:
                raise ImageValidationError(f"dimensiones inválidas: {width}x{height}")
            if width * height > MAX_PIXELS:
                raise ImageValidationError(
                    f"imagen demasiado grande: {width}x{height} > {MAX_PIXELS} píxeles"
                )
            image.verify()

        with Image.open(path) as image:
            image.seek(0)
            image.load()
    except ImageValidationError as exc:
        return ImageInfo(
            path=path,
            sha256=sha256,
            file_size=file_size,
            format=image_format,
            width=width,
            height=height,
            mode=mode,
            n_frames=n_frames,
            readable=False,
            error=str(exc),
        )
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        return ImageInfo(
            path=path,
            sha256=sha256,
            file_size=file_size,
            format=image_format,
            width=width,
            height=height,
            mode=mode,
            n_frames=n_frames,
            readable=False,
            error=f"{type(exc).__name__}: {exc}",
        )

    return ImageInfo(
        path=path,
        sha256=sha256,
        file_size=file_size,
        format=image_format,
        width=width,
        height=height,
        mode=mode,
        n_frames=n_frames,
        readable=True,
        error=None,
    )


def validate_image(path: Path) -> ImageInfo:
    """Valida una imagen y lanza ImageValidationError si no es utilizable."""

    info = inspect_image(path)
    if not info.readable:
        raise ImageValidationError(f"{info.path}: {info.error}")
    return info
