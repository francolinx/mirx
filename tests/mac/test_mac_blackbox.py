"""Black box recorder (M-03): the hash chain, the untracked run, the typed-text rule, the ledger feed."""

from __future__ import annotations

import json

from mirx import blackbox as B


def _lines(run_dir):
    return [json.loads(l) for l in (run_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def test_chain_holds_and_tampering_is_detected(tmp_path):
    bb = B.Blackbox("open Clock", source="script", target="phone", root=tmp_path)
    bb.write("plan", steps=["click #4"], by="model")
    bb.write("act", what="tap", where=[166.0, 376.0], why="open Clock", front_ok=True, sent=1)
    summary = bb.finish(True, "done")
    ok, msg = B.verify(bb.dir)
    assert ok and "chain holds" in msg
    lines = _lines(bb.dir)
    assert [l["kind"] for l in lines] == ["command", "plan", "act", "result"]
    assert lines[0]["prev"] == "" and all(lines[i]["prev"] == lines[i - 1]["hash"] for i in range(1, len(lines)))
    assert summary["acts"] == 1 and summary["ok"] is True
    assert (bb.dir / "summary.json").exists()
    assert (tmp_path / "index.jsonl").read_text(encoding="utf-8").strip().count("run_id") == 1
    # edit one line: the chain no longer holds
    text = (bb.dir / "trace.jsonl").read_text(encoding="utf-8").replace("open Clock", "open Maps", 1)
    (bb.dir / "trace.jsonl").write_text(text, encoding="utf-8")
    ok2, msg2 = B.verify(bb.dir)
    assert not ok2 and "hash" in msg2


def test_an_act_with_no_open_run_opens_an_untracked_run(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "DEFAULT_ROOT", tmp_path)
    B.set_active(None)
    line = B.record_act("tap", where=[10.0, 20.0], sent=1)
    assert line is not None and line["run_id"] == "untracked" and line["kind"] == "act"
    bb = B.current()
    assert bb is not None
    bb.finish(True, "test")
    ok, _ = B.verify(bb.dir)
    assert ok
    kinds = [l["kind"] for l in _lines(bb.dir)]
    assert "command" in kinds and "act" in kinds
    B.set_active(None)


def test_typed_text_is_kept_only_for_the_allowed_list(monkeypatch):
    monkeypatch.delenv("MIRX_BLACKBOX_TYPED", raising=False)
    assert B.safe_typed("Subway Surfers") == "Subway Surfers"
    assert B.safe_typed("Weather") == "Weather"
    assert B.safe_typed("Sanford Stadium, Athens GA") == "<26 chars>"      # a place is not in the default list
    assert B.safe_typed("hunter2") == "<7 chars>"
    assert B.safe_typed("") == "<0 chars>"
    monkeypatch.setenv("MIRX_BLACKBOX_TYPED", "Sanford Stadium, Athens GA")
    assert B.safe_typed("Sanford Stadium, Athens GA") == "Sanford Stadium, Athens GA"
    assert B.safe_typed("Weather") == "<7 chars>"


def test_ledger_feed_writes_model_and_gate_lines(tmp_path):
    bb = B.Blackbox("chore", root=tmp_path)

    class Ledger:
        on_row = None

    led = Ledger()
    B.attach_ledger(led, bb)
    led.on_row({"kind": "plan", "command": "plan", "requested_model": "auto",
                "served_model": "glm-5p3", "latency_ms": 1200, "ttft_ms": None,
                "prompt_tokens": 500, "completion_tokens": 60, "note": None})
    led.on_row({"kind": "decide", "command": "locate", "requested_model": "auto",
                "served_model": "auto", "latency_ms": 4000, "prompt_tokens": 0,
                "completion_tokens": 0, "note": "deadline_missed"})
    led.on_row({"kind": "gate", "command": "click #1", "gate": "confirm", "note": "approved"})
    led.on_row({"kind": "gate", "command": "click #9", "gate": "block: stale element", "note": "x"})
    bb.finish(True, "")
    lines = _lines(bb.dir)
    models = [l for l in lines if l["kind"] == "model"]
    assert len(models) == 2
    assert models[0]["outcome"] == "ok" and models[0]["served_model"] == "glm-5p3"
    assert models[1]["outcome"] == "timeout"
    gates = [l for l in lines if l["kind"] == "gate"]
    assert [g["verdict"] for g in gates] == ["confirm", "refuse"]


def test_picture_is_saved_in_the_run_and_only_its_name_is_traced(tmp_path):
    bb = B.Blackbox("look", root=tmp_path)
    name = bb.picture(b"\x89PNG\r\n\x1a\nfake", "0001_home")
    assert name == "0001_home.png" and (bb.pictures / name).exists()
    bb.write("look", want="Clock", how="local_text", found=True, picture=name)
    bb.finish(True, "")
    look = [l for l in _lines(bb.dir) if l["kind"] == "look"][0]
    assert look["picture"] == "0001_home.png"


def test_phone_click_writes_an_act_line_through_the_single_sender(tmp_path, monkeypatch):
    """Rule 1: patch the sender, send one tap, and the act line is there."""
    monkeypatch.setattr(B, "DEFAULT_ROOT", tmp_path)
    B.set_active(None)
    import pathlib
    import sys
    from mirx.agents import mac_iphone as I
    here = str(pathlib.Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from test_mac_iphone import MirrorBackend

    backend = MirrorBackend()
    sent = []
    backend.hardware_click = lambda *a, **k: sent.append(a)
    s = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True,
                              observe_fn=lambda *a, **k: {"app": "iPhone", "elements": {}, "text": ""})
    s.discover()
    s.last_window = 501
    s.click(10.0, 20.0)
    assert len(sent) == 1
    bb = B.current()
    assert bb is not None
    bb.finish(True, "tap")
    acts = [l for l in _lines(bb.dir) if l["kind"] == "act"]
    assert acts and acts[0]["what"] == "tap" and acts[0]["where"] == [10.0, 20.0] and acts[0]["sent"] == 1
    B.set_active(None)
