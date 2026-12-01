import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.clients.dres import DresApiError, DresClient
from app.clients.es import create_es_client
from app.clients.qdrant import create_qdrant_client
from app.core.config import get_settings
from app.search.encoders import EncoderRegistry
from app.search.engine import SearchEngine
from app.search.keyframe_index import KeyframeIndex
from app.services.catalog import load_video_catalog
from app.services.dres_session import DresSessionStore
from app.services.shots import ShotIndex
from app.services.storage import es_status, print_storage_warnings, qdrant_status
from app.services.timing import PTSMapper
from app.services.video_metadata import load_video_metadata

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for _noisy in ("elastic_transport", "httpx"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    # Dữ liệu trên đĩa
    app.state.video_metadata = load_video_metadata(settings.video_dirs, settings.video_metadata_path)
    logger.info("Đã nạp FPS của %d video", len(app.state.video_metadata))
    app.state.video_catalog = load_video_catalog(
        settings.keyframe_dirs, app.state.video_metadata, settings.video_catalog_path
    )
    logger.info("Danh mục có %d video", len(app.state.video_catalog))
    app.state.shot_index = ShotIndex.from_dir(settings.shot_dir)
    logger.info("Đã nạp shot của %d video", len(app.state.shot_index))
    app.state.keyframe_index = KeyframeIndex.build(settings.keyframe_dirs, settings.keyframe_index_path)
    logger.info("Đã lập chỉ mục keyframe của %d video", len(app.state.keyframe_index))

    if settings.use_pts_maps:
        app.state.pts_mapper = PTSMapper.from_dirs(settings.map_dirs)
        logger.info("timeMs: dùng file map của %d video", len(app.state.pts_mapper))
    else:
        app.state.pts_mapper = PTSMapper()
        logger.info("timeMs: frame / fps (USE_PTS_MAPS=false)")

    # Qdrant + Elasticsearch
    app.state.qdrant = create_qdrant_client(settings.qdrant_host_url)
    app.state.es = create_es_client(settings.es_host_url)
    print_storage_warnings(
        qdrant_status(app.state.qdrant, settings.qdrant_collections),
        es_status(app.state.es, settings.es_indexes),
    )

    # Model text: nạp nền để API (danh mục, video, DRES) dùng được ngay
    hf_token = settings.hf_token.get_secret_value() if settings.hf_token else None
    app.state.encoders = EncoderRegistry(settings.text_encoders, settings.resolved_device, hf_token)
    if settings.load_encoders_on_startup:
        app.state.encoders.start_background_load()
    else:
        app.state.encoders.finished = True
        logger.warning("LOAD_ENCODERS_ON_STARTUP=false: không nạp model, chỉ lọc OCR/lời nói/đối tượng được")

    app.state.search_engine = SearchEngine(
        settings,
        app.state.qdrant,
        app.state.es,
        app.state.encoders,
        app.state.shot_index,
        app.state.keyframe_index,
        app.state.video_metadata,
    )

    # DRES
    app.state.dres_client = DresClient(settings.dres_base_url, settings.dres_request_timeout_seconds)
    app.state.dres_sessions = DresSessionStore()

    yield

    app.state.qdrant.close()
    app.state.es.close()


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
