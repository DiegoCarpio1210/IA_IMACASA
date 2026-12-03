from __future__ import annotations

from PIL import Image

from enderezado_ml.io.mpo import load_frame0
from enderezado_ml.io.validate import inspect_image


def test_load_frame0_ignores_second_mpo_frame(tmp_path):
    first = Image.new("RGB", (16, 12), (10, 20, 30))
    second = Image.new("RGB", (16, 12), (200, 100, 50))
    path = tmp_path / "two_frames.mpo"
    first.save(path, format="MPO", save_all=True, append_images=[second])

    info = inspect_image(path)
    assert info.readable is True
    assert info.format == "MPO"
    assert info.n_frames == 2

    frame = load_frame0(path)
    assert frame.size == (16, 12)
    assert frame.getpixel((0, 0)) == (10, 20, 30)
    assert frame.getpixel((0, 0)) != (200, 100, 50)


def test_load_frame0_applies_exif_orientation(tmp_path):
    image = Image.new("RGB", (16, 12), (1, 2, 3))
    exif = Image.Exif()
    exif[274] = 6
    path = tmp_path / "rotated.jpg"
    image.save(path, format="JPEG", exif=exif)

    frame = load_frame0(path)

    assert frame.size == (12, 16)
