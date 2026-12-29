"""Made-up careers in which what the days off do is known."""

from __future__ import annotations

import random
from datetime import date, timedelta

from horse_racing_analysis.days.study import Run

SOON, USUAL, LONG = (4, 14), (15, 28), (91, 200)


def world(seed: int, horses: int = 700, *, soon: float = 0.0, long: float = 0.0, second: float = 0.0, haste: float = 0.0, form: float = 0.0, class_: float = 0.0) -> list[Run]:
    """``soon``, ``long`` and ``second`` are what it is worth to run after 4 to 14 days, after more than 90, and in the second run back.
    ``haste``: how much more often a good run brings a horse back soon. ``form``: how much of a day carries over to the next race.
    ``class_``: how much more often good horses are rested for long."""
    luck = random.Random(seed)
    out = []
    for n in range(horses):
        good, day, days, carried, back = luck.gauss(0.5, 0.12), date(2020, 1, 1) + timedelta(days=luck.randrange(300)), None, 0.0, False
        for k in range(luck.randint(6, 26)):
            x = good + 0.02 * min(k, 5) + carried
            if days is not None:
                x += soon * (days <= 14) + long * (days > 90) + second * (back and days <= 90)
            noise = luck.gauss(0, 0.25)
            beaten = min(1.0, max(0.0, x + noise))
            out.append(Run(f"h{n}", day.isoformat(), days, beaten, beaten > 0.93))
            carried = form * (carried + noise)
            back = days is not None and days > 90
            u = luck.random() + haste * (beaten - 0.5)
            days = luck.randint(*(LONG if luck.random() < 0.12 + class_ * (good - 0.5) else SOON if u > 0.6 else USUAL))
            day += timedelta(days=days)
    return out
