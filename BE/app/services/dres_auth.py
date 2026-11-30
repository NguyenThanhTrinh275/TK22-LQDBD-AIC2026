"""Đăng nhập DRES: gọi DresClient rồi lưu phiên vào DresSessionStore."""

import logging
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from app.clients.dres import DresApiError, DresClient
from app.core.config import Settings
from app.services.dres_session import DresSession, DresSessionStore

logger = logging.getLogger(__name__)

DRES_COOKIE_NAME = "aic_dres_session"
COOKIE_MAX_AGE = 8 * 60 * 60  # 8 giờ, bằng thời hạn phiên


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    """Chỉ giữ thông tin an toàn để gửi cho FE (bỏ sessionId)."""
    return {key: user[key] for key in ("id", "username", "role") if user.get(key) is not None}


def active_evaluations(evaluations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [ev for ev in evaluations if str(ev.get("status", "")).upper() == "ACTIVE"]


def visible_evaluation_ids(session: DresSession) -> set[str]:
    return {str(ev.get("id")) for ev in session.evaluations}


def ensure_visible_evaluation(session: DresSession, evaluation_id: str) -> None:
    """Chỉ cho dùng evaluation đang ACTIVE mà phiên này thấy được."""
    if evaluation_id not in visible_evaluation_ids(session):
        raise DresApiError(404, "Evaluation không tồn tại hoặc không ACTIVE")


@contextmanager
def forget_session_on_401(store: DresSessionStore, session: DresSession) -> Generator[None]:
    """DRES báo 401 (phiên DRES hết hạn) -> xoá luôn phiên nội bộ rồi báo lỗi tiếp."""
    try:
        yield
    except DresApiError as exc:
        if exc.status_code == 401:
            store.delete(session.local_id)
        raise


def session_response(session: DresSession, settings: Settings) -> dict[str, Any]:
    return {
        "connected": True,
        "user": public_user(session.user),
        "evaluations": session.evaluations,
        "selectedEvaluationId": session.selected_evaluation_id,
        "defaultUsername": settings.dres_default_username,
        "dresBaseUrl": settings.dres_base_url,
    }


def disconnected_response(settings: Settings) -> dict[str, Any]:
    return {
        "connected": False,
        "defaultUsername": settings.dres_default_username,
        "dresBaseUrl": settings.dres_base_url,
    }


async def pick_running_evaluation(
    client: DresClient, dres_session_id: str, evaluations: list[dict[str, Any]]
) -> str | None:
    """Chọn evaluation đầu tiên đang có task chạy; không có thì lấy evaluation đầu tiên."""
    for ev in evaluations:
        ev_id = str(ev.get("id"))
        try:
            task = await client.current_task(dres_session_id, ev_id)
        except DresApiError:
            continue
        if task.get("name"):
            return ev_id
    return str(evaluations[0].get("id")) if evaluations else None


async def login_to_dres(
    client: DresClient,
    store: DresSessionStore,
    username: str,
    password: str,
    old_local_id: str | None,
) -> DresSession:
    username = username.strip()
    if not username or not password:
        raise DresApiError(422, "Username và password không được để trống")

    # Đăng nhập lại -> đăng xuất phiên cũ trước
    old_session = store.delete(old_local_id)
    if old_session is not None:
        try:
            await client.logout(old_session.dres_session_id)
        except DresApiError:
            pass

    dres_user = await client.login(username, password)
    dres_session_id = dres_user["sessionId"]
    evaluations = active_evaluations(await client.list_evaluations(dres_session_id))
    selected = await pick_running_evaluation(client, dres_session_id, evaluations)

    return store.create(dres_session_id, public_user(dres_user), evaluations, selected)