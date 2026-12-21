# Mirx by voice on Linux: eyes, hands, hands-off, ears, pill on the Spark (S-95)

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
