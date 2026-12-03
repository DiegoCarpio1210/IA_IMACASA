from __future__ import annotations

import pytest
from PIL import Image

from enderezado_ml.config import PreprocessConfig
from enderezado_ml.preprocess import preprocess


def test_preprocess_is_deterministic_and_does_not_mutate_input():
    image = Image.new("RGB", (4, 4), (10, 20, 30))
    config = PreprocessConfig(image_size=(8, 8))
    original_bytes = image.tobytes()

    first = preprocess(image, config)
    second = preprocess(image, config)

    assert first.image.size == (8, 8)
    assert first.image.tobytes() == second.image.tobytes()
    assert first.config_hash == second.config_hash
    assert image.size == (4, 4)
    assert image.tobytes() == original_bytes


def test_config_hash_changes_with_configuration():
    low = PreprocessConfig(image_size=(8, 8))
    high = PreprocessConfig(image_size=(16, 16))

    assert low.config_hash != high.config_hash
    assert len(low.config_hash) == 64


def test_normalized_pixels_use_documented_mean_and_std():
    image = Image.new("RGB", (2, 1))
    image.putpixel((0, 0), (255, 0, 0))
    image.putpixel((1, 0), (0, 255, 0))
    config = PreprocessConfig(
        image_size=(2, 1),
        resample="nearest",
        mean=(0.0, 0.0, 0.0),
        std=(1.0, 1.0, 1.0),
    )

    pixels = preprocess(image, config).to_normalized_pixels()

    assert pixels[0] == pytest.approx((1.0, 0.0, 0.0))
    assert pixels[1] == pytest.approx((0.0, 1.0, 0.0))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"image_size": (0, 8)},
        {"resample": "unknown"},
        {"color_mode": "RGBA"},
        {"std": (0.0, 1.0, 1.0)},
        {"version": " "},
    ],
)
def test_config_rejects_invalid_values(kwargs):
    with pytest.raises(ValueError):
        PreprocessConfig(**kwargs)
