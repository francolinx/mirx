"""Round-4 audit tests: coach page clips/labels/token, deaths/validator, item coach, gsi port,
death_cards_build --planner, and platform-neutral command lines in scripts/linux."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from mirx.dota import bridge, deaths, gsi, gsi_sim, item_coach, validator
from mirx.ledger import Ledger

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _coach_page():
    sys.path.insert(0, str(ROOT / "scripts" / "linux"))
    try:
        import coach_page  # noqa: PLC0415
        return coach_page
    finally:
        sys.path.pop(0)


def _service(tmp_path, *, captain_label=None, coach_page=None):
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    kw = {"captain_label": captain_label} if captain_label is not None else {}
    strat = bridge.Strategist(router=None, ledger=led, min_interval_s=0.0, task_id="dota-bridge", **kw)
    store = gsi.StateStore()
    svc = coach_page.CoachService(None, led, store, strat, min_interval_s=0.0, every_n_posts=1)
    return svc, store, strat


# 1. coach_page serves death_<n>.webm|mp4 beside deaths.html or in its deaths/ folder.

def test_coach_page_serves_death_clips_next_to_deaths_html(tmp_path, monkeypatch):
    coach_page = _coach_page()
    monkeypatch.setattr(coach_page, "ROOT", tmp_path)
    match = tmp_path / "runs" / "dota" / "m1"
    (match / "deaths").mkdir(parents=True)
    (match / "deaths.html").write_text("<html>death cards</html>", encoding="utf-8")
    (match / "death_1.webm").write_bytes(b"webm-one")
    (match / "deaths" / "death_2.mp4").write_bytes(b"mp4-two")
    svc, store, strat = _service(tmp_path, coach_page=coach_page)
    client = TestClient(coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat))
    assert client.get("/deaths").status_code == 200
    r = client.get("/death_1.webm")
    assert r.status_code == 200 and r.content == b"webm-one"
    assert r.headers["content-type"].startswith("video/webm")
    r = client.get("/death_2.mp4")
    assert r.status_code == 200 and r.content == b"mp4-two"
    assert r.headers["content-type"].startswith("video/mp4")
    assert client.get("/death_3.webm").status_code == 404
    assert client.get("/death_secret.webm").status_code == 404
    assert client.get("/death_1.txt").status_code == 404


def test_coach_page_death_clip_404_when_no_match(tmp_path, monkeypatch):
    coach_page = _coach_page()
    monkeypatch.setattr(coach_page, "ROOT", tmp_path)
    svc, store, strat = _service(tmp_path, coach_page=coach_page)
    client = TestClient(coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat))
    assert client.get("/death_1.webm").status_code == 404


# 2. coach_page UI uses the configurable CAPTAIN_LABEL (default "Franco" unchanged).

def test_coach_page_uses_captain_label_env_with_franco_default(tmp_path, monkeypatch):
    coach_page = _coach_page()
    monkeypatch.delenv("CAPTAIN_LABEL", raising=False)
    assert coach_page.captain_label() == "Franco"
    monkeypatch.setenv("CAPTAIN_LABEL", "Alex")
    assert coach_page.captain_label() == "Alex"
    svc, store, strat = _service(tmp_path, captain_label="Alex", coach_page=coach_page)
    client = TestClient(coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat))
    html = client.get("/").text
    assert 'const CAPTAIN_LABEL = "Alex";' in html
    assert 'const CAPTAIN_LABEL = "Franco";' not in html
    r = client.post("/captain", json={"text": "group up"})
    assert r.status_code == 200 and r.json()["decider"] == "Alex"


# 3. deaths.py: purchase events are filtered by player_id like ability_used.

def test_deaths_purchase_events_only_for_own_player_id():
    samples = gsi_sim.morphling_mid_samples()
    samples[200]["events"].append({"type": "purchase", "player_id": 0, "item": "item_tango", "t": 200})
    samples[201]["events"].append({"type": "purchase", "player_id": 7, "item": "item_blink", "t": 201})
    samples[202]["events"].append({"type": "purchase", "item": "item_boots", "t": 202})  # no id: kept
    f = deaths.compute_deaths(samples)[0]["facts"][0]
    bought = {b["item"] for b in f["did"]["bought"]}
    assert "item_tango" in bought and "item_boots" in bought
    assert "item_blink" not in bought


# 4. validator.py: signed numbers are part of the number.

def test_validator_requires_exact_signed_numbers():
    ok, _ = validator.validate_text("You lost -500 gold.", set(), {-500.0})
    assert ok
    ok, bad = validator.validate_text("You lost 500 gold.", set(), {-500.0})
    assert not ok and "500" in bad
    ok, _ = validator.validate_text("Gold is 500.", set(), {500.0})
    assert ok
    ok, _ = validator.validate_text("Gold is +500.", set(), {500.0})   # +500 is 500
    assert ok
    ok, bad = validator.validate_text("You lost -500 gold.", set(), {500.0})
    assert not ok and "-500" in bad
    ok, bad = validator.validate_text("You have +500 gold.", set(), {-500.0})
    assert not ok and "+500" in bad
    ok, _ = validator.validate_text("35% health.", set(), {0.35})
    assert ok


# 5. item_coach: live_facts reuses the summary's build orders; samples fall back to package data.

def test_live_facts_reuses_summary_build_orders_without_rereading_matches(monkeypatch):
    summary = item_coach.sample_summary()
    assert summary["build_orders"]["early_0_10"] == item_coach.build_order("early_0_10")

    def boom():
        raise AssertionError("sampled_games should not be re-read when summary is passed")
    monkeypatch.setattr(item_coach, "sampled_games", boom)
    facts = item_coach.live_facts(500, 800, [], summary=summary)
    assert facts["next_item"] in facts["allowed_items"]
    assert item_coach.build_order("early_0_10", summary=summary) == summary["build_orders"]["early_0_10"]


def test_item_coach_samples_fallback_to_package_data(tmp_path, monkeypatch):
    pkg = tmp_path / "data"
    (pkg / "samples").mkdir(parents=True)
    (pkg / "samples" / "items.json").write_text(json.dumps({"blink": {"id": 1, "dname": "Blink Dagger", "cost": 2250}}),
                                                encoding="utf-8")
    (pkg / "samples" / "heroes.json").write_text(json.dumps([{"id": 10, "localized_name": "Morphling",
                                                               "name": "npc_dota_hero_morphling"}]),
                                                 encoding="utf-8")
    monkeypatch.setattr(item_coach, "SAMPLES", tmp_path / "missing")
    monkeypatch.setattr(item_coach, "DATA", pkg)
    assert item_coach.item_table()["blink"]["dname"] == "Blink Dagger"
    assert item_coach.hero_rows()[10]["localized_name"] == "Morphling"
    assert item_coach.hero_id_for("morphling") == 10


# 6. gsi default port matches the installer's GSI config and the coach page (8780).

def test_gsi_default_port_is_8780(monkeypatch):
    calls = {}
    fake_uvicorn = SimpleNamespace(run=lambda app, host, port, log_level: calls.update(host=host, port=port))
    monkeypatch.setitem(sys.modules, "uvicorn", fake_uvicorn)
    monkeypatch.setattr(sys, "argv", ["gsi.py"])
    gsi.main()
    assert calls == {"host": "127.0.0.1", "port": 8780}
    assert "8760" not in (gsi.__doc__ or "") and "8780" in (gsi.__doc__ or "")


# 7. death_cards_build: --planner wires render_planner_cards.

def test_death_cards_build_planner_flag_renders_planner_cards(tmp_path, monkeypatch):
    mod = _load(ROOT / "scripts" / "linux" / "death_cards_build.py", "r4_death_cards_build")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    assert mod.main(["--planner"]) == 0          # no planner json yet
    planner = tmp_path / "docs" / "fleet" / "planner"
    planner.mkdir(parents=True)
    (planner / "death_cards.json").write_text(json.dumps({
        "cards": [{"title": "Death 1", "what_happened": "W", "moment_lost": "M", "kept_alive": "K"}],
        "patterns": ["p"], "closing": ["c"]}), encoding="utf-8")
    ran = []
    monkeypatch.setattr(mod, "imageio_ffmpeg", SimpleNamespace(get_ffmpeg_exe=lambda: "ffmpeg"))
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: ran.append(a))
    n = mod.main(["--planner"])
    assert n == 3
    outdir = tmp_path / "runs" / "dota" / "review" / "cards_planner"
    assert sorted(p.name for p in outdir.glob("*.png")) == ["closing.png", "patterns.png", "planner_01.png"]
    assert ran and "ffmpeg" in ran[0][0]
    assert (tmp_path / "runs" / "dota" / "review" / "franco_deaths_planner.mp4").parent.is_dir()


# 8. scripts/linux docstrings: no Windows-only interpreter paths.

def test_scripts_linux_docstrings_have_no_windows_python_paths():
    files = sorted((ROOT / "scripts" / "linux").glob("*.py"))
    assert files
    for p in files:
        text = p.read_text(encoding="utf-8-sig")
        assert ".venv\\Scripts" not in text, p.name
        assert "Windows laptop" not in text, p.name


# 9. coach_page: optional MIRX_CAPTAIN_TOKEN on POST /captain.

def test_coach_page_captain_token_is_optional(tmp_path, monkeypatch):
    coach_page = _coach_page()
    monkeypatch.delenv("MIRX_CAPTAIN_TOKEN", raising=False)
    svc, store, strat = _service(tmp_path, coach_page=coach_page)
    client = TestClient(coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat))
    assert client.post("/captain", json={"text": "push mid"}).status_code == 200

    monkeypatch.setenv("MIRX_CAPTAIN_TOKEN", "cap-secret")
    assert client.post("/captain", json={"text": "defend"}).status_code == 403
    assert client.post("/captain", json={"text": "defend"},
                       headers={"X-Captain-Token": "wrong"}).status_code == 403
    r = client.post("/captain", json={"text": "defend"}, headers={"X-Captain-Token": "cap-secret"})
    assert r.status_code == 200 and r.json()["intent"] == "defend"
    r = client.post("/captain?token=cap-secret", json={"text": "group up"})
    assert r.status_code == 200 and r.json()["intent"] == "group"
    assert "MIRX_CAPTAIN_TOKEN" in (coach_page.__doc__ or "")
