"""Tìm kiếm chữ trong Elasticsearch: OCR (chữ trên màn hình), transcript (lời nói), caption (BM25)."""

import logging
from typing import Any

from elasticsearch import Elasticsearch

logger = logging.getLogger(__name__)

CAPTION_BM25_FIELDS = [
    "caption_text",
    "aspects.tong_the_canh_quay",
    "aspects.chu_the_hanh_dong",
    "aspects.vat_the_dac_diem",
    "aspects.boi_canh_khong_gian",
    "aspects.chu_logo_man_hinh",
    "aspects.goc_nhin_co_canh",
    "aspects.dien_bien_thoi_gian",
    "ocr_detected",
    "audio_transcript",
]


def _match_params(query: str, fuzziness: str | None) -> dict[str, Any]:
    params: dict[str, Any] = {"query": query}
    if fuzziness and str(fuzziness).upper() != "0":
        params["fuzziness"] = fuzziness
        params["prefix_length"] = 2
        params["max_expansions"] = 10
    return params


def fuzzy_search_ocr(
    es: Elasticsearch,
    index_name: str,
    query: str,
    ocr_sources: list[str] | None = None,
    fuzziness: str = "AUTO",
    size: int = 5000,
) -> list[dict[str, Any]]:
    """Tìm chữ OCR. Nhiều nguồn OCR (V6, VL1.6) trùng 1 keyframe -> lấy điểm cao nhất."""
    es_query: dict[str, Any] = {"bool": {"must": [{"match": {"ocr_text": _match_params(query, fuzziness)}}]}}
    if ocr_sources:
        es_query["bool"]["filter"] = {"terms": {"ocr_source": ocr_sources}}

    response = es.search(
        index=index_name,
        query=es_query,
        size=size,
        source=["video_id", "keyframe_idx", "ocr_source", "ocr_text"],
    )

    frames: dict[tuple[str, int], dict[str, Any]] = {}
    for hit in response["hits"]["hits"]:
        src = hit["_source"]
        key = (src["video_id"], src["keyframe_idx"])
        score = float(hit["_score"])
        if key not in frames or score > frames[key]["es_score"]:
            frames[key] = {
                "video_id": src["video_id"],
                "keyframe_idx": src["keyframe_idx"],
                "ocr_source": src.get("ocr_source"),
                "ocr_text": src.get("ocr_text", ""),
                "es_score": score,
            }
    return sorted(frames.values(), key=lambda item: item["es_score"], reverse=True)


def fuzzy_search_transcript(
    es: Elasticsearch, index_name: str, query: str, fuzziness: str = "AUTO", size: int = 500
) -> list[dict[str, Any]]:
    """Tìm lời nói. Trả về các đoạn {video_id, start, end, text, es_score} (giây)."""
    response = es.search(
        index=index_name,
        query={"bool": {"must": [{"match": {"text": _match_params(query, fuzziness)}}]}},
        size=size,
        source=["video_id", "start", "end", "text"],
    )
    return [
        {
            "video_id": hit["_source"]["video_id"],
            "start": hit["_source"]["start"],
            "end": hit["_source"]["end"],
            "text": hit["_source"].get("text", ""),
            "es_score": hit["_score"],
        }
        for hit in response["hits"]["hits"]
    ]


def search_caption_bm25(es: Elasticsearch, index_name: str, query: str, size: int = 1000) -> list[dict[str, Any]]:
    """BM25 trên mọi khía cạnh caption của shot, trọng số bằng nhau."""
    if not query or not query.strip():
        return []
    if not es.indices.exists(index=index_name):
        logger.warning("Elasticsearch chưa có index caption '%s'.", index_name)
        return []
    try:
        response = es.search(
            index=index_name,
            query={"multi_match": {"query": query, "fields": CAPTION_BM25_FIELDS, "type": "most_fields"}},
            size=size,
        )
    except Exception as exc:
        logger.error("Tìm caption BM25 lỗi: %s", exc)
        return []

    results = []
    for hit in response["hits"]["hits"]:
        src = hit["_source"]
        results.append(
            {
                "video_id": src["video_id"],
                "shot_idx": src["shot_idx"],
                "start_frame": src.get("start_frame", 0),
                "end_frame": src.get("end_frame", 0),
                "representative_frame": src.get("representative_frame", 0),
                "start_sec": src.get("start_sec", 0.0),
                "end_sec": src.get("end_sec", 0.0),
                "caption_text": src.get("caption_text", ""),
                "aspects": src.get("aspects", {}),
                "ocr_detected": src.get("ocr_detected", ""),
                "audio_transcript": src.get("audio_transcript", ""),
                "bm25_score": float(hit["_score"]),
            }
        )
    return results
