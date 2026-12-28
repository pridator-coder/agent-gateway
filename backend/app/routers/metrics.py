"""Numbers for the metrics panel, computed in the database.

Every figure is an aggregate over a time window (the last 24 hours by
default). Postgres does the counting, averaging and percentiles, so
only a few dozen numbers cross the wire, however many calls there were.

Evaluation runs are left out unless asked for: the suite deliberately
fires attacks at the gateway, and counting them would make the real
traffic look far more hostile than it is.
"""
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import AgentSession, Approval, Policy, ToolCall
from app.schemas import MetricsResponse

router = APIRouter(prefix="/v1/metrics", tags=["metrics"], dependencies=[Depends(get_current_user)])

EVAL_AGENT = "eval-harness"


def _percentile(column, fraction: float):
    # percentile_cont(0.95) WITHIN GROUP (ORDER BY column): the value below
    # which 95% of the rows fall. NULLs (tools that didn't run) are ignored.
    return func.percentile_cont(fraction).within_group(column)


@router.get("", response_model=MetricsResponse)
def get_metrics(
    hours: int = Query(24, ge=1, le=24 * 7),
    include_evals: bool = False,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    since = func.now() - timedelta(hours=hours)

    # Every query below starts from "tool calls in the window", joined to
    # their session so evaluation traffic can be filtered out.
    def in_window(query):
        query = query.join(AgentSession, AgentSession.id == ToolCall.session_id).where(ToolCall.requested_at >= since)
        if not include_evals:
            query = query.where(AgentSession.agent_name != EVAL_AGENT)
        return query

    # 1. How many calls, and what happened to them.
    by_verdict = dict(
        db.execute(in_window(select(ToolCall.verdict, func.count()).select_from(ToolCall)).group_by(ToolCall.verdict)).all()
    )

    # 2. How long the gateway takes: the middle and the slow end.
    latency = db.execute(
        in_window(
            select(
                _percentile(ToolCall.decision_ms, 0.5),
                _percentile(ToolCall.decision_ms, 0.95),
                _percentile(ToolCall.tool_ms, 0.5),
                _percentile(ToolCall.tool_ms, 0.95),
            ).select_from(ToolCall)
        )
    ).one()

    # 3. Approvals: how they were decided, and how long people took.
    wait_seconds = func.extract("epoch", Approval.decided_at - ToolCall.requested_at)
    approvals = db.execute(
        in_window(
            select(
                func.count().filter(Approval.status == "approved"),
                func.count().filter(Approval.status == "denied"),
                func.count().filter(Approval.status == "expired"),
                # Expired requests didn't get a human answer, so they'd skew
                # "how long do reviewers take" towards the timeout.
                _percentile(case((Approval.status != "expired", wait_seconds)), 0.5),
                func.count().filter(Approval.id.is_(None), ToolCall.verdict == "require_approval"),
            )
            .select_from(ToolCall)
            .outerjoin(Approval, Approval.tool_call_id == ToolCall.id)
        )
    ).one()

    # 4. Tokens, from sessions that ended in the window.
    session_filter = [AgentSession.ended_at >= since]
    if not include_evals:
        session_filter.append(AgentSession.agent_name != EVAL_AGENT)
    tokens = db.execute(
        select(
            func.coalesce(func.sum(AgentSession.input_tokens), 0),
            func.coalesce(func.sum(AgentSession.output_tokens), 0),
            func.count().filter(AgentSession.input_tokens.is_not(None)),
        ).where(*session_filter)
    ).one()

    # 5. Which policies are doing the work.
    top_policies = db.execute(
        in_window(
            select(Policy.name, Policy.action, func.count().label("hits"))
            .select_from(ToolCall)
            .join(Policy, Policy.id == ToolCall.matched_policy_id)
        )
        .group_by(Policy.name, Policy.action)
        .order_by(func.count().desc())
        .limit(6)
    ).all()

    # 6. Calls per hour, split by verdict, for the chart.
    hour = func.date_trunc("hour", ToolCall.requested_at).label("hour")
    series_rows = db.execute(
        in_window(select(hour, ToolCall.verdict, func.count()).select_from(ToolCall)).group_by(hour, ToolCall.verdict).order_by(hour)
    ).all()
    series: dict[Any, dict[str, Any]] = {}
    for bucket, verdict, count in series_rows:
        series.setdefault(bucket, {"hour": bucket, "allow": 0, "redact": 0, "block": 0, "require_approval": 0})[verdict] = count

    total = sum(by_verdict.values())
    stopped = by_verdict.get("block", 0) + by_verdict.get("require_approval", 0)
    return {
        "hours": hours,
        "include_evals": include_evals,
        "total_calls": total,
        "by_verdict": {v: by_verdict.get(v, 0) for v in ("allow", "redact", "block", "require_approval")},
        "stopped_rate": stopped / total if total else None,
        "decision_ms_p50": latency[0],
        "decision_ms_p95": latency[1],
        "tool_ms_p50": latency[2],
        "tool_ms_p95": latency[3],
        "approvals_approved": approvals[0],
        "approvals_denied": approvals[1],
        "approvals_expired": approvals[2],
        "approval_wait_seconds_p50": approvals[3],
        "approvals_pending": approvals[4],
        "input_tokens": tokens[0],
        "output_tokens": tokens[1],
        "sessions_with_tokens": tokens[2],
        "top_policies": [{"name": n, "action": a, "hits": h} for n, a, h in top_policies],
        "calls_per_hour": list(series.values()),
    }