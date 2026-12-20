# Mirx fleet pack: start here (for Franco)

Prepared Friday 18 December 2026, about 6:00 AM Eastern. **Status 09:00:** the project is published on `main` at
`https://github.com/francolinx/mirx`, the hub packages H00-H13 are done, the contract and conformance suite are in the
repo, the Spark has merged its Linux agent, and the Mac builder is waiting for Accessibility to be granted (see
`docs/fleet/WITH_FRANCO.md` for the ordered list of what you need to do). The steps below still apply in order. Deadline: **Sunday 20 December, 11:59 PM Eastern** (Monday 04:59 UTC).

## Tonight (Sunday 20 December)

**Laptop side is up** (started 18:08 EST with `scripts\demo.ps1`, port 8765): dispatcher, Practice Office (8770), two browser runners and one Windows runner, and the cockpit. `scripts\demo_check.py --port 8765` -> **DEMO CHECK PASS** (3 machines, 3 tasks done); `scripts\fleet_check.py` against `http://127.0.0.1:8765` -> **FLEET CHECK PASS**. On the laptop open `http://127.0.0.1:8765` and enter `FLEET_TOKEN` from the laptop's `.env`. Stop with `scripts\stop.ps1` (port 8765).

**Phone:** the dispatcher binds `127.0.0.1` only, and Tailscale on the laptop is **stopped** right now. Turn Tailscale on, then on the laptop run:

```
tailscale serve --bg 8765
```

`tailscale status` prints the laptop's address, like `https://<laptop>.<tailnet>.ts.net`. Open that in the phone browser and enter `FLEET_TOKEN` once. Never use `tailscale funnel` (public); Serve is private to your devices. `tailscale serve reset` removes the share.

**What the Mac and Spark need:** Tailscale on and signed in to the same account; `FLEET_URL=https://<laptop>.<tailnet>.ts.net` and `FLEET_TOKEN=<same token as the laptop>` in that machine's `.env` (moved by hand or password manager, never chat or git); then the two commands for each, from the repository root.

Mac Mini (two commands):

```
.venv/bin/python scripts/join_fleet_check.py
.venv/bin/python -m mirx.agent_runner --agent mac --name mac-mini
```

DGX Spark (two commands):

```
.venv/bin/python scripts/join_fleet_check.py
.venv/bin/python -m mirx.agent_runner --agent linux --name spark
```

Both read `FLEET_URL` and `FLEET_TOKEN` from `.env` by themselves (no `--url` needed). The first prints `ok`/`FAIL` per check and ends in `PASS`; the second registers the runner and it appears as a card in the cockpit. Nothing was started on the Mac or the Spark from the hub.

## What this pack does

The laptop build is finished. What is missing is the fleet: the Mac and the Spark can read their screens but cannot act, nothing has run on more than one machine, and the project is not on GitHub. This pack splits the remaining work across three coding agents:

| Machine | Role | What it builds |
| --- | --- | --- |
| Laptop | **hub** | Renames the project to Mirx, publishes to `github.com/francolinx/mirx`, writes the contract and tests the others build against, merges their work, measures time to first action, builds picture mode and the Practice Phone, prepares the submission |
| Mac Mini | **mac** | Makes the Mac agent act (TextEdit, Calculator, sandbox browser), with the same guards as Windows; prepares iPhone Mirroring for you to run |
| Spark | **spark** | Makes the Linux agent act; makes the Dota coach run there with a coach page for the recording |
| Desktop PC | no builder | Clean-install test of the README, and a fourth screen in the demo |

Each agent edits only its own files and its own branch. Only the hub pushes `main`.

## Step 1. Laptop, now (5 minutes)

In PowerShell, one line at a time:

```
cd C:\Users\franc\Documents\hackathon\fireworks\brailledive_fireworks_laptop
powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
Expand-Archive -Path $HOME\Downloads\Mirx-fleet-pack.zip -DestinationPath . -Force
```

That stops Thursday's fleet, replaces `AGENTS.md`, and adds `CLAUDE.md` and `docs\fleet\`. Close any leftover Notepad windows with **Don't save**. Do not rename the folder.

One check before you walk away, so the publish cannot stall on a sign-in:

```
git ls-remote https://github.com/francolinx/mirx.git
```

It should come back with nothing, because the repository is empty. If a GitHub sign-in window opens, sign in now. That window is one the hub is not allowed to touch.

Start the coding CLI the same way you did on Wednesday night, connected to Nexus. To check before you start it, run `nexus claude status` in Git Bash: it should show the model as `auto`. Then type:

```
Read docs/fleet/HUB_PROMPT.md and follow it. Stop time: Friday 8:00 PM.
```

By typing that line you are telling the hub to work unattended and to push the project to your private repository. It runs a secret scan over the whole history first and will not push if it finds a key.

**The other machines can start when** the Summary at the top of `PROGRESS.md` says "Published", or when GitHub shows the project's files on `main`. Expect about two hours.

Port 8765 is yours. After its first tidy-up the hub never touches it and tests on other ports.

## Step 2. Tailscale, your private network (15 minutes)

Install Tailscale on the laptop, the Mac, the Spark, the desktop and your phone, and sign in to the same account on each. You can do that part at any time.

**After the hub says "Published"** (not before: it is renaming the code until then), start the fleet on the laptop and share it with your own devices only:

```
powershell -ExecutionPolicy Bypass -File scripts\demo.ps1 -NoBrowser
tailscale serve --bg 8765
```

Tailscale prints an address like `https://laptop-name.your-tailnet.ts.net`. **That address is `FLEET_URL`** for every other machine. The first time, Tailscale may show a link to turn on HTTPS certificates for your network; open it and approve.

- `tailscale serve status` shows what is shared; `tailscale serve reset` removes the share (checked on Tailscale 1.106.6: `serve off` is not a command in this version).
- **Never use `tailscale funnel`.** Funnel is public; Serve is private to your devices.
- On the phone: open `FLEET_URL` in the browser and enter the fleet token once. The token is the `FLEET_TOKEN` line in the laptop's `.env`. Move it by hand or with your password manager, never through chat or git.

## Step 3. Mac Mini (about 40 minutes of your time)

The agent must not run in your personal login. A separate account is the wall between it and your mail, messages and files.

**In your own account first:**

1. `brew install python@3.12 git node gh` and install Tailscale.
2. System Settings, Users & Groups: add a standard user named `fleet`.

**Then log in as `fleet`** (do not sign in to iCloud, Mail, Messages or a browser there):

3. Make sure Tailscale shows Connected in this session.
4. Install the coding CLI and connect it to Nexus:

```
curl -fsSL https://claude.ai/install.sh | bash
curl -fsSL https://nexus.fireworks.ai/install.sh | bash
nexus login
nexus claude
nexus claude status
```

Four things from the Nexus page that matter here:

- Run `nexus claude` **before** you start the coding CLI. Its settings apply per session, so if the CLI was already open, quit it fully and start it again.
- `nexus claude status` should show the model as `auto`.
- If `nexus` is not found, open a new terminal window. The installer puts it in `~/.local/bin`.
- Under `auto`, a turn can go to a Claude model only when the CLI is also signed in to Anthropic. If the CLI starts without asking for that sign-in, leave it that way: every turn then goes to Fireworks models. If it does ask, open its sign-in link on your phone and paste the code back, so that no browser in the `fleet` account is signed in to anything, and know that some turns may then use your Claude plan.

The page also offers `NEXUS_CLAUDE_KEY_HELPER=1 nexus claude on`, which keeps the key out of the CLI's settings file (Mac and Linux only). Use it if you like.

5. Get the project (the repository is private, so sign in to GitHub when asked):

```
gh auth login
gh auth setup-git
gh repo clone francolinx/mirx
cd mirx
cp .env.example .env
```

6. Edit `.env`: `FIREWORKS_API_KEY`, the same `FLEET_TOKEN` as the laptop, and a new line `FLEET_URL=` with the address from step 2. `FLEET_URL` can wait until you have it; the builder needs it only to join the fleet.
7. System Settings, Privacy & Security: add your terminal app under **Accessibility**, and under **Screen Recording**. It asks for an administrator password. The agent never touches these prompts.
8. Keep the session awake and unlocked: run `caffeinate -dimsu` in a second terminal tab and leave the Mac logged in as `fleet`.
9. Start the CLI in the `mirx` folder and type:

```
Read docs/fleet/MAC_PROMPT.md and follow it. Stop time: Saturday 8:00 AM.
```

## Step 4. Spark (about 40 minutes of your time)

Same idea: a separate account, and the agent stays inside the repository folder.

**From your own account, with sudo:**

```
sudo adduser fleet
sudo apt update
sudo apt install -y python3-venv python3-gi gir1.2-atspi-2.0 at-spi2-core git curl gh gnome-text-editor gnome-calculator
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

**Then log in to the desktop as `fleet`**, at the machine. If the login screen offers "Ubuntu on Xorg", choose it. Turn the screen lock off for this account.

1. Install Node.js 22 or later for this user (nvm needs no sudo), then the coding CLI and Nexus:

```
curl -fsSL https://claude.ai/install.sh | bash
curl -fsSL https://nexus.fireworks.ai/install.sh | bash
nexus login
nexus claude
nexus claude status
```

The four notes under the Mac step apply here too.

**If `nexus claude` does not work on the Spark, stop here and tell me.** You told me earlier that the Nexus app does not run on the Spark although the API does. The command-line tool is a separate install that needs Node.js 22 or later, so it may still work, but its page does not say which processors it supports, and the rules want the coding agent on Nexus. The fallback is to let the Mac builder write the Linux code and use the Spark only to run it.

2. Get the project and settings, as on the Mac:

```
gh auth login
gh auth setup-git
gh repo clone francolinx/mirx
cd mirx
cp .env.example .env
```

Fill in `.env` the same way, including `FLEET_URL`.

3. Start the CLI in the `mirx` folder, from a terminal inside the desktop session, and type:

```
Read docs/fleet/SPARK_PROMPT.md and follow it. Stop time: Saturday 8:00 AM.
```

If the agent later lists a `sudo ... playwright install-deps chromium` line under Needs Franco, run it from your own account.

## Step 5. Desktop PC

See `docs/fleet/DESKTOP_CHECK.md`. Do it after the hub has pushed its install script (package H10).

## Where to look

| To see | Open |
| --- | --- |
| What the hub has done and what it needs from you | `PROGRESS.md`, top section |
| Everything that needs you, in one list | `docs/fleet/WITH_FRANCO.md` (the hub keeps it current) |
| The Mac's state | `docs/fleet/status/mac/STATUS.md` on branch `machine/mac` |
| The Spark's state | `docs/fleet/status/spark/STATUS.md` on branch `machine/spark` |
| Numbers | `docs/RESULTS.md` |

## What only you can do

- Sign-ins: GitHub, Tailscale, Nexus, on each machine.
- Permission prompts on the Mac, and any `sudo` line on the Spark.
- `tailscale serve` on the laptop.
- The real microphone test in the cockpit.
- Anything on a real app, the mirrored iPhone, and Dota in a local lobby.
- The recording, in your own voice, and the Nexus dashboard screenshot.
- Making the repository public, after reading the list headed "Before the repository is made public" in `PROGRESS.md`.

## A schedule that leaves room

- **Friday morning:** start the hub. Sleep.
- **Friday afternoon:** Tailscale, then the Mac and the Spark. Start both builders.
- **Saturday morning:** first run of the whole fleet from your phone (`scripts\fleet_demo_check.py`). Desktop check.
- **Saturday midday:** record the one-laptop fallback demo. It already works, and it is your insurance.
- **Saturday afternoon:** the session that needs you: real microphone, two or three real-app tasks, the mirrored iPhone, Dota with the coach page.
- **Saturday 8:00 PM Eastern:** feature freeze. Fixes and documents only after that.
- **Sunday:** rehearse, record the fleet demo, take the Nexus screenshot, make the repository public, submit by early evening Eastern.

## If something goes wrong

- **An agent stops early:** start the CLI again and type the same line. It resumes from its status file.
- **A push fails:** run `git push` yourself once in that folder.
- **The hub says a secret check stopped the publish:** it names the commit and the file, never the secret. Replace that secret. For the fleet token, put a new long random value on the `FLEET_TOKEN` line in `.env`. For the Fireworks key, make a new key at Fireworks, delete the old one, put the new one in `.env`, and run `nexus login` again if the CLI then stops with a 401. A secret that no longer works is harmless in the history. The hub checks again at its next package and publishes by itself. If it says the hit is an older key that is not in `.env`, delete that key at Fireworks and then type to the hub: `The old key is deleted. Push.`
- **A builder says it is not `fleet`, or has no Accessibility or no desktop session:** fix that and type the line again.
- **A builder says it is not on Nexus and stops:** run `nexus claude`, check `nexus claude status`, quit the CLI fully, start it again and type the line again. A builder that is not on Nexus is told to write no code, because that could make the entry ineligible.
- **Stop everything:** Ctrl+C in each CLI, `scripts\stop.ps1` on the laptop, `tailscale serve reset`.

## Checked on 18 December 2026

- Nexus CLI page (`github.com/fw-ai-external/nexus-cli`, a copy from 12 December): the install script, `nexus login`, `nexus claude`, `nexus claude status`; needs bash, git and Node.js 22 or later; puts the `nexus` command in `~/.local/bin`; settings apply per session; the main model starts on `auto`; the key helper is not supported on Windows; does not list supported processor types.
- Tailscale Serve documentation: `tailscale serve --bg <port>` shares a local port with your own tailnet over HTTPS and needs HTTPS certificates turned on; Funnel is the public one.
- Claude Code setup documentation: macOS 13 or later, Ubuntu 20.04 or later, x64 or ARM64; installed with the `claude.ai/install.sh` script.

Not checked: whether the Nexus CLI runs on the Spark, whether Tailscale stays connected when you switch macOS users, and which desktop session the Spark starts by default.
