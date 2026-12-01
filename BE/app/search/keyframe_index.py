"""Danh sách số frame của mọi keyframe theo video, giữ trong RAM (để mở rộng shot nhanh)."""

import bisect
import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

logger = logging.getLogger(__name__)

CACHE_VERSION = 1


def _scan_folder(path: str) -> list[int]:
    indices = []
    for entry in os.scandir(path):
        name = entry.name
        if name.startswith("keyframe_") and name.endswith(".webp"):
            try:
                indices.append(int(name[9:-5]))
            except ValueError:
                continue
    indices.sort()
    return indices


class KeyframeIndex:
    def __init__(self, keyframes: dict[str, list[int]] | None = None):
        self._keyframes = keyframes or {}

    @classmethod
    def build(cls, keyframe_dirs: list[Path], cache_path: Path | None = None) -> "KeyframeIndex":
        """Quét thư mục keyframe; thư mục video không đổi (mtime) thì dùng lại cache."""
        cached: dict = {}
        if cache_path is not None:
            try:
                data = json.loads(cache_path.read_text(encoding="utf-8"))
                if data.get("version") == CACHE_VERSION:
                    cached = data.get("videos", {})
            except (OSError, ValueError, TypeError):
                pass

        entries: list[tuple[str, str, int]] = []
        seen: set[str] = set()
        for base in keyframe_dirs:
            if not base.is_dir():
                continue
            for entry in os.scandir(base):
                if entry.is_dir() and entry.name not in seen:
                    seen.add(entry.name)
                    entries.append((entry.name, entry.path, entry.stat().st_mtime_ns))

        def process(item: tuple[str, str, int]) -> tuple[str, int, list[int]]:
            video_id, path, mtime_ns = item
            hit = cached.get(video_id)
            if hit and hit.get("mtime_ns") == mtime_ns:
                return video_id, mtime_ns, hit.get("indices", [])
            return video_id, mtime_ns, _scan_folder(path)

        with ThreadPoolExecutor(max_workers=min(16, os.cpu_count() or 4)) as pool:
            results = list(pool.map(process, entries))

        keyframes = {video_id: indices for video_id, _, indices in results}
        if cache_path is not None and results:
            try:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                tmp = cache_path.with_suffix(".tmp")
                payload = {
                    "version": CACHE_VERSION,
                    "videos": {vid: {"mtime_ns": mtime, "indices": idx} for vid, mtime, idx in results},
                }
                tmp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
                os.replace(tmp, cache_path)
            except OSError as exc:
                logger.warning("Không ghi được cache keyframe: %s", exc)
        return cls(keyframes)

    def __len__(self) -> int:
        return len(self._keyframes)

    def __contains__(self, video_id: str) -> bool:
        return video_id in self._keyframes

    def of(self, video_id: str) -> list[int]:
        return self._keyframes.get(video_id, [])

    def in_range(self, video_id: str, start_frame: int, end_frame: int) -> list[int]:
        """Các keyframe trong [start_frame, end_frame], tìm nhị phân."""
        frames = self._keyframes.get(video_id)
        if not frames:
            return []
        return frames[bisect.bisect_left(frames, start_frame) : bisect.bisect_right(frames, end_frame)]

    def nearest(self, video_id: str, frame_idx: int) -> int | None:
        frames = self._keyframes.get(video_id)
        if not frames:
            return None
        pos = bisect.bisect_left(frames, frame_idx)
        candidates = [frames[i] for i in (pos - 1, pos) if 0 <= i < len(frames)]
        return min(candidates, key=lambda f: abs(f - frame_idx))
