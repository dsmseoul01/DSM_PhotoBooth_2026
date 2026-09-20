from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from core.frame_catalog import MIN_TRANSPARENT_SLOT_RATIO, discover_frames


def test_discovers_more_than_four_frames_and_skips_invalid_files(
    tmp_path: Path,
) -> None:
    frame_directory = tmp_path / "frames" / "grid_2x2"
    frame_directory.mkdir(parents=True)
    for index in range(5):
        Image.new("RGBA", (1200, 1800), (0, 0, 0, 0)).save(
            frame_directory / f"frame_{index + 1}.png"
        )
    Image.new("RGBA", (100, 100), (0, 0, 0, 0)).save(
        frame_directory / "wrong_size.png"
    )
    (frame_directory / "broken.png").write_bytes(b"not a png")

    frames, warnings = discover_frames(
        frame_directory,
        [],
        (1200, 1800),
        [[52, 82, 530, 730]],
        [[0, 0]],
    )

    assert len(frames) == 5
    assert [frame["id"] for frame in frames] == [
        "frame_1",
        "frame_2",
        "frame_3",
        "frame_4",
        "frame_5",
    ]
    assert len(warnings) == 2
    assert any("wrong_size.png" in warning for warning in warnings)
    assert any("broken.png" in warning for warning in warnings)


def test_decorative_overlay_inside_photo_area_is_allowed(tmp_path: Path) -> None:
    frame_directory = tmp_path / "frames"
    frame_directory.mkdir()
    image = Image.new("RGBA", (1200, 1800), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    # A small star/banner-like decoration covers only 20% of the slot.
    draw.rectangle((52, 82, 52 + 106, 82 + 730), fill=(255, 255, 255, 255))
    image.save(frame_directory / "decorated.png")

    frames, warnings = discover_frames(
        frame_directory,
        [],
        (1200, 1800),
        [[52, 82, 530, 730]],
        [[0, 0]],
    )

    assert [frame["id"] for frame in frames] == ["decorated"]
    assert warnings == []


def test_mostly_opaque_photo_area_is_rejected(tmp_path: Path) -> None:
    frame_directory = tmp_path / "frames"
    frame_directory.mkdir()
    Image.new("RGBA", (1200, 1800), (0, 0, 0, 255)).save(
        frame_directory / "opaque.png"
    )

    frames, warnings = discover_frames(
        frame_directory,
        [],
        (1200, 1800),
        [[52, 82, 530, 730]],
        [[0, 0]],
    )

    assert frames == []
    assert "사진 영역의 투명 비율이 너무 낮습니다" in warnings[0]
    assert f"최소 {MIN_TRANSPARENT_SLOT_RATIO:.0%}" in warnings[0]


def test_frames_follow_numbered_filenames_even_when_config_order_differs(
    tmp_path: Path,
) -> None:
    frame_directory = tmp_path / "frames"
    frame_directory.mkdir()
    names = [
        "11_pink.png", "02_cream.png", "10_gray.png", "01_shepherd.png"
    ]
    for name in names:
        Image.new("RGBA", (1200, 1800), (0, 0, 0, 0)).save(
            frame_directory / name
        )
    configured = [
        {
            "id": "configured_pink",
            "display_name": "핑크",
            "path": frame_directory / "11_pink.png",
        },
        {
            "id": "configured_shepherd",
            "display_name": "양과 목자",
            "path": frame_directory / "01_shepherd.png",
        },
    ]

    frames, warnings = discover_frames(
        frame_directory, configured, (1200, 1800), [[52, 82, 530, 730]], [[0, 0]]
    )

    assert not warnings
    assert [frame["path"].name for frame in frames] == [
        "01_shepherd.png", "02_cream.png", "10_gray.png", "11_pink.png"
    ]
    assert frames[0]["id"] == "configured_shepherd"
    assert frames[0]["display_name"] == "양과 목자"
    assert frames[-1]["id"] == "configured_pink"
