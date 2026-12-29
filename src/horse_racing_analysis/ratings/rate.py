"""The ratings. A race is read as every pair of horses in it: one finished in front of the other.

A horse that beats more of its rivals than its rating said goes up, and one that beats fewer goes down. 100 points more
means finishing in front about 64 times in 100.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from itertools import groupby, product
from typing import Any, Callable, Iterable, Optional, Sequence

FEW = 100  # races needed to learn from, and to judge on
LAST = 10_000  # the place of a horse that did not finish: behind all that did, level with the others that did not


@dataclass(frozen=True)
class Race:
    """One race. ``places`` holds each horse that ran and where it finished, or None when it did not finish."""

    id: str
    date: str
    course: str
    places: dict[str, Optional[int]]


@dataclass(frozen=True)
class Rules:
    """How a race moves the ratings. :func:`learn` finds the ones that fit."""

    step: float = 40.0
    """How far a horse moves that beats all its rivals when half was expected: half of this."""
    first: float = 3.0
    """How many times further a horse moves in its first race. It falls to 1 over the next ones."""
    company: float = 0.5
    """A new horse begins this far from the average of all, 0, towards the average of the horses it first meets."""


def front(a: float, b: float) -> float:
    """The chance that a horse rated ``a`` finishes in front of one rated ``b``."""
    return 1 / (1 + 10 ** ((b - a) / 400))


def ahead(a: Optional[int], b: Optional[int]) -> float:
    """1 when the first place is in front of the second, 0 when it is behind, and a half when they are level."""
    x, y = a or LAST, b or LAST
    return 0.5 if x == y else float(x < y)


@dataclass
class Book:
    """Ratings that grow race by race."""

    rules: Rules = field(default_factory=Rules)
    horses: dict[str, float] = field(default_factory=dict)
    runs: dict[str, int] = field(default_factory=dict)

    def before(self, names: Iterable[str]) -> dict[str, float]:
        """The rating with which each of these horses would start a race between them."""
        names = list(names)
        known = [self.horses[n] for n in names if n in self.horses]
        new = self.rules.company * sum(known) / len(known) if known else 0.0
        return {n: self.horses.get(n, new) for n in names}

    def add(self, races: Sequence[Race]) -> list[dict[str, float]]:
        """Counts the races of one day, and gives the ratings each was started with."""
        started = [self.before(r.places) for r in races]
        for race, had in zip(races, started):
            for name, place in race.places.items():
                rivals = [x for x in race.places if x != name]
                if not rivals:
                    continue
                more = sum(ahead(place, race.places[x]) - front(had[name], had[x]) for x in rivals) / len(rivals)
                n = self.runs.get(name, 0)
                self.horses[name] = had[name] + self.rules.step * (1 + (self.rules.first - 1) / (1 + n)) * more
                self.runs[name] = n + 1
        return started


GRID = {"step": (20.0, 40.0, 70.0, 110.0, 160.0), "first": (1.0, 2.0, 4.0), "company": (0.0, 0.5, 1.0)}


def _days(races: Iterable[Race]) -> list[list[Race]]:
    """The races of each day, oldest first."""
    return [list(g) for _, g in groupby(sorted(races, key=lambda r: (r.date, r.id)), key=lambda r: r.date)]


def _year_on(day: str, years: int = 1) -> str:
    y, rest = int(day[:4]) + years, day[4:10]
    return f"{y}{'-02-28' if rest == '-02-29' else rest}"


def learn(races: Iterable[Race]) -> Rules:
    """The rules whose chances would have come truest on these races. The first year only fills the ratings."""
    days = _days(races)
    if not days:
        return Rules()
    begin = _year_on(days[0][0].date)
    best = (math.inf, Rules())
    for values in product(*GRID.values()):
        rules = Rules(*values)
        book, loss, races_ = Book(rules), 0.0, 0
        for day in days:
            seen = {n for r in day for n in r.places if n in book.runs}
            for race, had in zip(day, book.add(day)):
                if race.date >= begin:
                    said = [math.log(max(1e-9, front(had[a], had[b]))) for a, b in _pairs(race, seen)]
                    if said:
                        loss -= sum(said) / len(said)
                        races_ += 1
        if races_ and loss / races_ < best[0] - 1e-9:
            best = loss / races_, rules
    return best[1]


def _pairs(race: Race, seen: Iterable[str]) -> list[tuple[str, str]]:
    """Every pair with a clear result among the horses that had run before, the one in front named first."""
    names = [n for n in race.places if n in seen]
    return [(a, b) for a in names for b in names if ahead(race.places[a], race.places[b]) == 1]


@dataclass
class _Past:
    """What a simpler way knows of a horse: the share of rivals it beat, race by race."""

    beaten: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))

    def add(self, race: Race) -> None:
        for name, place in race.places.items():
            rivals = [x for x in race.places if x != name]
            if rivals:
                self.beaten[name].append(sum(ahead(place, race.places[x]) for x in rivals) / len(rivals))


SIMPLE: dict[str, Callable[[list[float]], float]] = {
    "Rivals beaten in its last race": lambda x: x[-1],
    "Rivals beaten in its last five": lambda x: sum(x[-5:]) / len(x[-5:]),
    "Rivals beaten in all its races": lambda x: sum(x) / len(x),
}


def _score(a: float, b: float) -> float:
    """Right, wrong, or half right when both are given the same."""
    return 0.5 if a == b else float(a > b)


def study(races: Iterable[Race], *, test: int = 1, tries: int = 1000) -> dict[str, Any]:
    """Learns the rules on the earlier races, judges them on the last ``test`` years, and rates every horse after the last race.

    ``book`` in the answer is the :class:`Book` to go on with, or None when there are too few races.
    """
    every = [r for r in races if len(r.places) > 1]
    out: dict[str, Any] = {"races": len(every), "judged": 0, "book": None}
    days = _days(every)
    if not days:
        return out
    edge, begin = _year_on(days[-1][0].date, -test), _year_on(days[0][0].date)
    early = [r for r in every if r.date <= edge]
    if sum(r.date >= begin for r in early) < FEW or len(every) - len(early) < FEW:
        return out
    rules = learn(early)
    book, past = Book(rules), _Past()
    names = ["The ratings", *SIMPLE]
    # For each day: pairs, and the pairs each way had right. Days are what luck draws from.
    by_day: list[list[float]] = []
    bands: dict[int, list[float]] = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    top = [0, 0.0, 0.0]
    first = last = ""
    for day in days:
        seen = {n for r in day for n in r.places if n in book.runs}
        started = book.add(day)
        if day[0].date > edge:
            row = [0.0] * (1 + len(names))
            for race, had in zip(day, started):
                pairs = _pairs(race, seen)
                row[0] += len(pairs)
                for a, b in pairs:
                    row[1] += _score(had[a], had[b])
                    for n, of in enumerate(SIMPLE.values(), 2):
                        row[n] += _score(of(past.beaten[a]), of(past.beaten[b]))
                    p = front(had[a], had[b])
                    band = bands[min(9, int(10 * max(p, 1 - p) + 1e-9))]
                    band[0] += 1
                    band[1] += max(p, 1 - p)
                    band[2] += _score(p, 1 - p)
                if all(n in seen for n in race.places):
                    high = max(had.values())
                    best = [n for n in had if had[n] == high]
                    winners = [n for n, p_ in race.places.items() if p_ == 1]
                    top[0] += 1
                    top[1] += len(set(best) & set(winners)) / len(best)
                    top[2] += len(winners) / len(race.places)
            by_day.append(row)
            first, last = first or day[0].date, day[0].date
        for race in day:
            past.add(race)
    pairs_ = sum(r[0] for r in by_day)
    if not pairs_:
        return out
    luck, drawn = random.Random(1), []
    for _ in range(tries):
        some = luck.choices(by_day, k=len(by_day))
        of_ = sum(r[0] for r in some) or 1.0
        drawn.append([sum(r[n] for r in some) / of_ for n in range(1, len(names) + 1)])
    ways = []
    for n, name in enumerate(names):
        less = sorted(d[0] - d[n] for d in drawn)
        ways.append({"name": name, "right": sum(r[n + 1] for r in by_day) / pairs_,
                     "less": None if n == 0 else [sum(r[1] - r[n + 1] for r in by_day) / pairs_, less[int(tries * 0.025)], less[int(tries * 0.975)]]})
    sure = sorted(d[0] for d in drawn)
    out.update(judged=sum(r.date > edge for r in every), pairs=int(pairs_), first=first, last=last, rules=rules, ways=ways,
               range=[sure[int(tries * 0.025)], sure[int(tries * 0.975)]],
               bands=[{"from": 10 * b, "to": 10 * b + 10, "pairs": int(x[0]), "said": x[1] / x[0], "came": x[2] / x[0]} for b, x in sorted(bands.items())],
               top={"races": int(top[0]), "won": top[1] / top[0], "chance": top[2] / top[0]} if top[0] else None, book=book)
    return out


def rested(day: str, today: str) -> int:
    """Days between two dates."""
    return (date.fromisoformat(today) - date.fromisoformat(day)).days
