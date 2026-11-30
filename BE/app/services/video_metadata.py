import json
import logging
from pathlib import Path

import cv2

from app.services.media import SUPPORTED_VIDEO_EXTS, stem_variants

logger = logging.getLogger(__name__)

DEFAULT_FPS = 25.0

# {"L21_V001": {"fps": 25.0}, ...}
VideoMetadata = dict[str, dict[str, float]]


def read_fps(video_path: Path) -> float:
    """Đọc FPS của 1 video. Lỗi hoặc FPS = 0 -> DEFAULT_FPS."""
    cap = cv2.VideoCapture(str(video_path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) if cap.isOpened() else 0.0
    finally:
        cap.release()

    if fps <= 0:
        return DEFAULT_FPS
    fps = round(fps, 3)
    if abs(fps - round(fps)) < 0.005:  # 25.001 -> 25.0
        fps = float(round(fps))
    return fps


def generate_video_metadata(
    video_dirs: list[Path], metadata_path: Path, force_rescan: bool = False
) -> VideoMetadata:
    """Quét các thư mục video, đọc FPS của video MỚI rồi ghi ra file JSON."""
    metadata: VideoMetadata = {}
    if not force_rescan and metadata_path.is_file():
        try:
            metadata = json.loads(metadata_path.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Không đọc được %s, quét lại từ đầu: %s", metadata_path, exc)

    scanned = 0
    for video_dir in video_dirs:
        if not video_dir.is_dir():
            continue
        for file in sorted(video_dir.iterdir()):
            if file.suffix.lower() not in SUPPORTED_VIDEO_EXTS:
                continue
            video_id = file.stem
            if video_id in metadata and not force_rescan:
                continue
            metadata[video_id] = {"fps": read_fps(file)}
            scanned += 1

    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(json.dumps(metadata, indent=4))
    logger.info("Đã lưu metadata: %d video (mới quét: %d)", len(metadata), scanned)
    return metadata


def load_video_metadata(video_dirs: list[Path], metadata_path: Path) -> VideoMetadata:
    """Đọc file JSON. Chưa có file thì quét video để tạo."""
    if not metadata_path.is_file():
        logger.info("Chưa có %s, đang tạo...", metadata_path)
        return generate_video_metadata(video_dirs, metadata_path)
    return json.loads(metadata_path.read_text())


def get_fps(metadata: VideoMetadata, video_id: str) -> float:
    """Tìm FPS theo mã video, thử cả L21_V001 / L21-V001 và có/không đuôi file."""
    raw = video_id.strip()
    for key in (*stem_variants(Path(raw).stem), raw):
        entry = metadata.get(key)
        if entry and "fps" in entry:
            return entry["fps"]
    return DEFAULT_FPS


if __name__ == "__main__":
    from app.core.config import get_settings

    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    generate_video_metadata(settings.video_dirs, settings.video_metadata_path)