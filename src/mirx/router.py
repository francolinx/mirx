"""Router client: the ONLY place a model is called. Every call goes to Nexus Auto and is logged.

OpenAI-compatible endpoint, model id "auto". The served model is read back from the
response and written to the ledger: that is the evidence of which model did which step.
"""

from __future__ import annotations

import os
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

from .ledger import MODEL_KINDS, Ledger
from .paths import config_dir

DEFAULT_BASE_URL = "https://api.fireworks.ai/inference/v1"
TEXT_DEADLINE_S = 2.5          # part C1: default deadline to the first token for a text call
PICTURE_DEADLINE_S = 6.0       # part C1: default deadline for a picture call


def deadline_enabled() -> bool:
    """MIRX_DEADLINE=0 turns the C1 deadlines off (used to measure before/after)."""
    return os.environ.get("MIRX_DEADLINE", "1") != "0"


def default_deadline(picture: bool = False) -> float | None:
    return (PICTURE_DEADLINE_S if picture else TEXT_DEADLINE_S) if deadline_enabled() else None
MODEL = "auto"
PRICES_FILE = config_dir() / "prices.toml"


def fa_level() -> int:
    """Time-to-first-action condition (docs/fleet/LIVE_LOOP.md Work 1, H05). Conditions are cumulative:
    1 = as before; 2 = +warm connection (keep-alive after 30 s idle); 3 = +observe early;
    4 = +cache-friendly prompt; 5 = +short first step (4 and 5 both on).
    6 = the kept default: 2 + 3 + 5, without the cache-friendly prompt (4), which made the tuning set
    worse on the Injection-page tasks (t20/t23, 4 tasks 4.8k -> 9.4k tokens, 2/4 passed) and so was
    not kept. Set MIRX_FA=1..5 to reproduce the measurement conditions."""
    raw = os.environ.get("MIRX_FA")
    if raw is None:
        return 6
    try:
        return max(1, min(6, int(raw)))
    except ValueError:
        return 6


def cache_prompt_enabled() -> bool:
    """Cache-friendly prompt order is measured only under conditions 4 and 5; off by default (6)."""
    return 4 <= fa_level() <= 5


class DeadlineMissed(TimeoutError):
    """A call did not answer before its deadline. It was cancelled and logged as `deadline_missed`."""


def _is_timeout(exc: BaseException) -> bool:
    return isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower()


@dataclass
class RouteResult:
    text: str
    served_model: str
    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int
    latency_ms: int
    cost_usd: float | None


def load_prices(path: str | Path | None = None) -> dict:
    """Optional {model: {input, output, cached_input}} in USD per 1M tokens. {} if absent."""
    path = Path(path) if path else PRICES_FILE
    if not path.exists():
        return {}
    with path.open("rb") as fh:
        return tomllib.load(fh).get("prices", {})


def cost_of(prices: dict, model: str, prompt: int, completion: int, cached: int = 0) -> float | None:
    p = prices.get(model)
    if not p:
        return None
    fresh = max(prompt - cached, 0)
    return round(
        fresh / 1e6 * p["input"] + cached / 1e6 * p.get("cached_input", p["input"]) + completion / 1e6 * p["output"],
        8,
    )


def _usage(resp: Any) -> tuple[int, int, int]:
    u = getattr(resp, "usage", None)
    prompt = int(getattr(u, "prompt_tokens", 0) or 0)
    completion = int(getattr(u, "completion_tokens", 0) or 0)
    details = getattr(u, "prompt_tokens_details", None)
    cached = int(getattr(details, "cached_tokens", 0) or 0)
    return prompt, completion, cached


class Router:
    def __init__(self, ledger: Ledger, client: Any = None, prices: dict | None = None):
        self.ledger = ledger
        self.prices = load_prices() if prices is None else prices
        self._client = client
        self._last_call_at: float | None = None

    def warm(self) -> None:
        """Level 2+: if the connection has been idle more than 30 s, send one tiny keep-alive call so
        the next planner call does not pay connection setup. Logged like any model call."""
        if fa_level() < 2 or self._last_call_at is None or time.time() - self._last_call_at <= 30:
            return
        t0 = time.perf_counter()
        try:
            resp = self.client.chat.completions.create(
                model=MODEL, messages=[{"role": "user", "content": "ok"}], max_tokens=4, reasoning_effort="low")
        except Exception:  # noqa: BLE001 - a failed keep-alive must never break a real call
            return
        served = getattr(resp, "model", None) or MODEL
        p, c, cached = _usage(resp)
        self._last_call_at = time.time()
        self._log("plan", None, "keep-alive", served, p, c, cached,
                  int((time.perf_counter() - t0) * 1000), note="keep-alive (idle > 30 s)")

    @property
    def client(self):
        if self._client is None:
            key = os.environ.get("FIREWORKS_API_KEY")
            if not key:
                raise RuntimeError("FIREWORKS_API_KEY is not set. Put it in .env (never commit it); "
                                   "`python scripts/first_run.py --check` checks the key.")
            try:
                from openai import OpenAI  # lazy: tests need neither SDK nor key
            except ImportError as exc:
                raise RuntimeError("model calls need the openai package: pip install -e '.[llm]'") from exc
            # a stalled connection must not hang a task for the SDK's 10-minute default
            self._client = OpenAI(base_url=os.environ.get("NEXUS_BASE_URL", DEFAULT_BASE_URL), api_key=key,
                                  timeout=60.0, max_retries=2)
        return self._client

    def _log(self, kind, task_id, label, served, p, c, cached, ms, note=None, timing=None,
             ttft_ms=None) -> float | None:
        cost = cost_of(self.prices, served, p, c, cached)
        self.ledger.record(
            task_id=task_id, kind=kind, requested_model=MODEL, served_model=served,
            prompt_tokens=p, completion_tokens=c, cached_tokens=cached,
            latency_ms=ms, ttft_ms=ttft_ms, cost_usd=cost, command=label, note=note,
            timing=dict(timing) if timing else None,
        )
        return cost

    def call(self, kind: str, messages: list[dict], *, task_id: str | None = None,
             label: str | None = None, deadline_s: float | None = None, **params: Any) -> RouteResult:
        """One non-streamed completion (decisions, extraction, strategy).

        `deadline_s` (part C1): if the call has not answered by then it is cancelled, logged with the
        note `deadline_missed` and DeadlineMissed is raised; the caller picks the fallback."""
        if kind not in MODEL_KINDS:
            raise ValueError(f"kind must be one of {MODEL_KINDS}")
        self.warm()
        t0 = time.perf_counter()
        client = self.client
        if deadline_s is not None:
            params.setdefault("timeout", deadline_s)
            if hasattr(client, "with_options"):
                client = client.with_options(max_retries=0, timeout=deadline_s)
        try:
            resp = client.chat.completions.create(model=MODEL, messages=messages, **params)
        except Exception as exc:  # noqa: BLE001
            if deadline_s is not None and _is_timeout(exc):
                self._last_call_at = time.time()
                self._log(kind, task_id, label or kind, MODEL, 0, 0, 0,
                          int((time.perf_counter() - t0) * 1000), note="deadline_missed")
                raise DeadlineMissed(f"{label or kind}: no answer within {deadline_s} s") from exc
            raise
        self._last_call_at = time.time()
        ms = int((time.perf_counter() - t0) * 1000)
        p, c, cached = _usage(resp)
        served = getattr(resp, "model", None) or MODEL
        text = resp.choices[0].message.content or ""
        cost = self._log(kind, task_id, label or kind, served, p, c, cached, ms, ttft_ms=ms)
        return RouteResult(text, served, p, c, cached, ms, cost)

    def chat(self, kind: str, messages: list[dict], **kwargs: Any) -> RouteResult:
        """Non-streamed completion with the same deadline rule as `call` (part C1 names this `chat`)."""
        return self.call(kind, messages, **kwargs)

    def stream_json(self, messages: list[dict], parse, *, task_id: str | None = None,
                    label: str = "locate", kind: str = "decide", deadline_s: float | None = None,
                    **params: Any):
        """Part D1: one streamed call that answers with a small JSON object. Returns parse(buffer) as
        soon as it is not None, WITHOUT waiting for the end of the stream. The rest of the stream is
        drained in a daemon thread so the ledger row still carries the full token usage. Returns None
        when the stream ends without a parseable answer; raises DeadlineMissed on a missed deadline."""
        if kind not in MODEL_KINDS:
            raise ValueError(f"kind must be one of {MODEL_KINDS}")
        import threading
        self.warm()
        t0 = time.perf_counter()
        client = self.client
        if deadline_s is not None:
            params.setdefault("timeout", deadline_s)
            if hasattr(client, "with_options"):
                client = client.with_options(max_retries=0, timeout=deadline_s)
        try:
            stream = client.chat.completions.create(
                model=MODEL, messages=messages, stream=True,
                stream_options={"include_usage": True}, **params,
            )
        except Exception as exc:  # noqa: BLE001 - a timeout before the stream opens is a missed deadline
            if deadline_s is not None and _is_timeout(exc):
                self._last_call_at = time.time()
                self._log(kind, task_id, label, MODEL, 0, 0, 0,
                          int((time.perf_counter() - t0) * 1000), note="deadline_missed")
                raise DeadlineMissed(f"{label}: no answer within {deadline_s} s") from exc
            raise
        self._last_call_at = time.time()
        it = iter(stream)
        state = {"buf": "", "served": MODEL, "usage": (0, 0, 0), "missed": False, "first_token_at": None}

        def absorb(chunk):
            if state["first_token_at"] is None:
                state["first_token_at"] = time.perf_counter()
            state["served"] = getattr(chunk, "model", None) or state["served"]
            if getattr(chunk, "usage", None):
                state["usage"] = _usage(chunk)
            for choice in getattr(chunk, "choices", None) or []:
                state["buf"] += getattr(choice.delta, "content", None) or ""

        def log():
            self._last_call_at = time.time()
            ttft = int((state["first_token_at"] - t0) * 1000) if state["first_token_at"] else None
            self._log(kind, task_id, label, state["served"], *state["usage"],
                      int((time.perf_counter() - t0) * 1000),
                      note="deadline_missed" if state["missed"] else None, ttft_ms=ttft)

        def drain():
            try:
                for chunk in it:
                    absorb(chunk)
            except Exception:  # noqa: BLE001 - the answer was already returned
                pass
            finally:
                log()

        try:
            while True:
                if deadline_s is not None and time.perf_counter() - t0 > deadline_s:
                    state["missed"] = True
                    raise DeadlineMissed(f"{label}: no answer within {deadline_s} s")
                try:
                    chunk = next(it)
                except StopIteration:
                    break
                except Exception as exc:  # noqa: BLE001
                    if deadline_s is not None and _is_timeout(exc):
                        state["missed"] = True
                        raise DeadlineMissed(f"{label}: no answer within {deadline_s} s") from exc
                    raise
                absorb(chunk)
                got = parse(state["buf"])
                if got is not None:
                    threading.Thread(target=drain, name="mirx-drain", daemon=True).start()
                    return got
        except BaseException:
            try:
                stream.close()
            except Exception:  # noqa: BLE001
                pass
            log()                    # a failed stream still spent tokens: log it (missed or not)
            raise
        log()
        return None

    def stream_lines(self, messages: list[dict], *, task_id: str | None = None,
                     label: str = "plan", timing: dict | None = None, deadline_s: float | None = None,
                     **params: Any) -> Iterator[str]:
        """Planner call: yields each complete line as soon as its newline arrives.

        The executor can run line N while the model is still writing line N+1.
        The ledger row is written when the stream ends.
        `timing` (if given) receives t_first_token (first streamed chunk) and t_first_line (first
        complete line) as wall-clock times, for the time-to-first-action measurement (H05).
        """
        t0 = time.perf_counter()
        self.warm()
        client = self.client
        if deadline_s is not None:
            params.setdefault("timeout", deadline_s)
            if hasattr(client, "with_options"):
                client = client.with_options(max_retries=0, timeout=deadline_s)
        try:
            stream = client.chat.completions.create(
                model=MODEL, messages=messages, stream=True,
                stream_options={"include_usage": True}, **params,
            )
        except Exception as exc:  # noqa: BLE001 - a timeout before the stream opens is a missed deadline
            if deadline_s is not None and _is_timeout(exc):
                self._last_call_at = time.time()
                self._log("plan", task_id, label, MODEL, 0, 0, 0,
                          int((time.perf_counter() - t0) * 1000), note="deadline_missed")
                raise DeadlineMissed(f"{label}: no answer within {deadline_s} s") from exc
            raise
        self._last_call_at = time.time()
        buf, served, usage, yielded, missed = "", MODEL, (0, 0, 0), 0, False
        first_token_at = None
        # time spent waiting on the model (opening the stream and between chunks), not on the executor
        # between lines; warm() and create() are model waits, so they count from t0
        waited = time.perf_counter() - t0
        try:
            it = iter(stream)
            while True:
                w0 = time.perf_counter()
                try:
                    chunk = next(it)
                except StopIteration:
                    break
                finally:
                    waited += time.perf_counter() - w0
                if deadline_s is not None and waited > deadline_s:
                    missed = True
                    raise DeadlineMissed(f"{label}: no complete answer within {deadline_s} s")
                if first_token_at is None:
                    first_token_at = time.perf_counter()
                if timing is not None and "t_first_token" not in timing:
                    timing["t_first_token"] = time.time()
                served = getattr(chunk, "model", None) or served
                if getattr(chunk, "usage", None):
                    usage = _usage(chunk)
                for choice in getattr(chunk, "choices", None) or []:
                    buf += getattr(choice.delta, "content", None) or ""
                    # Some served reasoning models leak their closing think tag into content.
                    if "</think>" in buf:
                        buf = buf.rsplit("</think>", 1)[1]
                    while "\n" in buf:
                        line, buf = buf.split("\n", 1)
                        if line.strip():
                            yielded += 1
                            if timing is not None and "t_first_line" not in timing:
                                timing["t_first_line"] = time.time()
                            yield line.strip()
            if buf.strip():
                yielded += 1
                if timing is not None and "t_first_line" not in timing:
                    timing["t_first_line"] = time.time()
                yield buf.strip()
        except Exception as exc:  # noqa: BLE001 - a timeout raised by the client counts as a missed deadline
            if deadline_s is not None and not missed and _is_timeout(exc):
                missed = True
                raise DeadlineMissed(f"{label}: no answer within {deadline_s} s") from exc
            raise
        finally:
            self._last_call_at = time.time()
            try:
                stream.close()       # also on a mid-stream error or an early stop: never leak the connection
            except Exception:  # noqa: BLE001
                pass
            # Runs even if the caller stops reading at `done`: the call is still logged.
            note = "deadline_missed" if missed else ("empty reply" if yielded == 0 else None)
            ttft = int((first_token_at - t0) * 1000) if first_token_at else None
            self._log("plan", task_id, label, served, *usage, int((time.perf_counter() - t0) * 1000),
                      note=note, timing=timing, ttft_ms=ttft)
