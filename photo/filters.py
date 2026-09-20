from __future__ import annotations

from PIL import Image, ImageEnhance, ImageOps


FILTER_NORMAL = "normal"
FILTER_BRIGHT = "bright"
FILTER_GRAYSCALE = "grayscale"

# Deliberately conservative so the kiosk's default print remains natural.
BRIGHT_FILTER_BRIGHTNESS = 1.06
BRIGHT_FILTER_CONTRAST = 1.05
BRIGHT_FILTER_COLOR = 1.08

FILTER_IDS = (FILTER_NORMAL, FILTER_BRIGHT, FILTER_GRAYSCALE)


def validate_filter_id(filter_id: str) -> str:
    if filter_id not in FILTER_IDS:
        raise ValueError(f"지원하지 않는 사진 필터입니다: {filter_id}")
    return filter_id


def apply_photo_filter(image: Image.Image, filter_id: str) -> Image.Image:
    """Return a filtered copy while leaving the source image unchanged."""
    filter_id = validate_filter_id(filter_id)
    if filter_id == FILTER_NORMAL:
        return image

    alpha = image.getchannel("A") if image.mode == "RGBA" else None
    rgb = image.convert("RGB")
    try:
        if filter_id == FILTER_BRIGHT:
            result = ImageEnhance.Brightness(rgb).enhance(BRIGHT_FILTER_BRIGHTNESS)
            contrasted = ImageEnhance.Contrast(result).enhance(BRIGHT_FILTER_CONTRAST)
            result.close()
            result = ImageEnhance.Color(contrasted).enhance(BRIGHT_FILTER_COLOR)
            contrasted.close()
        else:
            result = ImageOps.grayscale(rgb).convert("RGB")
    finally:
        rgb.close()

    if alpha is None:
        return result
    try:
        rgba = result.convert("RGBA")
        rgba.putalpha(alpha)
        return rgba
    finally:
        result.close()
        alpha.close()
