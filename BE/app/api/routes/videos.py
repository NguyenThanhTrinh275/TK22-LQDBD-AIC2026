from pathlib import Path

from fastapi import APIRouter

from app.api.deps import PTSMapperDep, SettingsDep, VideoCatalogDep, VideoMetadataDep
from app.schemas.video import (
    ShotKeyframesResponse,
    VideoKeyframesResponse,
    VideoListResponse,
)
from app.services.catalog import list_video_keyframes
from app.services.media import find_video_path
from app.services.video_metadata import get_fps

router = APIRouter(prefix="/api", tags=["videos"])


@router.get("/video_info/{video_id}")
def get_video_info(video_id: str, settings: SettingsDep, metadata: VideoMetadataDep):
    raw = video_id.strip()
    return {
        "video_id": Path(raw).stem,
        "fps": get_fps(metadata, raw),
        "exists": find_video_path(raw, settings.video_dirs) is not None,
    }


@router.get("/video_keyframes/{video_id}", response_model=VideoKeyframesResponse)
def get_video_keyframes(
    video_id: str,
    settings: SettingsDep,
    metadata: VideoMetadataDep,
    pts_mapper: PTSMapperDep,
):
    real_id, fps, keyframes = list_video_keyframes(
        video_id, settings.keyframe_dirs, metadata, pts_mapper
    )
    return VideoKeyframesResponse(video_id=real_id, fps=fps, keyframes=keyframes)


@router.get("/shot_keyframes/{video_id}", response_model=ShotKeyframesResponse)
def get_shot_keyframes(
    video_id: str,
    settings: SettingsDep,
    metadata: VideoMetadataDep,
    pts_mapper: PTSMapperDep,
    start_frame: int = 0,
    end_frame: int = 999_999_999,
):
    real_id, fps, keyframes = list_video_keyframes(
        video_id, settings.keyframe_dirs, metadata, pts_mapper, start_frame, end_frame
    )
    return ShotKeyframesResponse(
        video_id=real_id,
        fps=fps,
        keyframes=keyframes,
        start_frame=start_frame,
        end_frame=end_frame,
    )


@router.get("/videos", response_model=VideoListResponse)
def get_videos(catalog: VideoCatalogDep):
    return VideoListResponse(videos=catalog)
