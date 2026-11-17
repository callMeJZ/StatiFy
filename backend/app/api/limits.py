"""Transport limits and bounded per-worker guest admission."""
import time
from collections import deque
from starlette.responses import JSONResponse


class RequestLimitsMiddleware:
    def __init__(self, app, max_body_bytes=26_000_000, guest_body_bytes=2_065_536, guest_requests_per_minute=30, guest_concurrency=4):
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.guest_body_bytes = guest_body_bytes
        self.guest_requests_per_minute = guest_requests_per_minute
        self.guest_concurrency = guest_concurrency
        self.requests = {}
        self.active_guests = 0
        self.active_workloads = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        guest = "/guest/" in scope["path"] and scope["method"] == "POST"
        workload = guest or ("/datasets/" in scope["path"] and scope["method"] in {"POST", "PATCH", "DELETE"})
        limit = self.guest_body_bytes if guest else self.max_body_bytes
        headers = dict(scope.get("headers", []))
        try:
            length = int(headers.get(b"content-length", b"0"))
        except ValueError:
            return await JSONResponse({"detail": "Invalid Content-Length."}, 400)(scope, receive, send)
        if length > limit:
            return await JSONResponse({"detail": "Request body exceeds the upload limit."}, 413)(scope, receive, send)
        if workload and self.active_workloads >= self.guest_concurrency:
            return await JSONResponse({"detail": "Analysis service is busy. Try again shortly."}, 429, headers={"Retry-After":"5"})(scope, receive, send)
        if guest:
            now = time.monotonic()
            # Trust ASGI's client address, not user-controlled forwarded headers.
            key = (scope.get("client") or ("unknown",))[0]
            if len(self.requests) >= 10_000:
                self.requests = {k: v for k, v in self.requests.items() if v and now - v[-1] < 60}
                if key not in self.requests and len(self.requests) >= 10_000:
                    return await JSONResponse({"detail": "Guest service is busy. Try again shortly."}, 429, headers={"Retry-After":"60"})(scope, receive, send)
            timestamps = self.requests.setdefault(key, deque())
            while timestamps and now - timestamps[0] >= 60:
                timestamps.popleft()
            if len(timestamps) >= self.guest_requests_per_minute or self.active_guests >= self.guest_concurrency:
                return await JSONResponse({"detail":"Guest request limit reached. Try again shortly."}, 429, headers={"Retry-After":"60"})(scope, receive, send)
            timestamps.append(now)
            self.active_guests += 1
        if workload:
            self.active_workloads += 1
        received = 0
        too_large = False
        response_started = False

        async def bounded_receive():
            nonlocal received, too_large
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    too_large = True
                    raise BodyTooLarge()
            return message

        async def bounded_send(message):
            nonlocal response_started
            if too_large:
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            try:
                await self.app(scope, bounded_receive, bounded_send)
            except BodyTooLarge:
                pass
            if too_large and not response_started:
                await JSONResponse({"detail": "Request body exceeds the upload limit."}, 413)(scope, receive, send)
        finally:
            if guest:
                self.active_guests -= 1
            if workload:
                self.active_workloads -= 1


class BodyTooLarge(Exception):
    pass
