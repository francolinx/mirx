"""Picture mode building blocks (docs/fleet/LIVE_LOOP.md Work 2): capture provider, change gate,
settle, newest-only, and one model call per changed frame at most.

For screens with no accessibility text (a mirrored phone, a game, a canvas), and only those, Mirx
reads pictures: a PNG of one owned window or page, downscaled to a small greyscale grid and compared
with the last frame sent. Below the threshold nothing is sent. Frames stay in memory (and under
runs/ if a caller saves them); they are never committed.
"""

from __future__ import annotations

from io import BytesIO
import time
from typing import Callable, Protocol

GRID = 16
DEFAULT_THRESHOLD = 0.02        # mean absolute grey difference (0..1) below which a frame is unchanged
DEFAULT_CELL_THRESHOLD = 0.02   # a single grid cell changing by this much also counts (a small switch flip)
SETTLE_S = 0.8                  # wait at most this long for the screen to go quiet after an action


class CaptureProvider(Protocol):
    """Returns a PNG of one owned window or page, or None when nothing can be captured."""

    def capture(self) -> bytes | None: ...


def grey_grid(png: bytes, size: int = GRID) -> list[float]:
    """Downscale a PNG to a size x size greyscale grid of 0..1 values."""
    from PIL import Image
    img = Image.open(BytesIO(png)).convert("L").resize((size, size))
    return [round(v / 255.0, 4) for v in img.tobytes()]


def frame_distance(a: list[float], b: list[float]) -> float:
    """Mean absolute difference between two grids of the same size (0..1)."""
    if not a or len(a) != len(b):
        return 1.0
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


class ChangeGate:
    """Remembers the grid of the last frame sent; a frame is changed when it differs by >= threshold."""

    def __init__(self, threshold: float = DEFAULT_THRESHOLD, size: int = GRID,
                 cell_threshold: float = DEFAULT_CELL_THRESHOLD):
        self.threshold, self.size, self.cell_threshold = threshold, size, cell_threshold
        self.last: list[float] | None = None

    def changed(self, png: bytes) -> bool:
        """True when the frame differs from the last one sent: mean difference >= threshold, or any
        single grid cell differs by >= cell_threshold (a small switch flip on a big screen)."""
        g = grey_grid(png, self.size)
        if self.last is None or frame_distance(g, self.last) >= self.threshold or \
                max(abs(x - y) for x, y in zip(g, self.last)) >= self.cell_threshold:
            self.last = g
            return True
        return False

    def reset(self) -> None:
        self.last = None


def settle(capture: Callable | None, max_wait: float = SETTLE_S, poll: float = 0.05) -> bytes | None:
    """After an action, wait until two captures in a row match (quiet period) or max_wait, then
    return the last frame. Never raises on a None capture; returns the last non-None frame seen."""
    start = time.monotonic()
    prev = capture()
    while True:
        if time.monotonic() - start >= max_wait:
            return prev
        time.sleep(poll)
        cur = capture()
        if cur is not None and prev is not None and grey_grid(cur) == grey_grid(prev):
            return cur
        if cur is not None:
            prev = cur


class NewestOnly:
    """A single slot, never a queue: a newer frame replaces an older unsent one."""

    def __init__(self):
        self._latest: bytes | None = None

    def put(self, png: bytes | None) -> None:
        if png is not None:
            self._latest = png

    def take(self) -> bytes | None:
        png, self._latest = self._latest, None
        return png

    @property
    def pending(self) -> bool:
        return self._latest is not None


class PictureStream:
    """The whole picture loop for one screen: newest frame -> change gate -> at most one model call
    per changed frame (through mirx.agents.screenshot.observe_image, which goes through the router)."""

    def __init__(self, router, *, task_id: str | None = None, threshold: float = DEFAULT_THRESHOLD,
                 size: int = GRID, cell_threshold: float = DEFAULT_CELL_THRESHOLD):
        self.router, self.task_id = router, task_id
        self.gate = ChangeGate(threshold, size, cell_threshold)
        self.newest = NewestOnly()
        self.last_observation: dict | None = None
        self.model_calls = 0

    def offer(self, png: bytes | None) -> None:
        """A new capture arrived; keep only the newest unsent one."""
        self.newest.put(png)

    def observe(self) -> dict | None:
        """Read the newest frame if it changed; otherwise return the last observation with no call."""
        png = self.newest.take()
        if png is None or not self.gate.changed(png):
            return self.last_observation
        from .screenshot import observe_image
        self.model_calls += 1
        self.last_observation = observe_image(self.router, png, task_id=self.task_id)
        return self.last_observation

    def reset(self) -> None:
        self.gate.reset()
        self.newest.take()
        self.last_observation = None
