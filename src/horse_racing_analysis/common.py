"""What the four studies share: the key, the file and the way a run ends."""

from __future__ import annotations

import getpass
import json
import os
import sys

from .api import BASE_URL, Api
from .screen import say

SITE = "https://apihorseracing.com"
PLANS = "https://apihorseracing.com/pricing"
TYPES = ("Flat", "Hurdle", "Chase", "NH Flat")
WHOSE = {"races": "ratings", "sires": "sires", "families": "families", "runs": "days"}
"""What a file holds, and the command that wrote it."""


class Stop(Exception):
    """Ends the run with a message for the person."""


def connect(quiet: bool) -> Api:
    key = os.environ.get("HORSE_RACING_API_KEY", "").strip()
    if not key and not quiet and sys.stdin.isatty():
        say(f"A Horse Racing API key is needed. Get one: {SITE}")
        key = getpass.getpass("Paste the key (it stays hidden, and is not kept): ").strip()
    if not key:
        raise Stop(f"No API key. Set HORSE_RACING_API_KEY. Get one: {SITE}")
    return Api(key, base_url=os.environ.get("HORSE_RACING_BASE_URL", BASE_URL))


def opened(path: str, holds: str) -> None:
    """Stops with a clear word when a file was written by another command, or by something else."""
    try:
        with open(path, encoding="utf-8") as f:
            head = json.loads(f.readline())
        found = str(head["holds"])
    except (ValueError, KeyError, TypeError):
        raise Stop(f"{path} was not written by this tool.") from None
    if found != holds:
        raise Stop(f"{path} was written by the command {WHOSE.get(found, found)}, and this needs one of {WHOSE[holds]}.")
