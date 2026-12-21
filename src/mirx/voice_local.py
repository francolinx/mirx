"""Voice on the laptop's own microphone (Windows): capture, end-of-speech detection, speech to text.

The microphone is read through winmm (ctypes) at 16 kHz mono; speech segments are found by
loudness against a running noise floor; each finished segment is transcribed ON THIS MACHINE by
Whisper (faster-whisper, `pip install faster-whisper`; model base.en unless MIRX_STT_MODEL says
otherwise), so audio never leaves the laptop. The model is looked for on this machine first (see
`model_on_disk`), so a Hugging Face cache that points at a drive which is not plugged in cannot stop Mirx
from hearing. Fireworks' hosted Whisper is refused for a Nexus-plan
key (403), which is why the local helper is the default. Transcription only: what to DO with the
words is decided by the small grammar below (stop, mute, quit, draw: no model) or by the planner
through Nexus `auto`, never here. While muted, the microphone is closed: nothing is read or kept.
"""

from __future__ import annotations

import io
import math
import os
import re
import sys
import threading
import time
import wave
from array import array
from collections import deque
from pathlib import Path

RATE = 16000
BLOCK = 480                       # samples per block: 30 ms
BLOCK_S = BLOCK / RATE
STT_BASE = "https://audio-turbo.us-virginia-1.direct.fireworks.ai"
STT_MODEL = "whisper-v3-turbo"

# What Whisper tends to write for a cough, a click or room noise. A short segment that transcribes
# to one of these is dropped.
_NOISE_TEXT = {"", "you", "thank you", "thanks", "thanks for watching", "thank you for watching", "bye",
               "okay", "ok", "so", "the", "uh", "um", "hmm", "mm", "oh", "i", "yeah"}

_STOP = {"stop", "stop it", "stop stop", "stop drawing", "stop that", "cancel", "cancel that", "abort",
         "hold on", "wait stop", "stop now", "that's enough", "thats enough", "enough",
         "wait", "wait wait", "hang on", "pause", "halt", "never mind", "nevermind", "forget it", "forget about it"}
_STOP_TAIL = {"it", "now", "that", "please", "drawing", "everything", "there", "stop"}
_STOP_NOT = {"don't", "dont", "do", "not", "never", "won't", "wont", "can't", "cant", "cannot", "didn't", "didnt",
             "doesn't", "doesnt", "non", "to", "the", "a", "bus", "full"}
_MUTE = {"mute", "mute yourself", "mute the mic", "mute the microphone", "mute mic", "stop listening",
         "go on mute", "go mute"}
_QUIT = {"quit", "quit mirx", "exit", "exit mirx", "close mirx", "goodbye mirx", "shut down mirx"}
_REAL = re.compile(r"^(?:(?:turn|switch)\s+(on|off)\s+(?:the\s+)?real(?:[ -]?desktop)?(?:\s+mode)?"
                   r"|(?:turn|switch)\s+(?:the\s+)?real(?:[ -]?desktop)?(?:\s+mode)?\s+(on|off)"
                   r"|real(?:[ -]?desktop)?\s+mode\s+(on|off)|(enable|disable|leave|stop)\s+real(?:[ -]?desktop)?(?:\s+mode)?)$")
_DRAW = re.compile(r"^(?:(?:i want you to|i'd like you to|i would like you to|go ahead and|now)\s+)?"
                   r"(?:draw|paint|sketch)(?:\s+(?:me|us))?\s+(.{2,200})$")
# The name as speech models spell it: Mirx, Mercs, Merks, Mirks, Merx, Murks, Mertz, Merts, Mert (Parakeet writes
# "Mercs" nearly every time). Only as the first word of what was said, where it is an address and not content.
_NAME = r"m[eiu]r(?:e?t[sz]?|[ck]s?|x|ks|cs|z)"
_FILLER = re.compile(r"^(?:please|can you|could you|would you|hey " + _NAME + r"|hey|ok|okay|" + _NAME
                     + r"|so|and)[,\s]+|[\s.!?,]+$")


_FILLER_SAID = re.compile(_FILLER.pattern, re.I)


def stop_phrase(norm: str) -> bool:
    """A short stop said to Mirx by name, however the recogniser spelt the name: "mertz stop", "merks, stop it",
    "stop, mirx", "ok stop now". At most two words before "stop" and none of them a "don't"; after it only
    "it", "now", "that" and the like, or one word that starts like the name. "stop the timer" is a task."""
    words = re.findall(r"[a-z']+", str(norm or "").lower())
    if not words or len(words) > 4 or "stop" not in words:
        return False
    i = words.index("stop")
    lead, tail = words[:i], words[i + 1:]
    if len(lead) > 2 or any(w in _STOP_NOT for w in lead):
        return False
    return all(w in _STOP_TAIL or w[:1] == "m" for w in tail)


def command_of(text: str) -> tuple[str, str]:
    """(kind, argument) for a transcript: stop, mute, quit, draw <what>, window <minimize | maximize |
    restore | desktop>, real <on | off>, continue, remember <a fact>, forget <what>, or task <the words as said>."""
    norm = re.sub(r"\s+", " ", str(text or "").strip().lower())
    said, prev = re.sub(r"\s+", " ", str(text or "").strip()), None      # the same words as they were said, capitals and all
    while prev != norm:
        prev, norm = norm, _FILLER.sub("", norm).strip()
        said = _FILLER_SAID.sub("", said).strip()
    if not norm:
        return "none", ""
    if norm in _STOP or stop_phrase(norm):
        return "stop", ""
    if norm in _MUTE:
        return "mute", ""
    if norm in _QUIT:
        return "quit", ""
    from . import talk
    if talk.is_continue(norm):
        return "continue", ""
    if talk.fact_in(said):
        return "remember", talk.fact_in(said)
    if talk.forget_in(said):
        return "forget", talk.forget_in(said)
    m = _DRAW.match(norm)
    if m:
        return "draw", m.group(1).strip()
    m = _REAL.match(norm)
    if m:                                            # "turn on real mode": the typed box follows; it is never the answer
        word = next(g for g in m.groups() if g)
        return "real", "on" if word in ("on", "enable") else "off"
    if os.environ.get("MIRX_WINDOW_COMMANDS", "1") != "0":
        from .window_cmd import request as window_request
        op = window_request(text) or window_request(norm)   # "minimize the screen", "bring it back", "show the desktop";
                                                     # norm has the name taken off, however it was spelt ("Mercs, ...")
        if op:
            return "window", op
    return "task", str(text).strip()


_DRY = re.compile(r"\b(dry|drawer)(?=\s+(?:a|an|the|me|my|us|some|another)\b)", re.I)


def hear_fix(text: str) -> str:
    """"dry a monkey" is "draw a monkey": the recogniser's usual mishearing of the commonest command."""
    return _DRY.sub(lambda m: "Draw" if m.group(1)[0].isupper() else "draw", str(text or ""))


class StrayCounter:
    """Speech that was not a request for Mirx (a video, a call, people talking in the room, narration).
    `add` returns True when the microphone should be closed: after `limit` such utterances in a row, or
    `seconds` of such speech, so a room is never listened to, or sent anywhere as text, for long.
    limit 0 turns it off."""

    def __init__(self, limit: int = 3, seconds: float = 40.0):
        self.limit, self.seconds = int(limit), float(seconds)
        self.n, self.s = 0, 0.0

    def add(self, seconds: float = 0.0) -> bool:
        self.n += 1
        self.s += max(0.0, float(seconds or 0.0))
        return self.limit > 0 and (self.n >= self.limit or self.s >= self.seconds)

    def reset(self) -> None:
        self.n, self.s = 0, 0.0


LONG_SPEECH_S = 25.0          # speech this long with no pause is not a request: it is not sent anywhere
LONG_SPEECH_WORDS = 70


def too_long(pieces: list[str], seconds: float) -> bool:
    return seconds > LONG_SPEECH_S or sum(len(p.split()) for p in pieces) > LONG_SPEECH_WORDS


def is_noise(text: str, seconds: float) -> bool:
    words = re.sub(r"[^a-z' ]", "", str(text or "").lower()).strip()
    return words in _NOISE_TEXT and (seconds < 1.2 or not words)


def wav_bytes(pcm: bytes, rate: int = RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def rms(block: bytes) -> float:
    a = array("h")
    a.frombytes(block[:len(block) // 2 * 2])
    return math.sqrt(sum(x * x for x in a) / len(a)) if a else 0.0


_local: dict = {"model": None, "name": None, "path": None}
_local_lock = threading.Lock()
_client = None


def stt_backend() -> str:
    """MIRX_STT. local (default): speech is turned into text on this machine and the audio never leaves it;
    Parakeet v3 when it is installed here, else Whisper (see `local_engine`). parakeet / whisper: that one
    and no other. fireworks: Fireworks' hosted Whisper, for keys whose plan includes the audio endpoints
    (a Nexus-plan key is refused there with 403)."""
    return os.environ.get("MIRX_STT", "local").strip().lower()


_parakeet_off: dict = {"why": None}          # set when Parakeet was there but would not run: Whisper takes over


def local_engine() -> str:
    """Which model turns speech into text on this machine: "parakeet" or "whisper".

    Parakeet v3 (src/mirx/stt_parakeet.py) hears ordinary fast speech far better than Whisper base, so it is
    used whenever its files and the sherpa-onnx package are on this machine. Whisper stays as the ears of a
    machine that has neither, and takes over when Parakeet fails to load."""
    want = stt_backend()
    if want == "whisper":
        return "whisper"
    if want == "parakeet":
        return "parakeet"
    if _parakeet_off["why"]:
        return "whisper"
    from . import stt_parakeet
    return "parakeet" if stt_parakeet.ready() else "whisper"


_NEEDED = ("model.bin", "config.json", "tokenizer.json")     # a speech model folder that can be loaded as it is


def own_models_dir() -> Path:
    """Mirx's own folder for models (MIRX_MODELS, else ~/.cache/mirx/models): used when no other cache can be."""
    return Path(os.environ.get("MIRX_MODELS") or (Path.home() / ".cache" / "mirx" / "models"))


def hub_caches() -> list[Path]:
    """The folders a speech model may be in on this machine, in the order they are tried: the Hugging Face
    cache the environment names (HF_HUB_CACHE, HUGGINGFACE_HUB_CACHE, HF_HOME, XDG_CACHE_HOME), the default
    one in the home folder, then Mirx's own. A cache named in the environment may sit on a drive that is not
    there (an external disk, unplugged): it is tried and passed over like any other folder that is missing."""
    env = os.environ
    named = [env.get("HF_HUB_CACHE"), env.get("HUGGINGFACE_HUB_CACHE"),
             str(Path(env["HF_HOME"]) / "hub") if env.get("HF_HOME") else None,
             str(Path(env["XDG_CACHE_HOME"]) / "huggingface" / "hub") if env.get("XDG_CACHE_HOME") else None,
             str(Path.home() / ".cache" / "huggingface" / "hub"), str(own_models_dir())]
    out: list[Path] = []
    for value in named:
        if value and Path(value) not in out:
            out.append(Path(value))
    return out


def _repo_of(name: str) -> str:
    if "/" in name:
        return name
    try:
        from faster_whisper.utils import _MODELS
        if name in _MODELS:
            return str(_MODELS[name])
    except Exception:  # noqa: BLE001 - no table: the usual name
        pass
    return f"Systran/faster-whisper-{name}"


def _whole(folder: Path) -> bool:
    try:
        return folder.is_dir() and all((folder / f).is_file() for f in _NEEDED)
    except OSError:
        return False


def model_on_disk(name: str) -> str | None:
    """The folder of this speech model when it is already on this machine, else None. `name` may be a
    folder itself. The first cache that holds a whole copy wins; nothing is downloaded or written."""
    if _whole(Path(name).expanduser()):
        return str(Path(name).expanduser())
    folder = "models--" + _repo_of(name).replace("/", "--")
    for cache in hub_caches():
        try:
            snaps = cache / folder / "snapshots"
            found = [(s.stat().st_mtime, str(s)) for s in snaps.iterdir() if _whole(s)] if snaps.is_dir() else []
        except OSError:
            continue
        if found:
            return max(found)[1]
    return None


def download_root() -> str | None:
    """Where a speech model that is not on this machine yet is downloaded to: the first cache of
    `hub_caches` that can be written. None when none can (the library's own default is then tried)."""
    for cache in hub_caches():
        try:
            cache.mkdir(parents=True, exist_ok=True)
            if os.access(cache, os.W_OK):
                return str(cache)
        except OSError:
            continue
    return None


def load_local(name: str | None = None):
    """The local Whisper model, loaded once. A copy that is already on this machine is used as it is (no
    network, and no matter where the Hugging Face cache is said to be); only when there is none is it
    downloaded, into a cache folder that exists and can be written."""
    if name is None and local_engine() == "parakeet":
        from . import stt_parakeet
        try:
            rec = stt_parakeet.load()
            with _local_lock:
                _local["model"], _local["name"], _local["path"] = rec, stt_parakeet.NAME, stt_parakeet.loaded_from()
            return rec
        except Exception as exc:  # noqa: BLE001 - asked for by name: say so; found by itself: Whisper takes over
            if stt_backend() == "parakeet":
                raise RuntimeError(f"Parakeet v3 could not be loaded ({type(exc).__name__}: {str(exc)[:160]})") from exc
            _parakeet_off["why"] = f"{type(exc).__name__}: {str(exc)[:160]}"
    name = name or os.environ.get("MIRX_STT_MODEL", "base.en")
    with _local_lock:
        if _local["model"] is None or _local["name"] != name:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise RuntimeError("local speech to text needs the faster-whisper package: "
                                   "pip install faster-whisper (or pip install -e '.[voice]'), or set "
                                   "MIRX_STT=fireworks with a key that includes the audio endpoints") from exc
            opts = {"device": "cpu", "compute_type": "int8", "cpu_threads": max(2, min(8, os.cpu_count() or 4))}
            here, model = model_on_disk(name), None
            if here:
                try:
                    model = WhisperModel(here, **opts)
                except Exception:  # noqa: BLE001 - a broken copy: fetch a fresh one below
                    model = None
            if model is None:
                root = download_root()
                try:
                    model = WhisperModel(name, download_root=root, **opts)
                except Exception as exc:  # noqa: BLE001 - say what was tried, in words a person can act on
                    tried = ", ".join(str(c) for c in hub_caches())
                    raise RuntimeError(f"the speech model {name!r} is not on this machine and could not be "
                                       f"downloaded ({type(exc).__name__}: {str(exc)[:120]}); looked in: {tried}") from exc
                here = model_on_disk(name) or root
            _local["model"], _local["name"], _local["path"] = model, name, here
    return _local["model"]


def transcribe(pcm: bytes, rate: int = RATE) -> dict:
    """Speech to text for one segment: transcription only. Returns text, milliseconds and the model."""
    early = _claim_early(pcm)
    if early is not None:
        return early
    seconds = round(len(pcm) / 2 / rate, 2)
    if stt_backend() == "fireworks":
        global _client
        key = os.environ.get("FIREWORKS_API_KEY")
        if not key:
            raise RuntimeError("FIREWORKS_API_KEY is not set. Put it in .env (never commit it).")
        model = os.environ.get("MIRX_STT_MODEL", STT_MODEL)
        if _client is None:
            from openai import OpenAI
            _client = OpenAI(base_url=os.environ.get("MIRX_STT_BASE_URL", STT_BASE).rstrip("/") + "/v1", api_key=key,
                             timeout=20.0, max_retries=1)
        t0 = time.perf_counter()
        res = _client.audio.transcriptions.create(model=model, file=("speech.wav", wav_bytes(pcm, rate), "audio/wav"),
                                                  language="en", temperature=0)
        text = (getattr(res, "text", None) or (res if isinstance(res, str) else "") or "").strip()
        return {"text": text, "ms": int((time.perf_counter() - t0) * 1000), "model": f"{model} (Fireworks)",
                "seconds": seconds}
    if local_engine() == "parakeet":
        from . import stt_parakeet
        t0 = time.perf_counter()
        try:
            text = hear_fix(stt_parakeet.transcribe(pcm, rate))
            return {"text": text, "ms": int((time.perf_counter() - t0) * 1000),
                    "model": f"{stt_parakeet.NAME} (local)", "seconds": seconds}
        except Exception as exc:  # noqa: BLE001 - asked for by name: fail; found by itself: Whisper from here on
            if stt_backend() == "parakeet":
                raise
            _parakeet_off["why"] = f"{type(exc).__name__}: {str(exc)[:160]}"
    import numpy as np
    model = load_local()
    audio = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768.0
    t0 = time.perf_counter()
    # no opening prompt: Whisper echoes prompt words into what it "hears" (seen live: a sentence from a
    # video came back starting with "Mirx,"). The one known mishearing is fixed in hear_fix instead.
    segments, _info = model.transcribe(audio, language="en", beam_size=1, temperature=0.0,
                                       condition_on_previous_text=False, without_timestamps=True)
    text = hear_fix(" ".join(seg.text.strip() for seg in segments).strip())
    return {"text": text, "ms": int((time.perf_counter() - t0) * 1000),
            "model": f"whisper {_local['name']} (local)", "seconds": seconds}


def sources_from(text: str) -> list[str]:
    """Recording devices out of `pactl list short sources`: microphones first, then the "monitor" of each
    loudspeaker (what the computer itself is playing: used by the check that plays a recorded sentence)."""
    names = [parts[1] for parts in (line.split("\t") for line in str(text or "").splitlines()) if len(parts) > 1]
    return [n for n in names if not n.endswith(".monitor")] + [n for n in names if n.endswith(".monitor")]


def sources_from_pw(dump_text: str) -> list[str]:
    """Recording devices out of `pw-dump` (JSON, one object per PipeWire object): every node whose media.class
    is Audio/Source, named as its description (or its node.name when it has none), microphones before the
    "monitor" of each loudspeaker. Used where `pactl` is not installed, as on the Spark (S-98)."""
    import json
    try:
        objs = json.loads(str(dump_text or "") or "[]")
    except ValueError:
        return []
    names: list[str] = []
    for o in objs if isinstance(objs, list) else []:
        try:
            info = o.get("info") or {}
            props = info.get("props") or {}
            cls = props.get("media.class")
            node = str(props.get("node.name") or "")
            if cls == "Audio/Sink" and node:
                mon = node + ".monitor"                       # what the computer plays, as pactl names it
                if mon not in names:
                    names.append((mon, True))
                continue
            if cls != "Audio/Source":
                continue
            shown = str(props.get("node.description") or node)
            if shown and shown not in names:
                names.append((shown, node.endswith(".monitor")))
        except Exception:  # noqa: BLE001 - one odd object does not stop the list
            continue
    return [n for n, mon in names if not mon] + [n for n, mon in names if mon]


def _arecord_input_device(arecord: str) -> str | None:
    """Which ALSA device name `arecord` uses for the sound server here: `pipewire` or `pulse` when it lists one,
    otherwise its default. The Spark has PipeWire and no PulseAudio: `-D pulse` fails there (S-98)."""
    import subprocess
    try:
        got = subprocess.run([arecord, "-L"], capture_output=True, text=True, timeout=3).stdout or ""
    except Exception:  # noqa: BLE001
        return None
    words = {line.strip() for line in got.splitlines() if line and not line.startswith((" ", "\t"))}
    for dev in ("pipewire", "pulse"):
        if dev in words:
            return dev
    return None


MON_PW_NAME = "mirx-rec"


def monitor_port(listing: str, sink: str) -> str | None:
    """The first output port of a sink's monitor in `pw-link -o` ("<sink>:monitor_FL"), or None."""
    want = str(sink or "") + ":monitor_"
    for line in str(listing or "").splitlines():
        port = line.strip()
        if port.startswith(want):
            return port
    return None


def link_monitor(sink: str, node: str = MON_PW_NAME, tries: int = 12) -> bool:
    """Link a sink's monitor port into a `pw-record` started with autoconnect off (its node name is `node`):
    the only way found on the Spark (PipeWire without pactl, S-98) to record a null sink's monitor."""
    import shutil
    import subprocess
    pw_link = shutil.which("pw-link")
    if not pw_link:
        return False
    for _ in range(max(1, tries)):
        try:
            out = subprocess.run([pw_link, "-o"], capture_output=True, text=True, timeout=3).stdout
            port = monitor_port(out, sink)
            if port:
                done = subprocess.run([pw_link, port, f"{node}:input_MONO"], capture_output=True, timeout=3)
                if done.returncode == 0:
                    return True
        except Exception:  # noqa: BLE001 - try again while the stream comes up
            pass
        time.sleep(0.15)
    return False


def recorder_commands(source: str | None = None) -> list[list[str]]:
    """The programs a Linux desktop already has that can hand over the microphone as plain sound, in the order
    they are tried: PulseAudio's or PipeWire's `parec`, ALSA's `arecord`, PipeWire's `pw-record`. Each writes
    16 kHz mono 16-bit samples to its output and nothing else. No package has to be installed for this, and
    nothing needs the administrator. Where a source is named, `pw-record` goes first: it takes the source by
    name (`--target`), while `arecord` can only be pointed at one through the sound server."""
    import shutil
    out: list[list[str]] = []
    parec, arecord, pw = shutil.which("parec"), shutil.which("arecord"), shutil.which("pw-record")
    if parec:
        out.append([parec, "--format=s16le", f"--rate={RATE}", "--channels=1", "--raw", "--latency-msec=30"]
                   + ([f"--device={source}"] if source else []))
    monitor = bool(source and source.endswith(".monitor"))
    pw_cmd = None
    if pw:
        pw_cmd = [pw, "--format", "s16", "--rate", str(RATE), "--channels", "1"]
        if monitor:                                           # a sink's monitor is a port, not a node: linked by name
            pw_cmd += ["--properties", f"node.autoconnect=false node.name={MON_PW_NAME}"]
        elif source:
            pw_cmd += ["--target", source]
        pw_cmd += ["-"]
    if source and pw_cmd:
        out.append(pw_cmd)
    if arecord:
        dev = _arecord_input_device(arecord)
        out.append([arecord, "-q", "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "1"]
                   + (["-D", dev] if dev else []))             # the chosen source goes in PULSE_SOURCE
    if pw_cmd and not source:
        out.append(pw_cmd)
    return out


def input_devices() -> list[str]:
    """Names of the recording devices this computer offers (the first is not necessarily the default). On
    Linux they are the sound server's sources: from `pactl` when it is installed, else from `pw-dump` (the
    Spark has PipeWire without the PulseAudio tools, S-98); on a Mac the default device is used and none are
    listed."""
    if sys.platform.startswith("linux"):
        import shutil
        import subprocess
        pactl = shutil.which("pactl")
        if pactl:
            try:
                got = subprocess.run([pactl, "list", "short", "sources"], capture_output=True, text=True, timeout=4)
                return sources_from(got.stdout)
            except Exception:  # noqa: BLE001
                return []
        pw_dump = shutil.which("pw-dump")
        if pw_dump:
            try:
                got = subprocess.run([pw_dump], capture_output=True, text=True, timeout=4)
                return sources_from_pw(got.stdout)
            except Exception:  # noqa: BLE001
                return []
        return []
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    class _Caps(ctypes.Structure):
        _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                    ("szPname", wintypes.WCHAR * 32), ("dwFormats", wintypes.DWORD), ("wChannels", wintypes.WORD),
                    ("wReserved1", wintypes.WORD)]

    mm = ctypes.WinDLL("winmm")
    mm.waveInGetDevCapsW.argtypes = [ctypes.c_size_t, ctypes.POINTER(_Caps), wintypes.UINT]
    names = []
    for i in range(int(mm.waveInGetNumDevs())):
        caps = _Caps()
        if mm.waveInGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            names.append(caps.szPname)
    return names


MIC_FLOOR = 80.0     # the quietest sound that can count as speech (16-bit RMS) when the room itself is silent


def mic_floor() -> float:
    """MIRX_MIC_FLOOR overrides it: lower for a very quiet voice, higher for a room full of small noises."""
    try:
        return max(10.0, float(os.environ.get("MIRX_MIC_FLOOR", "") or MIC_FLOOR))
    except ValueError:
        return MIC_FLOOR


class Segmenter:
    """Loudness-based end-of-speech detection over 30 ms blocks. Pure logic: feed(block) returns a
    finished segment (bytes) or None. The noise floor follows the room while nobody is speaking.

    Sound counts as speech when it is louder than three times the room's own noise, and louder than
    `floor`. The floor was 300 at first, which suits a voice close to the microphone; a voice from an
    arm's length away, or kept low at night, reaches a laptop's microphone at 150 to 450 and was thrown
    away as background (seen live: a whole request left no trace but its loudness). It is 80 now. The
    room's noise is followed down at once and up only slowly, so quiet speech is never mistaken for a
    louder room and does not raise the bar against itself."""

    def __init__(self, floor: float | None = None, start_ms: int = 90, end_ms: int = 600, pre_ms: int = 300,
                 min_ms: int = 300, max_s: float = 20.0):
        self.floor = mic_floor() if floor is None else float(floor)
        self.start_n = max(1, round(start_ms / 1000 / BLOCK_S))
        self.end_n = max(1, round(end_ms / 1000 / BLOCK_S))
        self.min_n = max(1, round(min_ms / 1000 / BLOCK_S))
        self.max_n = int(max_s / BLOCK_S)
        self.ring: deque = deque(maxlen=max(1, round(pre_ms / 1000 / BLOCK_S)))
        self.noise = 120.0
        self.speaking = False
        self.level = 0.0
        self._hot = self._quiet = self._voiced = 0
        self._buf: list[bytes] = []
        self.end_override: int | None = None      # blocks of quiet that end THIS segment (EarlyStt sets it)
        self.starts = self.short = 0              # stretches of sound that began; those dropped as too short

    def reset(self) -> None:
        self.speaking = False
        self._hot = self._quiet = self._voiced = 0
        self._buf = []
        self.end_override = None
        self.ring.clear()

    @property
    def quiet_blocks(self) -> int:
        return self._quiet

    @property
    def voiced_blocks(self) -> int:
        return self._voiced

    def snapshot(self) -> bytes:
        """What has been said so far in the segment in progress, without its trailing quiet."""
        buf = self._buf
        return b"".join(buf[:max(1, len(buf) - max(0, self._quiet - 4))])

    def feed(self, block: bytes) -> bytes | None:
        level = self.level = rms(block)
        gate = max(self.floor, self.noise * 3.0)
        if not self.speaking:
            self.ring.append(block)
            if level > gate:
                self._hot += 1
            else:
                self._hot = 0
                # down at once (a quieter room), up slowly (about 8 s): a few quiet words are not the room
                self.noise += (0.05 if level < self.noise else 0.004) * (level - self.noise)
            if self._hot >= self.start_n:
                self.speaking, self._buf = True, list(self.ring)
                self._quiet, self._voiced = 0, self._hot
                self.starts += 1
            return None
        self._buf.append(block)
        # a steady noise is not speech: the floor creeps up under a long "utterance" until it ends
        self.noise += 0.0015 * (level - self.noise)
        gate = max(self.floor, self.noise * 3.0)
        if level > gate * 0.6:
            self._quiet = 0
            self._voiced += 1
        else:
            self._quiet += 1
        if self._quiet >= (self.end_override or self.end_n) or len(self._buf) >= self.max_n:
            voiced, buf, quiet = self._voiced, self._buf, self._quiet
            self.reset()
            if voiced >= self.min_n:
                return b"".join(buf[:max(1, len(buf) - max(0, quiet - 4))])
            self.short += 1
        return None


class Mic:
    """The default recording device through winmm, 16 kHz mono 16-bit, in 30 ms blocks."""

    def __init__(self, blocks: int = 12, device: int | None = None):
        if sys.platform != "win32":
            raise RuntimeError("the laptop microphone reader is Windows only")
        self.device = 0xFFFFFFFF if device is None else int(device)      # none: the Windows default
        import ctypes
        from ctypes import wintypes
        self._ct = ctypes

        class _Fmt(ctypes.Structure):
            _pack_ = 1
            _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD),
                        ("nSamplesPerSec", wintypes.DWORD), ("nAvgBytesPerSec", wintypes.DWORD),
                        ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD), ("cbSize", wintypes.WORD)]

        class _Hdr(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                        ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t),
                        ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
                        ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]

        self._Hdr = _Hdr
        self.mm = ctypes.WinDLL("winmm")
        self.k32 = ctypes.WinDLL("kernel32")
        self.k32.CreateEventW.restype = ctypes.c_void_p
        self.k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, ctypes.c_wchar_p]
        self.k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        self.k32.CloseHandle.argtypes = [ctypes.c_void_p]
        P = ctypes.POINTER
        self.mm.waveInOpen.argtypes = [P(ctypes.c_void_p), wintypes.UINT, P(_Fmt), ctypes.c_size_t,
                                       ctypes.c_size_t, wintypes.DWORD]
        for fn in ("waveInPrepareHeader", "waveInAddBuffer", "waveInUnprepareHeader"):
            getattr(self.mm, fn).argtypes = [ctypes.c_void_p, P(_Hdr), wintypes.UINT]
        for fn in ("waveInStart", "waveInStop", "waveInReset", "waveInClose"):
            getattr(self.mm, fn).argtypes = [ctypes.c_void_p]
        self.fmt = _Fmt(1, 1, RATE, RATE * 2, 2, 16, 0)
        self.event = self.k32.CreateEventW(None, False, False, None)
        self.handle = ctypes.c_void_p()
        self.bufs = [ctypes.create_string_buffer(BLOCK * 2) for _ in range(blocks)]
        self.hdrs = [_Hdr() for _ in range(blocks)]
        self._next = 0
        self.open = False

    def start(self) -> "Mic":
        ct = self._ct
        err = self.mm.waveInOpen(ct.byref(self.handle), self.device, ct.byref(self.fmt), self.event, 0, 0x00050000)
        if err:
            raise RuntimeError(f"the microphone could not be opened (winmm error {err}); check that a recording "
                               f"device is on and that desktop apps may use the microphone")
        self.open = True
        for buf, hdr in zip(self.bufs, self.hdrs):
            hdr.lpData = ct.cast(buf, ct.c_void_p)
            hdr.dwBufferLength = BLOCK * 2
            hdr.dwFlags = 0
            self.mm.waveInPrepareHeader(self.handle, ct.byref(hdr), ct.sizeof(hdr))
            self.mm.waveInAddBuffer(self.handle, ct.byref(hdr), ct.sizeof(hdr))
        self.mm.waveInStart(self.handle)
        return self

    def read(self, timeout: float = 0.2) -> list[bytes]:
        """The blocks recorded since the last call (waits up to `timeout` for the first one)."""
        ct = self._ct
        out: list[bytes] = []
        if not self.hdrs[self._next].dwFlags & 1:
            self.k32.WaitForSingleObject(self.event, int(timeout * 1000))
        while self.hdrs[self._next].dwFlags & 1:               # WHDR_DONE, in the order they were queued
            hdr = self.hdrs[self._next]
            if hdr.dwBytesRecorded:
                out.append(ct.string_at(hdr.lpData, hdr.dwBytesRecorded))
            hdr.dwBytesRecorded = 0
            self.mm.waveInAddBuffer(self.handle, ct.byref(hdr), ct.sizeof(hdr))
            self._next = (self._next + 1) % len(self.hdrs)
            if len(out) >= len(self.hdrs):
                break
        return out

    def close(self) -> None:
        if not self.open:
            return
        ct = self._ct
        self.open = False
        self.mm.waveInReset(self.handle)
        for hdr in self.hdrs:
            self.mm.waveInUnprepareHeader(self.handle, ct.byref(hdr), ct.sizeof(hdr))
        self.mm.waveInClose(self.handle)
        self.k32.CloseHandle(self.event)


class MicPort:
    """The default recording device on a Mac, through PortAudio (the `sounddevice` package): 16 kHz mono
    16-bit in 30 ms blocks, the same as the Windows reader gives. Nothing is kept and nothing leaves the
    computer here: the blocks go to the segmenter and the local speech model. On Linux it is used only when
    no recorder program is there (`MicPipe`). (Not yet run on a Mac.)"""

    def __init__(self, blocks: int = 12, device: int | None = None):
        try:
            import sounddevice as sd
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("the microphone reader needs the sounddevice package here: pip install sounddevice "
                               f"({type(exc).__name__})") from exc
        import queue as _queue
        self.sd, self.device, self.max = sd, device, max(4, int(blocks))
        self.q: "_queue.Queue[bytes]" = _queue.Queue(maxsize=400)
        self._empty = _queue.Empty
        self._full = _queue.Full
        self.stream = None
        self.open = False

    def start(self) -> "MicPort":
        def got(indata, _frames, _time, _status) -> None:
            try:
                self.q.put_nowait(bytes(indata))
            except self._full:
                pass                                          # nobody is reading: the oldest sound is not kept
        try:
            self.stream = self.sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK,
                                                 device=self.device, callback=got)
            self.stream.start()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"the microphone could not be opened ({type(exc).__name__}: {exc}); check that a "
                               f"recording device is on and that this program may use the microphone") from exc
        self.open = True
        return self

    def read(self, timeout: float = 0.2) -> list[bytes]:
        out: list[bytes] = []
        try:
            out.append(self.q.get(timeout=timeout))
        except self._empty:
            return out
        while len(out) < self.max:
            try:
                out.append(self.q.get_nowait())
            except self._empty:
                break
        return out

    def close(self) -> None:
        if not self.open:
            return
        self.open = False
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:  # noqa: BLE001
            pass


class MicPipe:
    """The microphone on Linux, read from a recorder program the desktop already has (`recorder_commands`):
    16 kHz mono 16-bit in 30 ms blocks, the same as the other readers give. The Spark showed why: PortAudio is
    a system package there, and installing one needs the administrator; these programs are already present.
    Nothing is kept and nothing leaves the computer: the blocks go to the segmenter and the local speech model.
    `device` is a number from `input_devices()`, a source's name, or None for the default microphone."""

    def __init__(self, blocks: int = 12, device=None):
        import queue as _queue
        names = input_devices() if isinstance(device, int) else []
        self.source = (names[device] if isinstance(device, int) and 0 <= device < len(names)
                       else (str(device) if isinstance(device, str) and device else None))
        self.max = max(4, int(blocks))
        self.q: "_queue.Queue[bytes]" = _queue.Queue(maxsize=400)
        self._empty, self._full = _queue.Empty, _queue.Full
        self.proc = None
        self.program = ""
        self.open = False

    def _pump(self, proc) -> None:
        want = BLOCK * 2
        buf = bytearray()
        while self.open and proc.poll() is None:
            data = proc.stdout.read(want - len(buf))
            if not data:                                       # the recorder ended
                break
            buf += data                                        # a pipe hands over what is ready, often less than asked
            while len(buf) >= want:
                block = bytes(buf[:want])
                del buf[:want]
                try:
                    self.q.put_nowait(block)
                except self._full:
                    pass                                       # nobody is reading: the oldest sound is not kept

    def start(self) -> "MicPipe":
        import subprocess
        import threading
        commands = recorder_commands(self.source)
        if not commands:
            raise RuntimeError("no recorder program was found here (parec, arecord or pw-record), so the "
                               "microphone cannot be read")
        env = dict(os.environ)
        if self.source:
            env["PULSE_SOURCE"] = self.source
        why = ""
        for cmd in commands:
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        stdin=subprocess.DEVNULL, env=env, bufsize=0)
            except Exception as exc:  # noqa: BLE001
                why = f"{os.path.basename(cmd[0])}: {type(exc).__name__}"
                continue
            time.sleep(0.35)                                   # one that cannot open the device ends at once
            if proc.poll() is not None:
                why = f"{os.path.basename(cmd[0])} ended at once (code {proc.returncode})"
                continue
            if os.path.basename(cmd[0]) == "pw-record" and self.source and self.source.endswith(".monitor"):
                if not link_monitor(self.source[:-len(".monitor")]):
                    proc.kill()
                    why = "pw-record started but the monitor of the loudspeaker was not linked"
                    continue
            self.proc, self.program, self.open = proc, os.path.basename(cmd[0]), True
            threading.Thread(target=self._pump, args=(proc,), daemon=True).start()
            return self
        raise RuntimeError(f"the microphone could not be opened ({why}); check that a recording device is on")

    def read(self, timeout: float = 0.2) -> list[bytes]:
        out: list[bytes] = []
        try:
            out.append(self.q.get(timeout=timeout))
        except self._empty:
            return out
        while len(out) < self.max:
            try:
                out.append(self.q.get_nowait())
            except self._empty:
                break
        return out

    def close(self) -> None:
        if not self.open:
            return
        self.open = False
        try:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=1.5)
            except Exception:  # noqa: BLE001
                self.proc.kill()
        except Exception:  # noqa: BLE001
            pass


def open_mic(device=None):
    """The microphone reader for this system (not started yet): winmm on Windows, a recorder program the
    desktop already has on Linux, PortAudio on a Mac (and on Linux when no such program is there)."""
    if sys.platform == "win32":
        return Mic(device=device)
    if sys.platform.startswith("linux") and recorder_commands():
        return MicPipe(device=device)
    return MicPort(device=device if isinstance(device, int) else None)


def pick_device() -> int | None:
    """The recording device to use: MIRX_MIC may hold its number (as listed by --mic-check) or part of
    its name; unset means the Windows default recording device."""
    want = os.environ.get("MIRX_MIC", "").strip()
    if not want:
        return None
    if want.isdigit():
        return int(want)
    for i, name in enumerate(input_devices()):
        if want.lower() in name.lower():
            return i
    return None


def listed_or_default() -> list[tuple]:
    """(device, name) for every recording device that can be named, or the default one alone where none can
    (a Mac, or Linux without `pactl`)."""
    names = input_devices()
    if names or sys.platform == "win32":
        return list(enumerate(names))
    return [(None, "default")]


def device_levels(seconds: float = 1.5) -> list[dict]:
    """Loudness heard on each recording device for a moment (nothing kept): which microphone is live."""
    out = []
    for i, name in listed_or_default():
        row = {"device": i, "name": name}
        try:
            mic = open_mic(i).start()
            if getattr(mic, "program", ""):
                row["through"] = mic.program
        except Exception as exc:  # noqa: BLE001
            row["error"] = str(exc)[:80]
            out.append(row)
            continue
        levels, end = [], time.time() + seconds
        try:
            while time.time() < end:
                levels += [rms(b) for b in mic.read(0.2)]
        finally:
            mic.close()
        levels.sort()
        row.update(blocks=len(levels), median=round(levels[len(levels) // 2], 1) if levels else None,
                   max=round(levels[-1], 1) if levels else None)
        out.append(row)
    return out


# ---------- early transcription and a wait that follows the words (MIRX_STT_EARLY=0 turns it off) ----------
# Design after Echo / Freefall's early transcription and adaptive end of turn (docs/THIRD_PARTY.md);
# written here from scratch, no code copied. Speech to text starts once the speaker has been quiet for
# EARLY_MS, while the segmenter is still waiting to be sure the sentence is over. If only quiet follows,
# that transcript is the answer and the wait costs nothing extra; if the speaker goes on, it is thrown
# away. The early words also set how long to wait: a finished request closes sooner, a sentence that
# stops on "and" or "the" is given longer.
EARLY_MS, FAST_END_MS, HOLD_END_MS = 250, 360, 850
_DANGLING = {"and", "then", "to", "the", "a", "an", "in", "on", "with", "for", "of", "my", "your", "this", "that",
             "or", "but", "into", "at", "from", "so", "also", "open", "click", "type", "press", "draw", "write",
             "make", "put", "add"}
_early_offer: dict = {"key": None, "job": None}


def early_enabled() -> bool:
    """Early transcription is part of the build for speech to text on this machine; MIRX_STT_EARLY=0 turns
    it off. With the hosted backend it stays off unless MIRX_STT_EARLY=1 (a dropped early run would be a
    second paid call)."""
    value = os.environ.get("MIRX_STT_EARLY", "").strip().lower()
    if value in ("0", "off", "false", "no"):
        return False
    if value in ("1", "on", "true", "yes"):
        return True
    return stt_backend() == "local"


def end_ms_for(text: str, voiced_ms: float, base_ms: int = 600) -> int:
    """How long the quiet must last before these words count as a whole request."""
    raw = str(text or "").strip()
    words = re.findall(r"[a-z0-9']+", raw.lower())
    if not words:
        return base_ms
    if command_of(raw)[0] in ("stop", "mute", "quit", "window"):
        return FAST_END_MS
    if raw.endswith((",", ";", ":", "...", "-")) or words[-1] in _DANGLING:
        return HOLD_END_MS
    if len(words) >= 4 and voiced_ms >= 900:
        return FAST_END_MS
    return base_ms                    # two or three words ("open Notepad"): leave room for "and type ..."


def _claim_early(pcm: bytes) -> dict | None:
    """The early transcript for exactly this finished segment, when one was started and still stands."""
    if _early_offer["key"] is None or _early_offer["key"] != (len(pcm), hash(pcm)):
        return None
    job, _early_offer["key"], _early_offer["job"] = _early_offer["job"], None, None
    job["done"].wait(15.0)
    res = job.get("result")
    return {**res, "early": True} if res and res.get("text") is not None and not job.get("error") else None


class EarlyStt:
    """Drives early transcription for one Segmenter. Call after_feed(result of seg.feed) for every block."""

    def __init__(self, seg: "Segmenter", fn=None, early_ms: int = EARLY_MS, threaded: bool = True):
        self.seg, self.fn, self.threaded = seg, fn, threaded
        self.early_n = max(1, round(early_ms / 1000 / BLOCK_S))
        self.job: dict | None = None
        self.started = self.used = self.dropped = 0

    def _run(self, job: dict) -> None:
        try:
            job["result"] = (self.fn or transcribe)(job["pcm"])
        except Exception as exc:  # noqa: BLE001 - a failed early run only means the normal one happens
            job["error"] = str(exc)
        finally:
            job["done"].set()

    def after_feed(self, done: bytes | None) -> None:
        seg, job = self.seg, self.job
        if done is not None:                                  # the segment closed
            if job is not None:
                _early_offer["key"], _early_offer["job"] = (len(done), hash(done)), job
                self.used += 1
            self.job = None
            return
        if not seg.speaking:
            self.job = None
            return
        if job is not None and seg.quiet_blocks == 0:         # the speaker went on: the early words are stale
            self.job, seg.end_override = None, None
            self.dropped += 1
            return
        if job is None and seg.quiet_blocks == self.early_n and seg.voiced_blocks >= seg.min_n:
            job = self.job = {"pcm": seg.snapshot(), "done": threading.Event(), "voiced_ms": seg.voiced_blocks * BLOCK_S * 1000}
            self.started += 1
            if self.threaded:
                threading.Thread(target=self._run, args=(job,), name="mirx-stt-early", daemon=True).start()
            else:
                self._run(job)
        if job is not None and not job.get("applied") and job["done"].is_set():
            job["applied"] = True
            text = (job.get("result") or {}).get("text") or ""
            if text and not job.get("error"):
                wait_ms = end_ms_for(text, job["voiced_ms"], round(seg.end_n * BLOCK_S * 1000))
                seg.end_override = max(self.early_n + 1, round(wait_ms / 1000 / BLOCK_S))


class Listener(threading.Thread):
    """Reads the microphone and calls `on_segment(pcm, t_end)` for each finished stretch of speech.
    While `is_muted()` is true the microphone is CLOSED (Windows shows no microphone in use) and
    nothing builds up; it is opened again on unmute. `on_error(text)` is told when it cannot be opened."""

    def __init__(self, on_segment, is_muted=None, on_hearing=None, on_error=None, on_level=None,
                 device: int | None = None, **segmenter):
        super().__init__(name="mirx-mic", daemon=True)
        self.on_segment, self.is_muted, self.on_hearing = on_segment, is_muted or (lambda: False), on_hearing
        self.on_error, self.on_level, self.device = on_error, on_level, device
        self.seg = Segmenter(**segmenter)
        self.early = EarlyStt(self.seg) if early_enabled() else None
        self.early_error: str | None = None
        self.error: str | None = None
        self.level = 0.0
        self.blocks = 0
        self.mic_open = False
        self._stop_evt = threading.Event()

    def stop(self) -> None:
        self._stop_evt.set()

    def _tell(self, fn, *args) -> None:
        if fn is not None:
            try:
                fn(*args)
            except Exception:  # noqa: BLE001 - a callback never ends the listener
                pass

    def run(self) -> None:
        mic, was = None, False
        peak, since = 0.0, time.time()
        try:
            while not self._stop_evt.is_set():
                if self.is_muted():
                    if mic is not None:
                        mic.close()
                        mic, self.mic_open = None, False
                        self.seg.reset()
                        self.level, was = 0.0, False
                    time.sleep(0.1)
                    continue
                if mic is None:
                    try:
                        mic = open_mic(self.device).start()
                        self.mic_open, self.error = True, None
                        peak, since = 0.0, time.time()
                    except Exception as exc:  # noqa: BLE001 - no microphone: say so, try again later
                        mic = None
                        if self.error != str(exc):
                            self.error = str(exc)
                            self._tell(self.on_error, self.error)
                        time.sleep(1.5)
                        continue
                try:
                    blocks = list(mic.read(0.2))
                except Exception as exc:  # noqa: BLE001 - a read that fails (device gone, permission) never ends listening
                    try:
                        mic.close()
                    except Exception:  # noqa: BLE001
                        pass
                    mic, self.mic_open = None, False
                    if self.error != str(exc):
                        self.error = str(exc)
                        self._tell(self.on_error, self.error)
                    time.sleep(1.5)
                    continue
                for block in blocks:
                    self.blocks += 1
                    done = self.seg.feed(block)
                    if self.early is not None:
                        try:
                            self.early.after_feed(done)
                        except Exception as exc:  # noqa: BLE001 - the early path may fail; listening may not
                            self.early, self.seg.end_override = None, None
                            self.early_error = str(exc)
                    self.level = self.seg.level
                    peak = max(peak, self.level)
                    if time.time() - since >= 5.0:          # every 5 s: how loud the loudest moment was
                        self._tell(self.on_level, round(peak, 1), round(self.seg.noise, 1))
                        peak, since = 0.0, time.time()
                    if self.seg.speaking != was:
                        was = self.seg.speaking
                        self._tell(self.on_hearing, was)
                    if done is not None:
                        self._tell(self.on_segment, done, time.time())
        finally:
            if mic is not None:
                mic.close()
            self.mic_open = False
