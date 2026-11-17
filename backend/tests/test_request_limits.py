import asyncio
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from app.api.limits import RequestLimitsMiddleware


def test_transport_rejects_before_endpoint_parsing():
    called = []
    app = FastAPI()
    app.add_middleware(RequestLimitsMiddleware, max_body_bytes=4)
    @app.post("/upload")
    async def upload(request: Request):
        called.append(True)
        return {"data": (await request.body()).decode()}
    with TestClient(app) as client:
        assert client.post("/upload", content=b"12345").status_code == 413
    assert called == []


def test_guest_rate_limit_does_not_block_workspace():
    app = FastAPI()
    app.add_middleware(RequestLimitsMiddleware, guest_requests_per_minute=2)
    @app.post("/api/guest/preview")
    def guest(): return {"ok":True}
    @app.get("/api/health")
    def health(): return {"ok":True}
    with TestClient(app) as client:
        assert client.post("/api/guest/preview").status_code == 200
        assert client.post("/api/guest/preview").status_code == 200
        limited = client.post("/api/guest/preview")
        assert limited.status_code == 429 and limited.headers["retry-after"] == "60"
        assert client.get("/api/health").status_code == 200


@pytest.mark.asyncio
async def test_chunked_body_is_limited_without_content_length():
    async def downstream(scope, receive, send):
        while (await receive()).get("more_body"): pass
    middleware = RequestLimitsMiddleware(downstream, max_body_bytes=4)
    chunks = iter([{"type":"http.request","body":b"123","more_body":True},{"type":"http.request","body":b"45","more_body":False}])
    async def receive(): return next(chunks)
    sent = []
    async def send(message): sent.append(message)
    await middleware({"type":"http","method":"POST","path":"/upload","headers":[]}, receive, send)
    assert sent[0]["status"] == 413


@pytest.mark.asyncio
async def test_guest_admission_releases_slot_after_failure():
    async def downstream(scope, receive, send): raise RuntimeError("worker failure")
    middleware = RequestLimitsMiddleware(downstream, guest_concurrency=1)
    async def receive(): return {"type":"http.request", "body":b""}
    async def send(message): pass
    with pytest.raises(RuntimeError):
        await middleware({"type":"http","method":"POST","path":"/api/guest/analyze","headers":[],"client":("test",123)}, receive, send)
    assert middleware.active_guests == 0
