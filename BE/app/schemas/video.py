from pydantic import BaseModel


class KeyframeItem(BaseModel):
    video_id: str
    keyframe_index: int
    fps: float
    timeMs: int


class VideoKeyframesResponse(BaseModel):
    video_id: str
    fps: float
    keyframes: list[KeyframeItem]


class ShotKeyframesResponse(VideoKeyframesResponse):
    start_frame: int
    end_frame: int
    
class VideoSummary(BaseModel):
    video_id: str
    fps: float
    keyframe_count: int
    first_keyframe: str | None = None


class VideoListResponse(BaseModel):
    videos: list[VideoSummary]