from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.services.video_metadata import VideoMetadata
from app.schemas.video import VideoSummary
from app.services.shots import ShotIndex

SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_video_metadata(request: Request) -> VideoMetadata:
    return request.app.state.video_metadata

VideoMetadataDep = Annotated[VideoMetadata, Depends(get_video_metadata)]

def get_video_catalog(request: Request) -> list[VideoSummary]:
    return request.app.state.video_catalog


VideoCatalogDep = Annotated[list[VideoSummary], Depends(get_video_catalog)]

def get_shot_index(request: Request) -> ShotIndex:
    return request.app.state.shot_index


ShotIndexDep = Annotated[ShotIndex, Depends(get_shot_index)]