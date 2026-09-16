from pathlib import Path

from core.photo_selection import PhotoSelection


def test_selection_preserves_order_and_limits_to_four() -> None:
    photos = [Path(f"photo_{index}.jpg") for index in range(6)]
    selection = PhotoSelection(photos, required_count=4)

    assert selection.toggle(4)
    assert selection.toggle(1)
    assert selection.toggle(5)
    assert selection.toggle(2)
    assert selection.is_complete
    assert selection.selected_indices == (4, 1, 5, 2)
    assert selection.selected_photos == [photos[4], photos[1], photos[5], photos[2]]
    assert [selection.selection_number(index) for index in (4, 1, 5, 2)] == [
        1,
        2,
        3,
        4,
    ]
    assert not selection.toggle(3)
    assert selection.selected_indices == (4, 1, 5, 2)


def test_selected_photo_can_be_removed_and_replaced() -> None:
    photos = [Path(f"photo_{index}.jpg") for index in range(5)]
    selection = PhotoSelection(photos, required_count=4)
    for index in (0, 1, 2, 3):
        selection.toggle(index)

    assert selection.toggle(1)
    assert not selection.is_complete
    assert [selection.selection_number(index) for index in (0, 2, 3)] == [1, 2, 3]
    assert selection.toggle(4)
    assert selection.selected_indices == (0, 2, 3, 4)
    assert selection.selection_number(4) == 4
