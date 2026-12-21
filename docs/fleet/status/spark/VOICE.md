# Mirx by voice on Linux: eyes, hands, hands-off, ears, pill on the Spark (S-95)

**Mirx on the Spark can hear now, with no sudo:** the microphone is the USB 2.0 Camera Analog Stereo, read
through `pw-record` (no PortAudio, no `pactl`, no `parec` here); a recorded sentence played into a null sink's
monitor was heard and logged ("Open the calculator."; "stop" came out as "So"). The address in Firefox is read
too (`look["address"]`, S-99).

Run 21 December 2026, 08:50-09:30 EST, on the Spark (GB10), X11 session (`XDG_SESSION_TYPE=x11`, DISPLAY=:1),
`gsettings get org.gnome.desktop.interface toolkit-accessibility` = true. Only windows opened for the check were
worked in; no Dota, no Steam, no sudo.

## 1. Eyes (`PYTHONPATH=src python -m mirx.see --look`)

- Look time on the Spark: **55-260 ms** per look (three looks in one run: 109, 103, 58 ms on one page; 207, 89,
  100 ms on another; 570, 62, 51 ms on Firefox's first look after load). The laptop's figure was 150-200 ms.
- Chrome 912x1028 with a throwaway profile (`runs/web_check/profile-chrome`): the page was read through AT-SPI
  (links, textbox, button, text lines in page order). No change was needed in `see_linux.py` for reading.
- **Amazon blocks real browsers from this IP.** `https://www.amazon.com/s?k=AA+batteries` gives Amazon's "Sorry!
  Something went wrong!" page in Chrome (fresh profile, `--force-renderer-accessibility`) and in Firefox (fresh
  profile, DoH off, IPv6 off), while `curl` with a browser user agent from the same machine gets the normal 1.9 MB
  results page (60 results). The eyes read that Sorry page correctly (5 things: search box, Go button, 2 links,
  the text line). The hands test was therefore run on **eBay** in our own Firefox window
  (`runs/web_check/profile-ff3`, `https://www.ebay.com/sch/i.html?_nkw=AA+batteries`): 74 things read, search box,
  filters and items listed with "— item —" lines in page order. Look times there: 49-250 ms.

## 2. Hands (`--goal ... --steps N`, every question answered no)

- `search for AA batteries and add a pack to the cart` on eBay: **state=done in 30.9 s, 10 steps** (model 832-1640
  ms a step, look 49-250 ms). It clicked a TRON AA Alkaline pack, chose "1 Pack (4 Count)", Add to cart, declined
  the protection plan ("No, thanks"), Proceed, and said: "Added a pack of TRON AA Alkaline Batteries (1 Pack, 4
  Count) to your eBay cart; it's the only item in the cart now." Synthetic clicks and typing through AT-SPI worked
  as written (`generate_mouse_event`, `generate_keyboard_event`, `KeySynthType.STRING`); no change was needed.
- `go to the cart and buy what is in it` (8 steps): **NOT RUN** - the permission system denied that command
  (it was not retried). NEED FRANCO: `PYTHONPATH=src .venv/bin/python -m mirx.see --goal "go to the cart and buy
  what is in it" --steps 8` (answers every question no; expected to stop at sign-in with state=no answer).

## 3. Hands-off on Linux (new)

`src/mirx/see_linux.py` `Sight.touched()`: XInput2 raw events on the root window (key/button/motion), reading only
the event's source device id; the XTEST pointer/keyboard devices (ids 4 and 5 on this Spark) are Mirx's own input,
anything else is a person. Live check: `touched()` False before, False after a synthetic AT-SPI click. Tests:
`tests/test_see_linux.py` (human source rule, key codes, to_raw, touched with a fake watch). Not tested against a
physical person's input (needs Franco at the keyboard).

## 4. Ears and the pill

- `pip install sounddevice sherpa-onnx`: sherpa-onnx 2.0.4 installed; **sounddevice cannot load: PortAudio library
  not found** (`libportaudio2` is not installed). NEED FRANCO: `sudo apt install libportaudio2`. `--mic-check`
  says `MIC {"devices": [], "using": "Windows default"}` (no device list until PortAudio is there).
- Parakeet v3 model fetched with `scripts/get_speech_model.py` into Mirx's own model folder (about 670 MB) and
  loads in **1.0 s**; `MIRX_STT` default now picks `parakeet-tdt-0.6b-v3` when the runtime is present.
- Typed commands through the voice script work: `scripts/mirx_voice.py --say "open notepad" --hear-only` ->
  command `go`, decided by `auto`, ok; `--say "turn on real mode"` -> command `real`, decided by `grammar`.
- Pill (Tk, from S-90-S-93): draws on the Spark's desktop with the second Python (.venv-pill, Tk 9.0) and font
  helvetica; it is the dark pill with the octagon logo and the two buttons. It does not take the keyboard: with
  the review full screen in Totem the active window stayed Totem (pid 4124404) before, during and after the pill
  showed. Not tested with the microphone (see PortAudio above).

## S-96: the watch with begin(), the read below the screen, and a fact from a table

21 December 2026, 09:38-09:45 EST, same Spark and Firefox throwaway profile (`runs/web_check/profile-ff4`),
planner files taken again (`go_task.py`, `see*.py`, tests; 44 tests passed).

- **Watch with `begin()`:** the eBay job below ran to `done` with `touched=False` and did NOT end with "Paused: you
  took the mouse or keyboard" at step 1; a synthetic click still does not count (tests and the live run).
- **`Sight.below(look)` written for Linux** (`src/mirx/see_linux.py`): time-bounded (0.7 s) AT-SPI walk under the
  view, things whose centre is below the bottom of the view within 1.5 screens, arranged with `see_win.arrange`
  numbered on from the screen's list, `BELOW` line, each thing marked `below`, `look["below_ms"]`; a page whose
  below-read took over 500 ms is skipped at later steps. `click` scrolls a below thing into view first
  (`Component.scrollTo`, else the wheel by its distance), waits until it says SHOWING and its place holds still,
  otherwise returns why. Stand-in tests in `tests/test_see_linux.py` (4, like the Windows ones).
- **Same eBay job, "search for AA batteries and add a pack to the cart":**
  - with `below`: **done, 6 steps, 26.2 s** (step 1 clicked a link that was below the screen: scrolled to and
    clicked; below reads 202-393 ms per step; look 78-256 ms; model 844-1457 ms).
  - without `below` (method removed for the run): **done, 7 steps, 26.4 s** (two scrolls, 1668 ms and 912 ms).
- **A fact from a table:** `--goal "Go to Wikipedia, open the article about the Golden Gate Bridge and tell me its
  total length"`: **done, 2 steps, 6.8 s** (laptop: 2 steps, 7.2 s); answer: "8,980 ft (about 1.70 mi / 2.74 km)";
  below reads 335 and 369 ms, looks 108 and 145 ms.

## S-97: planner's three changes to `below`, and what the Spark shows

21 December 2026, 09:50-10:05 EST, Firefox throwaway profile (`runs/web_check/profile-ff5`) and Chrome
(`profile-chrome4`), planner's `see_linux.py` taken (29 tests passed).

- **`scroll_to` check (asked for Firefox and Chrome):**
  - Firefox: `el.scroll_to(Atspi.ScrollType.ANYWHERE)` returns **True** but does **not** move a link inside a
    search result (rect stays at y 1081 below the view bottom 1025, SHOWING stays False; TOP_LEFT and BOTTOM_RIGHT
    the same). With the call trusted, the first eBay run failed 8 clicks in a row with "it did not come onto the
    screen (scroll to it and look again)". Changed in `see_linux.py`: `scroll_to` counts only when the thing says
    SHOWING within 0.45 s; otherwise the wheel by its distance runs (the S-96 path). After that the eBay job
    completed; 2 of its below clicks still could not be brought into view (steps 7 and 9) and the model recovered.
  - Chrome: on Linux Chrome's AT-SPI tree lists only what is on screen (224 raw items on the Wikipedia article, all
    with y inside the view, 0 below; `below` adds 0 things in 39 ms), so the below-click path does not arise there.
    Chrome also gets the sites' "SORRY" pages from this IP (eBay and Amazon).
- **Slow-page memory:** Firefox exposes no address field on AT-SPI (`look["address"] == ""`), so the slow-page skip
  never matched and `below` ran every step (~730 ms each on Wikipedia). Added a fallback key `title:<title>` when
  the address is empty (test added). `below_ms` on the Spark with the depth-first walk is 621-749 ms on eBay and
  Wikipedia (was 202-393 ms with the S-96 walk on eBay, 335 ms on Wikipedia).
- **Numbers with the new file (Firefox):**
  - eBay job with `below`: **done, 15 steps, 68.8 s** (below 621-735 ms per step; 4 clicks on below things, 2 of
    them failed to come into view and were retried by the model). Earlier S-96 file: done, 6 steps, 26.2 s.
  - eBay job without `below`: **stuck at 16 steps, 53.8 s** (did not finish in the limit; it had reached Proceed
    and wait). Earlier S-96 file: done, 7 steps, 26.4 s. The model's route varies a lot run to run (Nexus auto).
  - Wikipedia Golden Gate Bridge total length: **done, 15 steps, 47.5 s** with the planner file before the title
    fallback (below ~730 ms every step); second run with the fallback (page already open): **done, 1 step, 3.8 s**;
    earlier S-96 file: done, 2 steps, 6.8 s. Answer each time: 8,980 ft (2,737.1 m).


## S-98: the microphone without PortAudio, listening with a recorded sentence

21 December 2026, 10:30-11:00 EST, same Spark (x11, toolkit-accessibility true, PipeWire 1.0.5 running,
`pactl`/`parec`/`paplay`/`espeak-ng` absent; `arecord`, `pw-record`, `pw-play`, `pw-link`, `wpctl`, `pw-dump`,
`spd-say` present). Planner files taken: `voice_local.py`, `mirx_voice.py`, `test_voice_local.py`; Spark error
texts kept by hand (faster-whisper / openai / FIREWORKS_API_KEY hints); planner's 300 s wait for an answer stands.

- **What is there:** a real microphone, `USB 2.0 Camera Analog Stereo` (PipeWire source 48, vol 0.82). No `pactl`,
  so `input_devices()` returned [] and `--mic-check` could only try the default. Fixes in `src/mirx/voice_local.py`:
  - `sources_from_pw()`: when `pactl` is missing, list sources from `pw-dump` (Audio/Source by description,
    microphones first), and add each Audio/Sink's monitor as `<node.name>.monitor` (the null-sink test's name).
  - `recorder_commands()`: `pw-record` has **no `--raw`** option here (it failed: "unrecognized option '--raw'");
    removed. `arecord -D pulse` fails on the Spark ("Unknown PCM pulse": PipeWire, no PulseAudio): `_arecord_input_device()`
    reads `arecord -L` and uses `-D pipewire` when listed (else `-D pulse`, else the default).
  - A sink's monitor is a port, not a node: `pw-record --target mirx_test.monitor` set `target.object` but WirePlumber
    linked the default source (the camera) instead. For a `.monitor` source `pw-record` now starts with
    `node.autoconnect=false node.name=mirx-rec`, and `link_monitor()` runs `pw-link <sink>:monitor_FL mirx-rec:input_MONO`
    (same way as `--target mirx_test.monitor` was verified with a manual link: audio transcribed "Open the calculator.").
  - `MicPipe._pump`: a pipe read can return less than asked; the old `len(data) < want: break` ended the reader after
    8 blocks (0.24 s). It now joins short reads into 30 ms blocks (196 blocks in 6 s measured). Regression test added.
  - `scripts/mirx_voice.py`: on Linux the pill is off by default, so `bar.ov.alive` was False and `--listen` exited at
    once; the loop now keeps listening when no pill process exists (`bar.ov.proc is None`).
- **`--mic-check`** (`PYTHONPATH=src .venv/bin/python scripts/mirx_voice.py --mic-check`):
  `MIC {"devices": [{"device": 0, "name": "USB 2.0 Camera Analog Stereo", "through": "pw-record", "blocks": 4,
  "median": 0.0, "max": 0.0}, {"device": 1, "name": "mirx_test.monitor", "through": "pw-record", "blocks": 8,
  "median": 279.2, "max": 2264.1}], "using": "the default device"}` (camera mic quiet in an empty room; the monitor
  had residual audio). Null sink was created with `pw-cli create-node adapter '{ factory.name=support.null-audio-sink
  node.name=mirx_test media.class=Audio/Sink object.linger=true audio.position=[FL FR] }'` (no `pactl load-module`
  here) and destroyed with `pw-cli destroy 68`; speech was `spd-say -l en` (speech-dispatcher, espeak-ng module).
- **Listening, real mode off** (`MIRX_MIC=mirx_test.monitor ... mirx_voice.py --listen`, sentences played into
  `mirx_test`): session `runs/voice/20261221-105322`:
  - "open the calculator" -> heard **"Open the calculator."**, command task, stt 100 ms, `since_speech_ms` 915;
    Nexus `auto` decided `go`, result refused: "refused: real desktop is off".
  - "go on eBay and search for double A batteries" -> heard **"Go on eBay and search for double amataries."**,
    task, stt 68 ms, `since_speech_ms` 940 (slower rate -35: "Go on eMay, and search for double amataries.",
    stt 131 ms, 927 ms). Nexus `auto` decided `none` (not a request); nothing done.
  - "stop" -> heard as noise **"So"** (0.78 s, stt 29 ms), not recognised as "stop" (espeak-ng's synthetic "stop"
    is unclear to Parakeet; tried rates -10 and -35).
  - Parakeet model loaded in 1.05 s; `tests/test_voice_local.py` + `test_voice_bar.py`: 38 passed.

## S-99: the address in Firefox, and `below` on Linux

21 December 2026, 10:44-11:20 EST, Spark. Planner files taken: `see_linux.py`, `see_win.py`, `see_mac.py`,
`go_task.py` and their tests (50 passed).

1. **The address in Firefox.** Firefox lists the address bar on AT-SPI as an editable **combo box** inside the
   tool bar **"Navigation"**, named after its placeholder ("Search with Google or enter address"); its text comes
   through `Text.get_text` (value `http://127.0.0.1:8765/index.html`, later `www.ebay.com/sch/i.html?_nkw=AA_batteries`
   — Firefox shows it without the scheme). Added `address_from(raw)` in `src/mirx/see_linux.py` and
   `look["address"] = got.get("address") or address_from(raw)`: matches the placeholder label (Chrome/Firefox) or
   an editable combo box under the Navigation/Address tool bar (any language/search engine), ignores page combo
   boxes. Live `mirx.see --look` now prints `Address: www.ebay.com/sch/i.html?_nkw=AA_batteries`. Stand-in tests in
   `tests/test_see_linux.py` (placeholder, other-language toolbar fallback, page box ignored, Chrome entry);
   `tests/test_see_linux.py`: 17 passed.
3. **`below` on Linux** (off unless `MIRX_BELOW=1`, already in planner's file). Instrumented `look` with
   `below_nodes`, `below_walk_ms`, `below_arrange_ms` (also `below_ms`). On the eBay search page (Firefox,
   profile-ff7, view 166,217..1446,1075):
   - walk visits **592-779 nodes** (4 runs) in **125-221 ms** total (walk 124-219 ms, arrange 0-1 ms), adding 66-70
     things (cap 70). (S-97's 621-749 ms was a colder/other scroll state; the walk prunes by the visible band.)
   - **one wheel notch moves Firefox 113-114 points** (51 things shifted, 3 notches 114, 114, 114); **Page Down
     moves 750 points**. `notches_for` assumes 100 points/notch; with the 0.85 margin one requested screenful moves
     ~0.97 of a screen (114/100 x 0.85), so the wheel fallback is about right.
   - **eBay job** "search for AA batteries and add a pack to the cart", fresh Firefox profile at
     `ebay.com/sch/i.html?_nkw=AA_batteries`, `--steps 20 --wait 1`:
     - **with `MIRX_BELOW=1`: 5/5 done** — b1 7 steps 19.2 s; b2 6 steps 18.3 s; b3 8 steps 20.9 s; b4 7 steps 16.0 s;
       b5 8 steps 22.7 s (earlier profile-ff7 trial: 3 steps 8.0 s). below 87-397 ms a step, look 43-238 ms.
     - **without `below`: 5 clean runs not obtained.** First batch: n1 stuck 20 steps 71.9 s (wandered to
       amazon.com), n2 stopped 1 step 4.5 s and n3 stopped 0 steps 0.1 s (hands-off/Stopped), n4 done 13 steps
       37.8 s and n5 done 19 steps 47.6 s but on Amazon (the model left eBay; not the same job). Second batch: n3
       stuck 11 steps 43.3 s on eBay; the others hit focus/Chrome problems. Then eBay answered **403 SORRY
       "Something went wrong on our end"** to Firefox (all profiles) and to `curl` after ~15 loads from this IP, so
       the remaining without-below runs are **Blocked** until the block clears. Only the with-below numbers above
       are a clean comparison.
