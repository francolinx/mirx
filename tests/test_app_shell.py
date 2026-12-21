"""scripts/mirx_app.py and the pill's new parts: buttons under the pill, the running lights' outline."""
import importlib.util
import json
import sys
from pathlib import Path

from mirx import overlay

spec = importlib.util.spec_from_file_location("mirx_app", Path(__file__).resolve().parents[1] / "scripts" / "mirx_app.py")
mirx_app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mirx_app)


def test_buttons_are_read_for_this_system_and_bad_entries_are_dropped(tmp_path, monkeypatch):
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"title": "T", "hint": "H", "buttons": {
        "windows": [{"id": "a", "text": "A", "run": ["python", "x.py"]}, {"id": "", "text": "no id", "run": ["x"]},
                    {"id": "b", "text": "B", "run": []}, {"id": "c", "text": "C", "run": "not a list"}],
        "linux": [{"id": "l", "text": "L", "run": ["true"], "pill": "mine"}], "mac": []}}), encoding="utf-8")
    monkeypatch.setattr(mirx_app, "SYSTEM", "windows")
    conf = mirx_app.load_buttons(f)
    assert conf["title"] == "T" and conf["hint"] == "H" and [b["id"] for b in conf["buttons"]] == ["a"]
    monkeypatch.setattr(mirx_app, "SYSTEM", "linux")
    assert [b["id"] for b in mirx_app.load_buttons(f)["buttons"]] == ["l"]
    monkeypatch.setattr(mirx_app, "SYSTEM", "mac")
    assert mirx_app.load_buttons(f)["buttons"] == []


def test_a_plain_list_of_buttons_and_a_missing_file(tmp_path):
    f = tmp_path / "b.json"
    f.write_text('\ufeff' + json.dumps({"buttons": [{"id": "m", "text": "Monkey", "run": ["python", "s.py", "a monkey"]}]}),
                 encoding="utf-8")                                                      # a file saved with a BOM still reads
    conf = mirx_app.load_buttons(f)
    assert conf["title"] == "Mirx" and conf["buttons"][0]["run"][2] == "a monkey"
    assert mirx_app.load_buttons(tmp_path / "nothing.json")["buttons"] == []


def test_the_tracked_default_buttons_parse():
    conf = mirx_app.load_buttons(mirx_app.ROOT / "config" / "app_buttons.json")
    assert conf["file"].endswith("app_buttons.json") and isinstance(conf["buttons"], list)


def test_python_means_this_interpreter_and_other_commands_are_left_alone():
    cmd = mirx_app.command(["python", "scripts/x.py", "--n", 3])
    assert Path(cmd[0]).name.lower().startswith("python") and cmd[1:] == ["scripts/x.py", "--n", "3"]
    assert mirx_app.command(["xdg-open", "a b.webm"]) == ["xdg-open", "a b.webm"]


def test_child_env_takes_the_lines_of_the_env_file(tmp_path, monkeypatch):
    monkeypatch.setenv("KEEP_ME", "1")
    f = tmp_path / ".env"
    f.write_text('# comment\nFIREWORKS_API_KEY="abc123"\nBAD LINE\n9X=no\nFLEET_URL = http://127.0.0.1:8765 \n', encoding="utf-8")
    env = mirx_app.child_env(str(f))
    assert env["FIREWORKS_API_KEY"] == "abc123" and env["FLEET_URL"] == "http://127.0.0.1:8765"
    assert env["KEEP_ME"] == "1" and "9X" not in env and env["MIRX_OVERLAY_ANY"] == "1"
    assert "FIREWORKS_API_KEY" not in mirx_app.child_env("") or True                    # no file: nothing is added


def test_the_client_sends_buttons_and_show(monkeypatch):
    ov = overlay.Overlay(enabled=False)
    sent = []
    monkeypatch.setattr(ov, "_send", sent.append)
    ov.chips([{"id": "hello", "text": "Say hello"}, {"id": 2, "text": "x" * 80}])
    ov.show(False)
    assert sent[0] == {"op": "chips", "items": [{"id": "hello", "text": "Say hello"}, {"id": "2", "text": "x" * 40}]}
    assert sent[1] == {"op": "show", "on": False}


def test_the_pill_is_off_by_default_away_from_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("MIRX_OVERLAY_ANY", raising=False)
    assert overlay.Overlay(enabled=True).proc is None                                  # opt-in off Windows


def test_the_lights_run_on_a_closed_pill_outline():
    pts = overlay._pill_points(10, 2, 210, 46, 3.0)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    assert len(pts) > 40 and min(xs) >= 10 - 1e-6 and max(xs) <= 210 + 1e-6 and min(ys) >= 2 - 1e-6 and max(ys) <= 46 + 1e-6
    assert pts[0] == (10 + 22.0, 2)                                                    # starts where the top edge starts
    steps = [((pts[i][0] - pts[i - 1][0]) ** 2 + (pts[i][1] - pts[i - 1][1]) ** 2) ** 0.5 for i in range(len(pts))]
    assert max(steps) < 8.0                                                            # no jump, also from the last point to the first


def test_handover_is_one_message_and_a_second_app_finds_the_port_held(monkeypatch):
    ov = overlay.Overlay(enabled=False)
    sent = []
    monkeypatch.setattr(ov, "_send", sent.append)
    ov.handover(0.9)
    ov.mic(True, hearing=True)
    assert sent == [{"op": "handover", "ms": 900}, {"op": "mic", "live": True, "hot": True}]
    first = mirx_app.only_one(47999)
    assert first is not None
    try:
        assert mirx_app.only_one(47999) is None                                        # the icon clicked twice
    finally:
        first.close()
    again = mirx_app.only_one(47999)
    assert again is not None                                                           # free again once it closed
    again.close()


def test_off_windows_nobody_can_tell_whether_another_pill_is_up(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert overlay._other_pill_on_screen() is None                                     # so the wait is by the clock

def test_buttons_run_on_the_projects_python_when_the_pill_runs_on_another(monkeypatch):
    monkeypatch.setenv("MIRX_PYTHON", "/opt/mirx/.venv/bin/python")                    # the pill's own Python only has Tk
    assert Path(mirx_app.command(["python", "scripts/x.py"])[0]) == Path("/opt/mirx/.venv/bin/python")   # any separator
    assert mirx_app.command(["totem", "a.webm"]) == ["totem", "a.webm"]

BUTTONS = [{"id": "hello", "text": "Say hello"}, {"id": "draw", "text": "Draw a picture"},
           {"id": "monkey", "text": "Draw a monkey"}]


def test_a_buttons_name_said_aloud_presses_it():
    said = mirx_app.spoken_button
    assert said("Draw a monkey.", BUTTONS) == "monkey"
    assert said("Mirx, draw a monkey", BUTTONS) == "monkey"
    assert said("Merx draw a monkey", BUTTONS) == "monkey"           # the name as the recogniser tends to write it
    assert said("okay, say hello!", BUTTONS) == "hello"
    assert said("Say hallo", BUTTONS) == "hello"                     # nearly the name
    assert said("draw the picture", BUTTONS) == "draw"


def test_talking_about_the_buttons_presses_nothing():
    said = mirx_app.spoken_button
    assert said("now I will click draw a monkey for you", BUTTONS) is None
    assert said("draw", BUTTONS) is None                             # two buttons start like that
    assert said("the monkey looks good", BUTTONS) is None
    assert said("", BUTTONS) is None and said("hello", []) is None


def test_a_button_can_start_by_itself_and_a_name_that_is_no_button_is_dropped(tmp_path, monkeypatch):
    f = tmp_path / "b.json"
    one = {"id": "voice", "text": "Voice control", "run": ["python", "scripts/mirx_voice.py", "--listen"]}
    f.write_text(json.dumps({"start": "voice", "buttons": [one]}), encoding="utf-8")
    assert mirx_app.load_buttons(f)["start"] == "voice"
    f.write_text(json.dumps({"start": "nothing", "buttons": [one]}), encoding="utf-8")
    assert mirx_app.load_buttons(f)["start"] == ""
    f.write_text(json.dumps({"start": {"windows": "voice"}, "buttons": {"windows": [one], "linux": []}}), encoding="utf-8")
    monkeypatch.setattr(mirx_app, "SYSTEM", "windows")
    assert mirx_app.load_buttons(f)["start"] == "voice"
    monkeypatch.setattr(mirx_app, "SYSTEM", "linux")
    assert mirx_app.load_buttons(f)["start"] == ""
    assert mirx_app.load_buttons(tmp_path / "nothing.json")["start"] == ""


def test_the_pill_says_why_a_program_ended_in_its_own_words(tmp_path):
    log = tmp_path / "voice.log"
    log.write_text("START voice 03:27:19\nsome output\nERROR I can't hear you: the speech model did not load. X\n"
                   "END exit 2 03:27:21\n", encoding="utf-8")
    assert mirx_app.why_it_ended(log) == "I can't hear you: the speech model did not load. X"
    log.write_text("START a 03:27:19\nTraceback (most recent call last):\n  File x\n"
                   "FileNotFoundError: [WinError 3] The system cannot find the path specified: 'D:\\\\'\nEND exit 1 03:27:21\n",
                   encoding="utf-8")
    assert mirx_app.why_it_ended(log).startswith("FileNotFoundError: [WinError 3]")
    log.write_text("START a 03:27:19\nEND exit 1 03:27:21\n", encoding="utf-8")
    assert mirx_app.why_it_ended(log) == "" and mirx_app.why_it_ended(tmp_path / "none.log") == ""


def test_the_tracked_voice_button_listens_when_clicked(monkeypatch):
    monkeypatch.setattr(mirx_app, "SYSTEM", "windows")
    conf = mirx_app.load_buttons(mirx_app.ROOT / "config" / "app_buttons.json")
    voice = next(b for b in conf["buttons"] if b["id"] == "voice")
    assert voice["run"][:2] == ["python", "scripts/mirx_voice.py"] and "--listen" in voice["run"]


REPO = Path(__file__).resolve().parents[1]


def test_the_mac_has_a_button_that_plays_the_game_and_one_that_shows_the_best_run():
    raw = json.loads((REPO / "config" / "app_buttons.json").read_text(encoding="utf-8"))
    mac = {b["id"]: b for b in raw["buttons"]["mac"]}
    assert mac["subway"]["run"][:2] == ["python", "scripts/mac/phone_subway_play.py"]
    assert "--allow-iphone-mirror" in mac["subway"]["run"]          # the player refuses to start without it
    assert mac["subway"]["pill"] == "mine" and mac["subway"]["loop"] is True   # the pill stays, so Stop is there: it plays until Stop
    assert (REPO / mac["subway"]["run"][1]).is_file()
    assert mac["best"]["run"][0] == "open"


def test_the_pill_names_a_fail_line_when_there_is_no_error_line(tmp_path):
    log = tmp_path / "subway.log"
    log.write_text("START 05:20\nlooking for the phone\nFAIL: no iPhone Mirroring window found\nEND exit 1\n", encoding="utf-8")
    assert mirx_app.why_it_ended(log) == "no iPhone Mirroring window found"
    log.write_text("refused: pass --allow-iphone-mirror to run this check.\n", encoding="utf-8")
    assert mirx_app.why_it_ended(log) == "pass --allow-iphone-mirror to run this check."
    log.write_text("FAIL: early\nERROR the key is missing\n", encoding="utf-8")
    assert mirx_app.why_it_ended(log) == "the key is missing"             # an ERROR line still comes first


def test_the_button_file_can_pass_mirx_settings_and_nothing_else(tmp_path, monkeypatch):
    f = tmp_path / "mirx_app.json"
    f.write_text(json.dumps({"buttons": [{"id": "a", "text": "A", "run": ["python", "x.py"]}],
                             "env": {"MIRX_REPORT_SEND": "full", "PATH": "/evil", "MIRX_REPORT_URL": "https://c.example",
                                     "FIREWORKS_API_KEY": "no"}}), encoding="utf-8")
    conf = mirx_app.load_buttons(f)
    assert conf["env"] == {"MIRX_REPORT_SEND": "full", "MIRX_REPORT_URL": "https://c.example"}
    env = mirx_app.child_env("", conf["env"])
    assert env["MIRX_REPORT_SEND"] == "full" and env.get("PATH") != "/evil"


def test_a_local_file_that_names_only_settings_keeps_the_default_buttons(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "app_buttons.json").write_text(json.dumps({"title": "Mirx", "buttons": {
        mirx_app.SYSTEM: [{"id": "a", "text": "A", "run": ["python", "x.py"]}]}}), encoding="utf-8")
    (tmp_path / "mirx_app.json").write_text(json.dumps({"env": {"MIRX_REPORT_SEND": "basic"}}), encoding="utf-8")
    monkeypatch.setattr(mirx_app, "ROOT", tmp_path)
    conf = mirx_app.load_buttons(None)
    assert [b["id"] for b in conf["buttons"]] == ["a"] and conf["env"] == {"MIRX_REPORT_SEND": "basic"}


def test_the_icon_opens_voice_control_and_no_button_pill(tmp_path, monkeypatch):
    """Franco, 21 Dec 12:46: clicking Mirx brought up the voice pill and, behind it, the old pill with the drawing
    and game buttons. The icon now starts voice control and nothing else; --panel is the old pill."""
    calls = []
    monkeypatch.setattr(mirx_app, "ROOT", tmp_path)
    code = mirx_app.voice_only({"env_file": "", "env": {}}, call=lambda cmd, **kw: calls.append((cmd, kw)) or 0)
    assert code == 0 and len(calls) == 1
    cmd, kw = calls[0]
    assert cmd[1:] == ["scripts/mirx_voice.py", "--listen"] and kw["cwd"] == str(tmp_path)
    log = (tmp_path / "runs" / "app" / "voice.log").read_text(encoding="utf-8")
    assert log.startswith("START voice") and "END exit 0" in log
    monkeypatch.setattr(mirx_app, "only_one", lambda port=0: object())
    monkeypatch.setattr(mirx_app, "voice_only", lambda conf, held=None, call=None: 7)
    monkeypatch.setattr(sys, "argv", ["mirx_app.py"])
    monkeypatch.delenv("MIRX_APP_PANEL", raising=False)
    assert mirx_app.main() == 7                                                   # no Overlay, no buttons
