import json
import logging
from pathlib import Path

from pydantic import ValidationError

from app.schemas.video import KeyframeItem, VideoSummary
from app.services.media import find_keyframe_dir, list_keyframe_indices
from app.services.timing import PTSMapper
from app.services.video_metadata import VideoMetadata, get_fps

logger = logging.getLogger(__name__)


def list_video_keyframes(
    video_id: str,
    keyframe_dirs: list[Path],
    metadata: VideoMetadata,
    pts_mapper: PTSMapper,
    start_frame: int = 0,
    end_frame: int | None = None,
) -> tuple[str, float, list[KeyframeItem]]:
    """Trả về (mã video thật, fps, danh sách keyframe trong khoảng [start_frame, end_frame])."""
    raw = video_id.strip()
    base_id = Path(raw).stem
    fps = get_fps(metadata, raw)

    folder = find_keyframe_dir(base_id, keyframe_dirs)
    if folder is None:
        return base_id, fps, []

    real_id = folder.name
    keyframes = [
        KeyframeItem(
            video_id=real_id,
            keyframe_index=idx,
            fps=fps,
            timeMs=pts_mapper.time_ms(real_id, idx, fps),
        )
        for idx in list_keyframe_indices(folder)
        if idx >= start_frame and (end_frame is None or idx <= end_frame)
    ]
    return real_id, fps, keyframes


def scan_all_videos(keyframe_dirs: list[Path], metadata: VideoMetadata) -> list[VideoSummary]:
    """Mỗi thư mục con trong thư mục keyframe = 1 video. Xếp theo mã video."""
    videos: dict[str, VideoSummary] = {}
    for keyframe_dir in keyframe_dirs:
        if not keyframe_dir.is_dir():
            continue
        for folder in keyframe_dir.iterdir():
            if not folder.is_dir() or folder.name in videos:
                continue
            indices = list_keyframe_indices(folder)
            videos[folder.name] = VideoSummary(
                video_id=folder.name,
                fps=get_fps(metadata, folder.name),
                keyframe_count=len(indices),
                first_keyframe=f"keyframe_{indices[0]}.webp" if indices else None,
            )
    return sorted(videos.values(), key=lambda video: video.video_id)


def save_video_catalog(videos: list[VideoSummary], catalog_path: Path) -> None:
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    data = [video.model_dump() for video in videos]
    catalog_path.write_text(json.dumps(data), encoding="utf-8")


def load_video_catalog(
    keyframe_dirs: list[Path], metadata: VideoMetadata, catalog_path: Path
) -> list[VideoSummary]:
    """Có file cache thì đọc, không thì quét thư mục keyframe rồi lưu cache."""
    if catalog_path.is_file():
        try:
            data = json.loads(catalog_path.read_text(encoding="utf-8"))
            videos = [VideoSummary.model_validate(item) for item in data]
            if videos:
                return videos
        except (OSError, json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Cache danh mục video bị lỗi, quét lại: %s", exc)

    videos = scan_all_videos(keyframe_dirs, metadata)
    if videos:
        save_video_catalog(videos, catalog_path)
    return videos


if __name__ == "__main__":
    from app.core.config import get_settings
    from app.services.video_metadata import load_video_metadata

    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    metadata = load_video_metadata(settings.video_dirs, settings.video_metadata_path)
    videos = scan_all_videos(settings.keyframe_dirs, metadata)
    save_video_catalog(videos, settings.video_catalog_path)
    logger.info("Đã lưu danh mục %d video vào %s", len(videos), settings.video_catalog_path)