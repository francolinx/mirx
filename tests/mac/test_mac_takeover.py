"""Part E1 on the Mac (offline): MacTakeoverWatch ignores events Mirx tagged, counts any untagged
event as physical, keeps only the time, and pauses a running task through executor.run_task."""

from __future__ import annotations

import pathlib

import pytest

from mirx import ledger as ledger_mod
from mirx.agents import mac_ax as AX
from mirx.agents import mac_takeover as T
from mirx.agents.mock import MockDesktop
from mirx.executor import run_task
from mirx.policy import Policy


def fake_event(tag):
    return {"tag": tag}


def watch(tags_from_event=lambda ev: ev["tag"]):
    return T.MacTakeoverWatch(event_tag_fn=tags_from_event)


def test_untagged_event_counts_and_mirx_tagged_event_does_not():
    w = watch()
    w.on_event(fake_event(AX.MIRX_EVENT_TAG))          # Mirx's own click / key
    assert w.touched() is False and w.last_at is None
    w.on_event(fake_event(0))                          # a person, or another process
    assert w.touched() is True and w.last_at is not None
    w.clear()
    assert w.touched() is False and w.last_at is None


def test_only_the_tag_and_time_are_read():
    seen = []

    def tag_fn(ev):
        seen.append(sorted(ev.keys()))
        return ev["tag"]
    w = watch(tag_fn)
    w.on_event({"tag": AX.MIRX_EVENT_TAG, "keycode": 0, "chars": "secret", "x": 1, "y": 2})
    w.on_event({"tag": 0, "keycode": 1, "chars": "typed", "x": 3, "y": 4})
    assert w.touched() is True
    # the watch never kept the key, the text or the location: only a boolean and a time
    assert set(vars(w)) >= {"_touched", "last_at"}
    assert "secret" not in repr(vars(w)) and "typed" not in repr(vars(w))
    assert len(seen) == 2                              # the marker reader was called once per event
    assert not hasattr(w, "_events") and not hasattr(w, "_last_event")


def test_disabled_watch_never_fires_and_start_stop_are_safe():
    w = T.MacTakeoverWatch(enabled=False)
    w.start()
    w.on_event(fake_event(0))
    assert w.touched() is False
    w.stop()
    w2 = watch()
    w2.start()
    w2.stop()
    w2.stop()
    assert w2.touched() is False


class _Agent(MockDesktop):
    def __init__(self):
        super().__init__()
        self.acted = []

    def act(self, cmd):
        self.acted.append(cmd.raw)


def test_executor_pauses_with_paused_by_user_after_a_physical_event(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    agent = _Agent()
    w = watch()
    w.on_event(fake_event(0))
    out = run_task("do it", agent, lambda i, o: ["click #1", 'done "ok"'], Policy(), led, store=None,
                   dry_run=False, task_id="t", takeover=w)
    assert out["state"] == "paused_by_user" and out["success"] is False
    assert agent.acted == []
    assert any(r.get("note", "").startswith("paused by user") for r in ledger_mod.read(led.path))


def test_executor_does_not_pause_after_mirx_tagged_events(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    agent = _Agent()
    w = watch()
    w.on_event(fake_event(AX.MIRX_EVENT_TAG))
    out = run_task("do it", agent, lambda i, o: ['done "ok"'], Policy(), led, store=None,
                   dry_run=False, task_id="t", takeover=w)
    assert out["state"] == "done" and out["success"] is True
