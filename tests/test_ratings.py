import random
from datetime import date, timedelta

import pytest

from horse_racing_analysis.ratings import Book, Race, Rules, front, learn, study
from horse_racing_analysis.ratings.rate import ahead


def world(spread: float, races: int = 1500, seed: int = 4) -> list:
    """Made-up racing. Each horse has a true strength, and finishes by it and by the luck of the day."""
    luck = random.Random(seed)
    strength = {f"h{n}": luck.gauss(0, spread) for n in range(250)}
    out = []
    for n in range(races):
        names = luck.sample(sorted(strength), 10)
        order = sorted(names, key=lambda h: -strength[h] - luck.gauss(0, 1))
        day = date(2022, 1, 1) + timedelta(days=n * 1200 // races)
        out.append(Race(f"r{n:05}", day.isoformat(), "Course", {h: i + 1 for i, h in enumerate(order)}))
    return out


def test_places():
    assert [ahead(1, 2), ahead(3, 2), ahead(2, 2), ahead(9, None), ahead(None, 9), ahead(None, None)] == [1, 0, 0.5, 1, 0, 0.5]
    assert front(100, 0) == pytest.approx(0.64, abs=0.001)
    assert front(30, -70) + front(-70, 30) == pytest.approx(1)


def test_one_race_by_hand():
    book = Book(Rules(step=40, first=3, company=0))
    started = book.add([Race("r", "2026-01-01", "", {"a": 1, "b": 2, "c": None})])
    assert started == [{"a": 0, "b": 0, "c": 0}]
    # The winner beat both and half was expected: 40 x 3 x 0.5. The second beat one of two.
    assert book.horses == {"a": 60, "b": 0, "c": -60}
    book.add([Race("s", "2026-01-02", "", {"a": 1, "c": 2})])
    assert book.horses["a"] == pytest.approx(60 + 40 * 2 * (1 - front(60, -60)))


def test_a_new_horse_begins_near_those_it_meets():
    book = Book(Rules(company=0.5), {"a": 100, "b": 60}, {"a": 5, "b": 5})
    assert book.before(["a", "b", "new"]) == {"a": 100, "b": 60, "new": 40}
    assert Book().before(["x"]) == {"x": 0}


def test_races_of_one_day_do_not_see_each_other():
    book = Book()
    started = book.add([Race("r", "2026-01-01", "", {"a": 1, "b": 2}), Race("s", "2026-01-01", "", {"c": 1, "d": 2})])
    assert started[1] == {"c": 0, "d": 0}


def test_real_strength_is_found():
    d = study(world(1.0), tries=200)
    ratings = d["ways"][0]["right"]
    # Knowing the true strengths would name 75% of the pairs.
    assert 0.69 < ratings < 0.76
    assert all(w["less"][0] > 0 for w in d["ways"][1:3])
    assert d["ways"][1]["less"][1] > 0.02
    assert d["top"]["won"] > 2 * d["top"]["chance"]
    assert d["top"]["chance"] == pytest.approx(0.1)
    for b in d["bands"]:
        if b["pairs"] > 1000:
            assert abs(b["said"] - b["came"]) < 0.04


def test_nothing_is_found_where_there_is_nothing():
    d = study(world(0.0), tries=200)
    assert d["rules"].step == 20
    assert d["range"][0] < 0.5 < d["range"][1]
    assert abs(d["top"]["won"] - 0.1) < 0.05


def test_the_future_is_never_used():
    races = world(1.0, 900)
    last = max(r.date for r in races)
    a = study(races, tries=10)
    turned = [r if r.date <= a["first"] else Race(r.id, r.date, r.course, dict(zip(r.places, reversed(list(r.places.values()))))) for r in races]
    assert study(turned, tries=10)["rules"] == a["rules"]
    assert a["last"] == last


def test_too_few_races():
    assert study([])["book"] is None
    assert study(world(1.0, 100))["book"] is None
    assert learn([]) == Rules()


def test_the_order_of_the_list_does_not_matter():
    races = world(0.7, 700)
    again = races[:]
    random.Random(1).shuffle(again)
    assert study(races, tries=20)["ways"] == study(again, tries=20)["ways"]
