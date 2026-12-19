"""Voice-to-keys on a test window only (part F3).

Launches its own test window (gedit), then reads partial transcripts (one line per partial update
on stdin; a blank line or a line starting with FINAL ends the utterance) and presses each command
word's key once (30 ms tap) using the word list for the app in config/keys.toml. No model call.
Switches itself off after 10 idle minutes. Refuses when the focused window is not its own test
window. Dota 2 is refused by name and is not in config/keys.toml.

    printf 'hello\\nhello world\\n\\n' | .venv/bin/python scripts/linux/voice_keys.py
    .venv/bin/python scripts/linux/voice_keys.py --demo
"""

from __future__ import annotations

import argparse
import select
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents.linux_keys import (KEYS_CONFIG_DEFAULT, VoiceKeys,  # noqa: E402
                                    load_word_lists)


def main() -> int:
    parser = argparse.ArgumentParser(description="Voice-to-keys on a test window only")
    parser.add_argument("--app", default="gedit", help="test window app (gedit; dota is refused)")
    parser.add_argument("--config", default=str(KEYS_CONFIG_DEFAULT))
    parser.add_argument("--tap-ms", type=int, default=30)
    parser.add_argument("--idle-minutes", type=float, default=10.0)
    parser.add_argument("--demo", action="store_true", help="feed a short scripted partial transcript")
    args = parser.parse_args()
    try:
        lists = load_word_lists(args.config)
        vk = VoiceKeys(lists, app=args.app, tap_ms=args.tap_ms,
                       idle_timeout_s=args.idle_minutes * 60.0)
    except Exception as exc:  # noqa: refusal or bad config
        print(f"voice_keys: {exc}")
        return 1
    print(f"voice_keys: test window {vk.app} pid {vk.pid}, tap {vk.tap_ms} ms, "
          f"idle off after {args.idle_minutes:g} min. Partial transcript lines on stdin "
          f"(blank line or FINAL ends the utterance; Ctrl+D quits).", flush=True)
    try:
        if args.demo:
            for partial in ("hello", "hello world", "hello world up", "", "hello"):
                if partial == "":
                    vk.reset_utterance()
                    continue
                got = vk.feed_partial(partial)
                print(f"  partial {partial!r} -> " + (", ".join(f"{e['word']}={e['key']}" for e in got) or "-"),
                      flush=True)
            print("voice_keys status:", vk.status(), flush=True)
            return 0 if vk.pressed else 1
        while vk.active:
            ready, _, _ = select.select([sys.stdin], [], [], 5.0)
            if not ready:
                if not vk.check_idle():
                    print("voice_keys: idle timeout, switched off", flush=True)
                    break
                continue
            line = sys.stdin.readline()
            if line == "":
                break
            text = line.strip()
            if not text or text.upper().startswith("FINAL"):
                vk.reset_utterance()
                continue
            got = vk.feed_partial(text)
            if got:
                print("pressed: " + ", ".join(f"{e['word']}={e['key']}" for e in got), flush=True)
            if vk.refusals and vk.refusals[-1] not in getattr(vk, "_shown_refusals", []):
                vk._shown_refusals = getattr(vk, "_shown_refusals", []) + [vk.refusals[-1]]
                print("refused: " + vk.refusals[-1], flush=True)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        vk.close()


if __name__ == "__main__":
    raise SystemExit(main())
