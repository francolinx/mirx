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

DEFAULT_BASE_URL = "https://api.fireworks.ai/inference/v1"
MODEL = "auto"
PRICES_FILE = Path(__file__).resolve().parents[2] / "config" / "prices.toml"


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

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI  # lazy: tests need neither SDK nor key

            key = os.environ.get("FIREWORKS_API_KEY")
            if not key:
                raise RuntimeError("FIREWORKS_API_KEY is not set. Put it in .env (never commit it).")
            self._client = OpenAI(base_url=os.environ.get("NEXUS_BASE_URL", DEFAULT_BASE_URL), api_key=key)
        return self._client

    def _log(self, kind, task_id, label, served, p, c, cached, ms, note=None) -> float | None:
        cost = cost_of(self.prices, served, p, c, cached)
        self.ledger.record(
            task_id=task_id, kind=kind, requested_model=MODEL, served_model=served,
            prompt_tokens=p, completion_tokens=c, cached_tokens=cached,
            latency_ms=ms, cost_usd=cost, command=label, note=note,
        )
        return cost

    def call(self, kind: str, messages: list[dict], *, task_id: str | None = None,
             label: str | None = None, **params: Any) -> RouteResult:
        """One non-streamed completion (decisions, extraction, strategy)."""
        if kind not in MODEL_KINDS:
            raise ValueError(f"kind must be one of {MODEL_KINDS}")
        t0 = time.perf_counter()
        resp = self.client.chat.completions.create(model=MODEL, messages=messages, **params)
        ms = int((time.perf_counter() - t0) * 1000)
        p, c, cached = _usage(resp)
        served = getattr(resp, "model", None) or MODEL
        text = resp.choices[0].message.content or ""
        cost = self._log(kind, task_id, label or kind, served, p, c, cached, ms)
        return RouteResult(text, served, p, c, cached, ms, cost)

    def stream_lines(self, messages: list[dict], *, task_id: str | None = None,
                     label: str = "plan", **params: Any) -> Iterator[str]:
        """Planner call: yields each complete line as soon as its newline arrives.

        The executor can run line N while the model is still writing line N+1.
        The ledger row is written when the stream ends.
        """
        t0 = time.perf_counter()
        stream = self.client.chat.completions.create(
            model=MODEL, messages=messages, stream=True,
            stream_options={"include_usage": True}, **params,
        )
        buf, served, usage, yielded = "", MODEL, (0, 0, 0), 0
        try:
            for chunk in stream:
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
                            yield line.strip()
            if buf.strip():
                yielded += 1
                yield buf.strip()
        finally:
            # Runs even if the caller stops reading at `done`: the call is still logged.
            self._log("plan", task_id, label, served, *usage, int((time.perf_counter() - t0) * 1000),
                      note="empty reply" if yielded == 0 else None)
