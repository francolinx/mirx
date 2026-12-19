# The OpenSkydive ecosystem: every project, and what Mirx takes from it

Checked on Friday 18 December 2026 (evening, US Eastern). The list is https://openskydive.ai/ecosystem/, kept by Approximate Labs; its `ecosystem.json` held 72 entries that evening.

**How it was checked.** 72 shallow checkouts: the 70 repositories named on the page, plus NorthCUA's new home and SGLive's repository. For every checkout the licence file was read and the README and docs were read. The 70 listed repositories were also searched for 47 mechanisms (input method, capture, speech, safety, games, phone, pairing, and so on); the two late additions were searched by hand. Code was then read closely only where it bears on a gap Mirx has; those rows say **code read**. Entries with no repository were read from their model card or page. **Nothing from any checkout was executed.** These repositories hold several million lines in total; this is an assessment of every project, not a line-by-line audit of every file.

**Numbers.** Every speed and accuracy figure below is the author's own unless the row names who measured it. Do not repeat any of them as Mirx's.

**Verdicts.**

| Verdict | Meaning |
| --- | --- |
| TAKE | A pattern Mirx should rebuild in its own code. No code is copied |
| OPTION | An outside component Mirx could call. It stays outside this repository and must be declared in the README |
| REF | Read for understanding only |
| SKIP | Nothing Mirx lacks |
| NO | Must not be used: licence, a closed service, or it would make decisions outside Nexus |

The parts that come out of this file, and where each would live in Mirx, are in `docs/ARCHITECTURE.md`.

## 1. What the whole list says

1. **There are three shapes.** (a) A turn-based harness on any vision model: look, one model turn, act. Most shells are this, and so is Mirx today. (b) A cascade: a planner says the step in words, a small local "motor" model moves the pointer in a closed loop many times a second, and the planner keeps thinking beside it (Dexter-1, OpenSkydive-9B, Lumine-2 for games). (c) One streaming model that takes video and audio and emits actions (OpenAI's own product; open attempts are teasers or small). Shape (c) is not available through Nexus.
2. **Nobody routes.** A search of all 72 checkouts finds no mention of Nexus or FireRouter. Fireworks appears in four of them (Cua, Abhishek764/opensky, sglang-omni, Rikinshah787/open-skydive), each time as one ordinary provider among many. Sending every decision through one router with a per-step ledger is still Mirx's own.
3. **The open stack with the best desktop score plans with the model family Nexus serves us.** Approximate Labs' full runtime uses DeepSeek-V4.1-Flash as its planner, and their benchmark page lists that model, run as an agent, at 83.3% on OSWorld tasks at about 1.6 seconds a step, the highest figure in the rows we read. Mirx's brain is not the weak part.
4. **The published reaction speeds that look like Skydive come from the motor, not the planner.** About 40 ms a step for Dexter-1 and 110 to 160 ms for OpenSkydive-9B, on a workstation graphics card. Turn-based stacks report about 1 to 1.5 seconds to a first action.
5. **Almost every project stops the moment the person touches the mouse or keyboard.** Dexter-1, DeskDive, Linger-Skydive, SGLive, terencela/spacedive and sourabhsinha396/opendive all do. Mirx has a stop command and a kill switch but no such detection yet.
6. **Acting before speech ends is done two ways.** Some act on early words (OpenDive, MiniSkydive, Worky). Others only *prepare* during speech and act on the final sentence (terencela/spacedive, Doppio). The second way keeps Mirx's correction rule intact.
7. **iPhone Mirroring ignores ordinary background clicks.** Cua's click code first makes the app active through a private system call; Oxidive switches to real input for it. Oxidive also records the keyboard shortcuts that open a phone app with no picture at all.

## 2. Every project

### 2.1 Live motors and small models

| Project | Licence (from checkout or card) | What it is | Needs | Verdict | For Mirx |
| --- | --- | --- | --- | --- | --- |
| Dexter-1 0.8B, https://github.com/Steelman-Labs/dexter | Apache-2.0 | A small vision-language-action model that moves the pointer in a closed loop. A planner hands it steps in words (`Pointer('Click the "Search" field', window)`, `Type(...)`, `Key(...)`); it acts inside one named window and ends the session if the person moves the mouse | Server: PyTorch on an NVIDIA card (README: any 4090-class; openskydive.ai: 2.4 GB of graphics memory), or MLX on a Mac (README: 700 ms or more a round trip, poor). Client wheels: macOS, Windows x64, Linux x86_64 and aarch64 | **OPTION**, code read (Mac adapter) | The motor lane: Nexus still decides every step in words; Dexter only moves the pointer. Unknown until tried: whether its server runs on the Spark (aarch64 with CUDA) |
| OpenSkydive-9B v0.2 preview, https://github.com/approximatelabs/OpenSkydive | Apache-2.0 code; weights under their own terms | A desktop motor built on Lumine-2, plus a full runtime (`affordance/`): motor, a DeepSeek-V4.1-Flash planner on SGLang, local speech. Their figures: 112 to 130 ms a motor pass; "click the save button" in about 3 s; "stop" in about 0.2 s | Linux x86_64, RTX 50-class or H100, about 19 GB of graphics memory. Not Apple Silicon, not documented for aarch64 | REF | The clearest written planner-and-motor split (`docs/PROTOCOL.md`, `spec/`). Their own limits: trained on Linux at 1080p; small targets still missed |
| Lumine-2 9B, https://github.com/LumineResearch/Lumine2 | Apache-2.0 (code and weights) | A general game-playing model: watches the screen and plays with keyboard and mouse (5 looks and 30 action slices a second; 136 ms a turn on one RTX 5090). 35 games evaluated, 14 unseen | Linux x86_64 or WSL2, or Windows x64, with an RTX 40 or 50-class card and 16 GB or more of graphics memory | REF; OPTION only if such a PC exists | A possible "plays the hero" lane. No Dota and no game of that kind appears in its prompts or its evaluation, so the result is unknown |
| OpenDive (Kinglet + Earlybird), https://github.com/sahilmahendrakar/opendive | MIT code; Earlybird-29M MIT (card); Kinglet weights: read their licence first | Fully local Mac voice control. Earlybird writes words while they are spoken; a 23M model decides when there is enough to act; a 2B model picks the action | Apple Silicon, about 6 GB | **TAKE**, code read (`fastcu/live/voice.py`, `parakeet.py`, `namebias.py`); Earlybird is an OPTION | The rule that turns changing early words into words that are never taken back; two recognisers (fast for the trigger, accurate for the final); a bonus for names the machine knows. Their own note: on AirPods recordings Earlybird got about half the words wrong where Parakeet got about one in eight |
| Swooplet-Omni-2B, https://github.com/kareem-g/swooplet | PolyForm Noncommercial | One small offline model that sees, hears, clicks and types; Mac and Linux app | Mac or Linux | **NO** (licence) | Ideas only: a new request cancels the running one |
| Skysurf 4B | Teaser; no weights, no code | A 4B full-duplex prototype | - | REF | Nothing to use |
| OpenSkydive Omni-3B LoRA, https://github.com/wr-web/openskydive | Apache-2.0 | A Windows-first assistant. Route A is turn-based on any vision endpoint; route B streams changing frames while the person is still speaking; a small model refines click targets | Windows first; a gateway on SGLang | **TAKE**, code searched | Windows screen capture with `dxcam`, `mss` as the fallback. Mirx's Windows agent has no frame capture yet |
| WSP Computer-Use 2B, https://github.com/gogoymh/self-improving-computer-use | Apache-2.0 | Scores candidate actions in one forward pass; acts above a confidence gate, hands back below it | Rust; Mac, Windows, Linux | NO as a decider; REF | It would decide outside Nexus. The "act when sure, hand back when not" gate is the idea worth keeping |
| VegaML, https://github.com/NandhaKishorM/vegaml and Laya, https://github.com/NandhaKishorM/laya | Apache-2.0 | Calibrated decision models that can abstain; general classification, not computer control | - | SKIP | - |
| LFM3-VL-2B-ComputerUse (Hugging Face: Uddipan242) | LFM 1.0 | A 1.9B pointing fine-tune with GGUF files | - | REF | Licence terms not read |
| MOSS-VL-Realtime (Hugging Face: OpenMOSS-Team) | Apache-2.0 | A 22.7 GB streaming video-language model; its own page says it does not operate a desktop | - | SKIP | - |

### 2.2 Screen-pointing and GUI models

| Project | Licence | What it is | Verdict | For Mirx |
| --- | --- | --- | --- | --- |
| Deixis 0.8B and 4B, https://github.com/EschatiaLabs/Deixis | Apache-2.0 (code and weights); DeixisBench CC BY 4.0 | Pointing only: a screenshot and an instruction in, one JSON object out on a 0 to 1,000 grid: `{"x","y"}`, `{"box"}`, `{"start","end"}` or `{"not_found": true}`. The 0.8B has GGUF files of 0.5 to 1.5 GB for llama.cpp or Ollama. Card: click 44.5% (0.8B) and 55.3% (4B) on its own hard benchmark; refuses about two thirds of absent targets with about 5% false refusals; no speed claim | **TAKE** the output contract; **OPTION** the model | Use these four shapes, including "not found", for Mirx's own pointing call to Nexus. The model is the local "where is it" helper if Nexus pointing proves too slow |
| Holo-3.1 0.8B (Hugging Face: Hcompany) | Apache-2.0 | Locates a control from a description; the base of Dexter-1 and Deixis | REF | - |
| OmniParser v2.0 (Hugging Face: microsoft) | Not shown on the list. Cua's optional extension that bundles its icon detector is AGPL-3.0 | Finds icons and regions on a screenshot | NO for now | Licence risk for a public repository |
| Valen-Decision-1.5 (Hugging Face: Valen-Team) | Apache-2.0 | One forward pass returns typed decisions and boxes; five sizes; needs remote code and an NVIDIA card | NO as a decider; REF | Would decide outside Nexus |
| NorthCUA, https://github.com/beipo-ai/NorthCUA (the listed https://github.com/china-qijizhifeng/NorthCUA-Harness is now only a "moved" notice with no licence file) | Apache-2.0 | A model-agnostic desktop and web harness: working notes, live checks of the outcome, recoverable batches, evidence kept for every run | REF | - |
| UI-TARS, https://github.com/bytedance/UI-TARS | Apache-2.0 | A 7B GUI and game model; the repository is a parser and deployment notes, last changed September 2025 | SKIP | - |
| OpenCUA 7B to 72B (Hugging Face: xlangai) | MIT | Large turn-based computer-use models | SKIP | Too large and slow to help here |

### 2.3 Runtimes and harnesses

| Project | Licence | What it is | Verdict | For Mirx |
| --- | --- | --- | --- | --- |
| Freefall, https://github.com/walidboulanouar/freefall | MIT | In the corpus since 17 Dec. Version 0.3.0 now ships Windows and Linux previews | (taken 17 Dec) | Nothing new |
| DeskDive, https://github.com/lymvista/DeskDive | MIT or Apache-2.0 | In the corpus. One small Rust binary; physical mouse or keyboard input pauses it at once | (taken 17 Dec) | Adds weight to takeover detection |
| Opensky, https://github.com/saadkamal/opensky | MIT | In the corpus. Signed installers for Mac and Windows | (taken 17 Dec) | Nothing new |
| localdive, https://github.com/EschatiaLabs/localdive | Apache-2.0 (confirmed in the checkout) | In the corpus. Local models on Ollama | (taken 17 Dec) | Nothing new |
| NanoSkydive, https://github.com/TianyuCodings/NanoSkydive | MIT | In the corpus. About 900 lines; its README claims a first action in about 1 to 1.5 s | (taken 17 Dec) | A turn-based reference clock |
| iCode Dive, https://github.com/icodehq/icode-dive | Apache-2.0 | Now realtime-only: one realtime model (Qwen-Omni-Realtime or Gemini Live) does voice, frames and tool calls | SKIP now | A realtime service would bypass Nexus |
| Steelman open-skydive, https://github.com/Steelman-Labs/open-skydive | Apache-2.0 | Local speech, then a planner on any endpoint that speaks the Responses API, then Dexter-1 as the hands. Escape twice stops it; approvals on irreversible steps; starts before the sentence ends | REF | The reference wiring for the motor lane. Mirx would call `dexter-client` itself |
| Valen open-skydive, https://github.com/Valen-Team/open-skydive | Apache-2.0 | Installers for Mac, Windows and Debian; an offline practice canvas; per-click approval, with an opt-in single approval for a run of keyboard input; local OCR | **TAKE** | One approval for a run of typing |
| MiniSkydive, https://github.com/MiG-NJU/MiniSkydive | Apache-2.0 | Listens and watches all the time, starts before the sentence ends, reacts when the screen changes, stops at once. A fast mode acts; a planning mode checks that the task really succeeded. Any OpenAI-compatible vision and speech endpoint | REF | The closest project to Mirx's own position |
| SGLive, https://github.com/sgl-project/sglang-omni (`examples/sglive`) | Apache-2.0 | A cascade of separate OpenAI-compatible endpoints: speech recogniser, a text-only router, a screenshot executor. It keeps listening while it acts; any physical key or mouse press stops the task | **TAKE**, code read (router) | A text-only first hop before any picture (their note: about three times faster than a step with a screenshot). Their published clock, end of speech to first action, is 1.33 s at the median on recorded speech |
| Doppio, https://github.com/bigai-nlco/Doppio | MIT | A Swift app and a Python controller calling four separate services. Keeps only the newest waiting frame; gives a decision 1.4 s (text) or 2.5 s (image) and then escalates; drops late results from an interrupted turn; prepares intent during recognition | **TAKE**, docs read | A deadline with a fallback on every decision; late-result discard; prepare during speech |
| Qwen-Live-Harness, https://github.com/QwenLM/Qwen-Live-Harness | Apache-2.0 | A Mac harness on the Qwen Omni Realtime service | SKIP | Bypasses Nexus. Idea for later: "tell me when X appears" watchers |
| SkyBridge, https://github.com/OpenGCUA/SkyBridge | MIT | Re-points OpenAI's own Skydive app at a server you run, with a local certificate | **NO** | Built on the closed product and its traffic |
| jevdrive, https://github.com/awesamarth/jevdrive | MIT | A coding agent hands a whole screen goal to it as one tool call; needs a hosted model key | REF | Packaging idea: offer the Mirx fleet to other agents as one tool |
| Linger-Skydive, https://github.com/simplexai-labs/linger-skydive | MIT | Mac. Yields at once to human pointer, click or keyboard input; Escape twice aborts; zooms into a region for a second, closer look; strips secure text fields | **TAKE** | Takeover detection; a two-stage look at small targets |
| Oxidive, https://github.com/nhtera/oxidive | Apache-2.0 | Mac menu-bar app, accessibility first, waits for the screen to settle | **TAKE**, code read (`core/src/engine/prompt.rs`) | Its note on iPhone Mirroring: real input only; Home is Command-1, App Switcher Command-2, Spotlight Command-3 then the app's name and Return; ask the person if the phone asks to unlock |
| PauliBot, https://github.com/cybopal/PauliBot | Apache-2.0 client; server in private beta | A Swift Mac client that reads interface text first and takes a screenshot only when needed | SKIP | Confirms text-first |

### 2.4 Community shells

| Project | Licence | One line | Verdict | For Mirx |
| --- | --- | --- | --- | --- |
| https://github.com/castor639/airglide | MIT | Mac menu-bar app with a Windows port; local commands work with no model | (in corpus) | Nothing new |
| https://github.com/web-casa/divemakeup | Apache-2.0 | Pure Go for Mac, Windows and Linux; read-only by default, writing is opt-in; a journal of actions with undo | **TAKE** later | Action journal with undo for real-app mode |
| https://github.com/zicojiao/opendive | MIT | Mac agent wired to Gemini Live | SKIP | Bypasses Nexus |
| https://github.com/Rikinshah787/open-skydive | MIT or Apache-2.0 | Rust, Mac. "Your Mac on your phone" over Tailscale: the whole screen live, taps that click, Approve and Cancel, a QR code to pair | **TAKE**, docs read (`docs/phone.md`) | Live screens in the phone cockpit: one WebSocket, JPEG frames, at most 6 a second and only when the screen changed |
| https://github.com/Aadhihub/wingmate | Apache-2.0 | Mac, Windows, Linux. "Dual" mode locates the click target a second time independently and cancels on a mismatch; offline speech pack (Sherpa-ONNX) | **TAKE** | Two independent locates must agree before a risky picture click. Sherpa-ONNX is a cross-platform local speech option |
| https://github.com/abuzar0013/spacedive | MIT | Native Swift Mac voice agent on a realtime service | SKIP | - |
| https://github.com/terencela/spacedive | MIT | **Python on the Mac, like Mirx.** Prepares the first step during speech; instant voice keys; a game mode | **TAKE**, code read (`spacedive/prep.py`, `spacedive/fast/`, `spacedive/act/synth.py`) | Eager start. Voice-to-keys game mode. Hardware-level input posting in Python |
| https://github.com/BurdenOff/fluidAct | Apache-2.0 | Swift Mac assistant with a wake name | SKIP | - |
| https://github.com/starixs/SeedDive | PolyForm Noncommercial (its additions) | Mandarin Mac assistant on Doubao | **NO** (licence) | - |
| https://github.com/JuzerSaify/worky | MIT | **Windows** desktop agent on DeepSeek flash; starts on the first sentence and folds later words into the running task; add to a task while it runs | TAKE later | Add words to a running task without restarting it |
| https://github.com/carbongotfound/altitude | Apache-2.0 | Swift Mac app that draws arrows and checklists | SKIP | - |
| https://github.com/nettanvirdev/heydecent | MIT | Mac and Windows; control levels off, ask first, automatic | SKIP | - |
| https://github.com/nafisfaysal/OpenSkydive | MIT | Mac. "Click Star" works with no model, account or download, from local speech and local text detection | TAKE (check) | Confirm Mirx's instant grammar covers "click <visible label>" with no model call |
| https://github.com/ThinkFlowLab/openSkydive | Apache-2.0 | Mac, Windows, Linux x64 agent on any model | SKIP | - |
| https://github.com/AZERDSQ131/Open-Skydive | **No licence file** | Self-hosted backend on Mistral | **NO** | No licence means no reuse |
| https://github.com/BOT-HARI-01/opendive | MIT | Electron; validated on GNOME **Wayland**; acts through desktop portals | REF | The reference if the Spark's desktop session is Wayland |
| https://github.com/KiranTejz20005/OpenDive | MIT | One small Rust program for Windows and Linux; starts in a dry run that draws what it would do | SKIP | - |
| https://github.com/priyanshusaini105/paraglide | MIT or Apache-2.0 | Rust; Linux first, Windows preview. Transcribes locally while you talk; part of the work runs during speech and the rest 300 ms after you stop | REF | Design for a real-microphone clock |
| https://github.com/kenveroworks/benson | MIT | Swift Mac. Earlybird as the fast trigger with an optional accurate recogniser; voice routines in a file; masks keys, tokens and card numbers | (in corpus) + **TAKE** | Two-engine voice |
| https://github.com/UllrAI/OpenSkydive | Apache-2.0 | SwiftUI Mac preview that points at controls | SKIP | - |
| https://github.com/Anil-matcha/open-skydive | MIT | Mac agent on the model plan you already pay for | (in corpus) | Nothing new |
| https://github.com/Melinda-Mel/OpenSkydive | MIT | Mandarin fork of Opensky; corrects misheard app names; sends only the latest screenshot and the last two turns | TAKE later | Bias the transcript toward visible labels and app names |
| https://github.com/Abhishek764/opensky | MIT | Python and TypeScript agent for three systems; captures with `mss`; has a Fireworks provider preset | REF | - |
| https://github.com/elreco/opendive | MIT | Installers for Windows, Mac and Linux, including Linux ARM64 | SKIP | - |
| https://github.com/OpenSkyDrive/openskydrive | MIT or Apache-2.0 | Rust Mac voice assistant with no chat window and no wake word | SKIP | - |
| https://github.com/weishuyue/SkydiveKit | MIT | An Opensky-derived assistant packaged as a plug-in | SKIP | - |
| https://github.com/sourabhsinha396/opendive | MIT | Windows and Mac; waits while you move the mouse | SKIP | Same takeover lesson |
| https://github.com/Nexting-ai/open-skydive | MIT | A voice and screen front end for a coding agent session | SKIP | - |
| https://github.com/Heman10x-NGU/skydrift-openskydive | MIT | Mac; common requests never reach a cloud model | SKIP | Mirx already has instant commands |
| https://github.com/StarLight1212/open-skydive-mobile | MIT | An Android reading assistant for blind and low-vision users, in Mandarin | SKIP | - |

### 2.5 Hands, sandboxes and hardware

| Project | Licence | What it is | Verdict | For Mirx |
| --- | --- | --- | --- | --- |
| OpenSkydive (Mars-CRM-Agent), https://github.com/Mars-CRM-Agent/OpenSkydive | MIT | Two tools, `observe` and `act`. One `act` call carries a whole plan and each step is checked on the machine (accessibility text, a frame hash, or a small local model). With a streamed reply, a click target is used the moment its coordinates arrive | **TAKE**, code read (`native/.../Pointer/WindowEventPoster.swift`, `docs/native-executor.md`) | Waits checked locally; act on streamed coordinates. Their measurement for a phone streamed through an Apple developer-tools app they call Device Hub (bundle `com.apple.dt.Devices`): plain presses were dropped, presses carrying Command landed, and the mouse-up must be built after the hold |
| Cua, https://github.com/trycua/cua | MIT (the Spaces app is under a separate source-available licence; the optional perception extension is AGPL-3.0) | Cua Driver operates native apps on Mac, Windows and Linux, in the background. Spaces gives agents whole desktops across the computers you own | REF, code read (`libs/cua-driver/.../tools/click.rs`, `input/mouse.rs`); OPTION as a fallback | Its click code says iPhone Mirroring needs the target app made active first. The Driver is a fallback for phone taps (`cua-driver call click ...`). Spaces is the closest thing to Mirx's fleet. Do not install the perception extension |
| jarvis-arc, https://github.com/TKasperczyk/jarvis-arc | MIT | Firmware that makes a small badge a real USB keyboard and mouse; a Wayland input service; third-party notes on OpenAI's wire format | REF | A hardware keyboard and mouse is the input path no app can refuse; not this weekend. Its proof of concept needs a ChatGPT token and its own README warns about OpenAI's terms: never run it |

### 2.6 Clients for OpenAI's closed Skydive

All six need an OpenAI account with Skydive access and speak its undocumented protocol. The rule in `docs/SOURCES.md` stands: **do not use**. They were read only to understand the shape of the official loop: screen video goes up, commands come back on one open connection.

| Project | Licence | Note |
| --- | --- | --- |
| https://github.com/colonelpanic8/freefall | MIT | Linux, Windows and Android client |
| https://github.com/OttoOps/opendyv | Apache-2.0 | Rust client; its `docs/protocol.md` is a reverse-engineered description |
| https://github.com/fundotinc/joyride | MIT | Android port |
| https://github.com/Samraaj/Pocketdive | **GPL-3.0** | Phone browser that sees and steers the Mac's Skydive; pairs with a QR code and six digits typed on the Mac. The corpus said "repository not found"; this is it |
| https://github.com/PallavAg/skydive-mac-cli | MIT | Hands a task to the Skydive panel from a shell |
| https://github.com/nullarch/skydive-mcp | MIT | The same for coding agents |

### 2.7 Benchmarks and lists

| Project | What it is | For Mirx |
| --- | --- | --- |
| OSWorld, https://github.com/xlang-ai/OSWorld (Apache-2.0) | Whole-desktop tasks in virtual machines | The standard others report. Not this weekend |
| ComponentBench, https://componentbench.com/results | Single controls (set a slider, pick a date) timed against a person | A style of test to copy: one control, success and seconds |
| DeixisBench (in the Deixis repository, CC BY 4.0) | Clicks, boxes, drags and absent targets | The "target is not there" cases matter most |
| ScreenSpot-Pro (Hugging Face dataset: likaixin) | Small icons in professional software | - |
| Cua Driver Bench (Hugging Face dataset: earakely-scale) | 10 tasks, 5 runs each, on Linux and Mac | The one public table that includes OpenAI's product |
| awesome-skydive, https://github.com/Wanli-Lee/awesome-skydive (MIT) | 1,129 community cases of the real product, 49 failures, and `REALTIME.md`: eight skills where timing matters | Demo design. By its counts the timing skill people use most is changing course mid-task |
| Awesome-skydive-robotics, https://github.com/LambdaHumanoid/Awesome-skydive-robotics (CC0) | 235 demos of the product driving robot control panels, with failures | For the humanoid work, later |
| https://openskydive.ai/how-it-works/ , https://openskydive.ai/benchmarks/ , https://openskydive.ai/research/ | Approximate Labs' own explanation, probes and notes | Source of most third-party numbers in section 3 |

## 3. Numbers worth knowing

None of these is ours. "Who" is who measured it.

| Claim | Figure | Who | Caveat |
| --- | --- | --- | --- |
| Dexter-1 reaction, moving targets | 38.4 ms at the median; 92 to 100% hits | Approximate Labs, own workstation card | A synthetic probe, not a whole task |
| Dexter-1 static click | 39.6 ms a step; 18 of 19 after three steps | Approximate Labs | 720p targets |
| Deixis-0.8B (8-bit) reaction | 89.2 ms; 55.6% moving-target hits | Approximate Labs | Same probe |
| OpenSkydive-9B v0.2 | 111.7 to 129.6 ms a motor pass; 40.0% (24 of 60) on their OSWorld holdout | Approximate Labs (its maker) | 60 tasks |
| DeepSeek-V4.1-Flash as an agent | 83.3% on OSWorld tasks at about 1.58 s a step | Listed by Approximate Labs | 82 offline tasks; a different split from the row above |
| Single controls: a person | 100% at 4.8 s on average | ComponentBench | - |
| Single controls: OpenSkydive-9B v0.2 with a DeepSeek-V4.1-Flash planner | 76.0% at 5.46 s at the median | Approximate Labs | Live on Ubuntu |
| Single controls: Dexter-1 with a closed frontier planner | 98.9% at 9.1 s | ComponentBench leaderboard | Planner is not open |
| SGLive, end of speech to first action | 1.33 s at the median (recogniser 315 ms, router step 228 ms) | SGLang-Omni cookbook | Recorded or synthetic speech; a tunnel added about 250 ms a request |
| Turn-based reference | First action in about 1 to 1.5 s | NanoSkydive README | - |
| Earlybird-29M | Words about 90 ms before they end on clean speech; about twice real time on one processor thread; 12.6% of words wrong on average across eight test sets; 32% under background chatter | Its model card | English only |
| OpenAI Skydive against turn-based computer use, same model, Mac | About 82% in 35.5 s against about 42% in 103 s | Cua Driver Bench, as listed by Approximate Labs | The page does not say who ran it |
| OpenAI Skydive, "Click A. No, wait, click B" | Clicked A first 15 times of 15 | An independent test linked from openskydive.ai | One tester |
| OpenAI Skydive, 12 moving targets in 30 s | 7 hits; turn-based 0 | The same page | One tester |

## 4. Not verified

- Whether Dexter-1's server, Deixis or Earlybird run acceptably on the Spark (aarch64) or the Mac Mini M4. None was installed or run.
- Whether hardware-level taps reach iPhone Mirroring on this Mac's macOS version. Two projects say this is the way; nobody here has tried it.
- The Device Hub route to a physical iPhone (Mars-CRM-Agent's notes): not tried, what that app is has not been confirmed, and it needs Apple's developer tools.
- The licence terms of Kinglet, LFM3-VL-2B-ComputerUse, OmniParser v2.0 and the OpenSkydive-9B weights.
- Every figure in section 3.
- The web page showed 13 repositories that `ecosystem.json` did not list; they were taken from the page itself. If the page has changed since Friday evening, this file is behind it.
