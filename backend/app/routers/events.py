from collections.abc import AsyncIterable

from fastapi import APIRouter, Depends
from fastapi.sse import EventSourceResponse

from app.auth import check_login_briefly
from app.events import broadcaster

router = APIRouter(prefix="/v1", tags=["events"])


@router.get("/events", response_class=EventSourceResponse, dependencies=[Depends(check_login_briefly)])
async def stream_events() -> AsyncIterable[dict]:
    """One long-lived response per open dashboard tab.

    `async def` matters here: this function spends its life waiting, and
    an async function waits without holding a thread. FastAPI sends each
    yielded dict as one SSE message, and sends a keep-alive comment when
    things are quiet so proxies don't close an idle connection.
    """
    queue = broadcaster.subscribe()
    try:
        yield {"type": "connected"}
        while True:
            yield await queue.get()
    finally:
        # Runs when the browser disconnects (tab closed, page reloaded)
        # or the server shuts down.
        broadcaster.unsubscribe(queue)