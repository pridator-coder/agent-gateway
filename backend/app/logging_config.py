"""Structured logging: every log line is one JSON object.

A plain log line like "Refund held" is fine to read and useless to
search. A JSON line like

  {"time": "...", "level": "info", "message": "tool call decided",
   "request_id": "3f2a9c1d...", "tool": "refund_payment", "verdict": "require_approval"}

can be filtered, counted and joined by any log tool: "every call for
this session", "every block in the last hour", "everything that
happened during request 3f2a9c1d".

The request_id is added to every line automatically: middleware.py sets
it once per request, and RequestIdFilter copies it onto each record.

Set LOG_FORMAT=text for human-friendly lines while developing.
"""
import json
import logging
import os
import re
from contextvars import ContextVar
from datetime import datetime, timezone

# The id of whatever the gateway is doing right now: one HTTP request,
# or one run of the expiry sweep. A ContextVar is like a global, except
# each request (each asyncio task, and the threads they hand work to)
# sees its own value, so concurrent requests never mix up their ids.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Callers may send their own id (the agent does), but it ends up in our
# logs, so only safe characters are accepted. Anything else is replaced.
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def accept_request_id(incoming: str | None) -> str | None:
    """Return the caller's id if it's safe to log, otherwise None."""
    if incoming and _SAFE_ID.fullmatch(incoming):
        return incoming
    return None


# Attributes every LogRecord has; anything else on a record was passed
# by us through `extra=` and belongs in the output.
# color_message: a copy of the message with terminal colour codes, added by Uvicorn.
_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "request_id", "color_message"}


def _extras(record: logging.LogRecord) -> dict:
    return {key: value for key, value in vars(record).items() if key not in _STANDARD}


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
            **_extras(record),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        # default=str: anything json can't encode (a datetime, say) becomes text
        return json.dumps(entry, default=str, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        time = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        request_id = (getattr(record, "request_id", None) or "-")[:8]
        fields = " ".join(f"{key}={value}" for key, value in _extras(record).items())
        line = f"{time} {record.levelname:<7} [{request_id}] {record.getMessage()} {fields}".rstrip()
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        return line


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(TextFormatter() if os.environ.get("LOG_FORMAT") == "text" else JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)

    # Send Uvicorn's own messages through the same handler, as JSON.
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
    # Uvicorn's access log is replaced by the request log in middleware.py,
    # which also records the request id and how long the request took.
    logging.getLogger("uvicorn.access").disabled = True