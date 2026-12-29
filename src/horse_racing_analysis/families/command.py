"""The families command."""

from __future__ import annotations

import argparse
import os
from datetime import date
from typing import Any

from ..common import TYPES, Stop, connect
from ..screen import paint, progress, say
from . import read
from .kin import report, verdict

ABOUT = "how much brothers and sisters share"


def add(p: argparse.ArgumentParser) -> None:
    p.add_argument("--from", dest="first", type=int, metavar="YEAR", help="first year (five whole years)")
    p.add_argument("--to", dest="last", type=int, metavar="YEAR", help="last year (the last whole one)")
    p.add_argument("-r", "--region", default="GB", help="where the races are run (GB)")
    p.add_argument("-t", "--type", default="Flat", choices=TYPES, help="the type of race (Flat)")
    p.add_argument("-a", "--age", type=int, default=3, choices=(2, 3, 4, 5, 6), help="the age the horses are compared at (3)")
    p.add_argument("-l", "--least", type=int, default=3, help="runs a horse needs in that year (3)")
    p.add_argument("-f", "--file", help="keep the horses in a file, and use it from then on with no calls")


def run(args: argparse.Namespace) -> dict[str, Any]:
    if args.least < 2:
        raise Stop("--least is 2 or more. One run says very little about a horse.")
    calls = 0
    if args.file and os.path.isfile(args.file):
        about, horses = read.load(args.file)
        say(f"Using the horses in {args.file}. Delete it to read them again.")
    else:
        last = args.last or date.today().year - 1
        first = args.first or last - 4
        if not 1900 < first < last <= date.today().year:
            raise Stop("It takes at least two years, the earlier one first, such as --from 2018 --to 2025.")
        about = f"{args.age}-year-olds, {args.type}, {args.region}"
        api = connect(args.json)
        horses = read.read(api, range(first, last + 1), args.region, args.type, args.age, args.least, progress)
        calls = api.calls
        say(f"{len(horses):,} horses read in {calls:,} calls.")
        if args.file and horses:
            read.keep(args.file, about, horses)
    if not horses:
        raise Stop("No horses with a known mother came back for those years.")
    return {"about": about, "calls": calls, **report(horses)}


def show(d: dict[str, Any]) -> None:
    print("\n" + paint("Brothers and sisters", "blue") + f"   {d['about']}, {d['from']} to {d['to']}: {d['horses']:,} horses with {d['runs']:,} runs\n")
    print(f"  {d['families']:,} mares had two or more of them, which makes {d['pairs']:,} pairs of brothers and sisters.\n")
    print(f"  {'Elder brothers and sisters':<34} {'Horses':>7} {'Runs':>8} {'Won':>7}   Probably between")
    for g in d["groups"]:
        if g["runs"]:
            print(f"  {g['name']:<34} {g['horses']:>7,} {g['runs']:>8,} {g['won_pct']:>6}%   {g['low']}% and {g['high']}%")
    print()
    for name, x in (("Winning", d["winning"]), ("Coming in the first three", d["placing"])):
        if x["low"] is not None:
            print(f"  {name}: horses really differ by about {x['differ']} points in a hundred, and brothers and sisters share {x['link']:.0%} of that (probably {x['low']:.0%} to {x['high']:.0%}).")
    print()
    for line in verdict(d):
        print("  " + line)
