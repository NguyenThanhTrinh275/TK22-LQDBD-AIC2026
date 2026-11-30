from typing import Annotated

from fastapi import Cookie, Depends, Request
from app.core.config import Settings, get_settings
from app.services.video_metadata import VideoMetadata
from app.schemas.video import VideoSummary
from app.services.shots import ShotIndex
from app.clients.dres import DresClient
from app.services.dres_auth import DRES_COOKIE_NAME
from app.services.dres_session import DresSessionStore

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

def get_dres_client(request: Request) -> DresClient:
    return request.app.state.dres_client


def get_dres_sessions(request: Request) -> DresSessionStore:
    return request.app.state.dres_sessions


DresClientDep = Annotated[DresClient, Depends(get_dres_client)]
DresSessionStoreDep = Annotated[DresSessionStore, Depends(get_dres_sessions)]
# Đọc cookie "aic_dres_session" từ request (không có -> None)
DresCookieDep = Annotated[str | None, Cookie(alias=DRES_COOKIE_NAME)]