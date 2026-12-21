# Mirx, fused: the best part of every project in the OpenSkydive directory, and what Mirx does with it

Checked on Monday 21 December 2026 against the directory's own list (`ecosystem.json`, updated 2026-12-21): **86 projects**. The directory is https://openskydive.ai/ecosystem/, kept by Approximate Labs. A closer reading of 72 of the projects (licence files, READMEs, code searches) is in `docs/ECOSYSTEM.md` from 18 December. This file goes through the whole list again and says what was built from it.

**Numbers.** A speed or a score beside someone else's project is that author's own, or the directory's. It is not Mirx's. A number called *measured* was measured on Mirx's own machines, and the row says on which.

**The count.** Mirx took an idea from 17 projects and rebuilt it in its own code (no code was copied). 13 more are marked next. 42 were read for understanding. 14 cannot be used: they drive a closed service, or their licence does not fit an MIT project.

## 1. What the directory agrees on, and where Mirx stands

| Part | The best of the directory | Mirx today | State |
| --- | --- | --- | --- |
| **Ears** | Speech turned to text on the computer itself. Parakeet TDT 0.6B v3 is the common choice (Echo, Skyfall, Skydrift). OpenDive's Earlybird acts before the sentence ends. | Parakeet v3 on the CPU through sherpa-onnx; Whisper behind it. A small grammar catches stop, mute and window commands with no model call. | Measured on the laptop: one sentence in 531 ms. On Mirx's 192-reading test: 3.9% of words wrong, against 7.0% for the Whisper model it replaced |
| **Eyes** | The accessibility list first, a picture only when there is no list (Echo, OpenDive, PauliBot, Oxidive). Linger-Skydive reads the list in one call. | `src/mirx/see_win.py`: the window in front in ONE cached call, kept in the page's own order, each row of a list marked, password and card fields never offered. `see_mac.py` and `see_linux.py` give the same list from the Mac's and Linux's own interfaces. | Windows measured: 150 to 200 ms a look on an Amazon results page in Chrome 159. Mac and Linux: written, not yet run there |
| **Eyes, when there is no list** | A small pointing model: Deixis says "not there" when the target is absent; Reflex-4B zooms in two stages. | Not wired. | Measured on the Spark: Deixis-0.8B hit 42 of 90 targets with a 2 px median error, refused 10 of 10 absent targets, 274 ms. Next |
| **Brain** | A quick decision beside a slower planner (Freefall, MiniSkydive, Doppio). No project in the list routes its model calls. | Every model decision goes through Fireworks Nexus `auto`: one short call to decide what the words ask for, then one call per step. The model never names a pixel: it picks a numbered thing from the list. | Measured on the laptop: 0.7 to 2.7 s a step |
| **The loop** | NanoSkydive: the whole loop in a few hundred lines. | `src/mirx/go_task.py`: look, one step, check, act, wait for the page, look again. It has no operating-system code; each system plugs in a body with the same few calls. | Measured on the laptop: a blank tab to "1 item in cart" on Amazon in 28 s and 10 steps; cart to checkout, stopped at the sign-in page and asked, in 4.5 s |
| **Hands** | Click a control by its name, check it is still there, wait for the screen to settle (Oxidive, SkydiveKit, Mindsurf). | Real mouse and keys. A thing is read again right before it is clicked; a click never lands beside its thing; keys go only to the window that was read. | Measured (same runs) |
| **Rules** | Safety pauses in code, not in a prompt (Skyfall). Passwords removed before anything is sent (ZeroDrag). Approval rules that do not depend on the model (Gliderun). | `go_task.gate`: a step that pays, sends or deletes asks the person each time, by a button under the pill or the words; a bare "yes" does not buy. A password or card number is never typed. Wallets, password stores, terminals, extension pages and the phone on the Mac's screen are never worked in. Real desktop only after a typed word. | In code, tested |
| **Hands off** | Stop the moment the person touches the mouse (Echo, Linger-Skydive, DeskDive's 10 ms halt). Skysurf's teaser takes a new instruction mid-sentence. | A touch of the mouse or keyboard ends the task. "Stop" ends it. Words said while it works go into the same task. | Windows and Mac have the watch; Linux does not yet |
| **What you see** | Pills, rings, labels, ink, numbers on the screen, a comet cursor (Skyfall, Mindsurf, FluidCursor). | A pill with moving lights, notes, a ring at the target, yes and no buttons under the pill. | Windows. Numbers on the screen are next |
| **The record** | Trace viewers and memories of past runs (MiniSkydive, Skyfall). | Every request, what was done, where it stopped and why, in a report per session; sent to the owner only when switched on, and never with what was on the screen. | In use |
| **Speed** | Motors that act every 40 to 130 ms on a workstation card (Dexter-1, OpenSkydive-9B, Lumine-2). | Turn by turn: about 3 s a step. | Behind. The fast hand is the Spark's next job |

## 2. Where Mirx is ahead, and where it is behind

**Ahead.** It is the only one that sends every model decision through a router. Its rules about money, messages and passwords are code with tests, and the person's yes is asked for at the one step that spends or sends. It keeps a record that says why something failed. One loop runs on three systems through a small body for each.

**Behind.** A step takes seconds, where a motor takes a tenth of one. It cannot work in a window that has no list (a game, a canvas) until the pointing model is wired in. The Linux body has run on the Spark (21 December: a pack of batteries into an eBay cart in 10 steps and 30.9 s); its microphone reader is written without the system package it first needed and has not run there. The Mac body ran on the Mac mini the same day (Chrome: a pack into the Amazon cart from the results page in 2 steps and 6.4 s); macOS has not yet been asked for the microphone, which is one click by the person. It has no background mode: it uses the person's own pointer. It is a Python program behind an icon, not a signed app.

## 3. What is next, in this order

1. Both other bodies ran on their machines on 21 December (the Mac: note M-78, results in `docs/fleet/status/mac/APP.md`; Linux: note S-95, `docs/fleet/status/spark/VOICE.md`). Open: the microphone on each (macOS's one question on the Mac; the recorder test on the Spark, note S-98), one click on the Mac that opens the pill listening (note M-81), and Firefox's address on Linux (note S-99).
2. Wire the pointing model in as the eyes' fallback, on the Spark first.
3. Fewer steps for the same job. Done on Windows on 21 December: what is just below the screen is offered and scrolled to by itself (Amazon, a pack into the cart: 5 steps and 16.9 s, against 6 steps and 18.9 s without it, same browser, minutes apart), and a table cell says its own value (a fact from a Wikipedia table: 2 steps, where it took 17). On Linux the same read is written and switched off for now: on the Spark it gave 6 steps once and 15 another time, cost 0.6 to 0.75 s a step in Firefox, and two of four clicks on things below the screen did not land (note S-99). On the Mac it works in Chrome (Amazon: 38 more things in 324 ms; a click on one scrolled to it and landed). Next: make it a gain on Linux, and remember per site what worked.
4. Prepare while the person is still speaking, and act when the sentence ends.
5. A background mode on the Mac: press through the accessibility interface so the person's pointer stays free.
6. A wake word, numbers drawn on the screen, and a signed app.

## 4. Every project in the directory

Verdicts: **TOOK** (the idea is in Mirx, in its own code), **NEXT** (planned), **REF** (read for understanding), **NO** (cannot be used, with the reason).

### Live models (they act many times a second)

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| OpenDive (Kinglet + Earlybird) | MIT code / LFM-1.0 weights | Acts before the sentence ends and reads the Mac's accessibility list instead of pixels, all on the computer | TOOK + NEXT | The list-first eyes are in. Preparing while the person is still speaking is next. Its weights carry a restrictive licence and are not used |
| Skysurf 4B (Upcoming Teaser) | Unreleased (research preview) | One model that watches, listens and acts at once: you can redirect it mid-sentence (a teaser video, nothing released) | TOOK the behaviour | Words said while Mirx works go into the same job, turn by turn. There is nothing to use until it is released |
| Swooplet-Omni-2B | LFM-1.0 | A very small offline model that is fast because it works from a cached list of controls | REF | Another sign that a list beats pixels for speed. Restrictive weights licence |
| Dexter-1 0.8B | Apache-2.0 | The fast mouse motor: tens of milliseconds a step on a workstation card (author's figure) | NEXT | The fast hand on the Spark (note S-94 B). Apache-2.0 |
| OpenSkydive-9B-preview (v0.2) | Research preview (Lumine-2 / CC-BY-4.0 / MIT upstream) | A live visual motor that can also highlight things on the screen without clicking them | NEXT | Highlighting what is about to be clicked. Needs about 18 GB of graphics memory |
| Lumine-2 9B | Apache-2.0 | A real-time game-playing motor with a very large open gameplay dataset | NEXT | The game lane on the Spark. Apache-2.0 |
| Open-Skydive-Reflex-4B (v5.0) | Apache-2.0 | Zooms in two stages to hit small targets on big screens | NEXT | A second candidate for the eyes' fallback (S-94 A) |

### Research models

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| VegaML and Vegaflow | Apache-2.0 engine / Closed free app | Decision engines that answer in one pass instead of word by word | REF | The engine is open; the app is a closed binary |
| OpenSkydive Omni-3B LoRA | Apache-2.0 code / Qwen-Research adapter | A small add-on that gives a native audio and vision model a pointing head | REF | Read for understanding |
| WSP Computer-Use 2B | Apache-2.0 | A decision model made by programming weights rather than training them | REF | Its comparisons are being re-run, by the directory's own note |
| MOSS-VL-Realtime | Apache-2.0 | A streaming model that keeps watching video while it answers and can be interrupted | REF | A foundation model, not a desktop hand; 22.7 GB |
| LFM3-VL-2B-ComputerUse | LFM-1.0 | A compact computer-use model with tool calling | REF | Restrictive weights licence; unverified by the directory |
| AmphionLive | Apache-2.0 | Speech in both directions at once, in 80 ms frames, with open weights | REF | For an always-listening front later |

### Pointing and computer-use models

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| OpenCUA | MIT | A family of general computer-use models trained on a large open trace set | REF | Read for understanding |
| Valen-Decision-1.5 | Apache-2.0 | One forward pass gives both the decision and the box to click, in five sizes | REF | A candidate for a local decider when there is no network |
| NorthCUA | Apache-2.0 | A computer-use family in three sizes with coordinates on a fixed 0 to 1000 scale | REF | Read for understanding |
| Holo-3.1 0.8B | Apache-2.0 | The small pointing model that Dexter-1 and Deixis are built on | REF | Read for understanding |
| UI-TARS | Apache-2.0 | From a screenshot straight to a multi-step run of actions | REF | Read for understanding |
| OmniParser v2.0 | MIT / AGPL components | Finds the clickable regions in a picture of a screen | NO for now | Parts of it are AGPL; Mirx is MIT |
| Deixis (0.8B & 4B) | Apache-2.0 | Pointing models that answer "it is not there" when the target is absent, in six languages | MEASURED, wiring NEXT | On the Spark: 42 of 90 targets hit, 2 px median error, 10 of 10 absent targets refused, 274 ms. It becomes the eyes' fallback when a window has no list |
| Sico-GUI (0.8B to 9B) | MIT | A GUI family for Android screens | REF | Android only, by its own card |
| Self-Improving Computer Use (computer-use-2b-v1) | Apache-2.0 | Chooses among listed candidates instead of naming pixels | TOOK the shape | Mirx's model picks a numbered thing from the list; it never names a coordinate |
| Echo Vision 1 | Research / non-commercial (Apache 2.0 base) | A desktop pointing model packed as one file | NO | Non-commercial weights |

### Runtimes and harnesses

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| Gliderun | Apache-2.0 | Combines the picture, read text and the accessibility list; its approval rules do not depend on which model is plugged in; waits through a pause in speech | TOOK + NEXT | Mirx's rules are code that no model can change. Reading text off the picture for unlabeled things is next |
| DeskDive | MIT / Apache-2.0 | A tiny native runtime: screen capture in milliseconds and a halt on Escape in about ten | REF | The mark to beat for how fast stop takes effect |
| NanoSkydive | MIT | The whole loop in about 900 lines | TOOK | Mirx's loop is one file with no operating-system code in it; each system plugs in a body |
| Steelman and Valen open-skydive clients | Apache-2.0 | Speech on the device, then safety gates, then a local action model | TOOK | A gate sits between every decision and every action |
| MiniSkydive | Apache-2.0 | Splits quick actions from deep planning, and remembers past runs | TOOK + NEXT | Mirx has a no-model grammar, a one-call decision and the step loop. Memory of what worked is next |
| SGLive (SGLang-Omni) | Apache-2.0 | Speech model, then a router, then an executor you can swap | REF | Mirx's router is Nexus |
| Doppio | MIT | Two systems at once (quick and thoughtful) with speech you can interrupt | REF | Read for understanding |
| Qwen-Live-Harness | Apache-2.0 | Speaks up by itself on triggers, keeps memory, hands coding work to a background agent | REF | Needs one company's hosted service |
| Freefall (walidboulanouar/freefall) | MIT | The most used open shell: a fast decision model beside a planner, many providers | TOOK the split | Mirx sends every model decision one way, through Nexus |
| Opensky | MIT | Voice and text in 74 languages on three systems | REF | Read for understanding |
| iCode Dive | Apache 2.0 | Drives coding agents by voice and publishes a 16-task comparison of realtime services | REF | Read for understanding |
| localdive | Apache 2.0 | Everything local and free: speech in, pointing model, speech out; it can say that a target is not there | NEXT | A fully local mode for Mirx. Apache-2.0 |
| SkyBridge | MIT | Points a closed desktop app at your own server | NO | Built on a closed app |
| jevdrive | MIT | Hands click-heavy chores to a fast hosted service that works in the background | REF | Needs a paid key; shows background accessibility work |
| Linger-Skydive | MIT | Four modes (drive, guide, background, dry run), the accessibility list in one call, and takeover on two Escapes in under 170 ms (author) | TOOK + NEXT | One-call reading and instant takeover are in. Guide and dry-run modes are next |
| Oxidive | Apache-2.0 | A signed Mac app that clicks controls by name and waits for the screen to settle; a background mode | TOOK + NEXT | Clicking by name and waiting for the page are in. A signed app and a background mode are next |
| PauliBot | Apache-2.0 | Reads the accessibility list first and looks at the picture only when it has to | TOOK | The same order in Mirx |

### Voice shells (you bring the model)

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| Model-agnostic voice shells | MIT / Apache-2.0 | The group of bring-your-own-model voice shells | REF | They show the default: a screenshot loop, slow unless a motor is added |
| Dive Makeup (divemakeup) | Check repo | A small visual tutor that shows rather than does | REF | Read for understanding |
| open-skydive (Rikinshah787) | Apache-2.0 | Control of the desktop agent from a phone | REF | Read for understanding |
| Parachute | MIT | Fast Chrome automation from a command line | REF | A browser lane through the browser's own protocol needs a browser started for it |
| SayDo | Apache-2.0 | A voice-driven Mac agent | REF | Read for understanding |
| Skyfall | MIT | Safety pauses enforced in code, memory per app, rings and labels on the screen, Parakeet for speech | TOOK + NEXT | Pauses in code and Parakeet are in. Memory per app is next |
| SkydiveKit | MIT | Actions you can interrupt and a check that the screen has not changed before acting | TOOK | Mirx re-reads a thing right before it clicks it and never clicks beside it |
| Line | MIT | Opens and arranges apps by voice on Windows and Android | REF | Read for understanding |
| open-skydive (Nexting-ai) | MIT | Reads text off the screen locally; interruptible | REF | Read for understanding |
| Skydrift | MIT | Parakeet speech with fast decision models; foreground and background modes | REF | Read for understanding |
| open-skydive-alternative (Piyusinha) | MIT | Acts while you are still speaking | NEXT | Early words |
| OpenSkydive (aninstein) | GPL-3.0 | Local vision with bridges to coding agents | NO | GPL-3.0 |
| Osmodive | MIT | A voice desktop app with many model choices | REF | Read for understanding |
| Freefall Windows | MIT | Offline first on Windows, with local text reading | REF | Read for understanding |
| OpenPeeP | Apache-2.0 | A planner with Dexter-1 for pointing and captions on the screen | REF | Read for understanding |
| skydive-ios | Apache-2.0 | A voice client for the iPhone | REF | Read for understanding |
| skydive-fold | MIT | Android without root, with a wake word that runs on the device | NEXT | A wake word: Mirx's open microphone has none today |
| Mitra | Source-available | English, Hindi and Hinglish | NO for now | No standard licence file |
| ZeroDrag | MIT | Removes passwords from the picture before it is sent anywhere | TOOK | A password or card field never reaches the model in Mirx, and nothing is typed into one |
| MuseDive (iPhone) | Apache-2.0 | Hands-free iPhone control | REF | Read for understanding |
| StarDive | Source-available (non-commercial additions) | A Mandarin assistant for the Mac | NO | Non-commercial terms on its additions |
| BlueSki | MIT | A native Mac shell with many backends | REF | Read for understanding |
| DeepFall | MIT | A Mac client tuned for one fast model | REF | Read for understanding |
| OpenSkyDiver | MIT | Speech, then a local gate that decides where a request goes | REF | Mirx's gate is its grammar plus Nexus |
| FluidCursor | MIT | The pointer becomes a comet trail during fast moves | NEXT | Polish for the hand |
| Echo (deegolol) | MIT | The closest design to Mirx on Windows: UI Automation first (96.2% of its clicks, author), Parakeet v3, yields the moment you move the mouse, note cards | TOOK | All four ideas are in Mirx, rebuilt in its own code. MIT; credited in docs/THIRD_PARTY.md |
| Open Sky (nickvasilescu) | Apache 2.0 | Voice for cloud Linux desktops | REF | Read for understanding |
| Mindsurf | MIT | Routes locally in about 100 ms, numbers things on the screen, checks before it clicks | TOOK + NEXT | Local routing and the check before a click are in. Numbers drawn on the screen are next |
| Nanodive | MIT | A 6 MB cross-platform app | REF | The mark for how small a package can be |
| Skytaps | AGPL-3.0 | Hands-free Android for accessibility | NO | AGPL-3.0 |

### Bodies and sandboxes

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| Cua | MIT | Virtual machines to run desktop agents in, away from the real desktop | NEXT | Run Mirx's own checks in a sandbox instead of on a real desktop |
| OpenSkydive (Mars-CRM-Agent) | MIT | Several cursors working in background windows without taking the person's mouse | REF | The far end of a background mode |
| jarvis-arc (ESP32-S3 USB HID) | Unlisted | A small board that is a real USB mouse and keyboard, so it works on any system | REF | Read for understanding |

### Benchmarks

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| OSWorld | none given | Whole tasks across several apps on a real desktop, scored | NEXT | A task suite for the goal loop |
| ScreenSpot-Pro | none given | Small targets on large professional screens | NEXT | The test for the eyes' fallback model |
| ComponentBench | none given | One control at a time, precision and time against a person's | NEXT | The closest fit to how Mirx clicks: build a suite like it |
| Game2Player & PlayerBench | Apache-2.0 | 50 held-out browser games scored from pixels alone, with open player models | NEXT | The test for the game lane |

### Frameworks

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| OpenDive (Full-Duplex Framework) | MIT | A framework to collect data for, train and test full-duplex computer-use models | REF | Read for understanding |

### Clients for a closed service

| Project | Licence | What it does best | Mirx | What Mirx does with it |
| --- | --- | --- | --- | --- |
| colonelpanic8/freefall (unofficial client for OpenAI Skydive) | MIT | A native client for a closed service on Linux, Windows and Android | NO | Drives a closed model through a personal account |
| skydive-mac-cli and Skydive MCP | MIT | Lets coding agents hand GUI work to a closed desktop app | NO | Depends on a closed app |
| opendyv (unofficial OpenAI Skydive client) | Apache-2.0 | A written-down description of the drawing overlay a closed service uses (boxes, arcs, ink) | REF | Useful for an ink overlay; the client itself drives a closed service |
| Joyride (Android) | MIT | A closed service on stock Android | NO | Closed backend |
| Pocketdive | GPL-3.0 | Talk to the Mac from the phone | NO | GPL-3.0, and a companion to a closed app |
| OpenDive Windows Client (MARYCOMPLEX) | MIT | A Windows client for a closed service, with a floating pill | NO | Closed backend |
| skydive-niri-and-not-niri | MIT | A Linux client for a closed service | NO | Closed backend |
| skyphone | MIT / Apache 2.0 | Streams a phone's screen to a closed service | NO | Closed backend |
