"""Decide whether each backup job is healthy, late, or failed.

The rule set is deliberately small and explicit:

* No recorded success -> FAIL.
* Last success older than the expected interval plus a grace window -> FAIL
  (overdue).
* Last success older than `warn_ratio` of the interval -> WARN (approaching
  the deadline).
* A zero-byte backup, or one under a configured minimum size, is at least a
  WARN even when it ran on time -- a job that "succeeded" but wrote nothing is
  a classic silent failure.

Everything is pure and time-is-a-parameter: `evaluate` takes `now`, so the
logic is testable and has no hidden clock. Inputs are synthetic job records;
see sources.py.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

OK = "OK"
WARN = "WARN"
FAIL = "FAIL"
_ORDER = {OK: 0, WARN: 1, FAIL: 2}


@dataclass
class BackupJob:
    name: str
    last_success: str | None  # ISO 8601, or None if never succeeded
    interval_hours: float  # how often this job is expected to succeed
    size_bytes: int | None = None  # size of the most recent backup
    min_size_bytes: int | None = None  # floor below which size is suspect


@dataclass
class Result:
    job: str
    level: str
    reason: str


def _parse(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _escalate(level: str, floor: str) -> str:
    return level if _ORDER[level] >= _ORDER[floor] else floor


def evaluate(
    job: BackupJob,
    now: datetime,
    warn_ratio: float = 0.75,
    grace_hours: float = 1.0,
) -> Result:
    """Classify one job as OK / WARN / FAIL at time `now`."""
    if not job.last_success:
        return Result(job.name, FAIL, "no recorded successful backup")

    age_h = (now - _parse(job.last_success)).total_seconds() / 3600.0
    deadline = job.interval_hours + grace_hours

    if age_h > deadline:
        return Result(
            job.name,
            FAIL,
            f"overdue: last success {age_h:.1f}h ago, "
            f"expected every {job.interval_hours:g}h",
        )

    level, reason = OK, f"last success {age_h:.1f}h ago"
    if age_h > job.interval_hours * warn_ratio:
        level, reason = WARN, f"approaching deadline: {age_h:.1f}h of {job.interval_hours:g}h"

    # Size sanity: a timely backup that wrote nothing (or too little) is suspect.
    if job.size_bytes is not None:
        if job.size_bytes == 0:
            level = _escalate(WARN, level)
            reason = "backup ran but wrote 0 bytes"
        elif job.min_size_bytes is not None and job.size_bytes < job.min_size_bytes:
            level = _escalate(WARN, level)
            reason = (
                f"backup smaller than expected: {job.size_bytes} bytes "
                f"< {job.min_size_bytes} minimum"
            )

    return Result(job.name, level, reason)


def evaluate_all(jobs: list[BackupJob], now: datetime | None = None) -> list[Result]:
    now = now or datetime.now(timezone.utc)
    return [evaluate(j, now) for j in jobs]


def worst_level(results: list[Result]) -> str:
    return max((r.level for r in results), key=lambda lvl: _ORDER[lvl], default=OK)
