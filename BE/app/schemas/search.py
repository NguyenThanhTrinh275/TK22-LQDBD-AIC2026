from typing import Any, Literal

from pydantic import BaseModel


class SearchQuery(BaseModel):
    """Giống SearchQuery của BE cũ.

    text_queries: danh sách hành động. Mỗi phần tử là chuỗi hoặc
        {"text": ..., "ocr": ..., "audio": ..., "objects": [...]}.
        1 phần tử -> tìm 1 sự kiện; nhiều phần tử -> tìm chuỗi sự kiện theo thời gian.
    text_filters / ocr_query / audio: chuỗi, {"text", "level": "frame"|"video"} hoặc danh sách.
    objects: [{"label": "person", "min_instances": 1, "max_instances": 3}] hoặc {"label", "count"}.
    """

    text_queries: list[Any] | None = []
    text_filters: Any = None
    anchor_index: int = 0
    models: list[str] | None = None
    objects: list[Any] | None = None
    audio: Any = None
    ocr_query: Any = None
    group_by_shot: bool = False
    group_by_video: bool = False
    score_threshold: float = 0.0
    limit: int = 100
    search_mode: Literal["keyframe", "caption", "both"] | str = "keyframe"
    caption_weight: float | None = None


class OCRSearchQuery(BaseModel):
    query: str
    fuzziness: str = "AUTO"
    limit: int = 200
