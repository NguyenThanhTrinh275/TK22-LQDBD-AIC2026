from contextlib import asynccontextmanager
from app.services.catalog import load_video_catalog
from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import get_settings
from app.services.video_metadata import load_video_metadata
from app.services.shots import ShotIndex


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

    yield 

    app.state.video_metadata = {}
    app.state.video_catalog = []
    app.state.shot_index = ShotIndex({})


app = FastAPI(title="AIC 2026 Video Retrieval API", lifespan=lifespan)
app.include_router(api_router)