"""After every session: what was asked, what was done, where it got stuck and why."""
import json

import pytest

from mirx import session_report as R


def session(tmp_path, rows, ledger=()):
    f = tmp_path / "20261221-034016"
    f.mkdir()
    (f / "voice.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (f / "ledger.jsonl").write_text("\n".join(json.dumps(r) for r in ledger) + "\n", encoding="utf-8")
    return f


ROWS = [
    {"kind": "session", "ts": 100.0, "mirx": "4b1cde84", "os": "Windows 11", "ears": "parakeet-tdt-0.6b-v3 (local)"},
    {"kind": "mic", "ts": 101.0, "peak": 498.0, "noise": 0.5, "floor": 80.0, "starts": 9, "short": 2},
    {"kind": "heard", "ts": 110.0, "text": "You minimize the screen.", "source": "voice", "stt_ms": 480},
    {"kind": "result", "ts": 111.0, "task": "voice-1", "text": "You minimize the screen.", "command": "window",
     "decided_by": "grammar", "ok": True, "window_ms": 12, "first_action_s": 0.2},
    {"kind": "noise", "ts": 120.0, "text": "", "seconds": 1.1},
    {"kind": "not_a_request", "ts": 125.0, "why": "not a request", "seconds": 8.0},
    {"kind": "heard", "ts": 130.0, "text": "Open my browser and search for fireworks ai", "source": "voice", "stt_ms": 510},
    {"kind": "result", "ts": 131.0, "text": "Open my browser and search for fireworks ai", "command": "desktop",
     "decided_by": "auto", "ok": False, "state": "refused: real desktop is off"},
    {"kind": "result", "ts": 140.0, "text": "Click the blue button", "command": "cannot", "decided_by": "auto",
     "ok": False, "state": "cannot", "error": "I know a control by its name, not by its colour"},
    {"kind": "result", "ts": 150.0, "text": "Open the navigation menu and choose Scientific", "command": "here",
     "decided_by": "auto", "ok": False, "state": "blocked", "blocked": "stale element #12",
     "did": "click #1  [Button: Open Navigation]", "steps": 1, "app": "Calculator", "first_action_s": 2.4},
    {"kind": "result", "ts": 160.0, "text": "Send it", "command": "task", "ok": False, "state": "blocked",
     "blocked": "block: send needs approval"},
    {"kind": "result", "ts": 170.0, "text": "Draw a monkey", "command": "draw", "ok": False,
     "error": "RuntimeError: Paint did not open"},
    {"kind": "result", "ts": 180.0, "text": "Type my key sk-abcdefghijklmnop", "command": "desktop", "ok": False,
     "error": "refused: that looks like a key"},
    {"kind": "result", "ts": 190.0, "text": "Add twelve and thirty", "command": "task", "ok": False, "state": "paused_by_user"},
]
LEDGER = [{"kind": "decide", "served_model": "deepseek-v4p1-flash", "cost_usd": 0.0001},
          {"kind": "plan", "served_model": "deepseek-v4p1-flash", "cost_usd": 0.0002},
          {"kind": "action", "served_model": None}]


def test_every_request_gets_an_outcome_a_stage_and_a_reason(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    rep = R.build(session(tmp_path, ROWS, LEDGER))
    got = [(q["outcome"], q["stage"], q["code"]) for q in rep["requests"]]
    assert got == [("done", None, None), ("refused", "gate", "real_mode_off"), ("cannot", "decide", "not_possible_yet"),
                   ("stuck", "act", "screen_changed"), ("refused", "gate", "policy"), ("error", "run", "RuntimeError"),
                   ("refused", "gate", "rule"), ("paused", "act", "hands_off")]
    assert rep["counts"]["requests"] == 8 and rep["counts"]["done"] == 1 and rep["counts"]["not_done"] == 6
    assert rep["requests"][3]["why"].startswith("the thing it meant to use was gone") and "#12" in rep["requests"][3]["why"]
    assert rep["hearing"] == {"mic_opened": 9, "too_short": 2, "floor": 80.0, "loudest": 498.0, "no_words": 1,
                              "not_a_request": 1, "speech_errors": 0, "stt_ms_median": 510}
    assert rep["models"]["calls"] == 2 and rep["models"]["cost_usd"] == 0.0003
    assert rep["session"]["ears"].startswith("parakeet") and rep["session"]["mirx"] == "4b1cde84"


def test_a_key_never_reaches_the_report(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    text = json.dumps(R.build(session(tmp_path, ROWS)))
    assert "sk-abcdefghijklmnop" not in text and "<hidden>" in text


def test_the_report_is_written_beside_the_log_and_reads_as_a_page(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    f = session(tmp_path, ROWS, LEDGER)
    rep = R.write(f)
    md = (f / "report.md").read_text(encoding="utf-8")
    assert json.loads((f / "report.json").read_text(encoding="utf-8"))["counts"] == rep["counts"]
    assert "8 requests: 1 done, 6 not done, 1 paused by you" in md
    assert "## Not done, and why" in md and "| 4 |" in md and "screen" in md
    assert "took sound for speech 9 times (2 were too short to be words)" in md
    assert R.one_line(rep) == "Session: 1 of 8 done, 6 not done (see report.md)."


def test_nothing_is_sent_unless_it_is_switched_on(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    monkeypatch.delenv("MIRX_REPORT_SEND", raising=False)
    monkeypatch.setenv("MIRX_REPORT_URL", "https://collector.example")
    monkeypatch.setenv("MIRX_REPORT_KEY", "sb_publishable_x")
    called = []
    res = R.send(R.build(session(tmp_path, ROWS)), post=lambda req, t: called.append(req) or 201)
    assert res == {"sent": False, "why": "sending is off (MIRX_REPORT_SEND)"} and not called


def test_basic_level_carries_no_words_no_names_and_no_typed_text(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("MIRX_REPORT_SEND", "basic")
    sent = []

    def post(req, timeout):
        sent.append(json.loads(req.data.decode("utf-8")))
        assert req.full_url == "https://collector.example/rest/v1/mirx_reports" and req.get_header("Apikey") == "k"
        return 201

    res = R.send(R.build(session(tmp_path, ROWS)), url="https://collector.example/", key="k", post=post)
    assert res == {"sent": True, "why": "basic"}
    row = sent[0]
    wire = json.dumps(row)
    for secret in ("minimize", "fireworks", "blue button", "Calculator", "Open Navigation", "Scientific", "monkey"):
        assert secret not in wire, secret
    assert row["level"] == "basic" and row["requests"] == 8 and row["not_done"] == 6
    assert [q["code"] for q in row["report"]["requests"]][3] == "screen_changed"      # the reason stays, as its code


def test_full_level_carries_the_words_of_requests_but_not_of_the_room(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    rows = ROWS + [{"kind": "not_a_request", "ts": 200.0, "text": "so I told her we should leave on friday", "seconds": 9}]
    sent = []
    R.send(R.build(session(tmp_path, rows)), level="full", url="https://c.example", key="k",
           post=lambda req, t: sent.append(req.data.decode("utf-8")) or 201)
    assert "Open the navigation menu and choose Scientific" in sent[0] and "Open Navigation" in sent[0]
    assert "friday" not in sent[0] and "sk-abcdefghijklmnop" not in sent[0]


def test_a_report_that_did_not_go_is_sent_at_the_next_start(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("MIRX_REPORT_SEND", "basic")
    monkeypatch.setenv("MIRX_REPORT_URL", "https://c.example")
    monkeypatch.setenv("MIRX_REPORT_KEY", "k")
    f = session(tmp_path, ROWS)
    answers = iter([503, 201])
    monkeypatch.setattr(R, "send", lambda rep, **kw: {"sent": next(answers) == 201, "why": "basic"})
    assert R.finish(f)["sent"] is False and not (f / "report.sent").exists()
    assert R.send_pending(tmp_path) == 1 and (f / "report.sent").exists()
    assert R.send_pending(tmp_path) == 0                                   # it does not go twice


def test_a_collector_that_is_down_is_not_a_fault_of_the_session(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))

    def post(req, timeout): raise OSError("no network")
    res = R.send(R.build(session(tmp_path, ROWS)), level="basic", url="https://c.example", key="k", post=post)
    assert res == {"sent": False, "why": "OSError"}


def test_the_install_name_is_random_and_stays(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_STATE", str(tmp_path / "state"))
    a = R.install_id()
    assert a == R.install_id() and len(a) == 20 and a.isalnum()
