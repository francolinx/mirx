# mac decisions

One line per choice made without asking: date and time, what, why.

- 2026-12-18 08:18 EST — `whoami` is `dexterthetester`, not `fleet`. The session line says to treat this sandbox user as `fleet`, so real actuation is allowed once Accessibility is granted; no `fleet` account exists to switch to.
- 2026-12-18 08:20 EST — Python 3.12.16 from `/opt/homebrew/bin/python3.12` for `.venv` (system `python3` is 3.9.6, below the `>=3.11` requirement).
- 2026-12-18 08:20 EST — installed the `frames` extra (Pillow) as well as `dev,llm,server,browser,mac`, because `tests/test_frames.py` imports Pillow.
- 2026-12-18 08:25 EST — Accessibility (`AXIsProcessTrusted()`) is False for the venv Python and the terminal. Not granting or scripting permission prompts (AGENTS section 5); wrote the click path under Needs Franco and continue with offline work behind an injectable AX backend.
- 2026-12-18 ~08:21 EST — injected AX backend (`mac_ax.PyObjCBackend` in production, `tests/mac/fake_ax.py` offline) instead of hard-coded PyObjC calls, so every guard and act path has offline tests while Accessibility is missing.
- 2026-12-18 ~08:21 EST — window id is the CGWindowID matched by frame (the old `id(AXUIElement)` was not stable); a synthetic negative-free id is used only if no CG window matches.
- 2026-12-18 ~08:21 EST — save sheet is observed as "TextEdit dialog" with only the name field ("Textbox: Save As") and decision buttons, so the main window's document textbox cannot be mistaken for the file field.
- 2026-12-18 ~08:22 EST — marked desktop tests skip themselves when `AXIsProcessTrusted()` is False (conftest.py is hub-owned and still selects them); conformance failures on the Mac are recorded under Blockers.
- 2026-12-18 ~08:22 EST — `tasks_mac.py` ids t54-t57 tuning, h11-h12 held-out.
- 2026-12-18 ~08:35 EST — TextEdit plain-text preference (`defaults write com.apple.TextEdit RichText -bool NO`) was denied by the permission classifier; not retried another way. Put under Needs Franco; the save flow needs plain text for the conformance check.
- 2026-12-18 ~08:35 EST — FLEET_TOKEN is empty and FLEET_URL is unset in `.env`; `scripts/mac/fleet_of_one.py` makes its own temporary token for the 127.0.0.1 sandbox run, and the real fleet join is under Needs Franco.
