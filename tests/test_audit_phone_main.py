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
