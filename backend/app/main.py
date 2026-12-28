# uvicorn app.main:app --reload --timeout-graceful-shutdown 1

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.logging_config import configure_logging
from app.middleware import RequestContextMiddleware
from app.routers import tool_calls, policies, approvals, events, sessions, tools, metrics, auth
import asyncio
from contextlib import asynccontextmanager

from app.expiry import run_expiry_loop
from app.events import broadcaster

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Everything before `yield` runs once at startup, everything after
    # it runs once at shutdown.
    broadcaster.start(asyncio.get_running_loop())
    sweeper = asyncio.create_task(run_expiry_loop())
    yield
    sweeper.cancel()

configure_logging()

app = FastAPI(title="Agent Security Gateway", lifespan=lifespan, version="0.1.0")

app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"]
)
app.include_router(tool_calls.router)
app.include_router(policies.router)
app.include_router(approvals.router)
app.include_router(events.router)
app.include_router(sessions.router)
app.include_router(tools.router)
app.include_router(metrics.router)
app.include_router(auth.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}