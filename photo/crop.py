from __future__ import annotations

from PIL import Image, ImageOps


def fit_photo_to_slot(
    source: Image.Image, slot_size: tuple[int, int], *, mirror: bool = False
) -> Image.Image:
    """Center-crop photo content and optionally mirror it, never the frame."""
    fitted = ImageOps.fit(
        source,
        slot_size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )
    if not mirror:
        return fitted
    try:
        return ImageOps.mirror(fitted)
    finally:
        fitted.close()
