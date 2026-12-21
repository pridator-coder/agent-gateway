"""Timeout*****pire held calls that nobody decided in time.

A background loop (started in main.py) sweeps every 30 seconds. Each
sweep writes an "expired" approval for every overdue held call, which
the agent then sees as refused. Nothing is updated; expiring is just
one more decision, written by the system instead of a reviewer.
"""
import asyncio
import logging
from datetime import timedelta

from sqlalchemy import exists, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.events import broadcaster
from app.models import Approval, ToolCall

# Uvicorn only prints its own loggers, so borrow its main one for now.
# The structured logging in days 15–16 replaces this.
logger = logging.getLogger("uvicorn.error")

# How long a held call waits for a reviewer before it's refused.
APPROVAL_TIMEOUT = timedelta(minutes=15)

# How often the background loop checks.
SWEEP_INTERVAL_SECONDS = 30


def expire_overdue(db: Session) -> int:
    """Write an 'expired' decision for every overdue held call. Returns how many."""
    overdue = (
        db.query(ToolCall)
        .filter(
            ToolCall.verdict == "require_approval",
            ~exists().where(Approval.tool_call_id == ToolCall.id),  # no decision yet
            ToolCall.requested_at < func.now() - APPROVAL_TIMEOUT,
        )
        # Lock the rows we're about to expire, the same lock a reviewer takes.
        # skip_locked: if a reviewer is deciding a call right now, skip it
        # instead of waiting. Their decision wins, and the next sweep won't
        # see that call at all, because it will have an approval.
        .with_for_update(skip_locked=True)
        .all()
    )

    minutes = int(APPROVAL_TIMEOUT.total_seconds() // 60)
    for call in overdue:
        db.add(Approval(
            tool_call_id=call.id,
            status="expired",
            note=f"No decision within {minutes} minutes",
        ))

    try:
        db.commit()
    except IntegrityError:
        # The unique constraint caught a decision that slipped in anyway.
        # Nothing is lost: the overdue calls are picked up next sweep.
        db.rollback()
        return 0

    for call in overdue:
        broadcaster.publish({"type": "approval.decided", "tool_call_id": call.id, "status":"expired"})
    return len(overdue)


def _sweep_once() -> int:
    # The loop has no request, so it can't use get_db: it opens its own session.
    with SessionLocal() as db:
        return expire_overdue(db)


async def run_expiry_loop() -> None:
    """Runs for the life of the app. Started and stopped in main.py."""
    while True:
        try:
            # The database work is ordinary blocking code, so it runs in a
            # worker thread. Running it directly here would freeze every
            # other request while the sweep runs.
            expired = await asyncio.to_thread(_sweep_once)
            if expired:
                logger.info("Expired %d held call(s)",expired)
        except Exception:
            # A failed sweep (say, the database restarting) must not end
            # the loop, or timeouts would silently stop for good.
            logger.exception("Expiry sweep failed; will retry")
        await asyncio.sleep(SWEEP_INTERVAL_SECONDS)