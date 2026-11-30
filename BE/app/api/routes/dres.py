import logging

from fastapi import APIRouter, HTTPException, Response

from app.api.deps import (
    CurrentDresSessionDep,
    DresClientDep,
    DresCookieDep,
    DresSessionStoreDep,
    SettingsDep,
)
from app.clients.dres import DresApiError
from app.core.config import Settings
from app.schemas.dres import DresEvaluationSelection, DresLoginData, DresSubmissionData
from app.services.dres_auth import (
    COOKIE_MAX_AGE,
    DRES_COOKIE_NAME,
    active_evaluations,
    disconnected_response,
    ensure_visible_evaluation,
    forget_session_on_401,
    login_to_dres,
    session_response,
    visible_evaluation_ids,
)
from app.services.dres_session import DresSession
from app.services.dres_submission import build_dres_submission_payload, submission_fingerprint

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/dres", tags=["dres"])


def set_session_cookie(response: Response, session: DresSession, settings: Settings) -> None:
    response.set_cookie(
        DRES_COOKIE_NAME,
        session.local_id,
        max_age=COOKIE_MAX_AGE,
        httponly=True,  # JavaScript bên FE không đọc được cookie này
        secure=settings.dres_cookie_secure,
        samesite="strict",
        path="/",
    )


@router.post("/login/default")
async def login_default(
    response: Response,
    settings: SettingsDep,
    client: DresClientDep,
    store: DresSessionStoreDep,
    local_id: DresCookieDep = None,
):
    password = settings.dres_default_password.get_secret_value()
    if not password:
        raise HTTPException(503, "DRES_DEFAULT_PASSWORD chưa được cấu hình trong .env")
    session = await login_to_dres(client, store, settings.dres_default_username, password, local_id)
    set_session_cookie(response, session, settings)
    return session_response(session, settings)


@router.post("/login")
async def login(
    data: DresLoginData,
    response: Response,
    settings: SettingsDep,
    client: DresClientDep,
    store: DresSessionStoreDep,
    local_id: DresCookieDep = None,
):
    session = await login_to_dres(client, store, data.username, data.password, local_id)
    set_session_cookie(response, session, settings)
    return session_response(session, settings)


@router.get("/session")
async def session_status(
    response: Response,
    settings: SettingsDep,
    client: DresClientDep,
    store: DresSessionStoreDep,
    local_id: DresCookieDep = None,
):
    session = store.get(local_id)

    # Chưa có phiên mà .env có mật khẩu mặc định -> tự đăng nhập
    password = settings.dres_default_password.get_secret_value()
    if session is None and password:
        try:
            session = await login_to_dres(
                client, store, settings.dres_default_username, password, local_id
            )
            set_session_cookie(response, session, settings)
        except DresApiError as exc:
            logger.warning("Tự đăng nhập DRES thất bại: %s", exc.message)

    if session is None:
        return disconnected_response(settings)
    if session.selected_evaluation_id is None and session.evaluations:
        session.selected_evaluation_id = str(session.evaluations[0].get("id"))
    return session_response(session, settings)


@router.get("/evaluations")
async def list_evaluations(
    client: DresClientDep,
    store: DresSessionStoreDep,
    session: CurrentDresSessionDep,
):
    """Lấy lại danh sách evaluation ACTIVE mới nhất từ DRES."""
    with forget_session_on_401(store, session):
        session.evaluations = active_evaluations(
            await client.list_evaluations(session.dres_session_id)
        )
    # Evaluation đang chọn không còn ACTIVE -> bỏ chọn
    if session.selected_evaluation_id not in visible_evaluation_ids(session):
        session.selected_evaluation_id = None
    return {
        "evaluations": session.evaluations,
        "selectedEvaluationId": session.selected_evaluation_id,
    }


@router.post("/evaluation")
async def select_evaluation(
    data: DresEvaluationSelection,
    store: DresSessionStoreDep,
    session: CurrentDresSessionDep,
):
    """Chọn evaluation sẽ nộp bài vào."""
    ensure_visible_evaluation(session, data.evaluationId)
    store.select_evaluation(session.local_id, data.evaluationId)
    return {"selectedEvaluationId": data.evaluationId}


@router.get("/current-task/{evaluation_id}")
async def current_task(
    evaluation_id: str,
    client: DresClientDep,
    store: DresSessionStoreDep,
    session: CurrentDresSessionDep,
):
    """Task (câu hỏi) đang chạy trong evaluation."""
    ensure_visible_evaluation(session, evaluation_id)
    with forget_session_on_401(store, session):
        task = await client.current_task(session.dres_session_id, evaluation_id)
    return {"task": task}


@router.post("/submit")
async def submit(
    data: DresSubmissionData,
    client: DresClientDep,
    store: DresSessionStoreDep,
    session: CurrentDresSessionDep,
):
    # 1. Chọn evaluation: FE gửi lên, hoặc evaluation đang chọn trong phiên
    if not session.selected_evaluation_id and session.evaluations:
        session.selected_evaluation_id = str(session.evaluations[0].get("id"))
    evaluation_id = data.evaluationId or session.selected_evaluation_id
    if not evaluation_id:
        raise HTTPException(422, "Chưa chọn evaluation")
    ensure_visible_evaluation(session, evaluation_id)

    # 2. Tạo nội dung bài nộp theo chế độ KIS / Q&A / TRAKE
    try:
        payload = build_dres_submission_payload(
            mode=data.mode,
            video_id=data.videoId,
            time_ms=data.timeMs,
            answer=data.answer,
            frame_ids=data.frameIds,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    # 3. Lấy task đang chạy để trả kèm cho FE (không có task -> None, vẫn cho nộp)
    task = None
    try:
        with forget_session_on_401(store, session):
            task = await client.current_task(session.dres_session_id, evaluation_id)
    except DresApiError as exc:
        if exc.status_code != 404:
            raise

    # 4. Chống nộp trùng (bấm 2 lần, hoặc nộp lại y hệt trong 3 giây)
    fingerprint = submission_fingerprint(evaluation_id, payload)
    if not store.begin_submission(session.local_id, fingerprint):
        raise HTTPException(
            409,
            "Submission giống hệt đang được gửi hoặc vừa được gửi. "
            "Hãy chờ 3 giây nếu bạn thực sự muốn nộp lại.",
        )

    # 5. Nộp. Dù thành công hay lỗi đều phải gọi finish_submission
    accepted = False
    try:
        with forget_session_on_401(store, session):
            receipt = await client.submit(session.dres_session_id, evaluation_id, payload)
        accepted = True
    finally:
        store.finish_submission(session.local_id, fingerprint, accepted)

    session.selected_evaluation_id = evaluation_id
    return {
        **receipt,
        "dresStatus": receipt["dresHttpStatus"],
        "result": receipt["rawResult"],
        "evaluationId": evaluation_id,
        "destination": client.masked_submission_url(evaluation_id),
        "payload": payload,
        "task": task,
    }


@router.post("/logout")
async def logout(
    response: Response,
    client: DresClientDep,
    store: DresSessionStoreDep,
    local_id: DresCookieDep = None,
):
    session = store.delete(local_id)
    if session is not None:
        try:
            await client.logout(session.dres_session_id)
        except DresApiError:
            pass
    response.delete_cookie(DRES_COOKIE_NAME, path="/")
    return {"status": "success"}