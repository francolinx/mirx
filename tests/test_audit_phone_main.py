"""S-87 audit: `python -m mirx.server.practice` must serve /phone (PHONE_HTML defined before main runs)."""
from __future__ import annotations

import runpy
import sys

from fastapi.testclient import TestClient


def test_practice_run_as_main_serves_phone(monkeypatch):
    import mirx.server.practice as practice
    import uvicorn

    statuses = {}

    def fake_run(app, host="127.0.0.1", port=8770, log_level="warning"):
        c = TestClient(app)
        statuses["phone"] = c.get("/phone").status_code
        statuses["mail"] = c.get("/mail").status_code

    monkeypatch.setattr(uvicorn, "run", fake_run)
    monkeypatch.setattr(sys, "argv", ["practice", "--port", "8799"])
    runpy.run_module("mirx.server.practice", run_name="__main__")
    assert statuses["phone"] == 200
    assert statuses["mail"] == 200
    assert practice.PHONE_HTML.startswith("<!doctype html>")


def test_validator_possessive_only_strips_the_suffix():
    from mirx.dota.validator import validate_text
    # "Mars" ends in "s": rstrip("'s") turned it into "mar" and let a known hero name through
    ok, bad = validate_text("Mars was near.", {"you"}, set())
    assert not ok and bad == ["Mars"]
    # "Lina's" (unknown hero not in facts) is still rejected at sentence start
    ok, bad = validate_text("Lina's gank came late.", {"you"}, set())
    assert not ok and bad


def test_stream_deadline_counts_to_first_token_not_executor_time(tmp_path):
    """A consumer that takes longer than deadline_s per line must not cut the stream."""
    import time
    from types import SimpleNamespace
    from mirx import ledger as ledger_mod
    from mirx.router import Router

    def chunk(text):
        return SimpleNamespace(model="m", usage=None,
                               choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])

    class S:
        def __iter__(self):
            yield chunk("click #1\n")
            yield chunk("type #2 \"hi\"\n")
            yield chunk("done ok\n")

        def close(self):
            pass

    class Client:
        chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: S()))

    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    r = Router(led, client=Client(), prices={})
    out = []
    for line in r.stream_lines([{"role": "user", "content": "x"}], deadline_s=0.05, task_id="t"):
        out.append(line)
        time.sleep(0.12)  # slower than the deadline, as a real executor can be
    assert out == ["click #1", 'type #2 "hi"', "done ok"]
