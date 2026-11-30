import re
from pathlib import Path

import cv2

SUPPORTED_VIDEO_EXTS = (".mp4", ".mov", ".avi", ".mkv", ".webm")
ALL_VIDEO_EXTS = SUPPORTED_VIDEO_EXTS + tuple(ext.upper() for ext in SUPPORTED_VIDEO_EXTS)

# "L21_V001/keyframe_123.webp" -> nhóm 1 = "L21_V001", nhóm 2 = "123"
KEYFRAME_URL_RE = re.compile(r"^([\w-]+)/keyframe_(\d+)\.webp$")
# "keyframe_123.webp" -> nhóm 1 = "123"
KEYFRAME_FILE_RE = re.compile(r"^keyframe_(\d+)\.webp$")

def stem_variants(stem: str) -> list[str]:
    """L21_V001 -> [L21_V001, L21-V001, L21_V001]"""
    return [stem, stem.replace("_", "-"), stem.replace("-", "_")]


def find_video_path(video_name: str, video_dirs: list[Path]) -> Path | None:
    stem = Path(video_name).stem

    for video_dir in video_dirs:
        if not video_dir.is_dir():
            continue
        base = video_dir.resolve()

        # 1. Đúng tên file, nhưng phải nằm TRONG thư mục video
        direct = (base / video_name).resolve()
        if direct.is_relative_to(base) and direct.is_file():
            return direct

        # 2. Chỉ có mã video: thử các biến thể tên + đuôi file
        for name in stem_variants(stem):
            for ext in ALL_VIDEO_EXTS:
                candidate = base / f"{name}{ext}"
                if candidate.is_file():
                    return candidate

    return None



def find_keyframe_path(path: str, keyframe_dirs: list[Path]) -> Path | None:
    """'L21_V001/keyframe_0.webp' -> đường dẫn thật của ảnh (hoặc None)."""
    parts = path.strip("/").split("/", 1)
    if len(parts) == 2:
        folder, filename = parts
        sub_dirs = stem_variants(folder)
    else:
        sub_dirs = [""]
        filename = parts[0]

    for keyframe_dir in keyframe_dirs:
        if not keyframe_dir.is_dir():
            continue
        base = keyframe_dir.resolve()

        for sub_dir in sub_dirs:
            candidate = (base / sub_dir / filename).resolve()
            if candidate.is_relative_to(base) and candidate.is_file():
                return candidate

    return None


def parse_keyframe_url(path: str) -> tuple[str, int] | None:
    """'L21_V001/keyframe_123.webp' -> ('L21_V001', 123). Sai dạng -> None."""
    match = KEYFRAME_URL_RE.match(path.strip("/"))
    if match is None:
        return None
    return match.group(1), int(match.group(2))


def find_keyframe_dir(video_id: str, keyframe_dirs: list[Path]) -> Path | None:
    for keyframe_dir in keyframe_dirs:
        for name in stem_variants(video_id):
            candidate = keyframe_dir / name
            if candidate.is_dir():
                return candidate
    return None


def extract_frame_from_video(
    video_id: str, frame_idx: int, video_dirs: list[Path], cache_dir: Path
) -> Path | None:
    """Cắt đúng frame từ video, lưu thành webp trong cache. Lần sau dùng lại file cache."""
    cache_file = cache_dir / video_id / f"keyframe_{frame_idx}.webp"
    if cache_file.is_file():
        return cache_file

    video_path = find_video_path(video_id, video_dirs)
    if video_path is None:
        return None

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return None
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ok, frame = cap.read()
        if not ok or frame is None:
            return None

        cache_file.parent.mkdir(parents=True, exist_ok=True)
        if cv2.imwrite(str(cache_file), frame, [cv2.IMWRITE_WEBP_QUALITY, 85]):
            return cache_file
    except Exception as exc:
        print(f"Warning: không cắt được frame {frame_idx} của {video_id}: {exc}")
    finally:
        cap.release()
    return None


def find_nearest_keyframe_path(
    video_id: str, frame_idx: int, keyframe_dirs: list[Path]
) -> Path | None:
    """Trả về ảnh keyframe có số frame gần frame_idx nhất."""
    folder = find_keyframe_dir(video_id, keyframe_dirs)
    if folder is None:
        return None

    best_path: Path | None = None
    best_distance: int | None = None
    for file in folder.iterdir():
        match = KEYFRAME_FILE_RE.match(file.name)
        if match is None:
            continue
        distance = abs(int(match.group(1)) - frame_idx)
        if best_distance is None or distance < best_distance:
            best_path, best_distance = file, distance

    return best_path


def list_keyframe_indices(folder: Path) -> list[int]:
    """Số frame của mọi ảnh keyframe_<số>.webp trong thư mục, xếp tăng dần."""
    indices: list[int] = []
    for file in folder.iterdir():
        match = KEYFRAME_FILE_RE.match(file.name)
        if match is not None:
            indices.append(int(match.group(1)))
    return sorted(indices)