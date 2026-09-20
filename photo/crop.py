from __future__ import annotations

from PIL import Image, ImageOps


def fit_photo_to_slot(
    source: Image.Image, slot_size: tuple[int, int]
) -> Image.Image:
    """Apply the same centered crop to final photos and selection thumbnails."""
    return ImageOps.fit(
        source,
        slot_size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )
