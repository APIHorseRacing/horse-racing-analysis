from __future__ import annotations

import statistics

import pytest

from horse_racing_analysis.sires.read import DISTANCES
from horse_racing_analysis.sires.stats import PLACING, WINNING, Row, interval, leanings, levels, likely, report, spread, table, verdict, worth
from sires_worlds import rows_of, runs_of

YEARS = range(2018, 2026)


def found(real: float, seed: int) -> float:
    return float(spread(levels(rows_of(runs_of(250, YEARS, horses=12, sires=real, leaning=0.0, seed=seed)), WINNING), tries=1)["variance"])


@pytest.mark.parametrize("real", (0.02, 0.04))
def test_the_real_difference_is_found(real: float) -> None:
    got = statistics.mean(found(real, seed) for seed in range(4)) ** 0.5
    assert got == pytest.approx(real, rel=0.2)


def test_equal_sires_are_called_equal() -> None:
    runs = runs_of(250, YEARS, horses=12, sires=0.0, leaning=0.0, seed=3)
    d = report(rows_of(runs), rows_of(runs, 2022), DISTANCES, WINNING)
    assert d["real"]["low"] == 0 and "could be luck" in verdict(d)[0]
    # The best plain figure is far above the average, and the likely one is not.
    assert max(r["pct"] for r in d["table"]) > d["pct"] + 2.5 and d["table"][0]["likely"] < d["pct"] + 1


def test_a_leaning_is_found_where_it_is() -> None:
    runs = runs_of(300, YEARS, horses=16, sires=0.03, leaning=0.06, seed=5)
    s = {x["value"]: x for x in report(rows_of(runs), rows_of(runs, 2022), DISTANCES, WINNING)["suits"]}
    # Six points for stayers. Against the other three distances together that is what is left of it.
    assert s["staying"]["low"] > 3 and s["staying"]["differ"] == pytest.approx(6, abs=1.3)
    assert all(s[v]["differ"] < 3 for v in DISTANCES if v != "staying")


def test_the_range_holds_the_truth_as_often_as_it_says() -> None:
    inside = every = 0
    import random
    for seed in range(4):
        runs = runs_of(250, YEARS, horses=10, sires=0.03, leaning=0.0, seed=seed)
        luck = random.Random(seed)
        true = {f"Sire {n:03}": (luck.gauss(0, 0.03), luck.gauss(0, 0.0))[0] for n in range(250)}
        rows = rows_of(runs)
        units = levels(rows, WINNING)
        for sire, (_, low, high) in likely(units, spread(units, tries=1)["variance"], 0.125).items():
            every += 1
            inside += low <= true[sire] <= high
    assert 0.9 < inside / every < 0.99


def test_a_good_sire_is_ahead_and_lasts() -> None:
    d = report(rows_of(runs_of(250, YEARS, horses=12, sires=0.04, leaning=0.0, seed=2)), [], (), WINNING)
    groups = d["next_year"]
    assert groups[0]["low"] > groups[-1]["high"] and [g["name"] for g in groups][0] == "best fifth"
    assert "It holds" in " ".join(verdict(d)) and d["real"]["low"] > 2


def test_fifty_runs_of_one_horse_say_less() -> None:
    assert worth(50, 50, WINNING) == 50 and worth(5, 50, WINNING) < 35 and worth(5, 50, PLACING) < worth(5, 50, WINNING)
    assert interval(10, 100, 100, WINNING)[0] > interval(10, 100, 5, WINNING)[0]


def test_how_good_a_sire_is_drops_out_of_his_leaning() -> None:
    rows = [Row(p, v, s, 100, 100, 10 + up + (5 if v == "staying" and s == "A" else 0), 30) for p in (1, 2) for v in DISTANCES for s, up in (("A", 6), ("B", 0), ("C", 0))]
    got = leanings(rows, "staying", WINNING)
    assert got["A"][0][0] == pytest.approx(0.05 - 0.05 / 3) and got["B"][0][0] == pytest.approx(-0.05 / 3)


def test_few_sires_and_empty_rows() -> None:
    rows = [Row(2024, "", "A", 1, 5, 1, 2), Row(2025, "", "A", 1, 0, 0, 0), Row(2025, "", "B", 1, 5, 0, 1)]
    d = report(rows, [], (), WINNING)
    assert "Too few" in verdict(d)[0] and len(d["table"]) == 2 and table([], 0.0, WINNING) == []
