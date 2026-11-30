"""DRES GIẢ để thử BE mà không cần DRES thật. Mật khẩu đúng: "dung".

Chạy: uv run fastapi dev scripts/fake_dres.py --port 8099
"""

import secrets
import time

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI(title="DRES giả")
SESSIONS: set[str] = set()

EVALUATIONS = [
    {"id": "eval-old", "name": "Vòng cũ", "status": "ENDED"},
    {"id": "eval-1", "name": "Vòng sơ khảo", "status": "ACTIVE"},
    {"id": "eval-2", "name": "Vòng chung kết", "status": "ACTIVE"},
]
RUNNING_TASKS = {"eval-2": {"name": "kis-01", "taskGroup": "KIS"}}


def check_session(session: str) -> None:
    if session not in SESSIONS:
        raise HTTPException(401, "Phiên DRES không hợp lệ")


@app.post("/api/v2/login")
def login(body: dict):
    if body.get("password") != "dung":
        return JSONResponse(status_code=401, content={"description": "Sai tên đăng nhập hoặc mật khẩu"})
    session_id = secrets.token_hex(8)
    SESSIONS.add(session_id)
    return {"sessionId": session_id, "id": "u1", "username": body["username"], "role": "PARTICIPANT"}


@app.get("/api/v2/client/evaluation/list")
def list_evaluations(session: str):
    check_session(session)
    return EVALUATIONS


@app.get("/api/v2/client/evaluation/currentTask/{evaluation_id}")
def current_task(evaluation_id: str, session: str):
    check_session(session)
    if evaluation_id not in RUNNING_TASKS:
        return JSONResponse(status_code=404, content={"description": "Không có task đang chạy"})
    return RUNNING_TASKS[evaluation_id]


@app.get("/api/v2/logout")
def logout(session: str):
    SESSIONS.discard(session)
    return {"status": True, "description": "Đã đăng xuất"}


@app.post("/api/v2/submit/{evaluation_id}")
def submit(evaluation_id: str, session: str, body: dict):
    """Chấm giả: KIS/Q&A đúng nếu là video L21_V001, TRAKE trả 202 (chờ chấm). Chậm 1 giây."""
    check_session(session)
    time.sleep(1)  # giống DRES thật cần thời gian xử lý -> thử được bấm nộp 2 lần
    answer = body["answerSets"][0]["answers"][0]
    if answer.get("text", "").startswith("TR-"):
        return JSONResponse(status_code=202, content={"status": True, "description": "Đã nhận, chờ chấm"})
    is_correct = "L21_V001" in (answer.get("mediaItemName") or answer.get("text", ""))
    return {
        "status": True,
        "submission": "CORRECT" if is_correct else "WRONG",
        "description": "Submission received",
    }


@app.post("/test/expire-sessions")
def expire_sessions():
    """Chỉ để thử: làm mọi phiên DRES hết hạn -> BE sẽ nhận 401."""
    SESSIONS.clear()
    return {"status": True}