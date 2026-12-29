import json
import random
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

import pytest

from horse_racing_analysis import cli
from horse_racing_analysis.ratings import read as collect

COURSES = [{"course_id": "cr_1", "name": "Sha Tin"}, {"course_id": "cr_2", "name": "Happy Valley"}]
SEARCH = {"date_from", "date_to", "region", "course_id", "run_type", "result_available", "limit", "cursor"}


def days_ago(n):
    return (date.today() - timedelta(days=n)).isoformat()


class Server:
    def __init__(self):
        luck, self.races, self.asked, self.fail = random.Random(3), {}, [], None
        for n in range(700):
            order = sorted(luck.sample(range(80), 8), key=lambda h: h / 25 + luck.gauss(0, 1))
            self.races[f"rc_{n:04}"] = {"race_id": f"rc_{n:04}", "date": days_ago(1100 - n * 1090 // 700), "course": COURSES[n % 2]["name"], "course_id": COURSES[n % 2]["course_id"], "order": order}
        me = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlsplit(self.path)
                me.asked.append(self.path)
                status, body = me.answer(url.path[3:], dict(parse_qsl(url.query)))
                raw = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, path, q):
        part = path.split("/")
        if self.fail and len(self.asked) > self.fail:
            return 429, {"error": {"code": "quota_exceeded", "message": "The month is used up."}}
        if path == "/courses":
            return 200, {"data": COURSES, "meta": {}}
        if path == "/races/search":
            assert set(q) <= SEARCH and q["region"] == "HK"
            rows = [{k: v for k, v in r.items() if k != "order"} for r in self.races.values() if q["date_from"] <= r["date"] <= q["date_to"] and q.get("course_id") in (None, r["course_id"])]
            at = int(q.get("cursor", 0))
            return 200, {"data": rows[at:at + 10], "meta": {"next_cursor": str(at + 10) if at + 10 < len(rows) else None}}
        race = self.races.get(part[2])
        if race and part[3] == "result":
            rows = [{"horse_id": f"hs_{h}", "horse": f"Horse {h}", "position": n, "casualty": None, "run_status": "ran"} for n, h in enumerate(race["order"], 1)]
            left = [{"horse_id": "hs_gone", "horse": "Gone", "position": None, "casualty": None, "run_status": "non_runner"}]
            return 200, {"data": {"result": rows[:7], "unplaced": [{**rows[7], "position": None, "casualty": "Pulled up"}, *left]}, "meta": {}}
        if race and part[3] == "runners":
            return 200, {"data": [{"horse_id": f"hs_{h}", "horse": f"Horse {h}"} for h in race["order"]] + [{"horse_id": "hs_new", "horse": "Brand New"}], "meta": {}}
        return 404, {"error": {"code": "not_found", "message": "No such race."}}


@pytest.fixture
def server(monkeypatch):
    s = Server()
    monkeypatch.setenv("HORSE_RACING_API_KEY", "test")
    monkeypatch.setenv("HORSE_RACING_BASE_URL", s.url)
    monkeypatch.setattr("horse_racing_analysis.api.time.sleep", lambda seconds: None)
    yield s
    s.http.shutdown()
    s.http.server_close()


def test_the_whole_run(server, tmp_path, capsys):
    path = str(tmp_path / "hk.jsonl")
    assert cli.main(["ratings", "--file", path, "--horse", "horse 1", "--race", "rc_0699"]) == 0
    out = capsys.readouterr()
    assert "HK, Flat: 700 races" in out.out and "The horses of that race" in out.out and "not rated" in out.out
    assert "700 races to read" in out.err
    assert "None" not in out.out and "Gone" not in out.out
    calls = len(server.asked)
    assert cli.main(["ratings", "--file", path, "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert len(server.asked) == calls
    assert d["races"] == 700 and d["ways"][0]["right"] > 0.6 and len(d["table"]) == 20
    # A low number is a strong horse here.
    assert sum(int(x["horse"].split()[1]) for x in d["table"][:10]) / 10 < 20


def test_a_run_that_is_cut_off_goes_on(server, tmp_path, capsys):
    path = tmp_path / "hk.jsonl"
    server.fail = 300
    assert cli.main(["ratings", "--file", str(path)]) == 1
    assert "goes on from there" in capsys.readouterr().err
    held = len(collect.load(str(path)).races)
    assert 0 < held < 700
    with open(path, "ab") as f:
        f.write(b'["rc_9999", "2026-')
    server.fail, before = None, len(server.asked)
    assert cli.main(["ratings", "--file", str(path)]) == 0
    assert sum("/result" in x for x in server.asked[before:]) == 700 - held
    done = collect.load(str(path))
    assert done.done and len(done.races) == 700


def test_update_reads_only_what_is_new(server, tmp_path, capsys):
    path = str(tmp_path / "hk.jsonl")
    assert cli.main(["ratings", "--file", path, "--to", days_ago(200)]) == 0
    held, before = len(collect.load(path).races), len(server.asked)
    assert held < 700
    assert cli.main(["ratings", "--file", path, "--update"]) == 0
    new = server.asked[before:]
    assert sum("/result" in x for x in new) == 700 - held
    assert sum("/races/search" in x for x in new) < 30
    assert len(collect.load(path).races) == 700


def test_one_course(server, capsys):
    assert cli.main(["ratings", "--course", "valley", "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["courses"] == ["Happy Valley"] and d["races"] == 350


@pytest.mark.parametrize("args, said", [
    (["--course", "Ascot"], "No course in HK is called Ascot"), (["--course", "a"], "could be"), (["--from", "soon"], "are days"),
    (["--from", "2026-01-02", "--to", "2026-01-01"], "is after"), (["--update"], "needs a --file"), (["--test", "0"], "1 or more"),
    (["--from", days_ago(300)], "too few"), (["--course", "Sha Tin", "--horse", "nobody"], "No horse called"), (["--course", "Sha Tin", "--horse", "horse"], "could be"),
])
def test_what_it_refuses(server, capsys, args, said):
    assert cli.main(["ratings", *args]) == 1
    assert said in capsys.readouterr().err


def test_no_key(monkeypatch, capsys):
    monkeypatch.setenv("HORSE_RACING_API_KEY", "")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert cli.main(["ratings"]) == 1
    assert "No API key" in capsys.readouterr().err


def test_who_ran():
    row = {"horse_id": "h", "horse": "H", "position": None, "casualty": None, "run_status": "ran"}
    assert collect.ran({"result": [{**row, "position": 1}], "unplaced": None}) == [["h", "H", 1]]
    assert collect.ran({"unplaced": [{**row, "casualty": "Fell"}]}) == [["h", "H", None]]
    assert collect.ran({"unplaced": [{**row, "casualty": "Non-Runner"}, row, {**row, "horse_id": None}]}) == []


def test_a_file_of_something_else(tmp_path, capsys):
    path = tmp_path / "x.jsonl"
    path.write_text('["a"]\n')
    assert cli.main(["ratings", "--file", str(path)]) == 1
    assert "not written by this tool" in capsys.readouterr().err
