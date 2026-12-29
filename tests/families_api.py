from __future__ import annotations

import json
import random
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

def rows(year: int) -> list[dict[str, Any]]:
    """The three-year-olds of a year by their mother, as the API gives them, with two rows that must not count."""
    luck, out = random.Random(year), []
    for m in range(0, 400, 1 + year % 2):
        runs = luck.randint(3, 9)
        won = sum(luck.random() < 0.05 + (m % 5) * 0.05 for _ in range(runs))
        out.append({"dam": f"Mare {m:03}", "horses": 1, "runs": runs, "first": won, "second": 0, "third": luck.randint(0, runs - won), "fourth": 0})
    out[0]["horses"] = 2
    out[1]["runs"] = None
    return out


class Server:
    """A small horse racing API with made-up horses, so the tests need no network and no key."""

    def __init__(self) -> None:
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
        if path != "/analysis/angles" or q.get("by") != "dam":
            return 404, {"error": {"code": "not_found", "message": "No such endpoint."}}, {}
        all_ = rows(int(q["date_from"][:4])) if q["region"] == "GB" else []
        at, size = int(q.get("cursor", "0")), int(q["limit"])
        return 200, {"data": {"overall": {"runs": 1}, "by": "dam", "dam": all_[at:at + size]}, "meta": {"next_cursor": str(at + size) if at + size < len(all_) else None}}, {}


@pytest.fixture
def families_server(monkeypatch: pytest.MonkeyPatch) -> Any:
    s = Server()
    monkeypatch.setenv("HORSE_RACING_API_KEY", "test")
    monkeypatch.setenv("HORSE_RACING_BASE_URL", s.url)
    monkeypatch.setattr("horse_racing_analysis.api.time.sleep", lambda seconds: None)
    yield s
    s.http.shutdown()
