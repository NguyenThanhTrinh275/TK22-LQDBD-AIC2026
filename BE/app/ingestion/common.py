import logging
from collections.abc import Iterable, Iterator
from typing import TypeVar

logger = logging.getLogger("ingest")

T = TypeVar("T")


class VideoFilter:
    """Chỉ ingest video có mã bắt đầu bằng 1 trong các tiền tố (ví dụ L21 hoặc L21_V001)."""

    def __init__(self, prefixes: list[str] | None = None):
        self.prefixes = [p.strip() for p in (prefixes or []) if p.strip()]

    def __call__(self, video_id: str) -> bool:
        if not self.prefixes:
            return True
        return any(video_id.startswith(p) for p in self.prefixes)

    def __str__(self) -> str:
        return ", ".join(self.prefixes) if self.prefixes else "tất cả video"


def batched(items: Iterable[T], size: int) -> Iterator[list[T]]:
    batch: list[T] = []
    for item in items:
        batch.append(item)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch
