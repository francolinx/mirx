"""The microphone as a brake: while a Mirx program works, saying "stop" ends the task at once, the way a
hand on the mouse pauses it.

    guard = VoiceGuard(overlay).start()     # with the program's pill
    ...                                     # the work checks overlay.stop, as it does for the stop button
    guard.close()

Speech is turned into text on this machine (the local Whisper model voice mode uses) and only compared
with the stop words ("stop", "Mirx, stop", "wait", "hold on", "cancel", "that's enough"); nothing is
sent anywhere, no audio is kept, and of the words only a stop word is written to the run's log (other
speech leaves a line with its length, not its text). Only a short stretch of speech (under MAX_S seconds)
is looked at at all, so talking over the work costs nothing and cannot stop it by accident. The microphone button on
the pill closes the microphone and opens it again; red means Mirx is not listening.

It is off, and the button shows red, when the microphone reader is not available (it is Windows only),
when faster-whisper is not installed, when speech to text is not the local one (MIRX_STT), or with
MIRX_VOICE_STOP=0.
"""

from __future__ import annotations

import os
import queue
import sys
import threading
import time

from .voice_local import RATE, Listener, command_of, is_noise, load_local, stt_backend, transcribe

MAX_S = 2.6          # a longer stretch of speech is not a stop word: it is not transcribed at all
END_MS = 350         # quiet after the word before it is taken as finished (voice mode waits 600 for sentences)
MIN_MS = 150         # "stop" said sharply is shorter than the 300 ms voice mode asks of a sentence


def unavailable() -> str:
    """Why the guard cannot listen here; empty when it can. (Whether the speech model is installed shows
    when it is loaded, in the background, so a drawing never waits for it.)"""
    if os.environ.get("MIRX_VOICE_STOP", "1") == "0":
        return "MIRX_VOICE_STOP=0"
    if stt_backend() != "local":
        return "speech to text is not the local one"          # never send a room's audio out for a stop word
    import importlib.util
    if importlib.util.find_spec("faster_whisper") is None:
        return "faster-whisper is not installed"
    return ""


class VoiceGuard:
    """Listens for a spoken stop while `overlay`'s program works, and sets `overlay.stop`."""

    def __init__(self, overlay, on_stop=None, takeover=None, keep_text: bool = False, on_words=None,
                 act: bool = True):
        self.ov, self.on_stop, self.takeover = overlay, on_stop, takeover
        self.keep_text = keep_text           # a check asked for by the person: show what each thing was heard as
        self.on_words = on_words             # short speech that is not a stop: on_words(text) -> True when it used it
        self.act = act                       # False: only tell on_stop; the caller decides what a stop does
        self.paused = False                  # the microphone is closed while another Mirx program listens
        self.heard: list[dict] = []          # what was heard: a stop word as text, anything else as its length only
        self.why_off = ""
        self.listener: Listener | None = None
        self.ready = threading.Event()       # the model is loaded
        self._q: "queue.Queue" = queue.Queue()
        self._quit = threading.Event()
        self._worker: threading.Thread | None = None

    # ----- start and stop -----

    def start(self, microphone: bool = True) -> "VoiceGuard":
        self.why_off = unavailable()
        if not self.why_off and microphone and sys.platform != "win32":
            self.why_off = "the microphone reader is Windows only"
        if self.why_off:
            if sys.platform == "win32":      # here it could listen and does not: show that. Elsewhere the button
                self._muted(True)            # has never listened, and a red one would look like a fault.
            return self
        self._worker = threading.Thread(target=self._loop, name="mirx-voice-guard", daemon=True)
        self._worker.start()
        threading.Thread(target=self._warm, name="mirx-voice-guard-model", daemon=True).start()
        if microphone:
            self.listener = Listener(lambda pcm, t_end: self.feed(pcm, t_end),
                                     is_muted=lambda: self.paused or bool(getattr(self.ov, "muted", False)),
                                     on_hearing=lambda speaking: self._ring(True, speaking),
                                     on_error=self._mic_error, end_ms=END_MS, min_ms=MIN_MS)
            self._ring(True)                 # the microphone button shows that Mirx is listening
            self.listener.early = None       # no early pass: long speech is never transcribed here
            self.listener.seg.end_override = None
            self.listener.start()
        test = os.environ.get("MIRX_VOICE_GUARD_TEST", "")     # "<file.wav>@<seconds>": a recording played into
        if "@" in test:                                        # the guard that long after the start (checks only)
            threading.Thread(target=self._play, args=tuple(test.rsplit("@", 1)), daemon=True).start()
        return self

    def _play(self, path: str, after: str) -> None:
        try:
            import wave
            time.sleep(float(after))
            with wave.open(path, "rb") as w:
                if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
                    raise ValueError("the recording must be 16 kHz, mono, 16-bit")
                pcm = w.readframes(w.getnframes())
            self.ready.wait(20.0)
            self.heard.append({"test_recording": os.path.basename(path), "fed": self.feed(pcm)})
        except Exception as exc:  # noqa: BLE001
            self.heard.append({"test_recording_error": f"{type(exc).__name__}: {exc}"[:120]})

    def pause(self, on: bool) -> None:
        """Close the microphone for a while (another Mirx program is listening), or open it again."""
        self.paused = bool(on)
        if self.listener is not None:
            self._ring(not on)

    def close(self) -> None:
        self._quit.set()
        if self.listener is not None:
            self.listener.stop()
            self._ring(False)

    def _ring(self, live: bool, hearing: bool = False) -> None:
        show = getattr(self.ov, "mic", None)
        if show is not None:
            try:
                show(live, hearing)
            except Exception:  # noqa: BLE001 - a picture on a button never breaks the work
                pass

    @property
    def listening(self) -> bool:
        return not self.why_off and not self._quit.is_set() and not bool(getattr(self.ov, "muted", False))

    @property
    def stop_words(self) -> str:
        """The words that stopped the work, as they were heard; empty when no spoken stop came."""
        return next((str(h.get("text") or "") for h in reversed(self.heard) if h.get("stop")), "")

    def report(self) -> dict:
        return {"on": not self.why_off, "why_off": self.why_off, "heard": self.heard[-12:],
                "mic_open": bool(self.listener is not None and self.listener.mic_open)}

    # ----- the work -----

    def feed(self, pcm: bytes, t_end: float | None = None) -> bool:
        """One finished stretch of speech (16 kHz, 16-bit mono). False when it is too long to be a stop word."""
        seconds = len(pcm) / 2 / RATE
        if seconds > MAX_S:
            self.heard.append({"seconds": round(seconds, 2), "skipped": "long"})
            return False
        self._q.put((pcm, t_end or time.time()))
        return True

    def _muted(self, on: bool) -> None:
        try:
            self.ov.set_muted(on)
        except Exception:  # noqa: BLE001 - a pill that is not there
            pass

    def _mic_error(self, text: str) -> None:
        self.why_off = f"microphone: {text}"[:160]
        self._ring(False)
        self._muted(True)

    def _warm(self) -> None:
        try:
            load_local()
        except Exception as exc:  # noqa: BLE001 - no model: say so on the pill, never break the work
            self.why_off = f"speech model: {type(exc).__name__}: {exc}"[:200]
            self._muted(True)
        finally:
            self.ready.set()

    def _loop(self) -> None:
        while not self._quit.is_set():
            try:
                pcm, t_end = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            if self.paused or getattr(self.ov, "muted", False) or self.why_off:
                continue
            try:
                res = transcribe(pcm)
            except Exception as exc:  # noqa: BLE001
                self.heard.append({"error": f"{type(exc).__name__}: {exc}"[:120]})
                continue
            text = str(res.get("text") or "").strip()
            is_stop = command_of(text)[0] == "stop"
            row = {"seconds": res.get("seconds"), "stt_ms": res.get("ms"), "stop": is_stop,
                   "after_ms": int((time.time() - t_end) * 1000)}
            if is_stop or self.keep_text:
                row["text"] = text[:80]
            if not is_stop:
                if self.on_words is not None and text and not is_noise(text, float(res.get("seconds") or 0.0)):
                    try:
                        if self.on_words(text):
                            row.update(used=True, text=text[:80])      # a command it acted on: that much is logged
                    except Exception:  # noqa: BLE001 - a caller's mistake never ends the listening
                        pass
                self.heard.append(row)
                continue
            self.heard.append(row)
            if self.act:
                self.ov.stop.set()
                if self.takeover is not None:
                    try:
                        self.takeover.brake()
                    except Exception:  # noqa: BLE001
                        pass
                try:
                    self.ov.hide()                     # the note of the step it was on: gone, so the words below show
                    self.ov.state("Stopping", f"heard: {text}"[:70], "paused")
                except Exception:  # noqa: BLE001
                    pass
            if self.on_stop is not None:
                try:
                    self.on_stop(row)
                except Exception:  # noqa: BLE001
                    pass
