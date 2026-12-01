"""Chuẩn hoá điều kiện lọc từ request và lọc theo đối tượng (object detection)."""

import uuid
from typing import Any

from qdrant_client.models import FieldCondition, Filter, MatchValue, Range

LEVELS = ("frame", "video")


def point_id(video_id: str, frame_or_shot_idx: int) -> str:
    """ID điểm trong Qdrant: giống hệt BE cũ để dùng chung dữ liệu đã ingest."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{video_id}_{frame_or_shot_idx}"))


def parse_text_items(value: Any) -> list[dict[str, str]]:
    """str | {text, level} | list các thứ đó -> [{"text": ..., "level": "frame"|"video"}]."""
    items = value if isinstance(value, list) else [value]
    parsed: list[dict[str, str]] = []
    for item in items:
        if isinstance(item, str):
            if item.strip():
                parsed.append({"text": item.strip(), "level": "frame"})
        elif isinstance(item, dict):
            text = str(item.get("text", "") or "").strip()
            if text:
                level = str(item.get("level", "frame") or "frame").strip().lower()
                parsed.append({"text": text, "level": level if level in LEVELS else "frame"})
    return parsed


def parse_objects(objects: Any) -> list[dict[str, Any]] | None:
    """Bỏ phần tử sai; {label, count} -> min_instances = max_instances = count."""
    if not isinstance(objects, list):
        return None
    parsed = []
    for obj in objects:
        if not isinstance(obj, dict) or not obj.get("label"):
            continue
        item = dict(obj)
        count = item.pop("count", None)
        if isinstance(count, int) and not isinstance(count, bool) and count > 0:
            item["min_instances"] = count
            item["max_instances"] = count
        parsed.append(item)
    return parsed or None


def matches_object_filters(payload: dict[str, Any] | None, objects: list[dict[str, Any]] | None) -> bool:
    if not objects or not payload:
        return True
    frame_objects = payload.get("objects", [])
    class_counts = payload.get("class_counts", {})
    for obj in objects:
        if not isinstance(obj, dict):
            continue
        label = obj.get("label")
        if not label:
            continue
        if label not in frame_objects:
            return False
        actual = class_counts.get(label, 0)
        if actual < (obj.get("min_instances") or 1):
            return False
        max_instances = obj.get("max_instances")
        if isinstance(max_instances, int) and actual > max_instances:
            return False
    return True


def build_qdrant_filter(objects: list[dict[str, Any]] | None) -> Filter | None:
    """Điều kiện đối tượng -> Filter của Qdrant (lọc ngay trong Qdrant)."""
    if not objects:
        return None
    must = []
    for obj in objects:
        if not isinstance(obj, dict) or not obj.get("label"):
            continue
        label = obj["label"]
        must.append(FieldCondition(key="objects", match=MatchValue(value=label)))
        range_kwargs: dict[str, int] = {"gte": obj.get("min_instances") or 1}
        if isinstance(obj.get("max_instances"), int):
            range_kwargs["lte"] = obj["max_instances"]
        must.append(FieldCondition(key=f"class_counts.{label}", range=Range(**range_kwargs)))
    return Filter(must=must) if must else None
