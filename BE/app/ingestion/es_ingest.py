"""Đưa OCR, transcript (lời nói) và caption (BM25) vào Elasticsearch.

ID tài liệu cố định (giống BE cũ) nên chạy lại chỉ ghi đè, không bị trùng.
"""

import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
from tqdm import tqdm

from app.core.config import CAPTION_ASPECT_KEYS, OCR_SOURCES, Settings
from app.ingestion.common import VideoFilter, logger

TEXT_ANALYSIS = {
    "tokenizer": {
        "edge_ngram_tokenizer": {
            "type": "edge_ngram",
            "min_gram": 2,
            "max_gram": 15,
            "token_chars": ["letter", "digit"],
        }
    },
    "analyzer": {
        "folded": {"type": "custom", "tokenizer": "standard", "filter": ["lowercase", "asciifolding"]},
        "folded_ngram": {
            "type": "custom",
            "tokenizer": "edge_ngram_tokenizer",
            "filter": ["lowercase", "asciifolding"],
        },
    },
}


def _text_field() -> dict[str, Any]:
    return {"type": "text", "analyzer": "folded", "fields": {"ngram": {"type": "text", "analyzer": "folded_ngram"}}}


OCR_MAPPING = {
    "properties": {
        "video_id": {"type": "keyword"},
        "keyframe_idx": {"type": "integer"},
        "ocr_source": {"type": "keyword"},
        "ocr_text": _text_field(),
    }
}

TRANSCRIPT_MAPPING = {
    "properties": {
        "video_id": {"type": "keyword"},
        "segment_id": {"type": "integer"},
        "start": {"type": "float"},
        "end": {"type": "float"},
        "text": _text_field(),
    }
}

CAPTION_MAPPING = {
    "properties": {
        "video_id": {"type": "keyword"},
        "shot_idx": {"type": "integer"},
        "start_frame": {"type": "integer"},
        "end_frame": {"type": "integer"},
        "representative_frame": {"type": "integer"},
        "start_sec": {"type": "float"},
        "end_sec": {"type": "float"},
        "caption_text": {"type": "text", "analyzer": "folded"},
        "aspects": {
            "properties": {
                a: {"type": "text", "analyzer": "folded"} for a in CAPTION_ASPECT_KEYS if a != "full_caption"
            }
        },
        "ocr_detected": {"type": "text", "analyzer": "folded"},
        "audio_transcript": {"type": "text", "analyzer": "folded"},
    }
}


def ensure_index(es: Elasticsearch, name: str, mappings: dict, recreate: bool = False) -> None:
    if es.indices.exists(index=name):
        if not recreate:
            return
        logger.info("Xoá index '%s'...", name)
        es.indices.delete(index=name)
    es.indices.create(index=name, settings={"analysis": TEXT_ANALYSIS}, mappings=mappings)
    logger.info("Đã tạo index '%s'", name)


def _bulk(es: Elasticsearch, actions: Iterator[dict[str, Any]], desc: str) -> int:
    total = 0
    chunk: list[dict[str, Any]] = []
    for action in actions:
        chunk.append(action)
        if len(chunk) >= 2000:
            ok, _ = bulk(es, chunk, raise_on_error=False)
            total += ok
            chunk = []
    if chunk:
        ok, _ = bulk(es, chunk, raise_on_error=False)
        total += ok
    logger.info("%s: đã index %d tài liệu", desc, total)
    return total


# ---------------------------------------------------------------- OCR
def _ocr_texts(data: dict[str, Any]) -> list[str]:
    texts = []
    if isinstance(data.get("rec_texts"), list):  # PaddleOCR V6
        texts.extend(t.strip() for t in data["rec_texts"] if isinstance(t, str) and t.strip())
    if isinstance(data.get("parsing_res_list"), list):  # PaddleOCR-VL 1.6
        for block in data["parsing_res_list"]:
            if isinstance(block, dict) and block.get("block_content"):
                text = str(block["block_content"]).strip()
                if text:
                    texts.append(text)
    return texts


def _ocr_actions(index: str, ocr_dir: Path, sources: list[str], video_filter: VideoFilter) -> Iterator[dict]:
    for source in sources:
        source_dir = ocr_dir / source
        if not source_dir.is_dir():
            logger.warning("Không có thư mục OCR %s", source_dir)
            continue
        videos = [d for d in sorted(source_dir.iterdir()) if d.is_dir() and video_filter(d.name)]
        for video_dir in tqdm(videos, desc=f"OCR [{source}]", unit="video"):
            for name in os.listdir(video_dir):
                if not name.endswith(".json"):
                    continue
                try:
                    frame = int(name.replace("keyframe_", "").replace(".json", ""))
                    data = json.loads((video_dir / name).read_text(encoding="utf-8"))
                except (ValueError, OSError) as exc:
                    logger.debug("Bỏ qua %s: %s", name, exc)
                    continue
                texts = _ocr_texts(data)
                if not texts:
                    continue
                yield {
                    "_index": index,
                    "_id": f"{source}_{video_dir.name}_{frame}",
                    "_source": {
                        "video_id": video_dir.name,
                        "keyframe_idx": frame,
                        "ocr_source": source,
                        "ocr_text": " ".join(texts),
                    },
                }


def ingest_ocr(es: Elasticsearch, settings: Settings, video_filter: VideoFilter, recreate: bool = False) -> None:
    if not settings.ocr_dir.is_dir():
        logger.warning("Không có thư mục %s", settings.ocr_dir)
        return
    index = settings.es_ocr_index_name
    ensure_index(es, index, OCR_MAPPING, recreate)
    sources = [s for s in OCR_SOURCES if (settings.ocr_dir / s).is_dir()] or [
        d.name for d in settings.ocr_dir.iterdir() if d.is_dir()
    ]
    _bulk(es, _ocr_actions(index, settings.ocr_dir, sources, video_filter), "OCR")
    es.indices.refresh(index=index)


# ---------------------------------------------------------------- transcript
def _transcript_actions(index: str, transcript_dir: Path, video_filter: VideoFilter) -> Iterator[dict]:
    files = [f for f in sorted(transcript_dir.glob("*.json")) if video_filter(f.stem)]
    for file in tqdm(files, desc="Lời nói", unit="video"):
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.error("Lỗi đọc %s: %s", file, exc)
            continue
        for seg in data.get("segments", []):
            text = str(seg.get("text", "")).strip()
            if not text:
                continue
            seg_id = seg.get("segment_id", 0)
            yield {
                "_index": index,
                "_id": f"{file.stem}_{seg_id}",
                "_source": {
                    "video_id": file.stem,
                    "segment_id": seg_id,
                    "start": seg.get("start", 0.0),
                    "end": seg.get("end", 0.0),
                    "text": text,
                },
            }


def ingest_transcript(es: Elasticsearch, settings: Settings, video_filter: VideoFilter, recreate: bool = False) -> None:
    if not settings.transcript_dir.is_dir():
        logger.warning("Không có thư mục %s", settings.transcript_dir)
        return
    index = settings.es_transcript_index_name
    ensure_index(es, index, TRANSCRIPT_MAPPING, recreate)
    _bulk(es, _transcript_actions(index, settings.transcript_dir, video_filter), "Lời nói")
    es.indices.refresh(index=index)


# ---------------------------------------------------------------- caption (BM25)
def _caption_actions(index: str, settings: Settings, video_filter: VideoFilter) -> Iterator[dict]:
    files = [f for f in sorted(settings.caption_dir.glob("*.json")) if video_filter(f.stem)]
    for file in tqdm(files, desc="Caption ES", unit="video"):
        video_id = file.stem
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.error("Lỗi đọc %s: %s", file, exc)
            continue

        # Frame đại diện lấy từ file .pt nếu có (giống BE cũ)
        reps: dict[int, int] = {}
        pt_file = settings.caption_embedding_dir / f"{video_id}.pt"
        if pt_file.is_file():
            try:
                import torch

                emb = torch.load(pt_file, map_location="cpu", weights_only=True)
                reps = dict(zip(emb.get("shot_indices", []), emb.get("representative_frames", [])))
            except Exception:
                pass

        for shot in data.get("shots", []):
            s_idx = shot.get("shot_idx", 0)
            start, end = shot.get("start_frame", 0), shot.get("end_frame", 0)
            if s_idx in reps:
                rep = reps[s_idx]
            elif shot.get("sampled_keyframes"):
                sampled = shot["sampled_keyframes"]
                rep = sampled[len(sampled) // 2]
            else:
                rep = (start + end) // 2
            ocr = shot.get("ocr_detected", "")
            yield {
                "_index": index,
                "_id": f"{video_id}_{s_idx}",
                "_source": {
                    "video_id": video_id,
                    "shot_idx": s_idx,
                    "start_frame": start,
                    "end_frame": end,
                    "representative_frame": rep,
                    "start_sec": shot.get("start_sec", 0.0),
                    "end_sec": shot.get("end_sec", 0.0),
                    "caption_text": shot.get("caption_text", ""),
                    "aspects": shot.get("aspects", {}),
                    "ocr_detected": " ".join(ocr) if isinstance(ocr, list) else str(ocr),
                    "audio_transcript": shot.get("audio_transcript", ""),
                },
            }


def ingest_caption_es(es: Elasticsearch, settings: Settings, video_filter: VideoFilter, recreate: bool = False) -> None:
    if not settings.caption_dir.is_dir():
        logger.warning("Không có thư mục %s: bỏ qua caption ES", settings.caption_dir)
        return
    index = settings.es_caption_index_name
    ensure_index(es, index, CAPTION_MAPPING, recreate)
    _bulk(es, _caption_actions(index, settings, video_filter), "Caption")
    es.indices.refresh(index=index)
