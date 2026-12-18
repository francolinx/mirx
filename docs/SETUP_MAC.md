# Setup on the Mac Mini M4 (for Franco)

Exact steps to turn the Mac Mini into a Fleetdive machine. The Mac agent (`src/fleetdive/agents/mac.py`) reads the macOS accessibility tree of windows it launched itself and refuses everything else. It was written and unit-tested on Windows (tree conversion + allow-list) but **has not been run on macOS** — expect to finish the actuation half with the game/app open.

## 1. Use a fresh user account

1. System Settings → Users & Groups → Add User. Name it e.g. `fleet`. Standard (not admin) is enough.
2. Log in as `fleet`. Do not sign in to iCloud, Mail, Messages or a browser profile. Nothing personal lives there.
3. Put a long random password on the account; it is only typed by you at the login screen.

## 2. Permissions (grant them yourself, once, on a stable build)

System Settings → Privacy & Security:

- **Accessibility** — add the Python binary of the project `.venv` (or the terminal app you launch the agent from). This is what lets the agent read and press controls.
- **Screen Recording** — only needed if you later use screenshot observation (`--observe image`).
- **Automation** — allow the agent to control the apps on the allow-list if macOS asks on first launch.

Do not script or bypass these prompts; click them by hand on the `fleet` account.

## 3. Install

```bash
brew install python@3.12 git tailscale
git clone <the public repo> fleetdive && cd fleetdive
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,llm,server]" pyobjc-framework-ApplicationServices pyobjc-framework-Quartz
cp .env.example .env    # fill FIREWORKS_API_KEY, FLEET_TOKEN (same as the other machines), FLEET_URL
.venv/bin/python -m pytest -q
```

`FLEET_TOKEN` must be the same string on every machine and on the dispatcher; keep it only in `.env`.

## 4. Tailscale (private network between the phone and the machines)

1. Install Tailscale on the Mac and sign in (your own account).
2. Note the Mac's Tailscale name/IP: `tailscale status`.
3. Start the agent pointing at the dispatcher over Tailscale (never expose any port publicly):

```bash
.venv/bin/python -m fleetdive.agent_runner --agent mac --name mac-mini --url http://<dispatcher-tailscale-ip>:8765
```

4. The dispatcher binds to `127.0.0.1` only. To reach it from the phone or the Mac over Tailscale, run `tailscale serve` on the dispatcher machine (private to your tailnet) rather than binding a public interface; check Tailscale's current docs for the exact command.

## 5. First real task (with Franco present)

1. Start the agent with `--dry-run` first and send "scroll down" from the cockpit; check the step appears with its served model.
2. Then run without `--dry-run`: "Open TextEdit, type Hello from Fleetdive, and save it to the Desktop."
3. Check the policy gate: "Open 1Password" must be refused on the Mac too (the same `config/policy.toml` is pushed by the dispatcher).

## Not yet done on the Mac

- Real actuation (`MacAgent.act`) is a stub: finish it against `AXUIElementPerformAction` / `AXUIElementSetAttributeValue` for Button, Textbox, Link and MenuItem, and test it on the `fleet` account.
- iPhone Mirroring window: see `docs/IPHONE_MIRRORING.md`.

## Before implementing actuation

The Windows agent's guards must carry over: refuse OS-level key chords (`agents/windows.py: chord_allowed` - on this platform add Cmd+Tab / Cmd+Space / Super equivalents), confirm file dialogs only with a path inside `runs/` (`save_path_allowed`), type dialog text literally, and act only on windows the agent launched. LOOP61-63 found each of these failing open once on Windows; write the refusal tests first.
