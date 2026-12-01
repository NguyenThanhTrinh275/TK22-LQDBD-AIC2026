"""Bộ máy tìm kiếm: port từ RetrievalSystem của BE cũ, giữ nguyên cách tính điểm.

- semantic_search : 1 câu mô tả -> vector -> Qdrant (1 hoặc nhiều model, chuẩn hoá min-max rồi gộp)
- filter_search   : không có câu mô tả, chỉ lọc (OCR / lời nói / đối tượng / text filter)
- temporal_search : nhiều hành động nối tiếp nhau trong cùng video (TRAKE)
- caption_search  : tìm trên caption của shot (Qdrant nhiều aspect + BM25 Elasticsearch)
- fused_search    : gộp keyframe + caption
- ocr_search      : tìm chữ OCR thuần
"""

import bisect
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from elasticsearch import Elasticsearch
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny, QueryRequest, SearchParams

from app.core.config import CAPTION_ASPECT_KEYS, CAPTION_MODEL, VISION_MODELS, Settings
from app.search.encoders import EncoderRegistry
from app.search.filters import (
    build_qdrant_filter,
    matches_object_filters,
    parse_text_items,
    point_id,
)
from app.search.keyframe_index import KeyframeIndex
from app.search.text_search import fuzzy_search_ocr, fuzzy_search_transcript, search_caption_bm25
from app.services.shots import ShotIndex
from app.services.video_metadata import VideoMetadata, get_fps

logger = logging.getLogger(__name__)

PROXIMITY_FRAMES = 150  # ~5 giây: cửa sổ khớp OCR / text filter quanh keyframe
AUDIO_MARGIN_SECONDS = 2.0  # lời nói khớp nếu keyframe nằm trong đoạn nói ± 2 giây
FRAME_PAYLOAD = ["video_id", "keyframe_idx", "frame_idx"]
VISION_PRIORITY = ["SigLIP2", "SigLIP", "Qwen3_VL_Embedding", "CLIP_H14", "CLIP", "FG_CLIP2"]


def _minmax(score: float, low: float, high: float) -> float:
    if high == low:
        return 1.0 if high > 0 else 0.0
    return (score - low) / (high - low)


def _frame_of(payload: dict[str, Any]) -> int:
    return payload.get("keyframe_idx", payload.get("frame_idx", 0))


def group_results_by_shot(items: list[dict[str, Any]], limit: int, extra: bool = False) -> list[dict[str, Any]]:
    """Gom kết quả cùng shot thành 1 nhóm, điểm nhóm = điểm trung bình."""
    shots: dict[tuple, list[dict[str, Any]]] = {}
    for item in items:
        key = (item["video_id"], item["shot_start_frame"], item["shot_end_frame"])
        shots.setdefault(key, []).append(item)

    grouped = []
    for (video_id, start, end), frames in shots.items():
        frames.sort(key=lambda x: x["keyframe_index"])
        anchor = frames[0]
        group: dict[str, Any] = {
            "type": "shot",
            "video_id": video_id,
            "score": sum(f["score"] for f in frames) / len(frames),
            "frames": frames,
            "keyframe_index": anchor["keyframe_index"],
            "shot_start_frame": start,
            "shot_end_frame": end,
        }
        if extra:  # fused_search trả thêm thông tin của frame đầu
            group["display_frames"] = frames
            group["result_type"] = "fused"
            for field in ("ocr_text", "audio_text", "caption_text", "best_aspect", "best_aspect_caption"):
                group[field] = anchor.get(field, "")
        grouped.append(group)

    grouped.sort(key=lambda x: x["score"], reverse=True)
    return grouped[:limit]


class SearchEngine:
    def __init__(
        self,
        settings: Settings,
        qdrant: QdrantClient,
        es: Elasticsearch,
        encoders: EncoderRegistry,
        shots: ShotIndex,
        keyframes: KeyframeIndex,
        metadata: VideoMetadata,
    ):
        self.settings = settings
        self.qdrant = qdrant
        self.es = es
        self.encoders = encoders
        self.shots = shots
        self.keyframes = keyframes
        self.metadata = metadata
        self.collection = settings.qdrant_collection_name
        self.caption_collection = settings.qdrant_shot_caption_collection_name
        self.search_params = SearchParams(exact=False, hnsw_ef=settings.hnsw_ef_search)
        self.parallel = settings.resolved_device == "cuda"

    # ------------------------------------------------------------------ tiện ích
    def available_vision_models(self) -> list[str]:
        return [name for name in VISION_MODELS if name in self.encoders]

    def _shot_bounds(self, video_id: str, frame: int) -> tuple[int, int]:
        shot = self.shots.find_shot(video_id, frame)
        return shot if shot is not None else (0, 0)

    def _resolve_vision_models(self, model_names: list[str] | None) -> list[str]:
        loaded = [m for m in self.encoders.available() if m in VISION_MODELS]
        default = self.settings.default_vision_model
        if not model_names:
            return [default] if default in self.encoders else loaded
        if "all" in model_names:
            return loaded
        chosen = [m for m in model_names if m in VISION_MODELS]
        if not chosen and default in self.encoders:
            chosen = [default]
        return chosen

    # ------------------------------------------------------------------ OCR
    def ocr_search(self, query: str, ocr_sources: list[str] | None = None, fuzziness: str = "AUTO", size: int = 500):
        hits = fuzzy_search_ocr(
            self.es, self.settings.es_ocr_index_name, query, ocr_sources=ocr_sources, fuzziness=fuzziness, size=size
        )
        results = []
        for hit in hits:
            start, end = self._shot_bounds(hit["video_id"], hit["keyframe_idx"])
            results.append(
                {
                    "video_id": hit["video_id"],
                    "keyframe_index": hit["keyframe_idx"],
                    "score": hit["es_score"],
                    "shot_start_frame": start,
                    "shot_end_frame": end,
                }
            )
        return results

    def _get_ocr_filter_ranges(self, ocr_query: Any, fuzziness: str = "AUTO") -> dict:
        queries = parse_text_items(ocr_query)
        if not queries:
            return {}
        query_items = []
        text_map: dict[tuple[str, int], str] = {}
        for q in queries:
            hits = fuzzy_search_ocr(self.es, self.settings.es_ocr_index_name, q["text"], fuzziness=fuzziness, size=5000)
            vid_map: dict[str, dict[int, dict[str, Any]]] = {}
            for h in hits:
                vid_map.setdefault(h["video_id"], {})[h["keyframe_idx"]] = {
                    "score": h["es_score"],
                    "ocr_text": h.get("ocr_text", ""),
                }
                text_map[(h["video_id"], h["keyframe_idx"])] = h.get("ocr_text", "")
            query_items.append({"text": q["text"], "level": q["level"], "vid_map": vid_map})

        # AND: chỉ giữ video khớp MỌI câu OCR
        common = set(query_items[0]["vid_map"])
        for item in query_items[1:]:
            common &= set(item["vid_map"])
        if not common:
            return {}
        return {"common_vids": common, "query_items": query_items, "combined_ocr_text_map": text_map}

    def _frame_in_ocr_ranges(self, video_id: str, frame: int, data: dict) -> float:
        if not data or video_id not in data.get("common_vids", ()):
            return 0.0
        total = 0.0
        for item in data["query_items"]:
            frames = item["vid_map"].get(video_id, {})
            if item["level"] == "video":
                if not frames:
                    return 0.0
                total += max(info["score"] for info in frames.values())
            elif frame in frames:
                total += frames[frame]["score"]
            else:
                best = max(
                    (info["score"] for kf, info in frames.items() if abs(kf - frame) <= PROXIMITY_FRAMES),
                    default=0.0,
                )
                if best <= 0.0:
                    return 0.0
                total += best
        return total

    # ------------------------------------------------------------------ lời nói
    def _get_transcript_filter_ranges(self, audio_query: Any, fuzziness: str = "AUTO") -> dict:
        queries = parse_text_items(audio_query)
        if not queries:
            return {}
        query_items = []
        for q in queries:
            hits = fuzzy_search_transcript(
                self.es, self.settings.es_transcript_index_name, q["text"], fuzziness=fuzziness, size=5000
            )
            vid_map: dict[str, list[dict[str, Any]]] = {}
            for h in hits:
                vid_map.setdefault(h["video_id"], []).append(
                    {"start": h["start"], "end": h["end"], "text": h.get("text", ""), "score": h["es_score"]}
                )
            query_items.append({"text": q["text"], "level": q["level"], "vid_map": vid_map})

        common = set(query_items[0]["vid_map"])
        for item in query_items[1:]:
            common &= set(item["vid_map"])
        if not common:
            return {}
        return {"common_vids": common, "query_items": query_items}

    def _frame_seconds(self, video_id: str, frame: int) -> float:
        return frame / get_fps(self.metadata, video_id)

    def _get_audio_text_for_frame(self, video_id: str, frame: int, data: dict | None) -> str:
        if not data or "query_items" not in data:
            return ""
        t = self._frame_seconds(video_id, frame)
        texts: list[str] = []
        for item in data["query_items"]:
            for r in item["vid_map"].get(video_id, []):
                txt = r.get("text", "")
                if not txt or txt in texts:
                    continue
                near = (r["start"] - AUDIO_MARGIN_SECONDS) <= t <= (r["end"] + AUDIO_MARGIN_SECONDS)
                if near or item["level"] == "video":
                    texts.append(txt)
        return " | ".join(texts)

    def _frame_in_transcript_ranges(self, video_id: str, frame: int, data: dict) -> float:
        if not data or video_id not in data.get("common_vids", ()):
            return 0.0
        t = self._frame_seconds(video_id, frame)
        total = 0.0
        for item in data["query_items"]:
            ranges = item["vid_map"].get(video_id, [])
            if item["level"] == "video":
                scores = [r["score"] for r in ranges]
                total += max(scores) if scores else 1.0
                continue
            best = 0.0
            for r in ranges:
                if (r["start"] - AUDIO_MARGIN_SECONDS) <= t <= (r["end"] + AUDIO_MARGIN_SECONDS) and r["score"] > best:
                    best = r["score"]
            if best == 0.0:
                return 0.0
            total += best
        return total

    # ------------------------------------------------------------------ text filter (hình ảnh, không theo thứ tự)
    def _get_text_filter_ranges(self, text_filters: Any, model_names: list[str] | None = None, top_k: int = 1000) -> dict:
        if isinstance(text_filters, dict) and "common_vids" in text_filters:
            return text_filters  # đã tính sẵn (temporal / fused truyền xuống)
        queries = parse_text_items(text_filters)
        if not queries:
            return {}

        models = [m for m in (model_names or []) if m in self.encoders and m in VISION_MODELS]
        if not models:
            models = [m for m in VISION_PRIORITY if m in self.encoders]
        if not models:
            models = self.encoders.available()
        if not models:
            logger.error("Không có encoder nào cho text filter.")
            return {}
        model = models[0]

        def fetch(q: dict[str, str]):
            try:
                vector = self.encoders.encode(model, q["text"])[0].tolist()
                points = self.qdrant.query_points(
                    collection_name=self.collection,
                    query=vector,
                    using=model,
                    limit=top_k,
                    search_params=self.search_params,
                    with_payload=FRAME_PAYLOAD,
                ).points
                return q, points
            except Exception as exc:
                logger.error("Lỗi Qdrant khi lọc text '%s': %s", q["text"], exc)
                return q, []

        if len(queries) > 1 and self.parallel:
            with ThreadPoolExecutor(max_workers=min(len(queries), 4)) as pool:
                fetched = list(pool.map(fetch, queries))
        else:
            fetched = [fetch(q) for q in queries]

        query_items = []
        for q, points in fetched:
            if not points:
                continue
            scores = [p.score for p in points]
            low, high = min(scores), max(scores)
            vid_map: dict[str, dict[int, dict[str, Any]]] = {}
            for p in points:
                norm = _minmax(p.score, low, high)
                if norm < 0.15:  # bỏ phần đuôi nhiễu
                    continue
                vid = p.payload.get("video_id")
                if not vid:
                    continue
                vid_map.setdefault(vid, {})[_frame_of(p.payload)] = {
                    "score": norm,
                    "raw_score": p.score,
                    "text": q["text"],
                }

            sorted_kfs = {vid: sorted(frames) for vid, frames in vid_map.items()}
            shot_map: dict[str, dict[int, float]] = {}
            for vid, frames in vid_map.items():
                per_shot: dict[int, float] = {}
                for kf, info in frames.items():
                    s_idx = self.shots.find_shot_idx(vid, kf)
                    if s_idx >= 0:
                        per_shot[s_idx] = max(per_shot.get(s_idx, 0.0), info["score"])
                shot_map[vid] = per_shot
            query_items.append(
                {"text": q["text"], "level": q["level"], "vid_map": vid_map, "sorted_kfs": sorted_kfs, "shot_map": shot_map}
            )

        if not query_items:
            return {}
        common = set(query_items[0]["vid_map"])
        for item in query_items[1:]:
            common &= set(item["vid_map"])
        if not common:
            return {}
        return {"common_vids": common, "query_items": query_items}

    def _frame_in_text_filter_ranges(self, video_id: str, frame: int, data: dict) -> float:
        if not data or video_id not in data.get("common_vids", ()):
            return 0.0
        total = 0.0
        for item in data["query_items"]:
            frames = item["vid_map"].get(video_id, {})
            if item["level"] == "video":
                if not frames:
                    return 0.0
                total += max(info["score"] for info in frames.values())
                continue
            if frame in frames:
                total += frames[frame]["score"]
                continue

            best = 0.0
            sorted_kfs = item.get("sorted_kfs", {}).get(video_id)
            if sorted_kfs:
                i = bisect.bisect_left(sorted_kfs, frame - PROXIMITY_FRAMES)
                while i < len(sorted_kfs) and sorted_kfs[i] <= frame + PROXIMITY_FRAMES:
                    best = max(best, frames[sorted_kfs[i]]["score"])
                    i += 1
            else:
                for kf, info in frames.items():
                    if abs(kf - frame) <= PROXIMITY_FRAMES:
                        best = max(best, info["score"])

            # Cùng shot với 1 frame khớp cũng tính là khớp
            shot_map = item.get("shot_map", {}).get(video_id)
            if shot_map:
                current = self.shots.find_shot_idx(video_id, frame)
                if current >= 0 and current in shot_map:
                    best = max(best, shot_map[current])
            elif best == 0.0:
                for kf, info in frames.items():
                    if self.shots.same_shot(video_id, kf, frame):
                        best = max(best, info["score"])

            if best <= 0.0:
                return 0.0
            total += best
        return total

    # ------------------------------------------------------------------ lọc đối tượng theo danh sách điểm
    def _filter_candidates_by_objects(self, candidates: dict, objects: list) -> dict:
        ids = [point_id(vid, kf) for vid, kf in candidates]
        try:
            points = self.qdrant.retrieve(collection_name=self.collection, ids=ids, with_payload=True)
        except Exception as exc:
            logger.warning("Lỗi lấy điểm từ Qdrant: %s", exc)
            return candidates
        kept = {}
        for p in points:
            key = (p.payload.get("video_id"), _frame_of(p.payload))
            if matches_object_filters(p.payload, objects):
                kept[key] = candidates.get(key, 1.0)
        return kept

    # ------------------------------------------------------------------ filter_search
    def filter_search(
        self,
        ocr_query: Any = None,
        audio_query: Any = None,
        objects: list | None = None,
        text_filters: Any = None,
        model_names: list[str] | None = None,
        group_by_shot: bool = False,
        score_threshold: float = 0.0,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Chỉ có điều kiện lọc, không có câu mô tả."""
        if not ocr_query and not audio_query and not objects and not text_filters:
            return []

        transcript_ranges = None
        if audio_query:
            transcript_ranges = self._get_transcript_filter_ranges(audio_query)
            if not transcript_ranges and not ocr_query and not objects and not text_filters:
                return []

        ocr_ranges = None
        if ocr_query:
            ocr_ranges = self._get_ocr_filter_ranges(ocr_query)
            if not ocr_ranges and not audio_query and not objects and not text_filters:
                return []

        text_ranges = None
        if text_filters:
            text_ranges = self._get_text_filter_ranges(text_filters, model_names=model_names)
            if not text_ranges and not ocr_query and not audio_query and not objects:
                return []

        candidates: dict[tuple[str, int], float] = {}

        if text_ranges:
            # A. Có text filter: ứng viên = frame khớp text filter
            for vid in text_ranges["common_vids"]:
                if ocr_ranges and vid not in ocr_ranges["common_vids"]:
                    continue
                if transcript_ranges and vid not in transcript_ranges["common_vids"]:
                    continue
                frames: set[int] = set()
                for item in text_ranges["query_items"]:
                    if item["level"] == "frame":
                        frames.update(item["vid_map"].get(vid, {}))
                if not frames:
                    for item in text_ranges["query_items"]:
                        frames.update(item["vid_map"].get(vid, {}))
                for kf in frames:
                    txt = self._frame_in_text_filter_ranges(vid, kf, text_ranges)
                    if txt <= 0.0:
                        continue
                    ocr = 0.0
                    if ocr_ranges:
                        ocr = self._frame_in_ocr_ranges(vid, kf, ocr_ranges)
                        if ocr <= 0.0:
                            continue
                    aud = 0.0
                    if transcript_ranges:
                        aud = self._frame_in_transcript_ranges(vid, kf, transcript_ranges)
                        if aud <= 0.0:
                            continue
                    candidates[(vid, kf)] = txt + ocr + aud
            if objects and candidates:
                candidates = self._filter_candidates_by_objects(candidates, objects)

        elif ocr_ranges:
            # B. Có OCR: ứng viên = frame khớp OCR
            for vid in ocr_ranges["common_vids"]:
                for item in ocr_ranges["query_items"]:
                    for kf in item["vid_map"].get(vid, {}):
                        ocr = self._frame_in_ocr_ranges(vid, kf, ocr_ranges)
                        if ocr <= 0.0:
                            continue
                        if transcript_ranges is not None:
                            aud = self._frame_in_transcript_ranges(vid, kf, transcript_ranges)
                            if aud == 0.0:
                                continue
                            candidates[(vid, kf)] = ocr + aud
                        else:
                            candidates[(vid, kf)] = ocr
            if objects and candidates:
                candidates = self._filter_candidates_by_objects(candidates, objects)

        elif audio_query:
            # C. Chỉ lời nói (+ đối tượng): duyệt keyframe của các video có lời nói khớp
            qdrant_filter = build_qdrant_filter(objects) if objects else None
            points = []
            if qdrant_filter is None and transcript_ranges:
                vids = list(transcript_ranges.get("common_vids", []))
                if vids:
                    qdrant_filter = Filter(must=[FieldCondition(key="video_id", match=MatchAny(any=vids))])
            if qdrant_filter is not None and transcript_ranges:
                points, _ = self.qdrant.scroll(
                    collection_name=self.collection, scroll_filter=qdrant_filter, limit=5000, with_payload=True
                )
            for p in points:
                vid = p.payload.get("video_id")
                kf = _frame_of(p.payload)
                if vid and kf is not None:
                    aud = self._frame_in_transcript_ranges(vid, kf, transcript_ranges)
                    if aud > 0.0:
                        candidates[(vid, kf)] = aud

        elif objects:
            # D. Chỉ đối tượng
            points, _ = self.qdrant.scroll(
                collection_name=self.collection,
                scroll_filter=build_qdrant_filter(objects),
                limit=limit * 5 if group_by_shot else limit,
                with_payload=True,
            )
            for p in points:
                vid = p.payload.get("video_id")
                kf = _frame_of(p.payload)
                if vid and kf is not None:
                    candidates[(vid, kf)] = 1.0

        ocr_text_map = ocr_ranges.get("combined_ocr_text_map", {}) if ocr_ranges else {}
        results = []
        for (vid, kf), score in candidates.items():
            if score_threshold > 0 and score < score_threshold and score < 1.0:
                continue
            start, end = self._shot_bounds(vid, kf)
            results.append(
                {
                    "video_id": vid,
                    "keyframe_index": kf,
                    "score": score,
                    "shot_start_frame": start,
                    "shot_end_frame": end,
                    "ocr_text": ocr_text_map.get((vid, kf), ""),
                    "audio_text": self._get_audio_text_for_frame(vid, kf, transcript_ranges),
                }
            )

        if group_by_shot:
            return group_results_by_shot(results, limit)
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]

    # ------------------------------------------------------------------ semantic_search
    def _query_vectors(self, vectors: dict[str, Any], top_k: int, objects: list | None) -> dict[str, list]:
        payload_fields = FRAME_PAYLOAD + (["objects", "class_counts"] if objects else [])

        def keep(points: list) -> list:
            if objects:
                return [p for p in points if matches_object_filters(p.payload, objects)]
            return points

        def single(name: str, vector: Any) -> tuple[str, list]:
            points = self.qdrant.query_points(
                collection_name=self.collection,
                query=vector[0].tolist(),
                using=name,
                limit=top_k,
                search_params=self.search_params,
                with_payload=payload_fields,
            ).points
            return name, keep(points)

        results: dict[str, list] = {}
        if len(vectors) == 1:
            name, vector = next(iter(vectors.items()))
            _, points = single(name, vector)
            if points:
                results[name] = points
            return results

        items = list(vectors.items())
        try:
            # 1 request cho mọi model (giảm số lần gọi mạng)
            responses = self.qdrant.query_batch_points(
                collection_name=self.collection,
                requests=[
                    QueryRequest(
                        query=vector[0].tolist(),
                        using=name,
                        limit=top_k,
                        params=self.search_params,
                        with_payload=payload_fields,
                    )
                    for name, vector in items
                ],
            )
            for (name, _), response in zip(items, responses):
                points = keep(response.points)
                if points:
                    results[name] = points
        except Exception as exc:
            logger.warning("Gọi Qdrant theo lô lỗi, thử từng model: %s", exc)
            with ThreadPoolExecutor(max_workers=len(items)) as pool:
                for name, points in pool.map(lambda kv: single(*kv), items):
                    if points:
                        results[name] = points
        return results

    def semantic_search(
        self,
        query: str,
        model_names: list[str] | None = None,
        objects: list | None = None,
        top_k: int = 1000,
        score_threshold: float = 0.0,
        group_by_shot: bool = False,
        limit: int = 100,
        ocr_query: Any = None,
        audio_query: Any = None,
        text_filters: Any = None,
    ) -> list[dict[str, Any]]:
        if not query or not query.strip():
            return self.filter_search(
                ocr_query=ocr_query,
                audio_query=audio_query,
                objects=objects,
                text_filters=text_filters,
                model_names=model_names,
                group_by_shot=group_by_shot,
                score_threshold=score_threshold,
                limit=limit,
            )

        ocr_ranges = None
        if ocr_query:
            ocr_ranges = self._get_ocr_filter_ranges(ocr_query)
            if not ocr_ranges:
                return []
        transcript_ranges = self._get_transcript_filter_ranges(audio_query) if audio_query else None
        text_ranges = None
        if text_filters:
            text_ranges = self._get_text_filter_ranges(text_filters, model_names=model_names)
            if not text_ranges:
                return []

        vectors = self.encoders.encode_many(query, self._resolve_vision_models(model_names))
        model_results = self._query_vectors(vectors, top_k, objects)

        # Chuẩn hoá min-max từng model rồi lấy trung bình có trọng số (trọng số = 1)
        payloads: dict[Any, dict] = {}
        weighted: dict[Any, float] = {}
        weights: dict[Any, float] = {}
        for points in model_results.values():
            scores = [p.score for p in points]
            low, high = min(scores), max(scores)
            for p in points:
                payloads[p.id] = p.payload
                weighted[p.id] = weighted.get(p.id, 0.0) + _minmax(p.score, low, high)
                weights[p.id] = weights.get(p.id, 0.0) + 1.0
        final = {pid: (weighted[pid] / w if w > 0 else 0.0) for pid, w in weights.items()}

        def passes(pid: Any, check, data) -> bool:
            payload = payloads[pid]
            return check(payload.get("video_id"), _frame_of(payload), data) > 0.0

        if ocr_ranges is not None:
            final = {pid: s for pid, s in final.items() if passes(pid, self._frame_in_ocr_ranges, ocr_ranges)}
        if transcript_ranges is not None:
            final = {
                pid: s for pid, s in final.items() if passes(pid, self._frame_in_transcript_ranges, transcript_ranges)
            }
        if text_ranges is not None:
            final = {pid: s for pid, s in final.items() if passes(pid, self._frame_in_text_filter_ranges, text_ranges)}

        ocr_text_map = ocr_ranges.get("combined_ocr_text_map", {}) if ocr_ranges else {}
        results = []
        for pid, score in sorted(final.items(), key=lambda x: x[1], reverse=True):
            if score < score_threshold:
                continue
            payload = payloads[pid]
            vid = payload.get("video_id")
            kf = payload.get("keyframe_idx", payload.get("frame_idx"))
            start, end = self._shot_bounds(vid, kf)
            results.append(
                {
                    "video_id": vid,
                    "keyframe_index": kf,
                    "score": score,
                    "shot_start_frame": start,
                    "shot_end_frame": end,
                    "ocr_text": ocr_text_map.get((vid, kf), ""),
                    "audio_text": self._get_audio_text_for_frame(vid, kf, transcript_ranges),
                }
            )
            if not group_by_shot and len(results) >= limit:
                break

        if group_by_shot:
            return group_results_by_shot(results, limit)
        return results[:limit]

    # ------------------------------------------------------------------ temporal_search
    def temporal_search(
        self,
        queries: list,
        model_names: list[str] | None = None,
        objects: list | None = None,
        group_by_video: bool = False,
        score_threshold: float = 0.0,
        limit: int = 100,
        ocr_query: Any = None,
        audio_query: Any = None,
        text_filters: Any = None,
    ) -> list[dict[str, Any]]:
        """Nhiều hành động theo thứ tự thời gian trong cùng 1 video."""
        parsed = []
        for item in queries or []:
            if isinstance(item, str) and item.strip():
                parsed.append({"text": item.strip()})
            elif isinstance(item, dict) and str(item.get("text", "")).strip():
                parsed.append(item)
        if not parsed:
            return self.filter_search(
                ocr_query=ocr_query,
                audio_query=audio_query,
                objects=objects,
                text_filters=text_filters,
                model_names=model_names,
                score_threshold=score_threshold,
                limit=limit,
            )

        text_ranges = None
        if text_filters:
            text_ranges = self._get_text_filter_ranges(text_filters, model_names=model_names)
            if not text_ranges:
                return []

        def search_one(q: dict) -> list[dict[str, Any]]:
            return self.semantic_search(
                q["text"],
                model_names=model_names,
                objects=q.get("objects") if q.get("objects") is not None else objects,
                top_k=1000,
                score_threshold=score_threshold,
                limit=1000,
                ocr_query=q.get("ocr") if q.get("ocr") is not None else ocr_query,
                audio_query=q.get("audio") if q.get("audio") is not None else audio_query,
                text_filters=text_ranges,
            )

        if len(parsed) > 1 and self.parallel:
            with ThreadPoolExecutor(max_workers=len(parsed)) as pool:
                per_query = list(pool.map(search_one, parsed))
        else:
            per_query = [search_one(q) for q in parsed]

        # Gom ứng viên theo video
        by_video: dict[str, list[list[dict]]] = {}
        for q_idx, items in enumerate(per_query):
            for item in items:
                by_video.setdefault(item["video_id"], [[] for _ in parsed])[q_idx].append(item)

        max_gap = self.settings.max_frame_gap
        sequences: dict[str, list[list[dict]]] = {}
        for vid, groups in by_video.items():
            if any(not g for g in groups):
                continue

            # Gom ứng viên gần nhau (cùng shot hoặc cách <= 75 frame), giữ frame điểm cao nhất
            clustered_groups = []
            for g in groups:
                ordered = sorted(g, key=lambda x: x["keyframe_index"])
                clustered: list[dict] = []
                current: list[dict] = []
                for cand in ordered:
                    if current:
                        prev = current[-1]
                        same_shot = (
                            cand.get("shot_start_frame", 0) == prev.get("shot_start_frame", 0)
                            and cand.get("shot_start_frame", 0) > 0
                        )
                        close = abs(cand["keyframe_index"] - prev["keyframe_index"]) <= 75
                        if not (same_shot or close):
                            clustered.append(max(current, key=lambda x: x["score"]))
                            current = []
                    current.append(cand)
                if current:
                    clustered.append(max(current, key=lambda x: x["score"]))
                if len(clustered) > 15:
                    top = sorted(clustered, key=lambda x: x["score"], reverse=True)[:15]
                    clustered = sorted(top, key=lambda x: x["keyframe_index"])
                clustered_groups.append(clustered)

            found: list[list[dict]] = []

            def walk(q_idx: int, path: list[dict]) -> None:
                if len(found) >= 50:  # chặn bùng nổ tổ hợp
                    return
                if q_idx == len(parsed):
                    found.append(list(path))
                    return
                for cand in clustered_groups[q_idx]:
                    if path:
                        gap = cand["keyframe_index"] - path[-1]["keyframe_index"]
                        if not (0 < gap <= max_gap):
                            continue
                    path.append(cand)
                    walk(q_idx + 1, path)
                    path.pop()

            walk(0, [])
            if found:
                sequences[vid] = found

        results = []
        if group_by_video:
            for vid, seqs in sequences.items():
                scored = [(sum(f["score"] for f in s) / len(s), s) for s in seqs]
                video_score = sum(sc for sc, _ in scored) / len(scored)
                best_score, best = max(scored, key=lambda x: x[0])
                results.append(
                    {
                        "video_id": vid,
                        "sequence_score": video_score,
                        "best_sequence_score": best_score,
                        "frames": best,
                        "display_frames": best,
                        "all_sequences_count": len(seqs),
                        "keyframe_index": best[0]["keyframe_index"],
                        "score": video_score,
                    }
                )
        else:
            for vid, seqs in sequences.items():
                for s in seqs:
                    score = sum(f["score"] for f in s) / len(s)
                    results.append(
                        {
                            "video_id": vid,
                            "sequence_score": score,
                            "best_sequence_score": score,
                            "frames": s,
                            "display_frames": s,
                            "all_sequences_count": 1,
                            "keyframe_index": s[0]["keyframe_index"],
                            "score": score,
                        }
                    )
        results.sort(key=lambda x: x["sequence_score"], reverse=True)
        return results[:limit]

    # ------------------------------------------------------------------ caption_search
    def caption_search(
        self,
        query: str,
        top_k: int = 500,
        score_threshold: float = 0.0,
        limit: int = 100,
        ocr_query: Any = None,
        audio_query: Any = None,
        objects: list | None = None,  # BE cũ nhận nhưng không dùng cho caption
        dense_weight: float | None = None,
        bm25_weight: float | None = None,
        text_filters: Any = None,
    ) -> list[dict[str, Any]]:
        """Kết hợp vector caption (Qwen3_Embedding, mỗi aspect 1 vector) và BM25."""
        if not query or not query.strip():
            return []

        search_query = query
        translated = None
        if self.settings.auto_translate_en_caption:
            from app.search.translator import translate_query_to_vi_if_needed

            text, was_en = translate_query_to_vi_if_needed(query)
            if was_en:
                search_query = translated = text

        if CAPTION_MODEL not in self.encoders:
            logger.error("Chưa nạp encoder caption '%s'.", CAPTION_MODEL)
            return []
        query_vector = self.encoders.encode(CAPTION_MODEL, search_query)[0].tolist()

        ocr_ranges = None
        if ocr_query:
            ocr_ranges = self._get_ocr_filter_ranges(ocr_query)
            if not ocr_ranges:
                return []
        transcript_ranges = self._get_transcript_filter_ranges(audio_query) if audio_query else None
        text_ranges = None
        if text_filters:
            text_ranges = self._get_text_filter_ranges(text_filters)
            if not text_ranges:
                return []

        def search_aspect(aspect: str):
            try:
                points = self.qdrant.query_points(
                    collection_name=self.caption_collection,
                    query=query_vector,
                    using=aspect,
                    limit=top_k,
                    search_params=self.search_params,
                    with_payload=True,
                ).points
                return aspect, points
            except Exception as exc:
                logger.warning("Tìm caption aspect '%s' lỗi: %s", aspect, exc)
                return aspect, []

        def search_bm25():
            try:
                return search_caption_bm25(self.es, self.settings.es_caption_index_name, search_query, size=top_k)
            except Exception as exc:
                logger.warning("Tìm caption BM25 lỗi: %s", exc)
                return []

        payloads: dict[Any, dict] = {}
        aspect_raw: dict[Any, dict[str, float]] = {}
        all_scores: list[float] = []
        with ThreadPoolExecutor(max_workers=len(CAPTION_ASPECT_KEYS) + 1) as pool:
            aspect_futures = [pool.submit(search_aspect, a) for a in CAPTION_ASPECT_KEYS]
            bm25_future = pool.submit(search_bm25)
            for future in aspect_futures:
                aspect, points = future.result()
                for p in points:
                    payloads[p.id] = p.payload
                    aspect_raw.setdefault(p.id, {})[aspect] = p.score
                    all_scores.append(p.score)
            bm25_hits = bm25_future.result()

        # Chuẩn hoá min-max CHUNG cho mọi aspect; điểm shot = aspect cao nhất
        dense: dict[Any, float] = {}
        best_aspects: dict[Any, str] = {}
        if all_scores:
            low, high = min(all_scores), max(all_scores)
            span = high - low if high > low else 1.0
            for pid, per_aspect in aspect_raw.items():
                best = max(per_aspect, key=per_aspect.get)
                raw = per_aspect[best]
                dense[pid] = (raw - low) / span if high > low else (1.0 if high > 0 else 0.0)
                best_aspects[pid] = best

        bm25: dict[str, float] = {}
        bm25_data: dict[str, dict] = {}
        if bm25_hits:
            scores = [h["bm25_score"] for h in bm25_hits]
            low, high = min(scores), max(scores)
            span = high - low if high > low else 1.0
            for h in bm25_hits:
                pid = point_id(h["video_id"], h["shot_idx"])
                bm25[pid] = (h["bm25_score"] - low) / span if high > low else 1.0
                bm25_data[pid] = h

        w_dense = dense_weight if dense_weight is not None else self.settings.caption_dense_weight
        w_bm25 = bm25_weight if bm25_weight is not None else self.settings.caption_bm25_weight
        if dense and bm25:
            total = w_dense + w_bm25
            if total > 0:
                w_dense, w_bm25 = w_dense / total, w_bm25 / total
        elif dense:
            w_dense, w_bm25 = 1.0, 0.0
        elif bm25:
            w_dense, w_bm25 = 0.0, 1.0
        else:
            return []

        # ID của Qdrant có thể là UUID object -> đưa hết về chuỗi để khớp với BM25
        dense = {str(k): v for k, v in dense.items()}
        best_aspects = {str(k): v for k, v in best_aspects.items()}
        payloads = {str(k): v for k, v in payloads.items()}

        all_ids = set(dense) | set(bm25)
        final = {pid: w_dense * dense.get(pid, 0.0) + w_bm25 * bm25.get(pid, 0.0) for pid in all_ids}

        for pid in all_ids:
            if pid not in payloads and pid in bm25_data:
                h = bm25_data[pid]
                payloads[pid] = {
                    "video_id": h["video_id"],
                    "shot_idx": h["shot_idx"],
                    "start_frame": h.get("start_frame", 0),
                    "end_frame": h.get("end_frame", 0),
                    "representative_frame": h.get("representative_frame", 0),
                    "keyframe_idx": h.get("representative_frame", 0),
                    "start_sec": h.get("start_sec"),
                    "end_sec": h.get("end_sec"),
                    "caption_text": h.get("caption_text", ""),
                    "aspects": h.get("aspects", {}),
                    "ocr_detected": h.get("ocr_detected", []),
                    "audio_transcript": h.get("audio_transcript", ""),
                }

        def rep_frame(payload: dict) -> int:
            return payload.get("representative_frame", payload.get("keyframe_idx", 0))

        for check, data in (
            (self._frame_in_ocr_ranges, ocr_ranges),
            (self._frame_in_transcript_ranges, transcript_ranges),
            (self._frame_in_text_filter_ranges, text_ranges),
        ):
            if data is None:
                continue
            final = {
                pid: s
                for pid, s in final.items()
                if check(payloads.get(pid, {}).get("video_id"), rep_frame(payloads.get(pid, {})), data) > 0.0
            }

        results = []
        for pid, score in sorted(final.items(), key=lambda x: x[1], reverse=True):
            if score < score_threshold:
                continue
            payload = payloads.get(pid, {})
            best_key = best_aspects.get(pid, "tong_the_canh_quay")
            aspects = payload.get("aspects", {}) or {}
            frame = rep_frame(payload)
            item = {
                "video_id": payload.get("video_id"),
                "keyframe_index": frame,
                "score": score,
                "dense_score": dense.get(pid, 0.0),
                "bm25_score": bm25.get(pid, 0.0),
                "shot_idx": payload.get("shot_idx", 0),
                "shot_start_frame": payload.get("start_frame", 0),
                "shot_end_frame": payload.get("end_frame", 0),
                "representative_frame": frame,
                "caption_text": payload.get("caption_text", ""),
                "best_aspect": best_key,
                "best_aspect_caption": aspects.get(best_key, "") or payload.get("caption_text", ""),
                "aspects": aspects,
                "result_type": "caption",
            }
            if translated:
                item["translated_query"] = translated
            results.append(item)
            if len(results) >= limit:
                break
        return results

    # ------------------------------------------------------------------ fused_search
    def fused_search(
        self,
        query: str,
        model_names: list[str] | None = None,
        objects: list | None = None,
        top_k: int = 1000,
        score_threshold: float = 0.0,
        limit: int = 100,
        ocr_query: Any = None,
        audio_query: Any = None,
        keyframe_weight: float | None = None,
        caption_weight: float | None = None,
        text_filters: Any = None,
        group_by_shot: bool = False,
    ) -> list[dict[str, Any]]:
        """Gộp tìm keyframe và tìm caption; frame được cả 2 xác nhận thì được cộng thưởng."""
        w_kf = keyframe_weight if keyframe_weight is not None else self.settings.keyframe_search_weight
        w_cap = caption_weight if caption_weight is not None else self.settings.caption_search_weight

        text_ranges = None
        if text_filters:
            text_ranges = self._get_text_filter_ranges(text_filters, model_names=model_names)
            if not text_ranges:
                return []

        with ThreadPoolExecutor(max_workers=2) as pool:
            kf_future = pool.submit(
                self.semantic_search,
                query,
                model_names=model_names,
                objects=objects,
                top_k=top_k,
                score_threshold=0.0,
                limit=top_k,
                ocr_query=ocr_query,
                audio_query=audio_query,
                text_filters=text_ranges,
            )
            cap_future = pool.submit(
                self.caption_search,
                query,
                top_k=top_k,
                score_threshold=0.0,
                limit=top_k,
                ocr_query=ocr_query,
                audio_query=audio_query,
                objects=objects,
                text_filters=text_ranges,
            )
            kf_results = kf_future.result()
            cap_results = cap_future.result()

        translated = next((r["translated_query"] for r in cap_results if "translated_query" in r), None)

        kf_scores: dict[tuple[str, int], float] = {}
        kf_extra: dict[tuple[str, int], dict[str, str]] = {}
        for r in kf_results:
            key = (r["video_id"], r["keyframe_index"])
            kf_scores[key] = r["score"]
            kf_extra[key] = {"ocr_text": r.get("ocr_text", ""), "audio_text": r.get("audio_text", "")}

        # Điểm caption của shot gán cho MỌI keyframe trong shot đó
        cap_scores: dict[tuple[str, int], float] = {}
        cap_info: dict[tuple[str, int], dict[str, Any]] = {}
        for r in cap_results:
            vid, start, end, score = r["video_id"], r["shot_start_frame"], r["shot_end_frame"], r["score"]
            frames = self.keyframes.in_range(vid, start, end) or [r["representative_frame"]]
            for kf in frames:
                key = (vid, kf)
                if key not in cap_scores or score > cap_scores[key]:
                    cap_scores[key] = score
                    cap_info[key] = {
                        "shot_idx": r.get("shot_idx", 0),
                        "shot_start_frame": start,
                        "shot_end_frame": end,
                        "caption_text": r.get("caption_text", ""),
                        "best_aspect": r.get("best_aspect", ""),
                        "best_aspect_caption": r.get("best_aspect_caption", ""),
                    }

        all_keys = set(kf_scores) | set(cap_scores)
        if not all_keys:
            return []

        def normalize(scores: dict) -> dict:
            if not scores:
                return {}
            low, high = min(scores.values()), max(scores.values())
            return {k: _minmax(v, low, high) for k, v in scores.items()}

        kf_norm = normalize(kf_scores)
        cap_norm = normalize(cap_scores)

        fused_results = []
        for key in all_keys:
            vid, kf = key
            kf_s = kf_norm.get(key, 0.0)
            cap_s = cap_norm.get(key, 0.0)
            if key in kf_scores and key in cap_scores:
                total_w = w_kf + w_cap
                avg = (w_kf * kf_s + w_cap * cap_s) / total_w if total_w > 0 else (kf_s + cap_s) / 2.0
                fused = min(1.0, max(avg, kf_s, cap_s) + 0.15 * min(kf_s, cap_s))
            elif key in kf_scores:
                fused = kf_s
            else:
                fused = cap_s
            if fused < score_threshold:
                continue

            info = cap_info.get(key, {})
            if info:
                start, end = info["shot_start_frame"], info["shot_end_frame"]
            else:
                start, end = self._shot_bounds(vid, kf)
            extra = kf_extra.get(key, {})
            item = {
                "video_id": vid,
                "keyframe_index": kf,
                "score": fused,
                "keyframe_score": kf_s,
                "caption_score": cap_s,
                "shot_start_frame": start,
                "shot_end_frame": end,
                "ocr_text": extra.get("ocr_text", ""),
                "audio_text": extra.get("audio_text", ""),
                "caption_text": info.get("caption_text", ""),
                "best_aspect": info.get("best_aspect", ""),
                "best_aspect_caption": info.get("best_aspect_caption", ""),
                "result_type": "fused",
            }
            if translated:
                item["translated_query"] = translated
            fused_results.append(item)

        fused_results.sort(key=lambda x: x["score"], reverse=True)
        if group_by_shot:
            return group_results_by_shot(fused_results, limit, extra=True)
        return fused_results[:limit]

