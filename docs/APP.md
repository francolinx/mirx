# Mirx as an app

One icon opens Mirx: a glass pill at the top of the screen with buttons under it. No terminal.

| System | Make the icon once | Then |
| --- | --- | --- |
| Windows | `powershell -ExecutionPolicy Bypass -File scripts\make_app_shortcut.ps1` | Double-click **Mirx** on the Desktop, or drag it to the taskbar |
| Linux | `bash scripts/linux/make_app_launcher.sh` | Click **Mirx** on the desktop or in the applications menu |
| macOS | `bash scripts/mac/make_app.sh` | Open **Mirx** from `~/Applications`, or keep it in the Dock |

All three run `scripts/mirx_app.py`.

## What you see

- **The pill** says what Mirx is doing in one word. Its three round buttons are the microphone, stop and close.
- **While it works or thinks**, two lights run round the pill's edge and the mark at its left end spins. While it waits, the mark pulses.
- **The chip under the pill** says what Mirx is doing right now, and its words change with every step.
- **The buttons** under the pill start things. A button's program shows its own pill, so the app's pill steps aside the moment that one is on the screen and comes back when the program ends.
- Clicking the icon a second time does nothing: there is one pill.
- **You can speak to it.** With voice control running (see below) it does what you say. Without it, while the pill is up, say a button's name ("draw a monkey", "Mirx, say hello") and it starts as if you had clicked it. The pill shows what it heard, so you can see that the microphone works. The words are matched with the buttons' names on this computer; no model is asked.
- **Your voice stops it, like your hand on the mouse.** While a drawing runs, the microphone listens for "stop" (also "Mirx, stop", "wait", "hold on", "cancel"). The speech is turned into text on this computer and only compared with those words; nothing is sent anywhere. The microphone button has a thin green ring while Mirx listens and a bright one while it hears you; a click closes the microphone, and red means Mirx is not listening. Windows only for now. `scripts/check_voice_stop.py --mic 12` lets you try it without drawing.

## Your own buttons

The buttons come from `mirx_app.json` in the top folder when that file is there (it is not tracked by Git), otherwise from `config/app_buttons.json`.

```json
{"title": "Mirx", "hint": "Click a button",
 "buttons": [{"id": "monkey", "text": "Draw a monkey", "run": ["python", "scripts/sketch_paint.py", "a monkey"]},
             {"id": "review", "text": "Play the review", "run": ["xdg-open", "runs/dota/review/review.webm"], "pill": "mine"}]}
```

- `run` is the command, as a list. A first word `python` means the interpreter Mirx runs on.
- `"pill": "mine"` is for a command that shows no pill itself and runs for a while, such as a game loop: the app's pill stays up and says it is running; the square stops it.
- `"pill": "hide"` is for a command that should have the screen to itself, such as a video player: the app's pill leaves the screen and comes back when the command ends.
- `env_file` names another `.env` to take the key from when there is none in the top folder.
- `"start": "voice"` names a button that starts by itself when Mirx opens (one id, or one per system like `buttons`). `--no-start` opens with the buttons only.
- Each run writes `runs/app/<id>.log`. When a button's program ends with an error, the pill says why in the program's own words (its last line that starts with `ERROR`); the log has the rest.
- The drawing buttons pass `--quick-close`: the Paint window a run opened is ended when the run is over, so Paint's "Do you want to save your work?" never comes on screen. The picture itself is saved in the run's folder under `runs/`.

Off Windows the pill is a first version: it is drawn the same way but the window around it is not see-through yet.

## Voice control (Windows)

The **Voice control** button runs `scripts/mirx_voice.py --listen`: the pill says **Listening**, the ring on the
microphone button is green and brightens while it hears you, and what you say is done. With `"start": "voice"` in the
button file, opening Mirx is opening voice control; its X (or "quit") brings the buttons back.

| Say | What happens | Who decides |
| --- | --- | --- |
| "Open the calculator and add twelve and thirty", "Open Notepad and write hello" | A task in Notepad, Calculator or Paint, in a window Mirx opens itself | Nexus `auto`, then the planner and the policy gate |
| "Draw a sailboat at sunset", then "make the boat red" | A picture in Paint, then a change to it | a plain "draw ..." needs no model; a change is one `auto` call |
| "Minimize the screen", "maximize this window", "bring it back", "show the desktop" | The window in front changes state | a small grammar, no model |
| "Stop", "wait", "Mirx, stop" | The running task ends at once | no model |

### Real desktop (on from the start)

Mirx works in any window from the moment it starts. Say "turn off real mode" to keep it to its own three apps, and
"turn on real mode" to bring it back. (`MIRX_REAL_WORD=1` restores the old box where the word `real` had to be typed
first.) What it can do outside its own apps:

| Say | Steps |
| --- | --- |
| "Open Chrome", "open File Explorer", "open Settings" | open any installed app by its name (an app that is open already is brought forward) |
| "Open my browser and search for fireworks ai" | open the default browser, the address bar, type, Enter |
| "Type hello from Mirx", "press enter", "new tab", "go back", "scroll down" | text, a key from a short list, or the wheel, in the window in front |
| "Switch to Notepad", "close this window" | bring a window forward, or ask it to close (the program asks about unsaved work) |
| "Click the seven button", "open the navigation menu and choose Scientific" | read the window in front and click or type in it, one step at a time |
| "Go on Amazon and order me a pack of AA batteries", "search YouTube for lo-fi and play the first one" | a whole job on a website or in an app: see the next part |

### A whole job by voice

Anything that needs the screen to be read is worked on one step at a time (`src/mirx/go_task.py`): Mirx looks at the
window in front (its buttons, links and text by name), Nexus `auto` picks ONE step, the rules check it, real input
carries it out, and it looks again, until the job is done. It says what it is doing on the pill.

| When | What Mirx does |
| --- | --- |
| The job needs a website | Opens it in a new tab of your own browser; the page you had open stays as it was |
| You say something while it works ("no, the bigger pack") | The words go into the same job |
| A site wants you signed in | It says so and waits. Sign in yourself, then say "continue". It never types a password, a sign-in code or a card number |
| A step would pay or place an order | It stops and shows the total. Click **Yes, place the order** under the pill, or say "place the order". A bare "yes" does not buy. Anything else is a no |
| A step would send, post or delete something | It stops and asks, each time: the button, or "yes, send it" / "yes, delete it" |
| You say "stop", or take the mouse or keyboard | It ends at once |

It never works in a wallet, a password manager, a terminal or a browser extension's own pages. On a Mac the phone's
window (iPhone Mirroring) is never a goal's window either. Measured on the Windows laptop in Chrome 159 on
21 December: from a blank tab to "1 item in cart" on Amazon in 17 to 28 seconds (5 to 10 steps); from the cart to
Amazon's sign-in page, where it stopped and asked, in about 5 seconds. What is just below the screen is offered too,
and the page scrolls to it by itself (Windows; on Linux that part is switched off for now). Searching YouTube and playing the first video took 16
seconds. The whole checkout was rehearsed on a made-up test shop: it asked for the sign-in, went on after "continue", kept
the selected address and card, and stopped at the order button with the total. On the Spark (Linux, Firefox, eBay)
a pack went into the cart in 26 to 31 seconds when the run went well; the microphone there is not set up yet. On the Mac mini (Chrome) a pack went into the Amazon cart in 6 seconds
from the results page; macOS has not been asked for the microphone yet, which is one click by you the first time.

One plain command is matched by a small grammar with no model call. Anything longer goes to Nexus `auto`, which picks
the steps (`voice_intent.interpret_real`); `src/mirx/desktop_cmd.py` and the policy gate decide what may run:

- a forbidden app (`config/policy.toml`) is not opened, and nothing is typed or pressed while one is in front;
- text that looks like a password, a key or a card number is not typed; nothing is typed into a password field, a
  terminal, the Run box or the Start menu's search, where text runs as a command;
- keys come from an allow-list: no Delete, and no Enter while a mail or chat program is in front, where it sends;
- your hand on the mouse or keyboard, the stop button or "stop" ends it at once.

The box is the only way in (`src/mirx/real_gate.py`): no setting, file or environment variable answers for the person,
and `MIRX_REAL_DESKTOP=0` takes the feature away altogether. `scripts\mirx_voice.py --hear-only --as-real --say "..."`
shows what would be done.

**What goes to Nexus.** For a whole job, or for a thing you name in the window in front, the names and kinds of that
window's buttons, links, boxes and text go to Nexus `auto` with your words: what is on the screen now, as a list, not
a picture. That is what you allow by running Mirx with real desktop on (the default). Password and card fields are never on
the list, and neither is the browser's own toolbar. What was on the screen stays on this computer
(`runs/voice/<time>/go-N.json`); the session's report carries only the kinds of steps taken and why it ended.

**What it cannot do yet.** It knows a thing by its name, not by how it looks: "click the blue button", or a thing
with no name in the list (a picture, a game, a canvas on a web page), ends with what it could not do. A browser
window that is covered or on a screen that is off cannot be read (the browser stops listing its page), and Mirx
says so. Proven on Calculator, and on Amazon in Chrome on the Windows laptop (21 December); other programs and sites
are not proven.

**What it will not do.** With real desktop off, tasks run only in Notepad, Calculator and Paint windows that Mirx opened: it does not click,
type, read or close anything in another window, and a request for that is refused in words on the pill. The window
commands are the one exception, and a narrow one: they change a window's state through the window manager, as the
buttons in its title bar would, and touch nothing inside it (`src/mirx/window_cmd.py`; `MIRX_WINDOW_COMMANDS=0` turns
them off). Mirx does not speak: it writes on the pill.

**The microphone.** Speech is turned into text on this computer; the audio never leaves the machine, and the words
go to Nexus as text only to decide what they ask for. Two speech models can do it, and Mirx takes the first that is
there:

| Model | Size on disk | A sentence on the laptop's processor | Needs |
| --- | --- | --- | --- |
| Parakeet TDT 0.6B v3 (NVIDIA; run by sherpa-onnx) | 640 MB | about 0.25 s | `pip install sherpa-onnx`, then `python scripts/get_speech_model.py` |
| Whisper `base.en` (faster-whisper) | 141 MB | about 1.3 s | `pip install faster-whisper` |

On 21 December both were given the same 48 sentences spoken by the two Windows voices, clean, quiet, with room noise
and at 5 dB of noise, at normal and fast speed (192 readings each): Parakeet got 159 sentences word for word and
3.9% of the words wrong, Whisper 139 and 7.0%; in fast speech under noise 17 of 24 against 8 of 24. These were
synthetic voices, not a person at a real microphone. `MIRX_STT=whisper` or `=parakeet` picks one by name. Parakeet
writes "Mirx" as "Mercs" nearly every time and "seven" as "7". The name at the start of what you say is taken as
an address however it is spelt (Mercs, Merks, Mertz, Mert); "7" goes to the model as heard.

Whisper is looked for on the machine first: the Hugging Face cache the environment
names, the default one in the home folder, then `~/.cache/mirx/models`. A cache on a drive that is not plugged in is
passed over (this was the fault on the laptop on 21 December: `HF_HOME` pointed at an external disk).

Sound counts as speech when it is louder than three times the room's own noise and louder than a floor of 80 (16-bit
RMS). `MIRX_MIC_FLOOR` changes the floor: lower for a very quiet voice, higher for a room full of small noises. Every
five seconds the run's log (`runs/voice/<time>/voice.jsonl`, lines of kind `mic`) notes the loudest moment, the room's
noise, how many stretches of sound began and how many were too short to be speech: if Mirx did not react to something
you said, those numbers say whether it was loud enough to count. A laptop that cancels its own speakers at the
microphone (the Intel array on the hub laptop does) cannot be tested by playing a recording at it; `--wav file.wav`
feeds a recording in directly.

## The logo

A silver octagon mirror, and in it a face drawn by hand: two uneven eyes and a crooked smile. The frame is polished and
the face is not, on purpose: the mirror shows whoever is using it. Four notches come off the frame at the corners of
the glass. The vector master is `assets/mirx.svg`; `assets/mirx.png` (512 px) and `assets/mirx_mirror.ico` (16 to
256 px) are made from it with `rsvg-convert`. The sizes under 32 px come from a plainer cut with a bolder face,
`assets/logo/reflection/final/mirx_small.svg`. `assets/logo/reflection/make_logo3.py` draws both (`final()`); the
cuts that led here are kept beside it, and the first logo, a clean round mirror, is `assets/logo/mirror.svg`.

Every other format (the favicon set for a site, print files, app icons, one-color cuts, the mark with the name beside
it) is in `assets/brand/`; its README says which file is for what. The pill shows the logo in small while it is at rest.
