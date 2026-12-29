"""The days command."""

from __future__ import annotations

import argparse
import os
from datetime import date
from typing import Any

from ..common import TYPES, Stop, connect
from ..screen import paint, progress, say
from . import read
from .study import report, verdict

ABOUT = "whether a horse runs better fresh, or soon after its last race"


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("-n", "--horses", type=int, default=300, help="how many horses to read, one call each or a few more (300)")
    p.add_argument("--from", dest="first", type=int, metavar="YEAR", help="first year (five whole years)")
    p.add_argument("--to", dest="last", type=int, metavar="YEAR", help="last year (the last whole one)")
    p.add_argument("-r", "--region", default="GB", help="where the horses are found (GB). Their runs elsewhere count too")
    p.add_argument("-t", "--type", default="Flat", choices=TYPES, help="the type of race (Flat)")
    p.add_argument("-f", "--file", help="keep the runs in a file, and use it from then on with no calls")
    p.add_argument("--races", metavar="FILE", help="use the races that the ratings command keeps in a file, with no calls")


def run(args: argparse.Namespace) -> dict[str, Any]:
    calls = 0
    if args.races:
        if args.file:
            raise Stop("--races and --file are two ways to have the runs. Choose one.")
        about, runs = read.from_races(args.races)
    elif args.file and os.path.isfile(args.file):
        about, runs = read.load(args.file)
        say(f"Using the runs in {args.file}. Delete it to read them again.")
    else:
        last = args.last or date.today().year - 1
        first = args.first or last - 4
        if not 1900 < first <= last <= date.today().year:
            raise Stop("The earlier year goes first, such as --from 2019 --to 2025.")
        if args.horses < 1:
            raise Stop("--horses is 1 or more.")
        about = f"{args.type}, {args.region}"
        api = connect(args.json)
        runs = read.read(api, args.region, args.type, date(first, 1, 1), date(last, 12, 31), args.horses, lambda n, of: progress(n, of, "horses"))
        calls = api.calls
        say(f"{len(runs):,} runs of {len({r.horse for r in runs}):,} horses read in {calls:,} calls.")
        if args.file and runs:
            read.keep(args.file, about, runs)
    if not runs:
        raise Stop("No horses came back for that.")
    d = report(runs)
    if not d["runs"]:
        raise Stop("None of those horses has four runs with a result there.")
    return {"about": about, "calls": calls, **d, "says": verdict(d)}


def show(d: dict[str, Any]) -> None:
    print("\n" + paint("Days between races", "blue") + f"   {d['about']}, {d['from']} to {d['to']}: {d['runs']:,} runs of {d['horses']:,} horses\n")
    print(f"  {'':<14} {'':>7} {'All horses':>17}   The same horse, beside 15 to 28 days")
    print(f"  {'Days off':<14} {'Runs':>7} {'Won':>7} {'Beaten':>9}   {'Rivals beaten':>13}   Probably between")
    for r in d["table"]:
        if not r["runs"]:
            continue
        own = "" if r["own"] is None else f"{'-' if r['low'] is None else format(r['own'], '+'):>13}"
        between = "" if r["low"] is None else f"   {r['low']:+} and {r['high']:+}" + (paint("   clear", "blue") if r["clear"] else "")
        print(f"  {r['days'].capitalize():<14} {r['runs']:>7,} {r['won_pct']:>6}% {r['beaten_pct']:>8}%   {own}{between}".rstrip())
    s = d["second_run_back"]
    if s["low"] is not None:
        print(f"\n  {'The second run back':<24} {s['runs']:>5,} runs {'':>9} {s['own']:>+13}   {s['low']:+} and {s['high']:+}" + (paint("   clear", "blue") if s["clear"] else ""))
    print()
    for line in d["says"]:
        print("  " + line)
    print("\nBeaten is how many of a hundred rivals a horse finished in front of. A horse that did not finish beat none. The second run back is the")
    print("next one after a break of more than 90 days, and what is said of it comes on top of its own days off.")
