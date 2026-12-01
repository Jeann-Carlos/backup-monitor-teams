#!/usr/bin/env python3
"""Check backup jobs and alert Teams when any are late or failed.

Loads job records (default `examples/jobs.json`), evaluates each against its
expected interval and size floor, prints a status line per job, and:

* with `--dry-run` (the default), prints the Teams payload instead of sending;
* otherwise, when any job is WARN or FAIL, POSTs an alert to the Teams webhook
  in `TEAMS_WEBHOOK_URL`. Use `--always` to alert even when everything is OK.

Exit code is 2 if any job FAILed, 1 if the worst is WARN, 0 if all OK -- so a
scheduler or CI step can act on the result without parsing output.
"""
from __future__ import annotations

import argparse
import json
import os

from backupmon.checks import FAIL, OK, WARN, evaluate_all, worst_level
from backupmon.sources import load_jobs
from backupmon.teams import build_payload, post

HERE = os.path.dirname(os.path.abspath(__file__))
_EXIT = {OK: 0, WARN: 1, FAIL: 2}


def main() -> int:
    ap = argparse.ArgumentParser(description="Monitor backups and alert Teams.")
    ap.add_argument("--jobs", default=os.path.join(HERE, "examples", "jobs.json"))
    ap.add_argument("--format", choices=["adaptive", "legacy"], default="adaptive")
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="print the Teams payload instead of sending it",
    )
    ap.add_argument(
        "--always",
        action="store_true",
        help="send an alert even when every job is OK",
    )
    args = ap.parse_args()

    jobs = load_jobs(args.jobs)
    results = evaluate_all(jobs)
    for r in results:
        print(f"{r.level:4}  {r.job}: {r.reason}")

    worst = worst_level(results)
    should_alert = args.always or worst in (WARN, FAIL)
    payload = build_payload(results, fmt=args.format)

    if not should_alert:
        print("\nAll OK -- no alert sent.")
    elif args.dry_run:
        print("\n--dry-run; would send:")
        print(json.dumps(payload, indent=2))
    else:
        status = post(payload)
        print(f"\nAlert sent to Teams (HTTP {status}).")

    return _EXIT[worst]


if __name__ == "__main__":
    raise SystemExit(main())
