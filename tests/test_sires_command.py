from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from horse_racing_analysis import cli
from horse_racing_analysis.sires.read import GROUNDS, ground, row_of

YEARS = ["--from", "2020", "--to", "2025"]


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(["sires", *args])
    got = capsys.readouterr()
    return code, got.out, got.err


def test_six_years(sires_server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, *YEARS, "--show", "7")
    assert code == 0, err
    assert "3-year-olds, Flat, GB, 2020 to 2025: 60 sires" in out and "None" not in out and out.count("Sire 0") == 7
    # Two pages a year.
    assert "60 sires read in 12 calls" in err
    q = sires_server.asked[0][1]
    assert (q["by"], q["age_band"], q["run_type"], q["date_from"], q["date_to"], q["min_runs"], q["order"]) == ("sire", "3", "Flat", "2020-01-01", "2020-12-31", "5", "dim")


def test_the_most_races_won(sires_server: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = str(tmp_path / "s")
    d = json.loads(run(capsys, *YEARS, "--file", path, "--json")[1])
    best = max(d["table"], key=lambda r: r["got"])
    out = run(capsys, "--file", path, "--sort", "won", "--show", "3")[1]
    first = next(x for x in out.splitlines() if "Sire 0" in x)
    assert best["sire"] in first and f" {best['got']} " in first


def test_by_distance(sires_server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    d = json.loads(run(capsys, *YEARS, "--by", "distance", "--json")[1])
    assert [s["value"] for s in d["suits"]] == ["sprint", "mile", "middle", "staying"]
    assert sum(s["runs"] for s in d["suits"]) <= d["runs"] and d["suits"][3]["differ"] > 2
    halves = [(q["date_from"][:4], q["date_to"][:4]) for _, q in sires_server.asked if q.get("distance_band") == "mile" and "cursor" not in q]
    assert halves == [("2020", "2022"), ("2023", "2025")]
    assert "Staying" in run(capsys, *YEARS, "--by", "distance")[1]


def test_by_going(sires_server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    d = json.loads(run(capsys, *YEARS, "--by", "going", "--json", "--placed")[1])
    assert [s["value"] for s in d["suits"]] == list(GROUNDS) and d["counted"] == "first three" and d["pct"] > 30
    asked = {q["going"] for p, q in sires_server.asked if "going" in q}
    assert asked == {"Good To Firm", "Good", "Good (Good to Soft in places)", "Good To Soft", "Soft", "Heavy", "Standard"}


def test_one_sire(sires_server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, "Sire 001", *YEARS)
    assert code == 0 and "Sire 001   Flat, GB, 2020 to 2025" in out and "Soft or heavy" in out and "Read in 8 calls" in err and "None" not in out
    d = json.loads(run(capsys, "Sire 001", *YEARS, "--json")[1])
    assert set(d["splits"]) == {"year", "age", "distance", "going"} and len({sum(r["runs"] for r in s) for s in d["splits"].values()}) == 1
    assert all(r["low"] <= r["pct"] <= r["high"] for s in d["splits"].values() for r in s)
    sires_server.asked.clear()
    code, _, err = run(capsys, "Nobody", *YEARS)
    assert code == 1 and "No runners by Nobody" in err and len(sires_server.asked) == 1


def test_a_file_is_filled_once_and_then_used(sires_server: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = str(tmp_path / "sires.jsonl")
    first = json.loads(run(capsys, *YEARS, "--by", "distance", "--file", path, "--json")[1])
    sires_server.asked.clear()
    again = json.loads(run(capsys, "--file", path, "--json")[1])
    assert not sires_server.asked and {**again, "calls": 0} == {**first, "calls": 0}
    code, _, err = run(capsys, "--file", path, "--by", "going")
    assert code == 1 and "another file" in err


def test_ground_and_rows() -> None:
    said = {"Good To Firm": 0, "Good (Good to Soft in places)": 1, "Yielding": 2, "Heavy (Soft in places)": 3, "Very Soft": 3, "Standard/Slow": 4, "Fast": 4}
    assert {g: GROUNDS.index(ground(g) or "") for g in said} == said and ground(None) is None and ground("Abandoned") is None
    assert row_of({"sire": "A", "runs": 12, "first": 1, "second": 2, "third": 3}, 1, "") == row_of({"sire": "A", "horses": 2, "runs": 12, "first": 1, "second": 2, "third": 3}, 1, "")


def test_mistakes_are_said_plainly(sires_server: Any, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    for args, said in ((["--from", "2025", "--to", "2025"], "at least 2 years"), (["Frankel", "--by", "going"], "all sires together"), (["Frankel", "--from", "2025", "--to", "2024"], "earlier year")):
        code, out, err = run(capsys, *args)
        assert code == 1 and not out and said in err and not sires_server.asked, err
    code, _, err = run(capsys, *YEARS, "--region", "XX")
    assert code == 1 and "No runners with a known sire" in err
    sires_server.fail = [(403, {"error": {"code": "upgrade_required", "message": "Not on this plan."}}, {})]
    code, _, err = run(capsys, *YEARS)
    assert code == 1 and "bigger plan" in err
    monkeypatch.setenv("HORSE_RACING_API_KEY", "")
    code, _, err = run(capsys, *YEARS, "--json")
    assert code == 1 and "No API key" in err


def test_it_waits_while_a_long_question_is_worked_out(sires_server: Any, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    monkeypatch.setattr("horse_racing_analysis.api.time.sleep", slept.append)
    sires_server.fail = [(503, {"error": {"code": "temporarily_busy", "message": "Send the same call again in 30 seconds."}}, {"Retry-After": "30"})]
    code, out, err = run(capsys, *YEARS)
    assert code == 0 and "60 sires" in out and 30.0 in slept, err
    assert sires_server.asked[0] == sires_server.asked[1]
