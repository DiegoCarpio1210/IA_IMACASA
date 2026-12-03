from __future__ import annotations

import hashlib

import pytest
from PIL import Image

from enderezado_ml.errors import ImageValidationError
from enderezado_ml.io import validate as validate_module
from enderezado_ml.io.validate import inspect_image, sha256_file, validate_image


def test_inspect_and_validate_valid_jpeg(tmp_path):
    path = tmp_path / "valid.jpg"
    Image.new("RGB", (20, 10), (4, 5, 6)).save(path, format="JPEG")

    info = inspect_image(path)

    assert info.readable is True
    assert info.format == "JPEG"
    assert info.width == 20
    assert info.height == 10
    assert info.mode == "RGB"
    assert info.n_frames == 1
    assert info.error is None
    assert info.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert validate_image(path) == info


def test_validate_rejects_unreadable_file(tmp_path):
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"not-an-image")

    info = inspect_image(path)

    assert info.readable is False
    assert info.sha256 == sha256_file(path)
    assert info.error is not None
    with pytest.raises(ImageValidationError):
        validate_image(path)


def test_validate_rejects_missing_file(tmp_path):
    path = tmp_path / "does-not-exist.jpg"

    info = inspect_image(path)

    assert info.readable is False
    assert info.sha256 == ""
    assert info.error == "no es un archivo regular"
    with pytest.raises(ImageValidationError):
        validate_image(path)


def test_validate_rejects_unsupported_format(tmp_path):
    path = tmp_path / "image.gif"
    Image.new("RGB", (8, 8), (1, 2, 3)).save(path, format="GIF")

    info = inspect_image(path)

    assert info.readable is False
    assert info.format == "GIF"
    assert "formato no permitido" in (info.error or "")


def test_validate_rejects_oversized_image(tmp_path, monkeypatch):
    monkeypatch.setattr(validate_module, "MAX_PIXELS", 100)
    path = tmp_path / "large.png"
    Image.new("RGB", (20, 20), (1, 2, 3)).save(path, format="PNG")

    info = inspect_image(path)

    assert info.readable is False
    assert "imagen demasiado grande" in (info.error or "")
