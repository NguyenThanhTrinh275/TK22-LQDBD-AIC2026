from fastapi import APIRouter

from app.api.routes import system, media, videos

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(media.router)
api_router.include_router(videos.router)
