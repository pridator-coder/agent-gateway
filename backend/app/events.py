"""Live events: tell every open dashboard that something changed.

Endpoints and the expiry sweep call publish() after they commit. Each
open browser tab has its own queue here, and the /v1/events stream
(routers/events.py) forwards that queue to the browser.

Events are deliberately small, like {"type": "tool_call.created", "id": 7}.
They say *what* changed, not the new data. The browser responds by
re-fetching through the normal API, so there's still one source of truth
for what the data looks like.

This works within one server process. With several processes behind a
load balancer, each would only hear its own events; the usual fix is to
route them through Postgres LISTEN/NOTIFY or Redis pub/sub instead.
"""
import asyncio
from typing import Any

Event = dict[str, Any]


class Broadcaster:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[Event]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        """Called once at startup (main.py), from the event loop itself."""
        self._loop = loop

    def subscribe(self) -> asyncio.Queue[Event]:
        # A small limit: a tab that stops reading can't make memory grow forever.
        queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        self._subscribers.discard(queue)

    def publish(self, event: Event) -> None:
        """Safe to call from any thread.

        Your endpoints are plain `def` functions, which FastAPI runs in a
        thread pool, and the expiry sweep runs in a thread too. asyncio
        queues may only be touched from the event loop's own thread, so
        call_soon_threadsafe hands the delivery over to that thread.
        """
        if self._loop is None:
            return  # not started (for example, in unit tests)
        self._loop.call_soon_threadsafe(self._deliver, event)

    def _deliver(self, event: Event) -> None:
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                # This tab has fallen far behind. Dropping is safe: the
                # dashboard also re-fetches every 30 seconds as a backstop.
                pass


broadcaster = Broadcaster()