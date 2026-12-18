# Setup on the NVIDIA DGX Spark (Linux ARM64, for Franco)

Exact steps to turn the Spark into a Fleetdive machine and Dota strategist host. The Linux agent (`src/fleetdive/agents/linux.py`) reads the AT-SPI accessibility tree of windows it launched itself and refuses everything else. It was written and unit-tested on Windows (tree conversion + allow-list) but **has not been run on Linux/ARM64** — expect to finish the actuation half with a desktop session open.

## 1. Fresh user account

```bash
sudo adduser fleet
sudo usermod -aG sudo fleet    # optional; a plain account is fine
```

Log in as `fleet` on the desktop session (X11 — AT-SPI over X11 is what the adapter targets; on Wayland the accessibility bus often needs `ACCESSIBILITY_ENABLED=1` and extra packages).

## 2. System packages

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv python3-pip git curl \
  python3-gi gir1.2-atspi-2.0 gir1.2-gtk-3.0 at-spi2-core dbus-x11 \
  xdg-utils gedit nautilus firefox
```

Enable the accessibility bus for the session: in Settings → Universal Access turn on "Always show Universal Access Menu" (or set `gsettings set org.gnome.desktop.interface toolkit-accessibility true`) and log out/in.

## 3. Install Fleetdive

```bash
git clone <the public repo> fleetdive && cd fleetdive
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev,llm,server]"
cp .env.example .env    # FIREWORKS_API_KEY, FLEET_TOKEN (same as the fleet), FLEET_URL
.venv/bin/python -m pytest -q
```

The Nexus desktop app does not run on the Spark; Fleetdive only uses the Nexus API (`https://api.fireworks.ai/inference/v1`, model `auto`), so nothing else is needed.

## 4. Register with the dispatcher over Tailscale

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
.venv/bin/python -m fleetdive.agent_runner --agent linux --name spark --url http://<dispatcher-tailscale-ip>:8765
```

Keep the dispatcher on `127.0.0.1` on its own machine and reach it privately with Tailscale; never bind a public interface.

## 5. Dota 2 on the Spark (local lobby only)

Dota 2 on ARM64 Linux runs through x86 emulation (Steam/Proton); performance is not guaranteed. With the game open:

1. Start the strategist bridge: `.venv/bin/python -m fleetdive.dota.bridge --port 8761` (set `BOT_TOKEN` in `.env`).
2. Copy `src/fleetdive/dota/strategy_bridge.lua` into the bot script's Lua folder and adapt the `[ADAPT]` functions.
3. Start the GSI receiver: `.venv/bin/python -m fleetdive.dota.gsi --port 8760` and add the cfg from `docs/SETUP_DOTA.md`.
4. Run a **local lobby / bot match** only. On screen: "Local lobby, Valve bot interface".

## Not yet done on the Spark

- Real AT-SPI actuation (`LinuxAgent.act`) is a stub; finish it with `pyatspi` actions (`acc.queryAction().doAction(i)`) and text setting, on the `fleet` account.
- No ARM64 binary was built or tested; everything here is pure Python plus pip wheels.

## Before implementing actuation

The Windows agent's guards must carry over: refuse OS-level key chords (`agents/windows.py: chord_allowed` - on this platform add Cmd+Tab / Cmd+Space / Super equivalents), confirm file dialogs only with a path inside `runs/` (`save_path_allowed`), type dialog text literally, and act only on windows the agent launched. LOOP61-63 found each of these failing open once on Windows; write the refusal tests first.
