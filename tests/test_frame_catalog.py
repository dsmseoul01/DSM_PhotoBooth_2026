from __future__ import annotations

from pathlib import Path

from PIL import Image

from core.frame_catalog import discover_frames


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


def test_nontransparent_photo_area_is_rejected(tmp_path: Path) -> None:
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
    assert "사진 영역이 완전히 투명하지 않습니다" in warnings[0]
