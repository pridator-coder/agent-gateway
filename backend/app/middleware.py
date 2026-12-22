"""Gives every request an id, and logs every request when it finishes."""
import logging
import time
import uuid

from app.logging_config import accept_request_id, request_id_var

logger = logging.getLogger("gateway.http")


class RequestContextMiddleware:
    """Plain ASGI middleware: it wraps the whole app, sees every request.
     
    It's written against ASGI directly rather than with @app.middleware,
    because that shortcut buffers responses in ways that don't suit the
    never-ending SSE stream.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope["headers"])
        incoming = headers.get(b"x-request-id", b"").decode("latin-1") or None
        request_id = accept_request_id(incoming) or uuid.uuid4().hex
        token = request_id_var.set(request_id)

        started = time.perf_counter()
        status = 500  # if the app crashes before answering, that's what the client gets

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                # Echo the id back, so a caller can quote it when reporting a problem.
                message["headers"] = [*message.get("headers", []), (b"x-request-id", request_id.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
            request_id_var.reset(token)