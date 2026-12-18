# mac decisions

One line per choice made without asking: date and time, what, why.

- 2026-12-18 08:18 EST — `whoami` is `dexterthetester`, not `fleet`. The session line says to treat this sandbox user as `fleet`, so real actuation is allowed once Accessibility is granted; no `fleet` account exists to switch to.
- 2026-12-18 08:20 EST — Python 3.12.16 from `/opt/homebrew/bin/python3.12` for `.venv` (system `python3` is 3.9.6, below the `>=3.11` requirement).
- 2026-12-18 08:20 EST — installed the `frames` extra (Pillow) as well as `dev,llm,server,browser,mac`, because `tests/test_frames.py` imports Pillow.
- 2026-12-18 08:25 EST — Accessibility (`AXIsProcessTrusted()`) is False for the venv Python and the terminal. Not granting or scripting permission prompts (AGENTS section 5); wrote the click path under Needs Franco and continue with offline work behind an injectable AX backend.
