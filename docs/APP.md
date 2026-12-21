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
- **You can speak to it.** While the pill is up, say a button's name ("draw a monkey", "Mirx, say hello") and it starts as if you had clicked it. The pill shows what it heard, so you can see that the microphone works. The words are matched with the buttons' names on this computer; no model is asked.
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
- Each run writes `runs/app/<id>.log`.
- The drawing buttons pass `--quick-close`: the Paint window a run opened is ended when the run is over, so Paint's "Do you want to save your work?" never comes on screen. The picture itself is saved in the run's folder under `runs/`.

Off Windows the pill is a first version: it is drawn the same way but the window around it is not see-through yet.

## The logo

A silver octagon mirror, and in it a face drawn by hand: two uneven eyes and a crooked smile. The frame is polished and
the face is not, on purpose: the mirror shows whoever is using it. Four notches come off the frame at the corners of
the glass. The vector master is `assets/mirx.svg`; `assets/mirx.png` (512 px) and `assets/mirx_mirror.ico` (16 to
256 px) are made from it with `rsvg-convert`. The sizes under 32 px come from a plainer cut with a bolder face,
`assets/logo/reflection/final/mirx_small.svg`. `assets/logo/reflection/make_logo3.py` draws both (`final()`); the
cuts that led here are kept beside it, and the first logo, a clean round mirror, is `assets/logo/mirror.svg`.

Every other format (the favicon set for a site, print files, app icons, one-color cuts, the mark with the name beside
it) is in `assets/brand/`; its README says which file is for what. The pill shows the logo in small while it is at rest.
