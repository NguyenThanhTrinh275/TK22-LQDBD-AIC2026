import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from app.api.deps import PTSMapperDep, SearchEngineDep, SettingsDep, VideoMetadataDep
from app.core.config import CAPTION_MODEL
from app.schemas.search import OCRSearchQuery, SearchQuery
from app.search.engine import SearchEngine
from app.search.filters import parse_objects, parse_text_items
from app.services.timing import PTSMapper
from app.services.video_metadata import VideoMetadata, get_fps

logger = logging.getLogger(__name__)

router = APIRouter(tags=["search"])


def parse_text_queries(items: list[Any] | None) -> list[dict[str, Any]]:
    """Bỏ hành động không có mô tả; chuỗi -> {"text": ...}; chuẩn hoá objects (count -> min/max)."""
    valid = []
    for item in items or []:
        if isinstance(item, str) and item.strip():
            valid.append({"text": item.strip()})
        elif isinstance(item, dict) and str(item.get("text", "")).strip():
            q = dict(item)
            q["text"] = str(q["text"]).strip()
            if q.get("objects") is not None:
                q["objects"] = parse_objects(q["objects"]) or []
            valid.append(q)
    return valid


def resolve_models(models: list[str] | None, default_model: str) -> list[str]:
    if models and "all" in models:
        return ["all"]
    if models:
        return models
    return [default_model]


def ensure_encoders_ready(engine: SearchEngine, need_vision: bool, need_caption: bool) -> None:
    """Chưa nạp xong model -> 503 để FE báo người dùng chờ."""
    encoders = engine.encoders
    missing = []
    if need_vision and not engine.available_vision_models():
        missing.append("model ảnh (SigLIP2, ...)")
    if need_caption and CAPTION_MODEL not in encoders:
        missing.append(CAPTION_MODEL)
    if not missing:
        return
    if not encoders.finished:
        loading = f" (đang nạp {encoders.loading})" if encoders.loading else ""
        raise HTTPException(503, f"Model đang được nạp, thử lại sau ít phút{loading}")
    raise HTTPException(503, f"Chưa nạp được {', '.join(missing)}. Xem log BE / biến TEXT_ENCODERS.")


def annotate(results: list[dict[str, Any]], metadata: VideoMetadata, pts_mapper: PTSMapper) -> list[dict[str, Any]]:
    """Gắn fps + timeMs cho kết quả (và các frame lồng bên trong)."""
    for item in results:
        video_id = item.get("video_id")
        fps = get_fps(metadata, video_id) if video_id else 25.0
        pts_mapper.annotate(item, default_fps=fps)
    return results


def run_search(query: SearchQuery, engine: SearchEngine, default_model: str, caption_weight_default: float):
    text_queries = parse_text_queries(query.text_queries)
    audio = parse_text_items(query.audio) or None
    ocr = parse_text_items(query.ocr_query) or None
    text_filters = parse_text_items(query.text_filters) or None
    objects = parse_objects(query.objects)
    models = resolve_models(query.models, default_model)
    mode = query.search_mode or "keyframe"

    if len(text_queries) > 1:
        ensure_encoders_ready(engine, need_vision=True, need_caption=False)
        return engine.temporal_search(
            text_queries,
            model_names=models,
            objects=objects,
            group_by_video=query.group_by_video,
            score_threshold=query.score_threshold,
            limit=query.limit,
            ocr_query=ocr,
            audio_query=audio,
            text_filters=text_filters,
        )

    if len(text_queries) == 1:
        q = text_queries[0]
        q_ocr = q["ocr"] if q.get("ocr") is not None else ocr
        q_audio = q["audio"] if q.get("audio") is not None else audio
        q_objects = q["objects"] if q.get("objects") is not None else objects

        if mode == "caption":
            ensure_encoders_ready(engine, need_vision=bool(text_filters), need_caption=True)
            return engine.caption_search(
                q["text"],
                score_threshold=query.score_threshold,
                limit=query.limit,
                ocr_query=q_ocr,
                audio_query=q_audio,
                objects=q_objects,
                text_filters=text_filters,
            )
        if mode == "both":
            ensure_encoders_ready(engine, need_vision=True, need_caption=True)
            cap_w = query.caption_weight if query.caption_weight is not None else caption_weight_default
            return engine.fused_search(
                q["text"],
                model_names=models,
                objects=q_objects,
                score_threshold=query.score_threshold,
                limit=query.limit,
                ocr_query=q_ocr,
                audio_query=q_audio,
                keyframe_weight=1.0 - cap_w,
                caption_weight=cap_w,
                text_filters=text_filters,
                group_by_shot=query.group_by_shot,
            )
        ensure_encoders_ready(engine, need_vision=True, need_caption=False)
        return engine.semantic_search(
            q["text"],
            model_names=models,
            objects=q_objects,
            score_threshold=query.score_threshold,
            group_by_shot=query.group_by_shot,
            limit=query.limit,
            ocr_query=q_ocr,
            audio_query=q_audio,
            text_filters=text_filters,
        )

    # Không có câu mô tả -> chỉ lọc (OCR, lời nói, đối tượng, text filter)
    if text_filters:
        ensure_encoders_ready(engine, need_vision=True, need_caption=False)
    return engine.filter_search(
        ocr_query=ocr,
        audio_query=audio,
        objects=objects,
        text_filters=text_filters,
        model_names=models,
        score_threshold=query.score_threshold,
        group_by_shot=query.group_by_shot,
        limit=query.limit,
    )


@router.get("/api/models")
def get_models(engine: SearchEngineDep):
    """Chỉ liệt kê model ảnh đã nạp được encoder ("score" giữ lại giống BE cũ)."""
    return {"models": ["score", *engine.available_vision_models()]}


@router.post("/search")
@router.post("/api/search", include_in_schema=False)
def search(
    query: SearchQuery,
    engine: SearchEngineDep,
    settings: SettingsDep,
    metadata: VideoMetadataDep,
    pts_mapper: PTSMapperDep,
):
    try:
        results = run_search(query, engine, settings.default_vision_model, settings.caption_search_weight)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Tìm kiếm lỗi")
        raise HTTPException(500, f"Tìm kiếm lỗi (Qdrant/Elasticsearch đã chạy và ingest chưa?): {exc}") from exc
    return annotate(results, metadata, pts_mapper)


@router.post("/ocr-search")
@router.post("/api/ocr-search", include_in_schema=False)
def ocr_search(query: OCRSearchQuery, engine: SearchEngineDep, metadata: VideoMetadataDep, pts_mapper: PTSMapperDep):
    if not query.query:
        return []
    try:
        results = engine.ocr_search(query.query, fuzziness=query.fuzziness, size=query.limit)
    except Exception as exc:
        logger.exception("Tìm OCR lỗi")
        raise HTTPException(500, f"Tìm OCR lỗi: {exc}") from exc
    return annotate(results, metadata, pts_mapper)
