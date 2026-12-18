# Mac accessibility samples

Synthetic trees (hand-built from the documented AX attribute names, used by the early offline
tests while Accessibility was not granted):

- `textedit_main.json`, `textedit_save_sheet.json`, `calculator_42.json` — `"source": "synthetic…"`.

Real trees recorded on 2026-12-18 from windows `MacAgent` launched itself on the Mac Mini M4
(macOS 27.3), with `scripts/mac/record_samples.py`:

- `real_textedit_main.json` — an empty TextEdit document window.
- `real_textedit_save_sheet.json` — the real save panel (out-of-process, expanded with a file
  browser and the Where popup; the name field's identifier is `saveAsNameTextField`). Recording it
  exposed a bug: the browser's file cells (e.g. `AGENTS.md`) looked like the name field; the clean
  dialog now picks `saveAsNameTextField` and ignores the AXBrowser subtree.
- `real_calculator_42.json` — Calculator after the typed expression `17+25=` (display 42).

Each real file carries `"source": "recorded on Mac Mini M4…"` and is checked by
`tests/mac/test_mac_offline.py` (the real-panel tests run offline; re-record with
`.venv/bin/python scripts/mac/record_samples.py`).
