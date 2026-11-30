"""Đổi số frame sang thời điểm (mili giây) trong video.

Mặc định: timeMs = frame / fps * 1000, giống BE cũ.
Bật USE_PTS_MAPS=true trong .env để dùng bảng frame -> giây trong data/maps/*.csv
(nội suy tuyến tính giữa 2 mốc gần nhất). Hữu ích với video có FPS không đều.
Hiện file map trong data/maps chỉ là frame / fps làm tròn 0,01 giây nên không cần bật.
"""

import bisect
import csv
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Tên cột chấp nhận: định dạng BE cũ mong đợi và định dạng file thật trong data/maps
FRAME_COLUMNS = ("frame_idx", "FrameID")
SECONDS_COLUMNS = ("pts_time", "Seconds")
# Các khoá có thể chứa số frame trong 1 kết quả tìm kiếm
FRAME_KEYS = ("keyframe_index", "keyframe_idx", "frame_idx", "frameId")
NESTED_KEYS = ("frames", "display_frames", "temporal_sequence")


def frame_to_ms(frame_idx: int, fps: float) -> int:
    """Đổi số frame sang mili giây: 1500 frame / 30 fps = 50000 ms."""
    if fps <= 0:
        fps = 25.0
    return max(0, round(frame_idx / fps * 1000))


class PTSMap:
    """Bảng mốc (frame, giây) của 1 video, xếp tăng dần theo frame."""

    def __init__(self, frames: list[int], seconds: list[float], fps: float | None):
        self.frames = frames
        self.seconds = seconds
        self.fps = fps  # FPS ghi trong file (nếu có cột fps)

    def seconds_at(self, frame_idx: int, fallback_fps: float) -> float:
        idx = bisect.bisect_right(self.frames, frame_idx) - 1
        if idx < 0:
            return self.seconds[0]
        if idx >= len(self.frames) - 1:  # sau mốc cuối: đi tiếp theo FPS
            fps = self.fps or fallback_fps
            return self.seconds[-1] + (frame_idx - self.frames[-1]) / fps
        f1, f2 = self.frames[idx], self.frames[idx + 1]
        s1, s2 = self.seconds[idx], self.seconds[idx + 1]
        if f2 == f1:
            return s1
        return s1 + (frame_idx - f1) / (f2 - f1) * (s2 - s1)


def _pick_column(fieldnames: list[str], options: tuple[str, ...]) -> str | None:
    return next((name for name in options if name in fieldnames), None)


def read_pts_map(csv_file: Path) -> PTSMap | None:
    with csv_file.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        frame_col = _pick_column(fieldnames, FRAME_COLUMNS)
        seconds_col = _pick_column(fieldnames, SECONDS_COLUMNS)
        if frame_col is None or seconds_col is None:
            raise ValueError(f"thiếu cột frame/giây, chỉ có {fieldnames}")
        rows = []
        fps = None
        for row in reader:
            rows.append((int(row[frame_col]), float(row[seconds_col])))
            if row.get("fps"):
                fps = float(row["fps"])
    if not rows:
        return None
    rows.sort()
    return PTSMap([f for f, _ in rows], [s for _, s in rows], fps if fps and fps > 0 else None)


class PTSMapper:
    def __init__(self, maps: dict[str, PTSMap] | None = None):
        self._maps = maps or {}

    @classmethod
    def from_dirs(cls, map_dirs: list[Path]) -> "PTSMapper":
        """Đọc mọi file *.csv. Tên file: L21_V001.csv hoặc L21_V001_map.csv."""
        maps: dict[str, PTSMap] = {}
        for map_dir in map_dirs:
            if not map_dir.is_dir():
                continue
            for csv_file in sorted(map_dir.glob("*.csv")):
                video_id = csv_file.stem.removesuffix("_map")
                try:
                    pts_map = read_pts_map(csv_file)
                except (OSError, ValueError) as exc:
                    logger.warning("Bỏ qua file map %s: %s", csv_file.name, exc)
                    continue
                if pts_map is not None:
                    maps.setdefault(video_id, pts_map)
        return cls(maps)

    def __len__(self) -> int:
        return len(self._maps)

    def _find(self, video_id: str) -> PTSMap | None:
        raw = Path(video_id.strip()).stem
        for key in (raw, raw.replace("-", "_"), raw.replace("_", "-"), raw.upper(), raw.lower()):
            if key in self._maps:
                return self._maps[key]
        return None

    def time_ms(self, video_id: str, frame_idx: int, fps: float) -> int:
        """Có bảng map -> nội suy theo bảng; không có -> frame / fps."""
        fps = fps if fps > 0 else 25.0
        pts_map = self._find(video_id)
        if pts_map is None:
            return frame_to_ms(frame_idx, fps)
        return max(0, round(pts_map.seconds_at(frame_idx, fps) * 1000))

    def annotate(self, item: dict[str, Any], default_fps: float = 25.0) -> dict[str, Any]:
        """Gắn fps + timeMs vào 1 kết quả tìm kiếm (và các frame lồng bên trong). Dùng cho /search."""
        video_id = str(item.get("video_id") or item.get("videoId") or "")
        fps = float(item.get("fps") or default_fps)
        if fps <= 0:
            fps = 25.0
        pts_map = self._find(video_id)
        if pts_map is not None and pts_map.fps:
            fps = pts_map.fps
        item["fps"] = fps
        self._annotate_frame(item, video_id, fps)

        for key in NESTED_KEYS:
            for sub_item in item.get(key) or []:
                if isinstance(sub_item, dict):
                    sub_video_id = str(sub_item.get("video_id") or sub_item.get("videoId") or video_id)
                    sub_item["fps"] = fps
                    self._annotate_frame(sub_item, sub_video_id, fps)
        return item

    def _annotate_frame(self, item: dict[str, Any], video_id: str, fps: float) -> None:
        frame = next((item[key] for key in FRAME_KEYS if item.get(key) is not None), None)
        if frame is None:
            return
        try:
            frame_idx = int(frame)
        except (TypeError, ValueError):
            return
        item["keyframe_index"] = frame_idx
        item["timeMs"] = self.time_ms(video_id, frame_idx, fps)


if __name__ == "__main__":
    # So sánh 2 cách tính: uv run python -m app.services.timing L21_V001 1500
    import sys

    from app.core.config import get_settings
    from app.services.video_metadata import get_fps, load_video_metadata

    settings = get_settings()
    video_id, frame = sys.argv[1], int(sys.argv[2])
    fps = get_fps(load_video_metadata(settings.video_dirs, settings.video_metadata_path), video_id)
    mapper = PTSMapper.from_dirs(settings.map_dirs)
    print(f"Đọc được map của {len(mapper)} video")
    print(f"{video_id} frame {frame}, fps {fps}")
    print("  frame / fps :", frame_to_ms(frame, fps), "ms")
    print("  theo file map:", mapper.time_ms(video_id, frame, fps), "ms")
