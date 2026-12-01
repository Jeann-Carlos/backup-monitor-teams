"""Build a Teams alert from check results and post it to a webhook.

Teams has two incoming-webhook shapes, and this module builds both:

* **Adaptive Card** (`build_adaptive_card` + `workflow_message`) -- the format
  the current Workflows / Power Automate "When a webhook request is received"
  trigger expects. This is the default.
* **MessageCard** (`build_message_card`) -- the legacy Office 365 connector
  format. Kept for older webhooks still on that connector.

Posting uses the standard library (`urllib`) and reads the webhook URL from
`TEAMS_WEBHOOK_URL`; nothing is sent unless that is set (the CLI defaults to a
dry-run that prints the payload). The webhook URL is a secret -- it lets
anyone post to the channel -- so keep it in the environment, never in code.
"""
from __future__ import annotations

import json
import os
import urllib.request

from .checks import FAIL, OK, WARN, Result, worst_level

# Accent colors for the Adaptive Card container, by worst level.
_COLORS = {OK: "good", WARN: "warning", FAIL: "attention"}
# Hex for the legacy MessageCard theme color.
_THEME = {OK: "2EB67D", WARN: "ECB22E", FAIL: "E01E5A"}


def _summary(results: list[Result]) -> str:
    n = {OK: 0, WARN: 0, FAIL: 0}
    for r in results:
        n[r.level] += 1
    return f"{n[FAIL]} failed, {n[WARN]} warning, {n[OK]} ok"


def build_adaptive_card(results: list[Result], title: str = "Backup status") -> dict:
    worst = worst_level(results)
    facts = [{"title": r.job, "value": f"{r.level} -- {r.reason}"} for r in results]
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": title,
                "weight": "Bolder",
                "size": "Large",
                "color": _COLORS[worst],
            },
            {"type": "TextBlock", "text": _summary(results), "isSubtle": True},
            {"type": "FactSet", "facts": facts},
        ],
    }


def workflow_message(card: dict) -> dict:
    """Wrap an Adaptive Card for a Teams Workflows webhook."""
    return {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": card,
            }
        ],
    }


def build_message_card(results: list[Result], title: str = "Backup status") -> dict:
    """Legacy Office 365 connector MessageCard."""
    worst = worst_level(results)
    return {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "themeColor": _THEME[worst],
        "summary": title,
        "title": f"{title}: {_summary(results)}",
        "sections": [
            {
                "facts": [
                    {"name": r.job, "value": f"{r.level} -- {r.reason}"}
                    for r in results
                ],
                "markdown": False,
            }
        ],
    }


def build_payload(results: list[Result], fmt: str = "adaptive") -> dict:
    if fmt == "legacy":
        return build_message_card(results)
    return workflow_message(build_adaptive_card(results))


def post(payload: dict, url: str | None = None) -> int:
    """POST a prebuilt payload to the Teams webhook. Returns the HTTP status."""
    url = url or os.environ.get("TEAMS_WEBHOOK_URL", "")
    if not url:
        raise RuntimeError(
            "set TEAMS_WEBHOOK_URL to send alerts (or use --dry-run to print)"
        )
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, method="POST", headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.status
