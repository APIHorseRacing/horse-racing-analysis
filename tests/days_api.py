from __future__ import annotations

import json
import threading
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from days_worlds import world


class Server:
    """A small horse racing API with made-up careers, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.fail: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        self.runs: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.days: dict[str, list[str]] = defaultdict(list)
        for r in world(1, horses=90, soon=-0.1):
            self.runs[r.horse].append({"date": r.date, "run_type": "Flat", "runners": 11, "position": 11 - round(10 * r.beaten), "casualty": None, "last_run_days": r.days})
            self.days[r.date].append(r.horse)
        self.runs["h0"][2].update(run_type="Hurdle")
        self.runs["h0"][3].update(position=None, casualty="PulledUp")
        self.runs["h0"][4].update(position=None, casualty="NonRunner")
        self.runs["h0"].append({"date": "2024-12-31", "run_type": "Flat", "runners": 9, "position": None, "casualty": None, "last_run_days": 400})
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                u = urlsplit(self.path)
                q = {k: v[0] for k, v in parse_qs(u.query).items()}
                outer.asked.append((u.path, q))
                status, body, headers = outer.fail.pop(0) if outer.fail else outer.answer(u.path.replace("/v1", "", 1), q)
                raw = json.dumps(body).encode()
                self.send_response(status)
                for k, v in {**headers, "Content-Length": str(len(raw))}.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *args: Any) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, path: str, q: dict[str, str]) -> tuple[int, dict[str, Any], dict[str, str]]:
        part = path.split("/")
        if path == "/races/search":
            # No racing in the first days of a month.
            rows: list[dict[str, Any]] = [{"race_id": f"rc_{q['date_from']}", "result_available": True}] if q["region"] == "GB" and q["run_type"] == "Flat" and self.days.get(q["date_from"]) and q["date_from"][8:] > "02" else []
        elif part[1] == "races" and part[3] == "runners":
            return 200, {"data": [{"horse_id": h, "horse": h} for day in sorted(self.days) if part[2][3:] <= day <= part[2][3:-2] + "31" for h in self.days[day]][:9] + [{"horse_id": None}], "meta": {}}, {}
        elif part[1] == "horses" and part[3] == "form":
            rows = [r for r in reversed(self.runs[part[2]]) if q["from"] <= r["date"] <= q["to"]]
        else:
            return 404, {"error": {"code": "not_found", "message": "No such endpoint."}}, {}
        at, size = int(q.get("cursor", "0")), min(10, int(q["limit"]))
        return 200, {"data": rows[at:at + size], "meta": {"next_cursor": str(at + size) if at + size < len(rows) else None}}, {}


@pytest.fixture
def days_server(monkeypatch: pytest.MonkeyPatch) -> Any:
    s = Server()
    monkeypatch.setenv("HORSE_RACING_API_KEY", "test")
    monkeypatch.setenv("HORSE_RACING_BASE_URL", s.url)
    monkeypatch.setattr("horse_racing_analysis.api.time.sleep", lambda seconds: None)
    yield s
    s.http.shutdown()
    s.http.server_close()
