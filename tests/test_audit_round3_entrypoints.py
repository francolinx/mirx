"""Open-source readiness audit, round 3: missing tests for public entry points that are cheap to
test offline on Linux (scripts, `python -m` CLIs, MIRX_* switches, config loaders, server routes).

No desktop, no browser, no network, no real keys, and no writes inside the repository.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import wave
from array import array
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from mirx import blackbox as B
from mirx import commands, grammar, replay, results_doc, voice_local as vl
from mirx.overlay import Overlay
from mirx.story import MAX_CARDS, SheetError, load_sheet, parse_sheet, write_sheet

ROOT = Path(__file__).resolve().parents[1]


def _load_script(rel: str, name: str):
    """Load a script by path without leaving its sys.path changes behind for other tests."""
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location(name, ROOT / rel)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path[:] = saved


# =====================================================================================
# scripts/first_run.py: the README's first command (main / --check paths)
# =====================================================================================

def _first_run(monkeypatch, *, key_set: bool, all_installed: bool = True):
    fr = _load_script("scripts/first_run.py", "r3_first_run")
    monkeypatch.setattr(fr, "prepare_env", lambda *a, **k: {
        "env_made": False, "token_made": False, "key_set": key_set})
    parts = [("model calls", "llm", True, True), ("tests", "dev", True, True)]
    if not all_installed:
        parts.append(("browser agent", "browser", False, True))
    monkeypatch.setattr(fr, "installed", lambda: parts)
    monkeypatch.setattr(fr, "chromium_installed", lambda *a, **k: True)
    return fr


def test_first_run_without_a_key_says_not_ready(monkeypatch, capsys):
    fr = _first_run(monkeypatch, key_set=False)
    monkeypatch.setattr(sys, "argv", ["first_run.py"])
    # without --check the script only reports: it exits 0 and still says NOT READY YET
    assert fr.main() == 0
    out = capsys.readouterr().out
    assert "TODO  FIREWORKS_API_KEY is empty" in out
    assert "NOT READY YET" in out
    assert "READY\n" not in out


def test_first_run_with_key_and_all_parts_is_ready_and_exits_0(monkeypatch, capsys):
    fr = _first_run(monkeypatch, key_set=True)
    monkeypatch.setattr(sys, "argv", ["first_run.py"])
    assert fr.main() == 0
    out = capsys.readouterr().out
    assert "PASS  FIREWORKS_API_KEY is set" in out
    assert "READY" in out and "NOT READY" not in out


def test_first_run_missing_part_prints_the_pip_line_and_is_not_ready(monkeypatch, capsys):
    fr = _first_run(monkeypatch, key_set=True, all_installed=False)
    monkeypatch.setattr(sys, "argv", ["first_run.py"])
    assert fr.main() == 0
    out = capsys.readouterr().out
    assert "TODO  browser agent  (extra: browser)" in out
    assert 'pip install -e ".[browser]"' in out
    assert "NOT READY YET" in out


def test_first_run_check_without_a_key_skips_the_nexus_call(monkeypatch, capsys):
    fr = _first_run(monkeypatch, key_set=False)
    monkeypatch.setattr(sys, "argv", ["first_run.py", "--check"])
    assert fr.main() == 1
    out = capsys.readouterr().out
    assert "SKIP  the Nexus call: no key yet" in out


def test_first_run_check_without_the_llm_extra_skips_the_nexus_call(monkeypatch, capsys):
    fr = _first_run(monkeypatch, key_set=True)
    monkeypatch.setattr(fr, "importlib", SimpleNamespace(
        util=SimpleNamespace(find_spec=lambda name: None if name == "openai" else object())))
    monkeypatch.setattr(sys, "argv", ["first_run.py", "--check"])
    assert fr.main() == 1
    assert "SKIP  the Nexus call: the llm extra is not installed" in capsys.readouterr().out


def test_first_run_check_reports_the_served_model(monkeypatch, capsys):
    fr = _first_run(monkeypatch, key_set=True)
    monkeypatch.setattr(fr, "importlib", SimpleNamespace(
        util=SimpleNamespace(find_spec=lambda name: object())))
    import mirx.env as env_mod
    import mirx.ledger as ledger_mod
    import mirx.router as router_mod
    monkeypatch.setattr(env_mod, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(ledger_mod, "Ledger", lambda *a, **k: object())

    class FakeRouter:
        def __init__(self, *a, **k):
            pass

        def call(self, *a, **k):
            return SimpleNamespace(latency_ms=42, served_model="some-model")

    monkeypatch.setattr(router_mod, "Router", FakeRouter)
    monkeypatch.setattr(sys, "argv", ["first_run.py", "--check"])
    assert fr.main() == 0
    out = capsys.readouterr().out
    assert "PASS  Nexus auto answered in 42 ms; served by some-model" in out


def test_first_run_check_401_tells_a_stranger_what_to_check(monkeypatch, capsys):
    fr = _first_run(monkeypatch, key_set=True)
    monkeypatch.setattr(fr, "importlib", SimpleNamespace(
        util=SimpleNamespace(find_spec=lambda name: object())))
    import mirx.env as env_mod
    import mirx.ledger as ledger_mod
    import mirx.router as router_mod
    monkeypatch.setattr(env_mod, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(ledger_mod, "Ledger", lambda *a, **k: object())

    class BadRouter:
        def __init__(self, *a, **k):
            raise RuntimeError("HTTP Error 401: Unauthorized")

    monkeypatch.setattr(router_mod, "Router", BadRouter)
    monkeypatch.setattr(sys, "argv", ["first_run.py", "--check"])
    assert fr.main() == 1
    out = capsys.readouterr().out
    assert "FAIL  the Nexus call" in out
    assert "Fireworks key" in out


# =====================================================================================
# scripts/secret_scan.py
# =====================================================================================

def _secret_scan(tmp_path, monkeypatch, env_text: str):
    mod = _load_script("scripts/secret_scan.py", "r3_secret_scan")
    env = tmp_path / ".env"
    env.write_text(env_text, encoding="utf-8")
    monkeypatch.setattr(mod, "ENV", env)
    return mod


def test_secret_scan_reads_only_long_secret_values_from_env(tmp_path, monkeypatch):
    mod = _secret_scan(tmp_path, monkeypatch,
                       "# comment KEY=ignoredvalue12345\n"
                       "FIREWORKS_API_KEY=short\n"
                       'MY_TOKEN="quotedvalue123456"\n'
                       "DB_PASSWORD=plainpassword99\n"
                       "OTHER_LONG=notasecretvalue99\n")
    secrets = mod.env_secrets()
    assert set(secrets) == {"MY_TOKEN", "DB_PASSWORD"}
    assert secrets["MY_TOKEN"] == "quotedvalue123456"


def test_secret_scan_exact_never_prints_the_value_and_deduplicates(tmp_path, monkeypatch, capsys):
    secret = "s3cr3t-value-123456"
    mod = _secret_scan(tmp_path, monkeypatch, f"FLEET_TOKEN={secret}\n")
    raw = (
        "commit 1111111111111111111111111111111111111111\n"
        "diff --git a/a.txt b/a.txt\n"
        f"+FLEET_TOKEN={secret}\n"
        f"+again {secret}\n"
        "commit 2222222222222222222222222222222222222222\n"
        "diff --git a/b.txt b/b.txt\n"
        f"+FLEET_TOKEN={secret}\n"
    ).encode()
    hits = mod.scan_exact(raw, mod.env_secrets())
    out = capsys.readouterr().out
    assert hits == 2                                   # one per (commit, path, name)
    assert "REAL SECRET FLEET_TOKEN in commit 111111111111 path a.txt" in out
    assert secret not in out


def test_secret_scan_patterns_separate_random_from_placeholder(tmp_path, monkeypatch, capsys):
    mod = _secret_scan(tmp_path, monkeypatch, "")
    raw = (
        "commit aaaaaaaaaaaa\n"
        "diff --git a/x.py b/x.py\n"
        "+FLEET_TOKEN=abc123def456ghi789jkl\n"
        "+X-Fleet-Token: short\n"
        "-FLEET_TOKEN=removedline1234567890\n"
    ).encode()
    random_hits, placeholder_hits = mod.scan_patterns(raw)
    out = capsys.readouterr().out
    assert random_hits >= 1 and placeholder_hits >= 1
    assert "RANDOM-LOOKING" in out and "placeholder" in out
    assert "removedline1234567890" not in out           # removed lines are not scanned
    assert "abc123def456ghi789jkl" not in out           # never the value, only its length


def test_secret_scan_main_exit_codes(tmp_path, monkeypatch):
    mod = _secret_scan(tmp_path, monkeypatch, "FLEET_TOKEN=abc123def456ghi789jkl\n")
    placeholder_only = (
        "commit cccccccccccc\n"
        "diff --git a/y.py b/y.py\n"
        "+FLEET_TOKEN=change-me\n"
    ).encode()
    monkeypatch.setattr(mod, "history", lambda: placeholder_only)
    assert mod.main(["--patterns"]) == 0
    assert mod.main([]) == 0                           # no exact value from .env in that history
    with_secret = placeholder_only + b"+FLEET_TOKEN=abc123def456ghi789jkl\n"
    monkeypatch.setattr(mod, "history", lambda: with_secret)
    assert mod.main(["--patterns"]) == 1
    assert mod.main([]) == 1                           # the exact value from .env is in history


# =====================================================================================
# scripts/check_voice_early.py
# =====================================================================================

def _wav(path: Path, samples: list[int], rate: int = 16000, channels: int = 1) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array("h", samples).tobytes())


def test_check_voice_early_rejects_wrong_wav_format_and_silence(tmp_path):
    mod = _load_script("scripts/check_voice_early.py", "r3_voice_early")
    stereo = tmp_path / "stereo.wav"
    _wav(stereo, [0, 0, 1000, 1000], channels=2)
    with pytest.raises(SystemExit, match="16 kHz, mono, 16 bit"):
        mod.blocks_of(str(stereo))
    silent = tmp_path / "silent.wav"
    _wav(silent, [0] * 2000)
    with pytest.raises(SystemExit, match="no speech in the file"):
        mod.blocks_of(str(silent))


def test_check_voice_early_splits_a_speech_wav_into_fixed_blocks(tmp_path):
    mod = _load_script("scripts/check_voice_early.py", "r3_voice_early_2")
    path = tmp_path / "speech.wav"
    _wav(path, [0] * 800 + [3000] * 800 + [0] * 800)
    blocks, n_speech = mod.blocks_of(str(path))
    assert blocks and n_speech >= 1
    assert {len(b) for b in blocks} == {vl.BLOCK * 2}
    assert all(isinstance(b, bytes) for b in blocks)


# =====================================================================================
# scripts/story_plan.py and scripts/side_by_side.py (pure helpers)
# =====================================================================================

def test_story_plan_parse_cards_cleans_ids_titles_and_caps_at_ten():
    mod = _load_script("scripts/story_plan.py", "r3_story_plan")
    cards = [{"id": "Card One!", "title": "  A   very long title that goes past forty characters easily  ",
              "draw": "x" * 250}] + [{"id": f"c{i}", "title": f"T{i}", "draw": ""} for i in range(12)]
    text = "```json\n" + json.dumps({"cards": cards}) + "\n```"
    out = mod.parse_cards(text)
    assert len(out) == 10
    assert out[0]["id"] == "card-one"
    assert len(out[0]["title"]) == 40 and "  " not in out[0]["title"]
    assert len(out[0]["draw"]) == 200
    # a card without a title is dropped; an empty reply yields nothing
    assert mod.parse_cards('{"cards": [{"id": "a", "title": "  "}, {"id": "b", "title": "B"}]}') == [
        {"id": "b", "title": "B", "draw": ""}]
    assert mod.parse_cards('{"cards": []}') == []


def test_side_by_side_graph_and_escaping():
    mod = _load_script("scripts/side_by_side.py", "r3_side_by_side")
    assert mod._esc("50% a:b'c\\d") == "50\\% a\\:b\u2019c\\\\d"
    graph = mod.graph(["Mirx", "Sky:100%"], [3.5, 0.0], [10.0, 14.0], [90, 0], 720, 4.0, None)
    assert "trim=start=3.500" in graph and "trim=start=0.000" in graph
    assert "tpad=stop_mode=clone:stop_duration=4.000" in graph     # shorter clip holds its last frame
    assert "text='Mirx'" in graph and "text='Sky\\:100\\%'" in graph
    assert "finished 1\\:30" in graph
    assert "setpts=PTS/4.0000" in graph
    assert "hstack=inputs=2" in graph
    assert mod.find_font() is None or Path(mod.find_font()).exists()


# =====================================================================================
# scripts/mirx_voice.py: read_wav errors and the MIRX_AUTOMUTE default
# =====================================================================================

def test_mirx_voice_read_wav_checks_the_format(tmp_path):
    mod = _load_script("scripts/mirx_voice.py", "r3_mirx_voice")
    bad = tmp_path / "bad.wav"
    _wav(bad, [1, 2, 3, 4], rate=8000)
    with pytest.raises(SystemExit, match="16 kHz, mono, 16-bit"):
        mod.read_wav(str(bad))
    good = tmp_path / "good.wav"
    _wav(good, [1, 2, 3, 4], rate=16000)
    assert len(mod.read_wav(str(good))) == 8


@pytest.mark.parametrize("env_value, argv, want", [
    (None, ["mirx_voice.py", "--say", "hi"], 3),
    ("0", ["mirx_voice.py", "--say", "hi"], 0),
    ("", ["mirx_voice.py", "--say", "hi"], 3),
    ("5", ["mirx_voice.py", "--say", "hi", "--automute", "2"], 2),
])
def test_mirx_voice_automute_default_reads_the_env_switch(monkeypatch, env_value, argv, want):
    mod = _load_script("scripts/mirx_voice.py", "r3_mirx_voice_main")
    if env_value is None:
        monkeypatch.delenv("MIRX_AUTOMUTE", raising=False)
    else:
        monkeypatch.setenv("MIRX_AUTOMUTE", env_value)
    monkeypatch.setattr(mod, "load_dotenv", lambda *a, **k: None)
    seen = {}

    class StubBar:
        def __init__(self, listen, hear_only=False, idle_minutes=10.0, automute=3):
            seen["automute"] = automute
            seen["listen"] = listen
            self.results = [{"ok": True}]
            self.ov = SimpleNamespace(set_muted=lambda *_: None)

        def handle(self, *a, **k):
            pass

        def wait_idle(self, *a, **k):
            pass

        def close(self, **k):
            pass

    monkeypatch.setattr(mod, "VoiceBar", StubBar)
    monkeypatch.setattr(sys, "argv", argv)
    assert mod.main() == 0
    assert seen["automute"] == want


# =====================================================================================
# MIRX_* environment switches
# =====================================================================================

def test_voice_local_pick_device_reads_mirx_mic(monkeypatch):
    monkeypatch.setattr(vl, "input_devices", lambda: ["Microphone (USB)", "Built-in Mic"])
    monkeypatch.delenv("MIRX_MIC", raising=False)
    assert vl.pick_device() is None
    monkeypatch.setenv("MIRX_MIC", "1")
    assert vl.pick_device() == 1
    monkeypatch.setenv("MIRX_MIC", "usb")
    assert vl.pick_device() == 0
    monkeypatch.setenv("MIRX_MIC", "BUILT-IN")
    assert vl.pick_device() == 1
    monkeypatch.setenv("MIRX_MIC", "no-such-device")
    assert vl.pick_device() is None


def test_hosted_stt_uses_mirx_stt_base_url_and_model(monkeypatch):
    seen = {}

    class FakeTranscriptions:
        def create(self, **kw):
            seen["create"] = kw
            return SimpleNamespace(text=" hello world ")

    class FakeOpenAI:
        def __init__(self, **kw):
            seen["init"] = kw
            self.audio = SimpleNamespace(transcriptions=FakeTranscriptions())

    monkeypatch.setenv("MIRX_STT", "fireworks")
    monkeypatch.setenv("MIRX_STT_EARLY", "0")
    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setenv("MIRX_STT_BASE_URL", "https://example.invalid/stt/")
    monkeypatch.setenv("MIRX_STT_MODEL", "whisper-x")
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI))
    monkeypatch.setattr(vl, "_client", None)
    monkeypatch.setattr(vl, "_early_offer", {"key": None, "job": None})
    out = vl.transcribe(b"\x00\x00")
    assert seen["init"]["base_url"] == "https://example.invalid/stt/v1"
    assert seen["create"]["model"] == "whisper-x"
    assert out["text"] == "hello world"
    assert out["model"] == "whisper-x (Fireworks)"


def test_overlay_does_not_spawn_when_mirx_overlay_is_zero_or_off_windows(monkeypatch):
    def no_spawn(*a, **k):
        raise AssertionError("overlay must not spawn a process")

    monkeypatch.setattr("mirx.overlay.subprocess.Popen", no_spawn)
    monkeypatch.setenv("MIRX_OVERLAY", "0")
    monkeypatch.setattr(sys, "platform", "win32")
    o = Overlay(enabled=True)
    assert o.proc is None and o.alive is False
    o.close()
    monkeypatch.delenv("MIRX_OVERLAY", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    o2 = Overlay(enabled=True)
    assert o2.proc is None and o2.alive is False
    o2.close()


def test_grammar_story_draw_again_and_click_bounds(monkeypatch):
    assert grammar.story_request("next card") == ("next", None)
    assert grammar.story_request("clear card.") == ("clear", None)
    assert grammar.story_request("card Intro-1") == ("card", "intro-1")
    assert grammar.story_request("keep card Intro") == ("keep", "intro")
    assert grammar.story_request("draw a card") is None
    assert grammar.draw_request('draw "a red boat"') == "a red boat"
    assert grammar.draw_request("Please draw a dog.") == "a dog"
    assert grammar.draw_request("draw") is None
    last = ["click #1"]
    again = grammar.instant("again", last=last)
    assert again == ["click #1"] and again is not last
    assert grammar.instant("again", last=None) is None
    assert grammar.instant("click 1001, 10") is None
    assert grammar.instant("click 1000, 0") == ["click 1000,0"]
    assert grammar.instant("open the file") is None
    assert grammar.instant("open Notepad") == ['open "Notepad"']
    assert grammar.normalise("  Please   SCROLL   down.  ") == "scroll down"


# =====================================================================================
# src/mirx top-level: commands, replay, blackbox.verify, results_doc
# =====================================================================================

@pytest.mark.parametrize("line, message", [
    ("", "empty command"),
    ("bogus 1", "unknown verb"),
    ("type #5", "type needs a target and quoted text"),
    ('type #5 "unclosed', "cannot parse"),
    ("goto", "goto needs one quoted URL"),
    ("open a b c", "open needs an app name"),
    ("drag #3", "drag needs a start and an end"),
    ("fill", "fill needs exactly one argument"),
    ("size 1 2", "size needs exactly one argument"),
    ("path 1,2 3,4", "path needs 3 to 12 points"),
    ("hold ctrl 0", "hold needs a key and milliseconds"),
    ("hold ctrl 10001", "hold needs a key and milliseconds"),
    ("wait until nope", "wait needs seconds"),
    ("click", "click needs exactly one argument"),
])
def test_commands_parse_rejects_bad_lines_with_actionable_messages(line, message):
    with pytest.raises(commands.ParseError, match=message):
        commands.parse(line)


def test_commands_parse_accepts_every_verb_and_reports_elements():
    examples = {
        "click": "click #12",
        "type": 'type #5 "hello world"',
        "press": "press cmd+s",
        "open": 'open "TextEdit" "/tmp/runs/note.txt"',
        "goto": 'goto "https://example.com"',
        "scroll": "scroll down",
        "drag": "drag #3 #9",
        "hold": "hold ctrl 800",
        "send": "send #7",
        "delete": "delete #3",
        "pay": "pay #9",
        "wait": 'wait until text "Saved"',
        "done": 'done "all done"',
        "path": "path 1,2 3,4 5,6",
        "fill": "fill 10,20",
        "size": "size 2",
    }
    assert set(examples) == set(commands.VERBS)
    for verb, line in examples.items():
        cmd = commands.parse(line)
        assert cmd.verb == verb and cmd.raw == line
    c = commands.parse("click #12")
    assert c.target == "#12" and c.element == 12
    assert commands.parse("click 10,20").element is None
    o = commands.parse('open "TextEdit" "/tmp/runs/note.txt"')
    assert o.target == "TextEdit" and o.text == "/tmp/runs/note.txt"
    assert commands.parse("wait until settled").target == "until settled"
    assert commands.parse("wait 2").target == "2"
    assert commands.parse('wait until text "Saved"').text == "Saved"


def test_replay_key_for_and_skill_store_roundtrip(tmp_path):
    assert replay.key_for("Please open the Mail app!", app="Mail") == "mail::open mail app"
    assert replay.key_for("  Draw  a cat ") == "*::draw cat"
    path = tmp_path / "skills.json"
    store = replay.SkillStore(path)
    assert store.get("open mail", app="Mail") is None
    lines = ["click #1", 'done "ok"']
    store.save("open mail", lines, app="Mail", expect={"#1": "Button: Mail"},
               steps=[{"line": "click #1", "ref": "#1", "label": "Button: Mail"}])
    got = store.get("open mail", app="Mail")
    assert got == lines
    got.append("mutated")
    assert store.get("open mail", app="Mail") == lines          # caller's copy, not the store's list
    assert store.expectations("open mail", app="Mail") == {"#1": "Button: Mail"}
    assert store.steps_of("open mail", app="Mail")[0]["label"] == "Button: Mail"
    store.mark_run("open mail", app="Mail")
    assert json.loads(path.read_text(encoding="utf-8"))["mail::open mail"]["runs"] == 1
    assert replay.SkillStore(path).get("open mail", app="Mail") == lines
    store.forget("open mail", app="Mail")
    assert store.get("open mail", app="Mail") is None
    assert json.loads(path.read_text(encoding="utf-8")) == {}


def test_blackbox_verify_explains_missing_tampered_and_unreadable_traces(tmp_path):
    ok, msg = B.verify(tmp_path)
    assert not ok and "no trace at" in msg
    trace = tmp_path / "trace.jsonl"
    trace.write_text('{"seq": 1, "prev": "", "hash": "wrong", "action": "x"}\n', encoding="utf-8")
    ok, msg = B.verify(tmp_path)
    assert not ok and "hash does not match" in msg
    trace.write_text('{"seq": 1, "prev": "nope", "hash": "", "action": "x"}\n', encoding="utf-8")
    ok, msg = B.verify(tmp_path)
    assert not ok and "prev does not match" in msg
    trace.write_text("{not json\n", encoding="utf-8")
    ok, msg = B.verify(tmp_path)
    assert not ok and "unreadable trace" in msg


def test_results_doc_replaces_one_section_and_keeps_the_others(tmp_path):
    doc = tmp_path / "RESULTS.md"
    results_doc.write_section(doc, "A", "one")
    results_doc.write_section(doc, "B", "two")
    results_doc.write_section(doc, "A", "uno")
    text = doc.read_text(encoding="utf-8")
    assert text.startswith(results_doc.HEAD)
    assert "uno" in text and "two" in text and "one" not in text
    assert text.index("# A") < text.index("# B")
    proc = subprocess.run([sys.executable, "-m", "mirx.results_doc"], cwd=ROOT,
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0 and proc.stdout.strip() == "ok", proc.stderr


# =====================================================================================
# config loaders: story cue sheets, router prices
# =====================================================================================

def test_story_sheet_loader_errors_and_draft_roundtrip(tmp_path):
    with pytest.raises(SheetError, match="not valid TOML"):
        parse_sheet("[[card]\nid = ")
    with pytest.raises(SheetError, match="bad card id"):
        parse_sheet('[[card]]\nid = "Bad ID"\ntitle = "T"\n')
    with pytest.raises(SheetError, match="duplicate card id"):
        parse_sheet('[[card]]\nid = "a"\ntitle = "T"\n[[card]]\nid = "a"\ntitle = "U"\n')
    with pytest.raises(SheetError, match="title must be 1 to 40"):
        parse_sheet('[[card]]\nid = "a"\ntitle = "' + "x" * 41 + '"\n')
    with pytest.raises(SheetError, match=f"at most {MAX_CARDS} cards"):
        parse_sheet("".join(f'[[card]]\nid = "c{i}"\ntitle = "T"\n' for i in range(MAX_CARDS + 1)))
    path = tmp_path / "cards.toml"
    write_sheet(path, [{"id": "intro", "title": "MIRX", "draw": "a box"}], draft=True)
    assert path.read_text(encoding="utf-8").splitlines()[0].startswith("# DRAFT")
    assert load_sheet(path) == [{"id": "intro", "title": "MIRX", "draw": "a box"}]
    with pytest.raises(OSError):
        load_sheet(tmp_path / "missing.toml")


def test_router_price_loader_and_cached_cost_math(tmp_path):
    from mirx.router import cost_of, load_prices
    assert load_prices(tmp_path / "missing.toml") == {}
    prices = load_prices()
    assert prices, "config/prices.toml has no prices"
    for model, p in prices.items():
        assert p["input"] > 0 and p["output"] > 0, model
    table = {"m": {"input": 1.0, "output": 2.0, "cached_input": 0.5}}
    # 0.8M fresh * $1 + 0.2M cached * $0.5 + 0.5M output * $2 = 0.8 + 0.1 + 1.0
    assert cost_of(table, "m", 1_000_000, 500_000, cached=200_000) == 1.9
    assert cost_of(table, "unknown", 1000, 1000) is None


# =====================================================================================
# evals CLI and helpers
# =====================================================================================

def test_suite_cli_lists_heldout_tasks_only():
    from mirx.evals import suite
    proc = subprocess.run([sys.executable, "-m", "mirx.evals.suite", "--list", "--set", "heldout"],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    ids = [line.split("\t", 1)[0] for line in proc.stdout.splitlines() if line.strip()]
    want = [t.id for t in suite.tasks_for("heldout")]
    assert ids == want and ids
    assert not set(ids) & {t.id for t in suite.tasks_for("tuning")}


def test_suite_cli_rejects_an_unknown_set():
    proc = subprocess.run([sys.executable, "-m", "mirx.evals.suite", "--list", "--set", "bogus"],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2
    err = proc.stderr.lower()
    assert "invalid choice" in err and "tuning" in err and "heldout" in err


def test_suite_main_unknown_only_returns_2_with_the_id(monkeypatch, capsys):
    from mirx.evals import suite
    import mirx.env as env_mod
    import mirx.ledger as ledger_mod
    import mirx.router as router_mod
    monkeypatch.setattr(env_mod, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(ledger_mod, "Ledger", lambda *a, **k: object())
    monkeypatch.setattr(router_mod, "Router", lambda *a, **k: object())
    monkeypatch.setattr(sys, "argv", ["suite", "--only", "zzz", "--no-write"])
    assert suite.main() == 2
    err = capsys.readouterr().err
    assert "no tasks in the 'tuning' set match --only zzz" in err


def test_suite_task_cost_is_never_a_partial_sum():
    from mirx.evals import suite
    assert suite.task_cost([]) is None
    assert suite.task_cost([{"cost_usd": 0.5, "prompt_tokens": 10},
                            {"cost_usd": 0.25, "prompt_tokens": 5}]) == 0.75
    assert suite.task_cost([{"cost_usd": 0.5, "prompt_tokens": 10},
                            {"cost_usd": None, "prompt_tokens": 5}]) is None
    assert suite.task_cost([{"cost_usd": None, "prompt_tokens": 0}]) == 0.0


def _wp11_results() -> str:
    return (
        "# Results\n\n"
        "---\n\n# Task suite: tuning (WP11 pass 1: planner, fresh skills)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 40 | 100% | 3000 | 5.0 | 100 | $0.002000 |\n\n"
        "---\n\n# Task suite: tuning (WP11 pass 2: replay on)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 38 | 95% | 1000 | 1.0 | 10 | not measured |\n\n"
        "---\n\n# Other section\n\nkeep me\n"
    )


def test_cost_table_parse_pass_and_success_path(tmp_path, monkeypatch, capsys):
    from mirx.evals import cost_table
    doc = tmp_path / "RESULTS.md"
    doc.write_text(_wp11_results(), encoding="utf-8")
    monkeypatch.setattr(cost_table, "RESULTS", doc)
    p1 = cost_table.parse_pass("(WP11 pass 1: planner, fresh skills)")
    p2 = cost_table.parse_pass("(WP11 pass 2: replay on)")
    assert p1 == {"tasks": 40, "passed": 40, "success": 1.0, "tokens_per_task": 3000.0,
                  "median_wall_s": 5.0, "usd_per_success": 0.002}
    assert p2["usd_per_success"] is None and p2["success"] == 0.95
    assert cost_table.parse_pass("(no such pass)") is None

    assert cost_table.main() == 0
    out = capsys.readouterr().out
    text = doc.read_text(encoding="utf-8")
    assert "# WP12: cost comparison" in text and "# Other section" in text and "keep me" in text
    assert "# Task suite: tuning (WP11 pass 1: planner, fresh skills)" in text
    assert "user's price" in out and "Franco" not in out
    assert "not measured |" in out                     # pass 2 had no priced served model
    assert "with replay (skills on)" in out and "without replay (planner only)" in out


# =====================================================================================
# server routes not covered by rounds 1-2 (TestClient, no real server)
# =====================================================================================

TOKEN = "audit-round3-token"
H = {"X-Fleet-Token": TOKEN}


@pytest.fixture
def client(tmp_path):
    from mirx.server.dispatcher import create_app
    return TestClient(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN))


@pytest.fixture
def office():
    from mirx.server.practice import create_app as create_office
    return TestClient(create_office())


def test_dispatcher_machine_heartbeat_frames_and_delete(client):
    reg = client.post("/api/register", headers=H, json={"name": "laptop", "kind": "mock"}).json()
    mid = reg["machine_id"]
    assert client.post(f"/api/machines/{mid}/heartbeat", headers=H, json={"status": "busy"}).status_code == 200
    m = client.get("/api/machines", headers=H).json()[0]
    assert m["id"] == mid and m["online"] is True and m["state"] == "busy"
    # unknown machine id heartbeat is still 200 ok (backward-compatible) but reports known=false
    assert client.post("/api/machines/nope/heartbeat", headers=H, json={}).json() == {"ok": True, "known": False}
    assert client.post(f"/api/machines/{mid}/heartbeat", headers=H, json={}).json() == {"ok": True, "known": True}

    assert client.post(f"/api/machines/{mid}/frame", headers=H, content=b"").status_code == 400
    assert client.post(f"/api/machines/{mid}/frame", headers=H, content=b"x" * 1_500_001).status_code == 400
    assert client.get(f"/api/machines/{mid}/frame", headers=H).status_code == 204
    jpeg = b"\xff\xd8\xff" + b"0" * 32
    r = client.post(f"/api/machines/{mid}/frame", headers={**H, "X-Frame-Label": "x" * 200}, content=jpeg)
    assert r.json() == {"ok": True, "seq": 1}
    got = client.get(f"/api/machines/{mid}/frame", headers=H)
    assert got.status_code == 200 and got.content == jpeg
    assert got.headers["X-Frame-Seq"] == "1" and len(got.headers["X-Frame-Label"]) == 120
    assert client.get(f"/api/machines/{mid}/frame", headers=H, params={"since": 1}).status_code == 204
    assert client.get(f"/api/machines/{mid}/watching", headers=H).json() == {"watching": True}

    assert client.delete(f"/api/machines/{mid}", headers=H).json() == {"ok": True, "removed": mid}
    assert client.get("/api/machines", headers=H).json() == []
    assert client.get(f"/api/machines/{mid}/frame", headers=H).status_code == 204


def test_dispatcher_drafts_tips_approval_decide_and_limits(client):
    mid = client.post("/api/register", headers=H, json={"name": "laptop"}).json()["machine_id"]
    assert client.post("/api/drafts", headers=H, json={"intent": "  "}).status_code == 400
    draft = client.post("/api/drafts", headers=H,
                        json={"intent": "send the report", "quote": "I will send it", "speaker": "Alex"}).json()
    assert draft["status"] == "pending"
    pending = client.get("/api/approvals", headers=H, params={"status": "pending"}).json()
    assert [a["id"] for a in pending] == [draft["approval_id"]]
    assert pending[0]["command"] == "send the report" and "I will send it" in pending[0]["rule"]
    assert client.get("/api/approvals/9999", headers=H).status_code == 404
    assert client.post("/api/approvals/9999/decide", headers=H, json={"approve": True}).status_code == 404
    first = client.post(f"/api/approvals/{draft['approval_id']}/decide", headers=H, json={"approve": True}).json()
    assert first["status"] == "approved"
    again = client.post(f"/api/approvals/{draft['approval_id']}/decide", headers=H, json={"approve": False}).json()
    assert again["status"] == "approved"                # already decided: a second decision changes nothing

    assert client.post("/api/tips", headers=H, json={"text": " "}).status_code == 400
    for i in range(3):
        assert client.post("/api/tips", headers=H, json={"text": f"tip {i}", "cost_usd": i / 10}).status_code == 200
    tips = client.get("/api/tips", headers=H, params={"limit": 2}).json()
    assert [t["text"] for t in tips] == ["tip 1", "tip 2"]     # newest last, limit honoured
    assert tips[0]["cost_usd"] == pytest.approx(0.1)

    tids = [client.post("/api/tasks", headers=H, json={"machine": mid, "intent": f"task {i}"}).json()["id"]
            for i in range(3)]
    rows = [{"machine": mid, "kind": "plan", "cost_usd": 0.01 * (i + 1), "prompt_tokens": 10} for i in range(3)]
    for tid, row in zip(tids, rows):
        client.post(f"/api/tasks/{tid}/ledger", headers=H, json={"rows": [row]})
    assert len(client.get("/api/tasks", headers=H, params={"limit": 1}).json()) == 1
    led = client.get("/api/ledger", headers=H, params={"limit": 2}).json()
    assert len(led) == 2 and led[0]["cost_usd"] == pytest.approx(0.02) and led[1]["cost_usd"] == pytest.approx(0.03)


def test_practice_unknown_routes_phone_actions_and_reset(office):
    from mirx.server.practice import CHECKER_TOKEN
    c = {"X-Checker-Token": CHECKER_TOKEN}
    assert office.get("/api/page/nope").status_code == 404
    assert office.post("/api/nope/action", json={"action": "x"}).status_code == 404
    assert office.post("/api/phone/action", json={"action": "nope"}).status_code == 400
    assert office.post("/api/phone/action", json={"action": "confirm_unsubscribe"}).status_code == 400
    out = office.post("/api/phone/action", json={"action": "directions"}).json()
    assert out["maps"]["destination"] == "12 Oak Street"
    # reset restores the initial phone/mail state and returns an independent copy
    state = office.get("/api/state", headers=c).json()
    state["mail"]["folders"]["Inbox"].clear()
    assert len(office.get("/api/state", headers=c).json()["mail"]["folders"]["Inbox"]) == 3
    office.post("/api/phone/action", json={"action": "directions"})
    office.post("/api/reset", headers=c)
    assert office.get("/api/state", headers=c).json()["phone"]["maps"]["destination"] is None
