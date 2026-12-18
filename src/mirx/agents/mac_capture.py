"""Picture mode on the Mac: a `frames.CaptureProvider` for ONE owned window, by its window id.

For a window with no accessibility text (a canvas, a game, the mirrored phone) the Mac can capture
that window's picture (`CGWindowListCreateImage`, needs Screen Recording permission) and hand it to
`mirx.agents.frames.PictureStream`, which change-gates it and sends at most one image turn per
changed frame through `observe_image` (the router).

Only a window this agent launched is ever captured: `capture()` returns None for any other window
id, for a window whose process is gone, or when Screen Recording is not granted. Frames stay in
memory unless saved under runs/ (`save_frame` refuses any path outside runs/); they are never
committed.
"""

from __future__ import annotations

import pathlib

from .guards import RUNS_DIR, save_path_allowed


class WindowCaptureProvider:
    """frames.CaptureProvider for one owned macOS window. `agent` is a MacAgent."""

    def __init__(self, agent, window_id: int):
        self.agent = agent
        self.window_id = int(window_id)
        self.calls = 0
        self.refused = 0

    def capture(self) -> bytes | None:
        if not self.agent.is_allowed(self.window_id):
            self.refused += 1
            return None
        self.calls += 1
        return self.agent.backend.capture_window(self.window_id)


def frame_path(name: str, root: pathlib.Path = RUNS_DIR) -> pathlib.Path:
    """Path for a saved frame under runs/frames/; refuses names that would escape runs/."""
    target = pathlib.Path(root) / "frames" / pathlib.Path(name).name
    if not save_path_allowed(str(target), root):
        raise RuntimeError(f"refused: frames are written only inside {root}")
    return target


def save_frame(png: bytes, name: str, root: pathlib.Path = RUNS_DIR) -> pathlib.Path:
    """Write one frame under runs/frames/ (never anywhere else)."""
    target = frame_path(name, root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(png)
    return target
