from __future__ import annotations

import json
import threading
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from sires_worlds import runs_of

SPLITS = {"sire": 1, "year": 0, "distance_band": 3, "going": 4, "age_band": 5}


class Server:
    """A small horse racing API with made-up runners, so the tests need no network and no key."""

    def __init__(self) -> None:
        self.runs = runs_of(60, range(2020, 2026), horses=6, sires=0.05, leaning=0.05)
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.fail: list[tuple[int, dict[str, Any], dict[str, str]]] = []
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
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def answer(self, path: str, q: dict[str, str]) -> tuple[int, dict[str, Any], dict[str, str]]:
        by = q.get("by", "")
        if path not in ("/analysis/angles", "/analysis/breakdown") or by not in SPLITS:
            return 404, {"error": {"code": "not_found", "message": "No such endpoint."}}, {}
        found: dict[Any, list[Any]] = defaultdict(list)
        for r in self.runs if q["region"] == "GB" else []:
            if q["date_from"][:4] <= str(r[0]) <= q["date_to"][:4] and all(k not in q or q[k] == str(r[at]) for k, at in SPLITS.items()):
                found[r[SPLITS[by]]].append(r)
        rows = [{by: k, "horses": len({r[2] for r in v}), "runs": len(v), "first": sum(r[6] == 1 for r in v), "second": sum(r[6] == 2 for r in v), "third": sum(r[6] == 3 for r in v)}
                for k, v in sorted(found.items()) if len(v) >= int(q.get("min_runs", 1))]
        if by == "sire" and rows:
            rows += [{"sire": None, "horses": 9, "runs": 90, "first": 9, "second": 9, "third": 9}, {"sire": "Half Known", "horses": 1, "runs": None, "first": 0, "second": 0, "third": 0}]
        at, size = int(q.get("cursor", "0")), int(q["limit"])
        return 200, {"data": {"overall": {"runs": 1}, "by": by, by: rows[at:at + size]}, "meta": {"next_cursor": str(at + size) if at + size < len(rows) else None}}, {}


@pytest.fixture
def sires_server(monkeypatch: pytest.MonkeyPatch) -> Any:
    s = Server()
    monkeypatch.setenv("HORSE_RACING_API_KEY", "test")
    monkeypatch.setenv("HORSE_RACING_BASE_URL", s.url)
    monkeypatch.setattr("horse_racing_analysis.api.time.sleep", lambda seconds: None)
    yield s
    s.http.shutdown()
