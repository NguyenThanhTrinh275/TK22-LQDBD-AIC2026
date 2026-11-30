import logging

from fastapi import APIRouter, HTTPException, Response

from app.api.deps import DresClientDep, DresCookieDep, DresSessionStoreDep, SettingsDep
from app.clients.dres import DresApiError
from app.core.config import Settings
from app.schemas.dres import DresLoginData
from app.services.dres_auth import (
    COOKIE_MAX_AGE,
    DRES_COOKIE_NAME,
    disconnected_response,
    login_to_dres,
    session_response,
)
from app.services.dres_session import DresSession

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