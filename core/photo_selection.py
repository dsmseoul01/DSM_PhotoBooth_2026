from __future__ import annotations

from pathlib import Path


class PhotoSelection:
    """Keeps an ordered, limited selection independent from Qt widgets."""

    def __init__(self, photos: list[Path], required_count: int = 4) -> None:
        if required_count < 1:
            raise ValueError("required_count는 1 이상이어야 합니다.")
        if len(photos) < required_count:
            raise ValueError("선택에 필요한 사진 수가 부족합니다.")
        self.photos = list(photos)
        self.required_count = required_count
        self._selected_indices: list[int] = []

    @property
    def selected_indices(self) -> tuple[int, ...]:
        return tuple(self._selected_indices)

    @property
    def selected_photos(self) -> list[Path]:
        return [self.photos[index] for index in self._selected_indices]

    @property
    def is_complete(self) -> bool:
        return len(self._selected_indices) == self.required_count

    def selection_number(self, index: int) -> int | None:
        try:
            return self._selected_indices.index(index) + 1
        except ValueError:
            return None

    def toggle(self, index: int) -> bool:
        if not 0 <= index < len(self.photos):
            raise IndexError("사진 인덱스가 범위를 벗어났습니다.")
        if index in self._selected_indices:
            self._selected_indices.remove(index)
            return True
        if self.is_complete:
            return False
        self._selected_indices.append(index)
        return True
