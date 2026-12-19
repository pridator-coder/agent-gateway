from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import tool_calls, policies, approvals

app = FastAPI(title="Agent Security Gateway", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tool_calls.router)
app.include_router(policies.router)
app.include_router(approvals.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}