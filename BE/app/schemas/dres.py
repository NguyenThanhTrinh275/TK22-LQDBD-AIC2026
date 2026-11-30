from typing import Literal

from pydantic import BaseModel


class DresLoginData(BaseModel):
    username: str
    password: str


class DresEvaluationSelection(BaseModel):
    evaluationId: str


class DresSubmissionData(BaseModel):
    """Bài nộp FE gửi lên. Mỗi chế độ cần các trường khác nhau:
    kis: videoId + timeMs | qa: videoId + timeMs + answer | trake: videoId + frameIds
    """

    evaluationId: str | None = None  # bỏ trống -> dùng evaluation đang chọn
    mode: Literal["kis", "qa", "trake"]
    videoId: str
    timeMs: int | None = None
    answer: str | None = None
    frameIds: list[int] | None = None
