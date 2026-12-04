from __future__ import annotations

from pathlib import Path

from PIL import Image

from enderezado_ml.manifest import DEFECT_CLASSES

DEFAULT_TRAIN_COLORS = ((10, 10, 10), (20, 20, 20))
DEFAULT_TEST_COLORS = ((30, 30, 30),)
DEFAULT_DEFECT_COLORS = {
    "enconchado_real_m11-4": ((40, 40, 40),),
    "golpes_reales_m11-4": ((50, 50, 50),),
    "golpes_sinteticos": ((60, 60, 60),),
    "ondulacion_real_terceros": ((70, 70, 70),),
    "ondulacion_sintetica_otros": ((80, 80, 80),),
}


def write_image(
    path: Path,
    color: tuple[int, int, int],
    *,
    size: tuple[int, int] = (32, 32),
    format: str = "PNG",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format=format)
    return path


def make_layout(
    root: Path,
    *,
    train_colors: tuple[tuple[int, int, int], ...] = DEFAULT_TRAIN_COLORS,
    test_colors: tuple[tuple[int, int, int], ...] = DEFAULT_TEST_COLORS,
    test_groups: dict[str, tuple[tuple[int, int, int], ...]] | None = None,
    defect_colors: dict[str, tuple[tuple[int, int, int], ...]] | None = None,
) -> Path:
    selected_defects = defect_colors or DEFAULT_DEFECT_COLORS
    selected_test_groups = test_groups or {"good": test_colors}
    groups: list[tuple[str, tuple[tuple[int, int, int], ...]]] = [
        ("good/train/good", train_colors),
    ]
    groups.extend(
        (f"good/test/{group}", colors)
        for group, colors in selected_test_groups.items()
    )
    groups.extend(
        (f"defectos_PC08/{defect_class}", selected_defects[defect_class])
        for defect_class in DEFECT_CLASSES
    )
    for relative, colors in groups:
        for index, color in enumerate(colors, start=1):
            write_image(root / relative / f"sample_{index:04d}.png", color)
    return root
