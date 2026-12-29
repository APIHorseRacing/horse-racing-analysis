"""What the four studies share: one command, files that know whose they are, and races that two studies can use."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from horse_racing_analysis import cli
from horse_racing_analysis.days import read as days
from horse_racing_analysis.days import report
from horse_racing_analysis.ratings import read as races


def test_a_file_of_another_command_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = str(tmp_path / "hk.jsonl")
    races.begin(path, {"region": "HK", "type": "Flat", "courses": [], "from": "2026-01-01", "to": "2026-02-01"})
    for study in ("sires", "families", "days"):
        assert cli.main([study, "--file", path]) == 1
        assert "was written by the command ratings" in capsys.readouterr().err
    (tmp_path / "x").write_text("hello")
    assert cli.main(["days", "--races", str(tmp_path / "x")]) == 1 and "not written by this tool" in capsys.readouterr().err
    assert cli.main(["days", "--races", path, "--file", path]) == 1 and "Choose one" in capsys.readouterr().err


def test_days_from_the_races_of_the_ratings(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = str(tmp_path / "hk.jsonl")
    races.begin(path, {"region": "HK", "type": "Flat", "courses": [], "from": "2026-01-01", "to": "2026-12-31"})
    with open(path, "a", encoding="utf-8") as f:
        for n, day in enumerate(("2026-01-01", "2026-01-11", "2026-02-01", "2026-03-03", "2026-07-01")):
            f.write(json.dumps([f"r{n}", day, "Sha Tin", [["a", "A", 1], ["b", "B", 2], ["c", "C", None]]]) + "\n")
        f.write(json.dumps(["small", "2026-07-02", "Sha Tin", [["a", "A", 2], ["b", "B", 1]]]) + "\n")
        f.write(json.dumps({"done": "2026-12-31"}) + "\n")
    about, runs = days.from_races(path)
    assert about == "Flat, HK" and [(r.days, r.beaten, r.won) for r in runs if r.horse == "a"] == [(None, 1.0, True), (10, 1.0, True), (21, 1.0, True), (30, 1.0, True), (120, 1.0, True)]
    assert [r.beaten for r in runs if r.horse == "b"] == [0.5] * 5 and [r.beaten for r in runs if r.horse == "c"] == [0.0] * 5
    assert report(runs)["runs"] == 15
    assert cli.main(["days", "--races", path]) == 0
    out = capsys.readouterr().out
    assert "Flat, HK" in out and "Too few horses" in out and "None" not in out


def test_every_study_explains_itself(capsys: pytest.CaptureFixture[str]) -> None:
    for args in (["--help"], *([s, "--help"] for s in cli.STUDIES)):
        with pytest.raises(SystemExit) as end:
            cli.main(args)
        assert end.value.code == 0
    assert "sires" in capsys.readouterr().out
