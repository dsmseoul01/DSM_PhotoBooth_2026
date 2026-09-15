from pathlib import Path

from PIL import Image

from photo.composer import PhotoComposer


def test_center_crop_does_not_distort(tmp_path: Path) -> None:
    sources = []
    for index in range(4):
        path = tmp_path / f"source_{index}.jpg"
        image = Image.new("RGB", (800, 400), "red")
        image.save(path)
        sources.append(path)

    output = tmp_path / "result.jpg"
    composer = PhotoComposer(
        (200, 440),
        300,
        90,
        {
            "photo_slots": [
                [10, 10, 180, 90],
                [10, 110, 180, 90],
                [10, 210, 180, 90],
                [10, 310, 180, 90]
            ],
            "footer_text": ""
        },
        tmp_path / "missing.png",
    )
    composer.compose(sources, output)
    with Image.open(output) as result:
        assert result.size == (200, 440)
