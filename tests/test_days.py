from __future__ import annotations

import statistics
from typing import Any

import pytest

from horse_racing_analysis.days import Run, band, report, verdict
from days_worlds import world


def found(d: dict[str, Any], days: str) -> dict[str, Any]:
    return next(r for r in d["table"] if r["days"] == days)


@pytest.mark.parametrize("kind", ({}, {"haste": 1.2}, {"haste": 1.2, "class_": 1.0}, {"haste": 1.2, "form": 0.3}))
def test_nothing_is_found_where_there_is_nothing(kind: dict[str, float]) -> None:
    # Good runs that bring a horse back soon, good horses that are rested, and form that lasts all make the plain table lie.
    d = [report(world(seed, **kind)) for seed in range(8)]
    assert sum(r["clear"] for x in d for r in [*x["table"], x["second_run_back"]]) <= 1
    for days in ("8 to 14", "91 to 180"):
        assert abs(statistics.mean(found(x, days)["own"] for x in d)) < 0.9
        inside = sum(found(x, days)["low"] <= 0 <= found(x, days)["high"] for x in d)
        assert inside >= 6
    if kind:
        assert statistics.mean(found(x, "8 to 14")["beaten_pct"] - found(x, "15 to 28")["beaten_pct"] for x in d) > 4


def test_what_is_there_is_found() -> None:
    d = [report(world(seed, haste=1.2, class_=1.0, soon=-0.04, long=-0.06, second=0.04)) for seed in range(8)]
    # The plain table has both the wrong way round.
    assert all(found(x, "91 to 180")["beaten_pct"] > found(x, "15 to 28")["beaten_pct"] for x in d)
    assert statistics.mean(found(x, "8 to 14")["own"] for x in d) == pytest.approx(-4, abs=0.8)
    assert statistics.mean(found(x, "91 to 180")["own"] for x in d) == pytest.approx(-5.5, abs=1.2)
    assert statistics.mean(x["second_run_back"]["own"] for x in d) == pytest.approx(4, abs=1.5)
    assert "fewer of a hundred rivals" in " ".join(verdict(d[0]))


def test_words_for_nothing_found() -> None:
    said = verdict(report(world(1)))
    assert "No number of days off stands out" in said[0] and "not clearly better or worse" in said[1]


def test_a_race_of_another_type_is_not_looked_at_but_comes_between() -> None:
    runs = [Run("a", f"2026-0{m}-01", 30 if m > 1 else None, 0.5, False, m != 3) for m in range(1, 8)]
    d = report(runs)
    assert d["runs"] == 6 and found(d, "29 to 42")["runs"] == 5
    back = [Run("a", "2026-01-01", 120, 0.5, False, False), Run("a", "2026-01-20", 19, 0.5, False), *runs[3:]]
    assert report(back)["second_run_back"]["runs"] == 1


def test_few_horses_and_bands() -> None:
    d = report([r for r in world(1) if r.horse in ("h1", "h2")])
    assert d["horses"] == 2 and "Too few" in verdict(d)[0]
    assert [band(n) for n in (0, 7, 8, 28, 29, 180, 181, 999)] == [0, 0, 1, 2, 3, 6, 7, 7]
    assert report([])["runs"] == 0
