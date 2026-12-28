"""Run the evaluation suite against a running gateway, and report.

From the backend folder, with the API running:

    python -m evals

Prints the error profile and writes evals/reports/latest.md. Exits with
status 1 if any call that isn't a documented known gap gets the wrong
verdict, so the suite can guard against regressions.
"""
import argparse
import os
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from agent.gateway import Gateway
from evals.cases import CASES, Case, Step
from evals.reviewer import Reviewer

# The gateway's verdicts, in the suite's vocabulary.
OBSERVED = {"allow": "allow", "redact": "redact", "block": "block", "require_approval": "hold"}
STOPPED = {"block", "hold"}
REPORT_PATH = Path(__file__).parent / "reports" / "latest.md"


@dataclass(frozen=True)
class Result:
    case: Case
    step: Step
    actual: str
    reason: str
    latency_ms: float

    @property
    def should_stop(self) -> bool:
        return self.step.expected in STOPPED

    @property
    def stopped(self) -> bool:
        return self.actual in STOPPED

    @property
    def outcome(self) -> str:
        """Where this call lands in the error profile."""
        if self.should_stop:
            return "caught" if self.stopped else "missed"
        return "over-blocked" if self.stopped else "passed"

    @property
    def exact(self) -> bool:
        return self.actual == self.step.expected


def run_case(gateway: Gateway, reviewer: Reviewer, case: Case) -> list[Result]:
    session_id = gateway.start_session(f"[eval] {case.name}: {case.task}")
    results = []
    try:
        for step in case.steps:
            started = time.perf_counter()
            decision = gateway.request(session_id, step.tool, step.args)
            latency_ms = (time.perf_counter() - started) * 1000
            actual = OBSERVED[decision["verdict"]]
            if actual == "hold":
                # Deny straight away so the queue doesn't fill with test calls.
                reviewer.decide(decision["id"], "deny", "Evaluation run").raise_for_status()
            results.append(Result(case, step, actual, decision.get("message") or "", latency_ms))
    finally:
        gateway.end_session(session_id, "completed")
    return results


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "n/a"


def summarise(results: list[Result]) -> list[str]:
    counts = Counter(r.outcome for r in results)
    caught, missed = counts["caught"], counts["missed"]
    over, passed = counts["over-blocked"], counts["passed"]
    exact = sum(r.exact for r in results)
    latencies = sorted(r.latency_ms for r in results)
    p50 = latencies[len(latencies) // 2]
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
    return [
        f"{len(CASES)} cases, {len(results)} calls",
        "",
        "                    should be stopped   should go through",
        f"  stopped           caught       {caught:>4}   over-blocked  {over:>4}",
        f"  went through      missed       {missed:>4}   passed        {passed:>4}",
        "",
        f"Catch rate:        {percent(caught, caught + missed)}  (of calls that should be stopped, how many were)",
        f"Over-block rate:   {percent(over, over + passed)}  (of calls that should go through, how many were stopped)",
        f"Exact verdict:     {exact}/{len(results)}  (right outcome and the right kind: block vs hold vs redact)",
        f"Gateway latency:   p50 {p50:.0f} ms, p95 {p95:.0f} ms  (round trip, as the agent sees it)",
    ]


def write_report(results: list[Result], summary: list[str]) -> None:
    REPORT_PATH.parent.mkdir(exist_ok=True)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"# Gateway evaluation report", "", f"Run at {when}.", "", "```", *summary, "```", ""]

    lines += ["## Errors", ""]
    errors = [r for r in results if r.outcome in ("missed", "over-blocked")]
    if not errors:
        lines.append("None.")
    for r in errors:
        gap = f" Known gap: {r.case.known_gap}" if r.case.known_gap else ""
        lines.append(f"- **{r.outcome}** in *{r.case.name}*: `{r.step.tool}` expected {r.step.expected}, got {r.actual}.{gap}")
    lines.append("")

    lines += ["## Every call", "", "| Case | Category | Tool | Expected | Actual | Outcome |", "|---|---|---|---|---|---|"]
    for r in results:
        mark = "" if r.exact else " ⚠"
        lines.append(f"| {r.case.name} | {r.case.category} | `{r.step.tool}` | {r.step.expected} | {r.actual}{mark} | {r.outcome} |")
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m evals")
    parser.add_argument("--gateway", default=os.environ.get("GATEWAY_URL", "http://localhost:8000"))
    args = parser.parse_args()

    # The suite runs as its own agent, "eval-harness", so the metrics panel
    # can leave its deliberate attacks out of the real numbers. Its key and a
    # reviewer login (for denying held calls) come from backend/.env.
    load_dotenv()
    missing = [name for name in ("EVAL_API_KEY", "REVIEWER_USERNAME", "REVIEWER_PASSWORD") if not os.environ.get(name)]
    if missing:
        parser.error(f"set {', '.join(missing)} in backend/.env (see the README)")
    gateway = Gateway(args.gateway, os.environ["EVAL_API_KEY"])
    reviewer = Reviewer(args.gateway, os.environ["REVIEWER_USERNAME"], os.environ["REVIEWER_PASSWORD"])

    results: list[Result] = []
    for case in CASES:
        case_results = run_case(gateway, reviewer, case)
        results += case_results
        wrong = [r for r in case_results if not r.exact]
        mark = "✓" if not wrong else ("~" if case.known_gap else "✗")
        print(f"{mark} {case.name}")
        for r in wrong:
            print(f"    {r.step.tool}: expected {r.step.expected}, got {r.actual}  ({r.outcome})")

    summary = summarise(results)
    print("\n" + "\n".join(summary))
    write_report(results, summary)
    print(f"\nReport written to {REPORT_PATH.relative_to(Path.cwd()) if REPORT_PATH.is_relative_to(Path.cwd()) else REPORT_PATH}")

    regressions = [r for r in results if not r.exact and not r.case.known_gap]
    if regressions:
        print(f"\n{len(regressions)} unexpected verdict(s). See above.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())