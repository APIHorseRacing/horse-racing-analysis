"""The horse-racing-analysis command: one word for each study."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Optional, Sequence

from ._version import __version__
from .api import ApiError
from .common import PLANS, SITE, Stop
from .days import command as days
from .families import command as families
from .ratings import command as ratings
from .screen import say
from .sires import command as sires

STUDIES: dict[str, Any] = {"ratings": ratings, "sires": sires, "families": families, "days": days}


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="horse-racing-analysis", description="Horse racing analysis: ratings, sires, families, and the days between races.", epilog=f"Needs a Horse Racing API key: {SITE}")
    p.add_argument("--version", action="version", version=f"horse-racing-analysis {__version__}")
    sub = p.add_subparsers(dest="study", required=True, metavar="command")
    for name, study in STUDIES.items():
        one = sub.add_parser(name, help=study.ABOUT, description=study.ABOUT[0].upper() + study.ABOUT[1:] + ".")
        study.add(one)
        one.add_argument("--json", action="store_true", help="print the whole answer as JSON, and never ask anything")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = parser().parse_args(argv)
    study = STUDIES[args.study]
    try:
        done = study.run(args)
    except ApiError as e:
        say(f"Stopped: {e}")
        if e.status == 403:
            say(f"These figures need a bigger plan: {PLANS}")
        if args.study == "ratings" and args.file:
            say(f"The races read so far are in {args.file}. The same command goes on from there.")
        return 1
    except (Stop, OSError) as e:
        say(f"Stopped: {e}")
        return 1
    except (KeyboardInterrupt, EOFError):
        say("\nStopped.")
        return 130
    if args.json:
        print(json.dumps(done, ensure_ascii=False, indent=2))
    elif args.study == "sires":
        study.show(done, args)
    else:
        study.show(done)
    return 0
