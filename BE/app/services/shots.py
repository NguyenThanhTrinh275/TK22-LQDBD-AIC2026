import bisect
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# 1 shot = (frame bắt đầu, frame kết thúc), ví dụ (63, 331)
Shot = tuple[int, int]


class ShotIndex:
    """Ranh giới shot (AutoShot) của mọi video, tra cứu nhanh frame thuộc shot nào."""

    def __init__(self, shots: dict[str, list[Shot]]):
        self._shots = shots
        # Danh sách frame bắt đầu của từng shot, để tìm kiếm nhị phân
        self._starts = {video_id: [start for start, _ in items] for video_id, items in shots.items()}

    @classmethod
    def from_dir(cls, shot_dir: Path) -> "ShotIndex":
        """Đọc mọi file *.json trong data/shot: {"L21_V001.mp4": [[0, 62], [63, 331], ...]}"""
        shots: dict[str, list[Shot]] = {}
        if not shot_dir.is_dir():
            logger.warning("Không có thư mục shot: %s", shot_dir)
            return cls(shots)

        for file in sorted(shot_dir.glob("*.json")):
            try:
                data = json.loads(file.read_text())
            except (OSError, json.JSONDecodeError) as exc:
                logger.error("Lỗi đọc %s: %s", file.name, exc)
                continue
            for video_key, boundaries in data.items():
                video_id = video_key.split(".")[0]  # "L21_V001.mp4" -> "L21_V001"
                shots[video_id] = sorted((int(s), int(e)) for s, e in boundaries)
        return cls(shots)

    def __len__(self) -> int:
        return len(self._shots)

    def shots_of(self, video_id: str) -> list[Shot]:
        return self._shots.get(video_id, [])

    def find_shot_idx(self, video_id: str, frame: int) -> int:
        """Số thứ tự (từ 0) của shot chứa frame, -1 nếu không thuộc shot nào."""
        starts = self._starts.get(video_id)
        if not starts:
            return -1
        idx = bisect.bisect_right(starts, frame) - 1
        if idx >= 0 and frame <= self._shots[video_id][idx][1]:
            return idx
        return -1

    def find_shot(self, video_id: str, frame: int) -> Shot | None:
        idx = self.find_shot_idx(video_id, frame)
        return self._shots[video_id][idx] if idx >= 0 else None

    def same_shot(self, video_id: str, frame_a: int, frame_b: int) -> bool:
        idx = self.find_shot_idx(video_id, frame_a)
        return idx >= 0 and idx == self.find_shot_idx(video_id, frame_b)


if __name__ == "__main__":
    # Thử: uv run python -m app.services.shots L21_V009 100
    import sys

    from app.core.config import get_settings

    index = ShotIndex.from_dir(get_settings().shot_dir)
    video_id, frame = sys.argv[1], int(sys.argv[2])
    print(f"Đã nạp shot của {len(index)} video")
    print(f"{video_id} có {len(index.shots_of(video_id))} shot")
    print(f"Frame {frame} thuộc shot số {index.find_shot_idx(video_id, frame)}: {index.find_shot(video_id, frame)}")