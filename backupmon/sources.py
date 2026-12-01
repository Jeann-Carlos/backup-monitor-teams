"""Load backup-job records from a JSON status file.

In a real deployment you would gather this from wherever your backup tool
records outcomes -- a log directory, a vendor API, a database. This module
keeps that boundary thin: it reads a plain JSON list of job records into
`BackupJob` objects, so swapping the collector for your own means producing
the same small JSON shape. The example file ships synthetic jobs.
"""
from __future__ import annotations

import json

from .checks import BackupJob


def load_jobs(path: str) -> list[BackupJob]:
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    jobs = []
    for r in raw:
        jobs.append(
            BackupJob(
                name=r["name"],
                last_success=r.get("last_success"),
                interval_hours=float(r["interval_hours"]),
                size_bytes=r.get("size_bytes"),
                min_size_bytes=r.get("min_size_bytes"),
            )
        )
    return jobs
