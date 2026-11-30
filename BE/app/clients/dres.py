from typing import Any
from urllib.parse import quote, urlparse

import httpx


class DresApiError(Exception):
    """Lỗi khi gọi DRES, kèm mã HTTP để route trả về cho FE."""

    def __init__(self, status_code: int, message: str, details: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.details = details


class DresClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        normalized = base_url.strip().rstrip("/")
        parsed = urlparse(normalized)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("DRES_BASE_URL phải là URL đầy đủ http(s)://...")
        if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"}:
            raise ValueError("DRES_BASE_URL không phải localhost thì phải dùng https")
        if timeout_seconds <= 0:
            raise ValueError("Timeout DRES phải lớn hơn 0")

        self.base_url = normalized
        self.timeout_seconds = timeout_seconds
        self.transport = transport  # để test: thay DRES thật bằng DRES giả

    async def _request(
        self,
        method: str,
        path: str,
        *,
        expected_statuses: set[int] | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        expected = expected_statuses or {200}
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                transport=self.transport,
                follow_redirects=False,
            ) as client:
                response = await client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise DresApiError(504, "DRES không phản hồi trong thời gian cho phép") from exc
        except httpx.RequestError as exc:
            raise DresApiError(502, "Không thể kết nối tới DRES") from exc

        if response.status_code not in expected:
            details = self._response_body(response)
            message = self._error_message(details) or f"DRES trả về HTTP {response.status_code}"
            raise DresApiError(response.status_code, message, details)
        return response

    @staticmethod
    def _response_body(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return response.text.strip() or None

    @classmethod
    def _error_message(cls, details: Any) -> str | None:
        if isinstance(details, str):
            return details[:500]
        if isinstance(details, dict):
            for key in ("description", "message", "error", "detail"):
                value = details.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()[:500]
                if isinstance(value, dict):
                    nested = cls._error_message(value)
                    if nested:
                        return nested
        return None

    async def login(self, username: str, password: str) -> dict[str, Any]:
        response = await self._request(
            "POST",
            "/api/v2/login",
            json={"username": username, "password": password},
        )
        data = self._response_body(response)
        if not isinstance(data, dict) or not data.get("sessionId"):
            raise DresApiError(502, "Phản hồi đăng nhập DRES không có sessionId")
        return data

    async def list_evaluations(self, session_id: str) -> list[dict[str, Any]]:
        response = await self._request(
            "GET",
            "/api/v2/client/evaluation/list",
            params={"session": session_id},
        )
        data = self._response_body(response)
        if not isinstance(data, list):
            raise DresApiError(502, "Phản hồi danh sách evaluation của DRES không hợp lệ")
        return [item for item in data if isinstance(item, dict)]

    async def current_task(self, session_id: str, evaluation_id: str) -> dict[str, Any]:
        response = await self._request(
            "GET",
            f"/api/v2/client/evaluation/currentTask/{quote(evaluation_id, safe='')}",
            params={"session": session_id},
        )
        data = self._response_body(response)
        if not isinstance(data, dict):
            raise DresApiError(502, "Phản hồi current task của DRES không hợp lệ")
        return data

    async def logout(self, session_id: str) -> None:
        await self._request("GET", "/api/v2/logout", params={"session": session_id})


if __name__ == "__main__":
    # Thử với DRES GIẢ (không cần mạng, không cần mật khẩu thật):
    # uv run python -m app.clients.dres
    import asyncio
    import json

    def fake_dres(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v2/login":
            body = json.loads(request.content)
            if body["password"] == "dung":
                return httpx.Response(200, json={"sessionId": "abc123", "username": body["username"]})
            return httpx.Response(401, json={"description": "Sai tên đăng nhập hoặc mật khẩu"})
        if request.url.path == "/api/v2/client/evaluation/list":
            return httpx.Response(200, json=[{"id": "eval-1", "name": "Vòng sơ khảo"}])
        return httpx.Response(404, json={"description": "Không tìm thấy"})

    async def demo() -> None:
        client = DresClient("https://dres.example", transport=httpx.MockTransport(fake_dres))
        print("1. Đăng nhập đúng:", await client.login("team_197", "dung"))
        print("2. Evaluation:", await client.list_evaluations("abc123"))
        try:
            await client.login("team_197", "sai")
        except DresApiError as exc:
            print("3. Đăng nhập sai:", exc.status_code, exc.message)
        try:
            await DresClient("http://localhost:1").login("a", "b")
        except DresApiError as exc:
            print("4. DRES tắt:", exc.status_code, exc.message)
        try:
            DresClient("http://dres.example")
        except ValueError as exc:
            print("5. URL không an toàn:", exc)

    asyncio.run(demo())