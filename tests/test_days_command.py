from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from horse_racing_analysis import cli
from horse_racing_analysis.days.read import runs_of

ASK = ["--from", "2020", "--to", "2023", "--horses", "60"]


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    code = cli.main(["days", *args])
    got = capsys.readouterr()
    return code, got.out, got.err


def test_sixty_horses(days_server: Any, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(capsys, *ASK)
    assert code == 0, err
    assert "Flat, GB, 2020-" in out and "of 60 horses" in out and "None" not in out and "nan" not in out and "15 to 28" in out
    forms = [p for p, q in days_server.asked if p.endswith("/form") and "cursor" not in q]
    assert len(forms) == len(set(forms)) == 60 and any("cursor" in q for p, q in days_server.asked if p.endswith("/form"))
    # The horses come from days all over the years, not only from the first.
    days = [p for p, _ in days_server.asked if p.endswith("/runners")]
    assert len({d[13:17] for d in days}) >= 3


def test_a_file_is_filled_once_and_then_used(days_server: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = str(tmp_path / "runs.jsonl")
    first = json.loads(run(capsys, *ASK, "--file", path, "--json")[1])
    days_server.asked.clear()
    again = json.loads(run(capsys, "--file", path, "--json")[1])
    assert not days_server.asked and {**again, "calls": 0} == {**first, "calls": 0}


def test_what_counts_as_a_run(days_server: Any) -> None:
    runs = runs_of("h0", days_server.runs["h0"], "Flat")
    assert len(runs) == len(days_server.runs["h0"]) - 2                       # the one that did not run, and one still to come
    assert [r.counts for r in runs[:5]] == [True, True, False, True, True] and runs[3].beaten == 0
    row = {"date": "2026-02-01", "runners": 5, "position": 2, "run_type": None}
    before = {"date": "2026-01-01", "runners": 5, "position": 1, "run_type": "Flat"}
    got = runs_of("h", [row, before], "Flat")
    assert [(r.days, r.beaten, r.won, r.counts) for r in got] == [(None, 1.0, True, True), (31, 0.75, False, True)]
    assert not runs_of("h", [row, {**before, "run_type": "Hurdle"}], "Flat")[1].counts
    assert runs_of("h", [{**row, "runners": 2}, {**row, "position": 6}, {**row, "runners": None}], "Flat") == []


def test_mistakes_are_said_plainly(days_server: Any, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    for args, said in ((["--from", "2025", "--to", "2024"], "earlier year"), (["--horses", "0"], "1 or more")):
        code, out, err = run(capsys, *args)
        assert code == 1 and not out and said in err and not days_server.asked, err
    code, _, err = run(capsys, *ASK, "--region", "XX")
    assert code == 1 and "No horses came back" in err
    days_server.fail = [(403, {"error": {"code": "upgrade_required", "message": "Not on this plan."}}, {})]
    code, _, err = run(capsys, *ASK)
    assert code == 1 and "bigger plan" in err
    monkeypatch.setenv("HORSE_RACING_API_KEY", "")
    code, _, err = run(capsys, *ASK, "--json")
    assert code == 1 and "No API key" in err
