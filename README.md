# Backup monitor with Teams alerts

A small, dependency-free backup monitor: it reads the recent outcome of each backup job, decides whether the job is healthy, late, or failed, and posts a status card to a Microsoft Teams channel when something needs attention. It runs on a schedule (cron, Task Scheduler, a CI job) and tells you in Teams the moment a backup stops happening — or silently starts writing nothing.

It is a reference implementation built around a thin, swappable status source and explicit health rules. All example data is synthetic.

## What it checks

For each job ([`backupmon/checks.py`](backupmon/checks.py)):

- **Never succeeded** → FAIL.
- **Overdue** — last success older than the expected interval plus a grace window → FAIL.
- **Approaching the deadline** — older than 75% of the interval → WARN.
- **Ran but suspicious size** — a zero-byte backup, or one under a configured minimum → at least WARN. A job that "succeeds" but writes nothing is the failure that usually goes unnoticed, so it is called out explicitly.

The logic is pure and takes the current time as a parameter, so it is easy to test and has no hidden clock.

## Run it

Python 3.10+, no install step.

```sh
git clone https://github.com/Jeann-Carlos/backup-monitor-teams.git
cd backup-monitor-teams
python run_monitor.py --dry-run
```

Dry-run prints each job's status and the exact Teams payload it *would* send. The sample jobs are fixed so you always see a mix: one failed (never succeeded), one overdue, one that ran on time but wrote 0 bytes, and one healthy.

To actually alert:

```sh
export TEAMS_WEBHOOK_URL='https://...'   # your channel's webhook (a secret)
python run_monitor.py                    # alerts only if something is WARN/FAIL
python run_monitor.py --always           # alert even when all OK
```

Exit code is `2` if any job failed, `1` if the worst is a warning, `0` if all healthy — so a scheduler or CI step can branch on the result.

## Teams webhook formats

Teams has two incoming-webhook shapes, and both are built for you ([`backupmon/teams.py`](backupmon/teams.py)):

- **Adaptive Card** (default, `--format adaptive`) — for the current **Workflows** / Power Automate "When a webhook request is received" trigger. Create a workflow from that template on the target channel and use the URL it gives you.
- **MessageCard** (`--format legacy`) — the older Office 365 connector format, for webhooks still on that connector.

The webhook URL is a secret: anyone who has it can post to the channel. Keep it in `TEAMS_WEBHOOK_URL`, never in the repo; `.gitignore` already excludes `.env` and `webhook.txt`.

## Wire in your own backups

[`backupmon/sources.py`](backupmon/sources.py) reads a plain JSON list of job records. Point your backup tool's output at the same shape — `name`, `last_success` (ISO 8601 or null), `interval_hours`, optional `size_bytes` and `min_size_bytes` — and the checks and alerting work unchanged. See [`examples/jobs.json`](examples/jobs.json).

## License

Released under the MIT license. See [`LICENSE`](LICENSE).
