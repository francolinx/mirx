"""Round-3 audit tests: the missing offline tests listed by the round-1 audit.

Fast and offline: no network, no real microphone, no desktop, no model calls.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


# ---------- mirx.results_doc CLI (`python -m mirx.results_doc`) ----------

def test_results_doc_runs_as_a_module():
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"}
    r = subprocess.run([sys.executable, "-m", "mirx.results_doc"], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "ok"


# ---------- mirx.meeting.post_draft ----------

def test_post_draft_posts_a_commitment_to_the_approval_queue():
    from mirx import meeting

    class FakeClient:
        def __init__(self, reply):
            self.reply = reply
            self.calls = []

        def _call(self, method, path, body):
            self.calls.append((method, path, body))
            return self.reply

    c = meeting.Commitment(quote="I'll send the price comparison after this call.",
                           speaker="Maya", task="Send the price comparison", line_index=0)
    client = FakeClient({"approval_id": 42})
    assert meeting.post_draft(client, c) == 42
    assert client.calls == [("POST", "/api/drafts", {
        "intent": "Send the price comparison", "speaker": "Maya",
        "quote": "I'll send the price comparison after this call.", "source": "meeting"})]
    client2 = FakeClient({"approval_id": 7})
    assert meeting.post_draft(client2, c, source="call") == 7
    assert client2.calls[0][2]["source"] == "call"


# ---------- mirx.voice_local MIRX_STT_MODEL / MIRX_STT_BASE_URL switches ----------

def test_stt_backend_defaults_to_local_and_reads_env(monkeypatch):
    from mirx import voice_local as vl
    monkeypatch.delenv("MIRX_STT", raising=False)
    assert vl.stt_backend() == "local"
    monkeypatch.setenv("MIRX_STT", " Fireworks ")
    assert vl.stt_backend() == "fireworks"


def test_load_local_uses_mirx_stt_model_and_caches_by_name(monkeypatch):
    from mirx import voice_local as vl
    loaded = []

    class FakeWhisperModel:
        def __init__(self, name, device=None, compute_type=None, cpu_threads=None):
            loaded.append(name)
            self.name = name

    fake = types.ModuleType("faster_whisper")
    fake.WhisperModel = FakeWhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake)
    monkeypatch.setattr(vl, "_local", {"model": None, "name": None})
    monkeypatch.setenv("MIRX_STT_MODEL", "small.en")
    m = vl.load_local()
    assert m.name == "small.en" and vl._local["name"] == "small.en"
    assert vl.load_local() is m and loaded == ["small.en"]          # cached for the same name
    assert vl.load_local("tiny.en").name == "tiny.en"                # explicit name wins over env
    assert loaded == ["small.en", "tiny.en"]
    monkeypatch.setenv("MIRX_STT_MODEL", "medium.en")
    assert vl.load_local().name == "medium.en"                       # env change reloads
    assert loaded == ["small.en", "tiny.en", "medium.en"]


class _FakeOpenAI:
    instances: list = []

    def __init__(self, base_url, api_key, timeout=None, max_retries=None):
        self.base_url, self.api_key = base_url, api_key
        self.created = []
        outer = self

        class _Transcriptions:
            def create(self, **kw):
                outer.created.append(kw)
                return SimpleNamespace(text="  hello world  ")

        self.audio = SimpleNamespace(transcriptions=_Transcriptions())
        _FakeOpenAI.instances.append(self)


@pytest.mark.parametrize("model_env,base_env,expected_model,expected_base", [
    (None, None, None, None),                                   # defaults: STT_MODEL and STT_BASE
    ("whisper-v4-turbo", "http://stt.test:1234/", "whisper-v4-turbo", "http://stt.test:1234/v1"),
])
def test_transcribe_fireworks_uses_mirx_stt_model_and_base_url(monkeypatch, model_env, base_env,
                                                               expected_model, expected_base):
    from mirx import voice_local as vl
    _FakeOpenAI.instances.clear()
    fake = types.ModuleType("openai")
    fake.OpenAI = _FakeOpenAI
    monkeypatch.setitem(sys.modules, "openai", fake)
    monkeypatch.setattr(vl, "_client", None)
    monkeypatch.setattr(vl, "_early_offer", {"key": None, "job": None})
    monkeypatch.setenv("MIRX_STT", "fireworks")
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    for var, value in (("MIRX_STT_MODEL", model_env), ("MIRX_STT_BASE_URL", base_env)):
        if value is None:
            monkeypatch.delenv(var, raising=False)
        else:
            monkeypatch.setenv(var, value)
    pcm = b"\x00\x00" * 16000                                       # 1 s at 16 kHz
    out = vl.transcribe(pcm)
    assert len(_FakeOpenAI.instances) == 1
    client = _FakeOpenAI.instances[0]
    assert client.api_key == "test-key-not-real"
    assert client.base_url == (expected_base or vl.STT_BASE + "/v1")
    model = expected_model or vl.STT_MODEL
    assert client.created[0]["model"] == model
    assert out["text"] == "hello world" and out["model"] == f"{model} (Fireworks)"
    assert out["seconds"] == 1.0


def test_transcribe_fireworks_without_a_key_names_the_variable(monkeypatch):
    from mirx import voice_local as vl
    monkeypatch.setenv("MIRX_STT", "fireworks")
    monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
    monkeypatch.setattr(vl, "_early_offer", {"key": None, "job": None})
    with pytest.raises(RuntimeError, match="FIREWORKS_API_KEY"):
        vl.transcribe(b"\x00\x00" * 160)


# ---------- mirx.agents.linux_keys / scripts/linux/voice_keys.py --config ----------

def test_load_word_lists_errors_name_the_config_path_used(tmp_path):
    from mirx.agents import linux_keys as lk
    missing = tmp_path / "nope.toml"
    with pytest.raises(FileNotFoundError) as exc:
        lk.load_word_lists(missing)
    assert str(missing) in str(exc.value)
    bad = tmp_path / "bad.toml"
    bad.write_text("[other]\nup = 'up'\n", encoding="utf-8")
    with pytest.raises(ValueError) as exc2:
        lk.load_word_lists(bad)
    assert str(bad) in str(exc2.value) and "no [apps.<name>] tables" in str(exc2.value)


def test_voice_keys_script_reports_a_bad_config_path(tmp_path):
    script = ROOT / "scripts" / "linux" / "voice_keys.py"
    missing = tmp_path / "custom.toml"
    r = subprocess.run([sys.executable, str(script), "--config", str(missing)],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and str(missing) in r.stdout
    bad = tmp_path / "bad.toml"
    bad.write_text("[other]\nup = 'up'\n", encoding="utf-8")
    r2 = subprocess.run([sys.executable, str(script), "--config", str(bad)],
                        capture_output=True, text=True, timeout=30)
    assert r2.returncode == 1 and str(bad) in r2.stdout


# ---------- mirx.policy Policy default vs shipped config ----------

def test_policy_default_and_shipped_confirm_verbs_are_documented_and_enforced():
    from mirx.commands import parse
    from mirx.policy import Policy
    default = Policy()
    assert default.confirm_verbs == ["send", "delete", "pay"]
    shipped = Policy.load()
    assert shipped.confirm_verbs == ["send", "delete"]
    # shipped policy: send/delete pause for approval; pay is blocked outright as a forbidden verb
    assert shipped.check(parse("send #1")).decision == "confirm"
    assert shipped.check(parse("delete #1")).decision == "confirm"
    assert shipped.check(parse("pay #1")).decision == "block"
    # bare dataclass default has no forbidden verbs, so pay pauses for approval instead
    assert default.check(parse("pay #1")).decision == "confirm"


# ---------- mic_clock.html COMMANDS stays in sync with mirx.mic_clock.FIXED_COMMANDS ----------

def test_mic_clock_page_commands_match_fixed_commands():
    from mirx.mic_clock import FIXED_COMMANDS
    html = (ROOT / "src" / "mirx" / "cockpit" / "mic_clock.html").read_text(encoding="utf-8")
    m = re.search(r"const COMMANDS\s*=\s*(\[[^\]]*\])", html)
    assert m, "mic_clock.html has no `const COMMANDS = [...]`"
    assert json.loads(m.group(1)) == FIXED_COMMANDS


# ---------- mirx.server.practice shared header/nav ----------

def test_practice_shared_header_links_every_app_on_every_page():
    from fastapi.testclient import TestClient
    from mirx.server.practice import create_app
    client = TestClient(create_app())
    apps = ("mail", "sheet", "files", "crm", "calendar", "tasks", "injection", "phone")
    for name in ("mail", "sheet", "files", "crm", "calendar", "tasks", "injection"):
        r = client.get(f"/{name}")
        assert r.status_code == 200, name
        assert "<header>" in r.text and "</header>" in r.text, name
        header = r.text.split("<header>", 1)[1].split("</header>", 1)[0]
        assert "Practice Office" in header, name
        for app in apps:
            assert f'href="/{app}"' in header, f"{name} header missing /{app}"
        assert f"<title>{name.title()} - Practice Office</title>" in r.text
        assert f"<h1>{name.title()}</h1>" in r.text
    # the index page also links every app
    index = client.get("/").text
    for app in apps:
        assert f'href="/{app}"' in index


# ---------- mirx.dota.hands Adaptive Strike mana cost (portable, not Linux-only) ----------

def test_hands_adaptive_strike_mana_cost_matches_ability_docs():
    from mirx.dota import hands as H
    bind = {"ability_keys": {"morphling_waveform": "q", "morphling_adaptive_strike_agi": "w",
                             "morphling_morph": "d", "morphling_morph_agi": "d",
                             "morphling_morph_str": "f", "morphling_replicate": "r"},
            "ctrl_key": "ctrl", "learn_ability": None}
    rows = [{"team": "dire", "hero": "npc_dota_hero_nevermore", "visible": True, "alive": True,
             "x": 400, "y": 0, "health": 350, "max_health": 700, "level": 5}]
    feed = {"clock": 300, "hero": {"x": 0, "y": 0, "health": 900, "max_health": 1000, "attack_range": 500,
                                   "attack_damage": 60, "attack_point": 0.3, "seconds_per_attack": 1.5,
                                   "projectile_speed": 1150}, "creeps": []}
    # docs/DOTA_MORPH_ABILITIES.md: Waveform mc 115, Adaptive Strike mc 40/50/60/70
    for ad_lvl, ad_cost in {1: 40, 2: 50, 3: 60, 4: 70}.items():
        abilities = {"a": {"name": "morphling_waveform", "level": 2},
                     "b": {"name": "morphling_adaptive_strike_agi", "level": ad_lvl},
                     "c": {"name": "morphling_morph_agi", "level": 1},
                     "d": {"name": "morphling_morph_str", "level": 1}}
        need = 115 + ad_cost

        def kills_at(mana):
            h = H.Hands(mode=H.MODE_FULL, bindings=bind, skill_order=[])
            post = {"hero": {"alive": True, "level": 5, "health": 900, "max_health": 1000,
                             "xpos": 0, "ypos": 0, "mana": mana},
                    "player": {"gold": 0}, "items": {}, "abilities": abilities,
                    "map": {"clock_time": 300}}
            acts = h.step(post, feed, rows=rows, towers=[])
            return any(a.get("kind") == "kill" for a in acts)

        assert not kills_at(need - 1), f"adaptive level {ad_lvl}: kill at {need - 1} mana"
        assert kills_at(need), f"adaptive level {ad_lvl}: no kill at {need} mana"
