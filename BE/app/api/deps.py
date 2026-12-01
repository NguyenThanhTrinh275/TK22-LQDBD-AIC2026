from typing import Annotated

from elasticsearch import Elasticsearch
from fastapi import Cookie, Depends, HTTPException, Request
from qdrant_client import QdrantClient

from app.core.config import Settings, get_settings
from app.services.video_metadata import VideoMetadata
from app.schemas.video import VideoSummary
from app.services.shots import ShotIndex
from app.clients.dres import DresClient
from app.services.dres_auth import DRES_COOKIE_NAME
from app.services.dres_session import DresSession, DresSessionStore
from app.services.timing import PTSMapper
from app.search.encoders import EncoderRegistry
from app.search.engine import SearchEngine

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


def get_pts_mapper(request: Request) -> PTSMapper:
    return request.app.state.pts_mapper


PTSMapperDep = Annotated[PTSMapper, Depends(get_pts_mapper)]

def get_dres_client(request: Request) -> DresClient:
    return request.app.state.dres_client


def get_dres_sessions(request: Request) -> DresSessionStore:
    return request.app.state.dres_sessions


DresClientDep = Annotated[DresClient, Depends(get_dres_client)]
DresSessionStoreDep = Annotated[DresSessionStore, Depends(get_dres_sessions)]
# Đọc cookie "aic_dres_session" từ request (không có -> None)
DresCookieDep = Annotated[str | None, Cookie(alias=DRES_COOKIE_NAME)]


def get_current_dres_session(
    store: DresSessionStoreDep, local_id: DresCookieDep = None
) -> DresSession:
    """Route nào cần đăng nhập DRES thì dùng dependency này: chưa đăng nhập -> 401."""
    session = store.get(local_id)
    if session is None:
        raise HTTPException(401, "Phiên DRES không tồn tại hoặc đã hết hạn")
    return session


CurrentDresSessionDep = Annotated[DresSession, Depends(get_current_dres_session)]


def get_qdrant(request: Request) -> QdrantClient:
    return request.app.state.qdrant


def get_es(request: Request) -> Elasticsearch:
    return request.app.state.es


def get_encoders(request: Request) -> EncoderRegistry:
    return request.app.state.encoders


def get_search_engine(request: Request) -> SearchEngine:
    return request.app.state.search_engine


QdrantDep = Annotated[QdrantClient, Depends(get_qdrant)]
ElasticsearchDep = Annotated[Elasticsearch, Depends(get_es)]
EncoderRegistryDep = Annotated[EncoderRegistry, Depends(get_encoders)]
SearchEngineDep = Annotated[SearchEngine, Depends(get_search_engine)]
