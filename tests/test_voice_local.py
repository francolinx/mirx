"""The laptop voice path's pure logic: what a transcript means, noise filtering and end-of-speech detection."""

import math
import struct

from mirx import voice_local
from mirx.voice_local import BLOCK, RATE, Segmenter, command_of, is_noise, rms, wav_bytes


def block(level: float, freq: float = 220.0) -> bytes:
    return struct.pack(f"<{BLOCK}h", *(int(level * math.sin(2 * math.pi * freq * i / RATE)) for i in range(BLOCK)))


def test_commands():
    assert command_of("Draw a monkey holding a banana.") == ("draw", "a monkey holding a banana")
    assert command_of("Hey Mirx, can you paint me a red sailboat?") == ("draw", "a red sailboat")
    assert command_of("Stop.") == ("stop", "")
    assert command_of("okay, cancel that") == ("stop", "")
    assert command_of("Mute yourself") == ("mute", "")
    assert command_of("Quit Mirx.") == ("quit", "")
    assert command_of("Open Notepad and type hello") == ("task", "Open Notepad and type hello")
    assert command_of("  ...  ") == ("none", "")
    # a sentence that merely contains the word is not a stop
    assert command_of("do not stop the music")[0] == "task"


def test_noise_text_is_dropped_only_when_short():
    assert is_noise("Thank you.", 0.6) and is_noise("", 3.0) and is_noise("you", 0.4)
    assert not is_noise("Thank you.", 2.5)
    assert not is_noise("draw a cat", 0.9)


def test_rms_and_wav():
    assert rms(block(0)) == 0.0
    assert 6500 < rms(block(10000)) < 7500
    w = wav_bytes(block(1000) * 3)
    assert w[:4] == b"RIFF" and len(w) == 44 + BLOCK * 2 * 3


def feed(seg, blocks):
    out = []
    for b in blocks:
        got = seg.feed(b)
        if got is not None:
            out.append(got)
    return out


def test_one_utterance_is_cut_out_with_lead_in_and_short_tail():
    seg = Segmenter()
    quiet, loud = block(60), block(4000)
    segs = feed(seg, [quiet] * 30 + [loud] * 40 + [quiet] * 30)
    assert len(segs) == 1
    n = len(segs[0]) // (BLOCK * 2)
    assert 45 <= n <= 60                      # ~10 blocks of lead-in + 40 of speech + a few of tail
    assert not seg.speaking


def test_a_click_is_not_an_utterance_and_a_pause_inside_speech_does_not_split_it():
    seg = Segmenter()
    quiet, loud = block(60), block(4000)
    assert feed(seg, [quiet] * 20 + [loud] * 2 + [quiet] * 40) == []
    segs = feed(seg, [loud] * 20 + [quiet] * 8 + [loud] * 20 + [quiet] * 30)
    assert len(segs) == 1


def test_a_steady_noise_stops_counting_as_speech():
    seg = Segmenter()
    hum = block(800)                           # steady, and louder than the starting gate
    segs = feed(seg, [hum] * 900)              # 27 seconds of it
    assert len(segs) <= 1 and not seg.speaking and seg.noise > 400
    # speech well above the hum is still heard afterwards
    assert len(feed(seg, [block(9000)] * 30 + [hum] * 40)) == 1


class FakeRouter:
    """Answers the intent call with canned text and records what it was asked."""

    def __init__(self, replies):
        self.replies, self.asked = list(replies), []

    def call(self, kind, messages, **kw):
        self.asked.append((kind, messages[-1]["content"], kw.get("label")))
        text = self.replies.pop(0)
        if isinstance(text, Exception):
            raise text
        return type("R", (), {"text": text})()


def test_intent_reads_the_model_answer_and_falls_back_cleanly():
    from mirx.voice_intent import interpret
    r = FakeRouter(['{"action":"draw","what":"a boat"}'])
    assert interpret(r, "when you draw a boat") == {"action": "draw", "what": "a boat"}
    assert r.asked[0][0] == "decide" and "Picture on the canvas now: none" in r.asked[0][1]
    # a change needs a picture on the canvas; without one it is a new picture
    assert interpret(FakeRouter(['{"action":"change","what":"a dolphin in the water"}']), "put a dolphin in it",
                     picture="a boat at sunset") == {"action": "change", "what": "a dolphin in the water"}
    assert interpret(FakeRouter(['{"action":"change","what":"a dolphin"}']), "a dolphin")["action"] == "draw"
    assert interpret(FakeRouter(['Sure! {"action":"none"} hope that helps']), "for me on the paint") == {"action": "none"}
    assert interpret(FakeRouter(['{"action":"task","text":"open Notepad"}']), "get me notepad")["action"] == "task"
    # an empty or broken answer is asked for once more, then given up on
    assert interpret(FakeRouter(["", '{"action":"draw","what":"a cat"}']), "cat please")["what"] == "a cat"
    assert interpret(FakeRouter(["no json", "still none"]), "hmm") == {"action": "unknown"}
    assert interpret(FakeRouter([TimeoutError("late")]), "draw a cat") == {"action": "unknown"}


def test_a_change_request_carries_the_old_shape_list():
    from mirx.sketch_run import change_note
    note = change_note(["note hull", "poly 1,1 9,1 9,9 Brown"], "add a dolphin")
    assert "poly 1,1 9,1 9,9 Brown" in note and "add a dolphin" in note and "complete new shape list" in note


def test_dry_is_heard_as_draw_only_before_a_thing():
    assert voice_local.hear_fix("Can you dry a monkey?") == "Can you draw a monkey?"
    assert voice_local.hear_fix("Dry the boat again") == "Draw the boat again"
    assert voice_local.hear_fix("If I just dry the monkey but then") == "If I just draw the monkey but then"
    assert voice_local.hear_fix("the paint is dry") == "the paint is dry"
    assert voice_local.command_of(voice_local.hear_fix("dry a red sailboat")) == ("draw", "a red sailboat")


def test_three_things_in_a_row_that_were_not_requests_close_the_microphone():
    c = voice_local.StrayCounter(3, 40.0)
    assert [c.add(2.0), c.add(3.0), c.add(1.5)] == [False, False, True]
    c.reset()
    assert (c.n, c.s) == (0, 0.0) and c.add(4.0) is False
    # a request in between starts the count again (the caller resets), so two strays never mute
    c.reset()
    assert c.add(1.0) is False and c.add(1.0) is False
    # a lot of speech mutes sooner than three utterances
    c = voice_local.StrayCounter(3, 40.0)
    assert c.add(25.0) is False and c.add(16.0) is True
    # 0 turns it off
    c = voice_local.StrayCounter(0)
    assert not any(c.add(60.0) for _ in range(10))


def test_long_speech_with_no_pause_is_not_a_request():
    assert not voice_local.too_long(["draw a boat sailing in front of the sunset"], 3.2)
    assert voice_local.too_long(["word " * 12] * 6, 20.0)            # 72 words
    assert voice_local.too_long(["a few words"], 25.5)               # more than 25 s of speech


def test_a_quiet_voice_is_heard_and_does_not_raise_the_bar_against_itself(monkeypatch):
    """Seen on the laptop: a voice that reaches the microphone at 150 to 450 left no words under the old floor of 300."""
    monkeypatch.delenv("MIRX_MIC_FLOOR", raising=False)
    silence, soft, murmur = block(1), block(350), block(90)     # RMS about 0.7, 250 and 64
    seg = Segmenter()
    assert len(feed(seg, [silence] * 40 + [soft] * 60 + [silence] * 30)) == 1
    seg = Segmenter()
    assert feed(seg, [silence] * 40 + [murmur] * 60) == [] and seg.noise * 3.0 < seg.floor   # not taken for "the room"
    assert len(feed(seg, [soft] * 40 + [silence] * 30)) == 1                       # and the next sentence is still heard
    assert Segmenter(floor=300).floor == 300.0
    assert feed(Segmenter(floor=300), [silence] * 40 + [soft] * 60 + [silence] * 30) == []    # the old behaviour
    monkeypatch.setenv("MIRX_MIC_FLOOR", "200")
    assert Segmenter().floor == 200.0
    monkeypatch.setenv("MIRX_MIC_FLOOR", "nonsense")
    assert Segmenter().floor == 80.0


def test_the_detector_counts_what_began_and_what_was_too_short_to_be_speech():
    seg = Segmenter()
    silence, loud = block(1), block(4000)
    feed(seg, [silence] * 20 + [loud] * 4 + [silence] * 30)             # a knock: began, too short
    assert (seg.starts, seg.short) == (1, 1)
    assert len(feed(seg, [loud] * 30 + [silence] * 30)) == 1 and (seg.starts, seg.short) == (2, 1)


def test_the_name_is_an_address_however_the_speech_model_spells_it():
    """Parakeet writes "Mirx" as "Mercs" nearly every time; a person's dictation gives Mertz, Merts, Mert."""
    from mirx.voice_local import command_of
    for said in ("Mercs, minimize the screen.", "Hey Mertz, minimize my screen", "merks minimize the screen", "Mirx, minimize the screen."):
        assert command_of(said) == ("window", "minimize"), said
    assert command_of("Mert, draw a cat") == ("draw", "a cat")
    assert command_of("Mercs, stop.") == ("stop", "") and command_of("Stop, Mercs.") == ("stop", "")
    # words that only begin like the name are content, and the name inside a sentence is content too
    for said in ("Mercy is a virtue", "Merge the two files", "Mark the task done", "Mirror my screen",
                 "Open Notepad and write hello from Mercs."):
        assert command_of(said) == ("task", said), said


# ---- the microphone on Linux, through a recorder program the desktop already has (no PortAudio, no sudo) ----
import sys as _sys
import time

import pytest

_FAKE_RECORDER = ("import sys, time\n"
                  "b = (1000).to_bytes(2, 'little', signed=True) * 480\n"
                  "while True:\n"
                  "    sys.stdout.buffer.write(b); sys.stdout.buffer.flush(); time.sleep(0.01)\n")


def test_recording_devices_on_linux_list_microphones_before_what_the_computer_plays():
    from mirx import voice_local as V
    text = ("52\talsa_output.usb-headset.analog-stereo.monitor\tPipeWire\ts16le 2ch 48000Hz\tSUSPENDED\n"
            "53\talsa_input.usb-headset.mono-fallback\tPipeWire\ts16le 1ch 48000Hz\tSUSPENDED\n"
            "77\tmirx_test.monitor\tPipeWire\tfloat32le 2ch 48000Hz\tIDLE\n")
    assert V.sources_from(text) == ["alsa_input.usb-headset.mono-fallback",
                                    "alsa_output.usb-headset.analog-stereo.monitor", "mirx_test.monitor"]
    assert V.sources_from("") == []


def test_the_linux_reader_hands_over_30_ms_blocks_from_a_recorder_program(monkeypatch):
    from mirx import voice_local as V
    monkeypatch.setattr(V, "recorder_commands", lambda source=None: [[_sys.executable, "-c", _FAKE_RECORDER]])
    mic = V.MicPipe().start()
    try:
        blocks, end = [], time.time() + 3.0
        while len(blocks) < 5 and time.time() < end:
            blocks += mic.read(0.3)
    finally:
        mic.close()
    assert len(blocks) >= 5 and all(len(b) == V.BLOCK * 2 for b in blocks)
    assert int.from_bytes(blocks[0][:2], "little", signed=True) == 1000
    assert mic.proc.poll() is not None                          # the recorder is ended with the reader


@pytest.mark.skipif(_sys.platform == "win32", reason="the reader for Linux; the stand-in recorder is a Python program, which starts too slowly here")
def test_a_recorder_that_cannot_open_the_device_is_passed_over_for_the_next_one(monkeypatch):
    from mirx import voice_local as V
    monkeypatch.setattr(V, "recorder_commands", lambda source=None: [
        [_sys.executable, "-c", "raise SystemExit(3)"], [_sys.executable, "-c", _FAKE_RECORDER]])
    mic = V.MicPipe().start()
    try:
        assert mic.read(1.0)
    finally:
        mic.close()
    monkeypatch.setattr(V, "recorder_commands", lambda source=None: [[_sys.executable, "-c", "raise SystemExit(3)"]])
    with pytest.raises(RuntimeError, match="could not be opened"):
        V.MicPipe().start()
    monkeypatch.setattr(V, "recorder_commands", lambda source=None: [])
    with pytest.raises(RuntimeError, match="no recorder program"):
        V.MicPipe().start()


def test_on_linux_the_recorder_program_is_used_when_there_is_one(monkeypatch):
    from mirx import voice_local as V
    monkeypatch.setattr(V.sys, "platform", "linux")
    monkeypatch.setattr(V, "recorder_commands", lambda source=None: [["parec"]])
    assert isinstance(V.open_mic(None), V.MicPipe)
    monkeypatch.setattr(V, "input_devices", lambda: ["usb-mic", "mirx_test.monitor"])
    assert V.MicPipe(device=1).source == "mirx_test.monitor" and V.MicPipe(device=None).source is None
    assert V.listed_or_default() == [(0, "usb-mic"), (1, "mirx_test.monitor")]
    monkeypatch.setattr(V, "input_devices", lambda: [])
    assert V.listed_or_default() == [(None, "default")]


def test_pipewire_sources_are_listed_without_pactl_and_microphones_come_first():
    """The Spark has PipeWire but no pactl (S-98): pw-dump lists the same sources."""
    import json
    from mirx import voice_local as V
    dump = json.dumps([
        {"id": 33, "type": "PipeWire:Interface:Node", "info": {"props": {"media.class": "Audio/Sink",
                                                                       "node.name": "mirx_test",
                                                                       "node.description": "mirx_test"}}},
        {"id": 48, "type": "PipeWire:Interface:Node", "info": {"props": {
            "media.class": "Audio/Source", "node.name": "alsa_input.usb-Camera.analog-stereo",
            "node.description": "USB 2.0 Camera Analog Stereo"}}},
    ])
    assert V.sources_from_pw(dump) == ["USB 2.0 Camera Analog Stereo", "mirx_test.monitor"]
    assert V.sources_from_pw("not json") == [] and V.sources_from_pw("") == []


def test_pw_record_gets_no_raw_flag_and_takes_a_source_by_name(monkeypatch):
    """Measured on the Spark: pw-record has no --raw option (s16 to stdout is raw), and --target takes the
    source's name or description. arecord gets the ALSA device the sound server really offers."""
    import shutil
    from mirx import voice_local as V
    monkeypatch.setattr(shutil, "which", lambda name: {"pw-record": "/usr/bin/pw-record", "arecord": "/usr/bin/arecord"}.get(name))
    monkeypatch.setattr(V, "_arecord_input_device", lambda arecord: "pipewire")
    plain = V.recorder_commands()
    assert all("--raw" not in c for c in plain if c[0].endswith("pw-record"))
    assert any(c[0].endswith("arecord") and c[-2:] == ["-D", "pipewire"] for c in plain)
    named = V.recorder_commands("USB 2.0 Camera Analog Stereo")
    assert named[0][0].endswith("pw-record") and named[0][-3:] == ["--target", "USB 2.0 Camera Analog Stereo", "-"]
    assert "--raw" not in named[0]


def test_a_recorder_that_writes_half_a_block_at_a_time_is_still_read(monkeypatch):
    """A pipe gives what is ready, often less than asked (measured on the Spark with pw-record, S-98): a short
    read must not end the reader. The blocks are joined back to the full 30 ms."""
    from mirx import voice_local as V
    half = _sys.executable, "-c", (
        "import sys, time\n"
        "b = (1000).to_bytes(2, 'little', signed=True) * 240\n"
        "while True:\n"
        "    sys.stdout.buffer.write(b); sys.stdout.buffer.flush(); time.sleep(0.005)\n")
    monkeypatch.setattr(V, "recorder_commands", lambda source=None: [list(half)])
    mic = V.MicPipe().start()
    try:
        blocks, end = [], time.time() + 3.0
        while len(blocks) < 6 and time.time() < end:
            blocks += mic.read(0.3)
    finally:
        mic.close()
    assert len(blocks) >= 6 and all(len(b) == V.BLOCK * 2 for b in blocks)


def test_a_sink_monitor_is_found_in_pw_link_and_pw_record_waits_for_the_link(monkeypatch):
    """A sink's monitor is a port, not a node (S-98): pw-record is started with autoconnect off and its node
    named, then the monitor port is linked into it."""
    import shutil
    from mirx import voice_local as V
    listing = "alsa_input.usb-Camera:capture_FL\nmirx_test:monitor_FL\nmirx_test:monitor_FR\n"
    assert V.monitor_port(listing, "mirx_test") == "mirx_test:monitor_FL"
    assert V.monitor_port(listing, "other") is None
    monkeypatch.setattr(shutil, "which", lambda name: {"pw-record": "/usr/bin/pw-record"}.get(name))
    cmd = V.recorder_commands("mirx_test.monitor")[0]
    assert cmd[0].endswith("pw-record") and "--target" not in cmd
    assert "node.autoconnect=false" in " ".join(cmd) and f"node.name={V.MON_PW_NAME}" in " ".join(cmd)
