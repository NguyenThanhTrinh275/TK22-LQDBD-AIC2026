from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.api.deps import SettingsDep
from app.services.media import (
    extract_frame_from_video,
    find_keyframe_path,
    find_nearest_keyframe_path,
    find_video_path,
    parse_keyframe_url,
)

router = APIRouter(tags=["media"])


@router.get("/video/{video_name:path}")
def serve_video(video_name: str, settings: SettingsDep):
    file_path = find_video_path(video_name, settings.video_dirs)
    if file_path is None:
        raise HTTPException(status_code=404, detail=f"Video '{video_name}' not found")

    media_type = "video/mp4" if file_path.suffix.lower() in (".mp4", ".mov") else None
    return FileResponse(file_path, media_type=media_type)


@router.get("/keyframes/{path:path}")
def serve_keyframe(path: str, settings: SettingsDep):
    # 1. Ảnh có sẵn (thư mục keyframe hoặc ảnh đã cắt lần trước)
    search_dirs = [*settings.keyframe_dirs, settings.extracted_keyframe_dir]
    file_path = find_keyframe_path(path, search_dirs)

    if file_path is None:
        parsed = parse_keyframe_url(path)
        if parsed is not None:
            video_id, frame_idx = parsed
            # 2. Cắt đúng frame từ video
            file_path = extract_frame_from_video(
                video_id, frame_idx, settings.video_dirs, settings.extracted_keyframe_dir
            )
            # 3. Không cắt được -> keyframe gần nhất
            if file_path is None:
                file_path = find_nearest_keyframe_path(video_id, frame_idx, settings.keyframe_dirs)

    if file_path is None:
        raise HTTPException(status_code=404, detail=f"Keyframe '{path}' not found")

    return FileResponse(file_path)