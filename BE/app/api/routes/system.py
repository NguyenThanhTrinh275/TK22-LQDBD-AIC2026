from fastapi import APIRouter

from app.api.deps import SettingsDep

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health_check(settings: SettingsDep):
    return {
        "status": "ok",
        "data_dir_exists": settings.data_root.is_dir(),
    }