from contextlib import asynccontextmanager
from app.services.catalog import load_video_catalog
from fastapi import FastAPI, Request
from app.api.router import api_router
from app.core.config import get_settings
from app.services.video_metadata import load_video_metadata
from app.services.shots import ShotIndex
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.clients.dres import DresApiError, DresClient
from app.services.dres_session import DresSessionStore
from app.services.timing import PTSMapper


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.video_metadata = load_video_metadata(
        settings.video_dirs, settings.video_metadata_path
    )
    print(f"Đã nạp FPS của {len(app.state.video_metadata)} video")
    app.state.video_catalog = load_video_catalog(
        settings.keyframe_dirs, app.state.video_metadata, settings.video_catalog_path
    )
    print(f"Danh mục có {len(app.state.video_catalog)} video")
    
    app.state.shot_index = ShotIndex.from_dir(settings.shot_dir)
    print(f"Đã nạp shot của {len(app.state.shot_index)} video")

    if settings.use_pts_maps:
        app.state.pts_mapper = PTSMapper.from_dirs(settings.map_dirs)
        print(f"timeMs: dùng file map của {len(app.state.pts_mapper)} video")
    else:
        app.state.pts_mapper = PTSMapper()
        print("timeMs: frame / fps (USE_PTS_MAPS=false)")

    app.state.dres_client = DresClient(
        settings.dres_base_url, settings.dres_request_timeout_seconds
    )
    app.state.dres_sessions = DresSessionStore()

    yield 

    app.state.video_metadata = {}
    app.state.video_catalog = []
    app.state.shot_index = ShotIndex({})
    app.state.pts_mapper = PTSMapper()


app = FastAPI(title="AIC 2026 Video Retrieval API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True, 
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)

@app.exception_handler(DresApiError)
async def handle_dres_error(request: Request, exc: DresApiError):
    """Mọi DresApiError chưa bị bắt -> trả JSON {"detail": ...} với mã HTTP tương ứng."""
    status_code = exc.status_code if 400 <= exc.status_code <= 599 else 502
    return JSONResponse(status_code=status_code, content={"detail": exc.message})