from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from horse_racing_analysis import cli

YEARS = ["--from", "2020", "--to", "2025"]


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(["families", *args])
    got = capsys.readouterr()
    return code, got.out, got.err


def test_six_years(families_server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, *YEARS)
    assert code == 0, err
    assert "Brothers and sisters" in out and "3-year-olds, Flat, GB, 2020 to 2025" in out and "None" not in out
    # Eight pages for the even years and four for the others, and two rows of each year left out.
    assert "1,788 horses read in 36 calls" in err
    q = families_server.asked[0][1]
    assert (q["age_band"], q["run_type"], q["date_from"], q["date_to"], q["min_runs"], q["order"]) == ("3", "Flat", "2020-01-01", "2020-12-31", "3", "dim")


def test_the_figures(families_server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    d = json.loads(run(capsys, *YEARS, "--json")[1])
    assert d["horses"] == 1788 and d["families"] == 398 and d["winning"]["link"] > 0.4 and d["winning"]["low"] > 0 and sum(g["horses"] for g in d["groups"]) == 1788 - 398


def test_a_file_is_filled_once_and_then_used(families_server: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = str(tmp_path / "horses.jsonl")
    first = json.loads(run(capsys, *YEARS, "--file", path, "--json")[1])
    families_server.asked.clear()
    again = json.loads(run(capsys, "--file", path, "--json")[1])
    assert not families_server.asked and {**again, "calls": 0} == {**first, "calls": 0}


def test_mistakes_are_said_plainly(families_server: Any, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    for args, said in ((["--from", "2025", "--to", "2024"], "at least two years"), (["--least", "1"], "2 or more")):
        code, out, err = run(capsys, *args)
        assert code == 1 and not out and said in err and not families_server.asked, err
    code, _, err = run(capsys, *YEARS, "--region", "XX")
    assert code == 1 and "No horses with a known mother" in err
    families_server.fail = [(403, {"error": {"code": "upgrade_required", "message": "Not on this plan."}}, {})]
    code, _, err = run(capsys, *YEARS)
    assert code == 1 and "bigger plan" in err
    monkeypatch.setenv("HORSE_RACING_API_KEY", "")
    code, _, err = run(capsys, *YEARS, "--json")
    assert code == 1 and "No API key" in err
