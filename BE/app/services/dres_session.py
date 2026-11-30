import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from threading import RLock
from typing import Any


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class DresSession:
    local_id: str  # mã nội bộ, gửi cho trình duyệt qua cookie
    dres_session_id: str  # sessionId thật của DRES, chỉ BE biết
    user: dict[str, Any]
    evaluations: list[dict[str, Any]]
    selected_evaluation_id: str | None = None
    last_used: datetime = field(default_factory=_now)


class DresSessionStore:
    def __init__(self, ttl: timedelta = timedelta(hours=8)) -> None:
        self._sessions: dict[str, DresSession] = {}
        self._lock = RLock()  # nhiều request cùng lúc không làm hỏng dict
        self._ttl = ttl

    def create(
        self,
        dres_session_id: str,
        user: dict[str, Any],
        evaluations: list[dict[str, Any]],
        selected_evaluation_id: str | None = None,
    ) -> DresSession:
        local_id = secrets.token_urlsafe(32)  # chuỗi ngẫu nhiên, không đoán được
        if selected_evaluation_id is None and evaluations:
            selected_evaluation_id = str(evaluations[0].get("id"))
        session = DresSession(
            local_id=local_id,
            dres_session_id=dres_session_id,
            user=user,
            evaluations=evaluations,
            selected_evaluation_id=selected_evaluation_id,
        )
        with self._lock:
            self._sessions[local_id] = session
        return session

    def get(self, local_id: str | None) -> DresSession | None:
        """Lấy phiên; quá hạn (không dùng quá ttl) thì xoá và trả None."""
        if not local_id:
            return None
        now = _now()
        with self._lock:
            session = self._sessions.get(local_id)
            if session is None:
                return None
            if now - session.last_used > self._ttl:
                self._sessions.pop(local_id, None)
                return None
            session.last_used = now
            return session

    def delete(self, local_id: str | None) -> DresSession | None:
        if not local_id:
            return None
        with self._lock:
            return self._sessions.pop(local_id, None)

    def select_evaluation(self, local_id: str, evaluation_id: str) -> DresSession | None:
        session = self.get(local_id)
        if session is None:
            return None
        with self._lock:
            session.selected_evaluation_id = evaluation_id
        return session


if __name__ == "__main__":
    # Thử: uv run python -m app.services.dres_session
    import time

    store = DresSessionStore(ttl=timedelta(seconds=1))
    session = store.create(
        "dres-secret-123",
        {"username": "team_197"},
        [{"id": "eval-1"}, {"id": "eval-2"}],
    )
    print("1. Mã nội bộ (gửi cho trình duyệt):", session.local_id)
    print("2. Evaluation mặc định:", session.selected_evaluation_id)
    print("3. Chọn eval-2:", store.select_evaluation(session.local_id, "eval-2").selected_evaluation_id)
    print("4. Mã sai:", store.get("ma-bua"))
    time.sleep(1.1)
    print("5. Sau 1,1 giây (hết hạn):", store.get(session.local_id))