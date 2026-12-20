"""The laptop voice path's pure logic: what a transcript means, noise filtering and end-of-speech detection."""

import math
import struct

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
