from pathlib import Path

from PIL import Image


def validate_jpeg(path: Path) -> None:
    """Check a captured file's format and complete pixel data, not just its name."""
    with Image.open(path) as photo:
        if photo.format != "JPEG":
            raise ValueError("JPEG 파일이 아닙니다.")
        photo.verify()
    with Image.open(path) as photo:
        photo.load()
