"""N10 Saturday kits: join_fleet_check.py against a live dispatcher, and the real-app rehearsal (fakes only)."""

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn

from mirx.server.dispatcher import create_app

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "test-token-join"


def _minimal_env(**extra):
    """Only what a subprocess needs to start Python: never the caller's API keys or FLEET_* values."""
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "COMSPEC", "PYTHONPATH") if k in os.environ}
    env.update(extra)
    return env


def _dotenv_sets_fleet_url() -> bool:
    """True only when .env has an active (non-comment, non-empty) FLEET_URL= line."""
    path = ROOT / ".env"
    if not path.exists():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and s.startswith("FLEET_URL=") and s.split("=", 1)[1].strip():
            return True
    return False


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _live(tmp_path):
    port = _free_port()
    app = create_app(db_path=tmp_path / "j.sqlite3", token=TOKEN)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    return server, th, port


def test_join_fleet_check_prints_pass_against_a_live_dispatcher(tmp_path):
    server, th, port = _live(tmp_path)
    try:
        env = _minimal_env(FLEET_URL=f"http://127.0.0.1:{port}", FLEET_TOKEN=TOKEN)
        out = subprocess.run([sys.executable, str(ROOT / "scripts" / "join_fleet_check.py")],
                             capture_output=True, text=True, env=env, timeout=60)
        assert out.returncode == 0, out.stdout + out.stderr
        assert out.stdout.strip().splitlines()[-1] == "PASS"
        for label in ("dispatcher reachable", "token accepted", "runner registered", "dry-run task round trip"):
            assert label in out.stdout
        assert TOKEN not in out.stdout and TOKEN not in out.stderr
    finally:
        server.should_exit = True
        th.join(timeout=5)


def test_join_fleet_check_fails_cleanly_without_url():
    if _dotenv_sets_fleet_url():
        import pytest
        pytest.skip("this machine's .env sets FLEET_URL")
    env = _minimal_env(FLEET_TOKEN=TOKEN)
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "join_fleet_check.py")],
                         capture_output=True, text=True, env=env, timeout=60)
    assert out.returncode == 1 and out.stdout.strip().splitlines()[-1].startswith("FAIL:")


def test_real_demo_rehearsal_passes_against_fakes_only(tmp_path, monkeypatch, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("real_demo_rehearsal",
                                                  ROOT / "scripts" / "real_demo_rehearsal.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    demo = tmp_path / "real_demo"
    monkeypatch.setattr(mod, "OUT", demo)              # write inside tmp_path, not the repo's runs/
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "REAL-DEMO REHEARSAL PASS (fakes only; no real app was launched)" in out
    assert (demo / "clean.csv").exists() and (demo / "chart.txt").exists() and (demo / "report.md").exists()
