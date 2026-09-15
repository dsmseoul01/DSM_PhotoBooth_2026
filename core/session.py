from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class PhotoSession:
    session_id: str
    directory: Path

    def original_path(self, number: int) -> Path:
        return self.directory / f"original_{number:02d}.jpg"

    @property
    def result_path(self) -> Path:
        return self.directory / "result.jpg"


class SessionManager:
    def __init__(self, root: Path) -> None:
        self.root = root

    def create(self) -> PhotoSession:
        self.root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        for _ in range(10):
            session_id = f"{timestamp}_{uuid4().hex[:6]}"
            directory = self.root / session_id
            try:
                directory.mkdir()
                return PhotoSession(session_id, directory)
            except FileExistsError:
                continue
        raise RuntimeError("고유한 촬영 세션 폴더를 만들 수 없습니다.")

    def latest_result(self) -> Path | None:
        if not self.root.exists():
            return None
        results = [path for path in self.root.glob("*/result.jpg") if path.is_file()]
        return max(results, key=lambda path: path.stat().st_mtime, default=None)
