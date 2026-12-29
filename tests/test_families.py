from __future__ import annotations

import random

import pytest

from horse_racing_analysis.families import Horse, report, shared, verdict


def world(seed: int, alike: float, *, mares: int = 6000, years: int = 6, apart: float = 0.07) -> list[Horse]:
    """Made-up horses that differ, of which brothers and sisters share the part ``alike``. A mare has a runner in about two years of five."""
    luck, out = random.Random(seed), []
    for m in range(mares):
        family = luck.gauss(0, 1)
        for y in range(years):
            if luck.random() < 0.4:
                good = alike ** 0.5 * family + (1 - alike) ** 0.5 * luck.gauss(0, 1)
                p = min(0.6, max(0.0, 0.12 + apart * good))
                runs = luck.randint(3, 10)
                won = sum(luck.random() < p for _ in range(runs))
                out.append(Horse(2018 + y, f"mare {m}", runs, won, won + sum(luck.random() < 0.22 for _ in range(runs - won))))
    return out


@pytest.mark.parametrize("alike", [0.2, 0.5])
def test_what_they_share_is_measured(alike: float) -> None:
    all_ = [report(world(n, alike)) for n in range(4)]
    assert sum(r["winning"]["link"] for r in all_) / 4 == pytest.approx(alike, abs=0.08)
    assert all(r["winning"]["low"] > 0 and r["winning"]["low"] < r["winning"]["link"] < r["winning"]["high"] for r in all_)
    # Horses at the bottom cannot win less than never, so they differ a little less than was built in.
    assert sum(r["winning"]["differ"] for r in all_) / 4 == pytest.approx(6.7, abs=0.6)
    assert verdict(all_[0])[0].startswith("Yes, but only in part")


def test_nothing_in_common_is_said() -> None:
    all_ = [report(world(10 + n, 0.0)) for n in range(6)]
    assert abs(sum(r["winning"]["link"] for r in all_) / 6) < 0.03
    assert sum(verdict(r)[0].startswith("No clear sign") for r in all_) >= 5


def test_horses_that_are_all_the_same() -> None:
    r = report(world(20, 0.5, apart=0.0))
    assert r["winning"]["differ"] < 2 and not verdict(r)[0].startswith("Yes")


def test_a_good_year_for_everybody_is_not_a_family_trait() -> None:
    # Everybody wins more in some years, and horses of one mare fall in different years.
    links = []
    for n in range(30, 36):
        luck = random.Random(n)
        horses = [Horse(h.year, h.dam, h.runs, h.won + sum(luck.random() < 0.15 * (h.year % 2) for _ in range(h.runs - h.won)), h.runs) for h in world(n, 0.0)]
        links.append(shared(horses, lambda h: h.won, tries=10)["link"] or 0.0)
    assert abs(sum(links) / 6) < 0.08


def test_the_groups_look_back_only() -> None:
    horses = [Horse(2020, "a", 10, 0, 0), Horse(2021, "a", 10, 3, 5), Horse(2022, "a", 10, 1, 2), Horse(2020, "b", 10, 5, 5), Horse(2021, "c", 10, 9, 9)]
    g = report(horses)["groups"]
    # The second of a comes after one that never won, and the third after two that won 3 of 20.
    assert [(x["horses"], x["won"]) for x in g] == [(1, 3), (0, 0), (1, 1), (0, 0)]


def test_the_groups_go_up_with_the_family() -> None:
    g = report(world(22, 0.5))["groups"]
    assert g[0]["won_pct"] < g[2]["won_pct"] < g[3]["won_pct"] and g[3]["low"] > g[0]["high"]


def test_too_little_says_so() -> None:
    assert verdict(report(world(23, 0.5, mares=40)))[0].startswith("Too few")
    assert report([])["horses"] == 0 and verdict(report([]))[0].startswith("Too few")
