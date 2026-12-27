"""Gives every request an id, logs every request when it finishes, and
turns any unexpected crash into a clean JSON error."""
import json
import logging
import time
import uuid

from app.logging_config import accept_request_id, request_id_var

logger = logging.getLogger("gateway.http")


class RequestContextMiddleware:
    """Plain ASGI middleware: it wraps the whole app, sees every reques************ written against ASGI directly rather than with @app.middleware,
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
        response_started = False

        async def send_with_id(message):
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status = message["status"]
                # Echo the id back, so a caller can quote it when reporting a problem.
                message["headers"] = [*message.get("headers", []), (b"x-request-id", request_id.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            # Anything not already turned into an HTTP error lands here: a bug,
            # the database going away, a library failing. The full traceback
            # goes to the log, tagged with the request id. The client gets a
            # plain message and the id to quote, never the traceback.
            logger.exception("unhandled error", extra={"method": scope["method"], "path": scope["path"]})
            if response_started:
                # Part of a response is already on its way (an SSE stream,
                # say). It's too late to send an error, so let the
                # connection close.
                raise
            await _send_internal_error(send, request_id)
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


async def _send_internal_error(send, request_id: str) -> None:
    body = json.dumps({
        "detail": "Something went wrong on our side. Quote the request id if you report it.",
        "request_id": request_id,
    }).encode()
    await send({
        "type": "http.response.start",
        "status": 500,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
            (b"x-request-id", request_id.encode()),
        ],
    })
    await send({"type": "http.response.body", "body": body})