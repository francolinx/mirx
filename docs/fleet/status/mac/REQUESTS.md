# Requests from mac to the hub

Numbered. Each entry: what you need changed, in which file, why, and what you are doing meanwhile. The hub answers in docs/fleet/status/hub/NOTES_FOR_MAC.md.

1. **`src/mirx/agent_runner.py`: wire `--allow-iphone-mirror` (M10).**
   The Mac side is ready in `src/mirx/agents/mac_iphone.py` (tests in `tests/mac/test_mac_iphone.py`):
   `confirm_iphone_mirror(input_fn=None, print_fn=print, is_tty=None)` needs a TTY and the exact
   phrase typed at the keyboard; `IPhoneMirrorSession(backend, router, allow_iphone_mirror=True, confirmed=True)`
   refuses to construct without both, observes pictures only (`observe()` -> `observe_image`), hides and
   refuses banking/wallet/password/payment app labels, has `always_ask = True` and `replay = False`, and
   `close()` never quits iPhone Mirroring. What is missing is the runner flag itself (hub-owned):
   - add `parser.add_argument("--allow-iphone-mirror", action="store_true", ...)` to `main()`;
   - when set: `from .agents.mac_iphone import confirm_iphone_mirror, IPhoneMirrorSession`; if
     `not confirm_iphone_mirror(): raise SystemExit(2)`; build the agent factory as
     `lambda: IPhoneMirrorSession(MacAgent().backend, router, allow_iphone_mirror=True, confirmed=True)`;
   - for this kind of runner: every non-`done`/`wait` command goes to approval (`always_ask`), replay is
     off (`replay = False`), and `reset()`/`close()` must not quit iPhone Mirroring.
   Meanwhile: the session is unit-tested with a fake window list and is never started by me.

2. **`tests/conftest.py`: `_mac_ok()` should also require Accessibility.**
   `_mac_ok()` currently returns True whenever `ApplicationServices` imports and `open` exists, so the
   hub's `tests/conformance/test_conformance.py` (marked `mac`) is selected and fails (7 of 8) on this
   Mac Mini because `AXIsProcessTrusted()` is False (Accessibility not granted to this Python; see Needs
   Franco in STATUS.md). Request: `_mac_ok()` return `... and ApplicationServices.AXIsProcessTrusted()`
   (or add that condition to the mac marker skip) so an ungranted Mac reports those scenarios as
   skipped, not failed. My own `tests/mac/test_mac_desktop.py` already skips itself in that case.
   Meanwhile: offline tests pass; the conformance failures are recorded under Blockers as
   Accessibility-blocked, not code failures.

3. **`docs/SETUP_MAC.md` / install extras:** the Mac needs the `frames` extra (Pillow) as well as
   `dev,llm,server,browser,mac` for `tests/test_frames.py` and picture mode. I documented
   `.venv/bin/python -m pip install -e ".[dev,llm,server,browser,mac,frames]"` in `docs/SETUP_MAC.md`
   (mac-owned). No change needed in `pyproject.toml`.
