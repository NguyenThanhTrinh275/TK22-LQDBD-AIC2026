from fastapi import APIRouter

from app.api.deps import ElasticsearchDep, EncoderRegistryDep, QdrantDep, SettingsDep
from app.services.storage import es_status, qdrant_status

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health_check(settings: SettingsDep, qdrant: QdrantDep, es: ElasticsearchDep, encoders: EncoderRegistryDep):
    return {
        "status": "ok",
        # Giống BE cũ: True khi đã tìm kiếm được (đã nạp xong model)
        "system_ready": encoders.finished and bool(encoders.available()),
        "data_dir_exists": settings.data_root.is_dir(),
        "encoders": encoders.status(),
        "qdrant": qdrant_status(qdrant, settings.qdrant_collections),
        "elasticsearch": es_status(es, settings.es_indexes),
    }
