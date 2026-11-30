"""Kiểm tra dữ liệu và tạo nội dung bài nộp DRES (AIC 2026) cho 3 chế độ KIS / Q&A / TRAKE."""

import hashlib
import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


def normalize_video_id(video_id: str) -> str:
    """Bỏ đuôi file và đổi về dạng DRES dùng: L21-V001 -> L21_V001, N097_V001 -> N097-V001."""
    raw = video_id.strip()
    if not raw or "/" in raw or "\\" in raw:
        raise ValueError("Video ID không hợp lệ")
    path = Path(raw)
    normalized = path.stem if path.suffix.lower() in VIDEO_EXTENSIONS else raw
    if not normalized or not VIDEO_ID_PATTERN.fullmatch(normalized):
        raise ValueError("Video ID không hợp lệ")
    # Video giao thông (bắt đầu bằng N) trên DRES dùng dấu gạch ngang: N097-V001
    if re.match(r"^N\d+_", normalized, re.IGNORECASE):
        normalized = re.sub(r"^(N\d+)_([A-Za-z0-9]+)$", r"\1-\2", normalized, flags=re.IGNORECASE)
    # Video L trên DRES dùng dấu gạch dưới: L21_V001
    elif re.match(r"^L\d+-", normalized, re.IGNORECASE):
        normalized = re.sub(r"^(L\d+)-([A-Za-z0-9]+)$", r"\1_\2", normalized, flags=re.IGNORECASE)
    return normalized


def _validate_time_ms(time_ms: int | None) -> int:
    if time_ms is None or isinstance(time_ms, bool) or time_ms < 0:
        raise ValueError("Thời gian submit phải là số nguyên millisecond không âm")
    return int(time_ms)


def _validate_frame_ids(frame_ids: Iterable[int] | None) -> list[int]:
    frames = list(frame_ids or [])
    if not frames:
        raise ValueError("TRAKE cần ít nhất một frame")
    if any(isinstance(frame, bool) or not isinstance(frame, int) or frame < 0 for frame in frames):
        raise ValueError("TRAKE chỉ chấp nhận frame ID nguyên không âm")
    if len(set(frames)) != len(frames):
        raise ValueError("TRAKE không chấp nhận frame trùng nhau")
    if any(current >= following for current, following in zip(frames, frames[1:])):
        raise ValueError("Frame TRAKE phải tăng nghiêm ngặt theo thứ tự thời gian")
    return frames


def build_dres_submission_payload(
    *,
    mode: str,
    video_id: str,
    time_ms: int | None = None,
    answer: str | None = None,
    frame_ids: Iterable[int] | None = None,
) -> dict[str, Any]:
    """Dữ liệu sai -> ValueError (câu báo lỗi tiếng Việt để hiện cho người dùng)."""
    normalized_video_id = normalize_video_id(video_id)
    normalized_mode = mode.strip().lower()

    if normalized_mode == "kis":
        timestamp = _validate_time_ms(time_ms)
        dres_answer: dict[str, Any] = {
            "mediaItemName": normalized_video_id,
            "start": timestamp,
            "end": timestamp,
        }
    elif normalized_mode == "qa":
        timestamp = _validate_time_ms(time_ms)
        normalized_answer = (answer or "").strip()
        if not normalized_answer:
            raise ValueError("Q&A cần câu trả lời")
        if any(character in normalized_answer for character in ("\n", "\r")):
            raise ValueError("Câu trả lời Q&A phải nằm trên một dòng")
        dres_answer = {"text": f"QA-{normalized_answer}-{normalized_video_id}-{timestamp}"}
    elif normalized_mode == "trake":
        frames = _validate_frame_ids(frame_ids)
        frame_text = ",".join(str(frame) for frame in frames)
        dres_answer = {"text": f"TR-{normalized_video_id}-{frame_text}"}
    else:
        raise ValueError("Loại submission không được hỗ trợ")

    return {"answerSets": [{"answers": [dres_answer]}]}


def submission_fingerprint(evaluation_id: str, payload: dict[str, Any]) -> str:
    """Mã băm của (evaluation, bài nộp): 2 bài giống hệt nhau -> cùng mã, dùng để chống nộp trùng."""
    serialized = json.dumps(
        {"evaluationId": evaluation_id, "payload": payload},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    # Thử: uv run python -m app.services.dres_submission
    print("KIS  :", build_dres_submission_payload(mode="kis", video_id="L21-V001.mp4", time_ms=50000))
    print("Q&A  :", build_dres_submission_payload(mode="qa", video_id="L21_V001", time_ms=50000, answer="màu đỏ"))
    print("TRAKE:", build_dres_submission_payload(mode="trake", video_id="N097_V001", frame_ids=[10, 250, 900]))
    for bad in (
        {"mode": "kis", "video_id": "L21_V001"},
        {"mode": "qa", "video_id": "L21_V001", "time_ms": 1, "answer": " "},
        {"mode": "trake", "video_id": "L21_V001", "frame_ids": [900, 250]},
        {"mode": "kis", "video_id": "../etc/passwd", "time_ms": 1},
    ):
        try:
            build_dres_submission_payload(**bad)
        except ValueError as exc:
            print("Lỗi  :", bad, "->", exc)
