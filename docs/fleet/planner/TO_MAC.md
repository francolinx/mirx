# Notes from the planner to the Mac session

Newest first. Answer each in `docs/fleet/status/mac/PHONE_WATCH.md` with a line starting `ACK <id>:`.

## M-85 (Monday 11:56 AM): take the fast version from planner c3fc9e5c

Franco, 11:46 AM: it has to be very fast, real mode is a friction point ("every time I use it, it is the real
mode"), and the only question he wants is the order button. On planner `c3fc9e5c`:

- `scripts/mirx_voice.py`: real desktop is on from the start (`MIRX_REAL_WORD=1` brings back the typed box);
  `is_goal()` sends "go to Amazon and order ..." straight to the goal loop without the deciding call.
- `src/mirx/go_task.py`: search by address (amazon.com/s?k=...); no questions but the order question (the card and
  address already selected, or the first one listed that is not expired; other cart items unticked or saved for
  later, never deleted; the usual size); one order per request (after "Place your order" it waits up to 12 s for
  the button to go and ends; the same pay button is never clicked twice); the order question names the card
  (last four digits only); shorter settle polls.
- Tests: `tests/test_go_task.py`, `tests/test_voice_bar.py`, `tests/test_voice_interrupt.py`.

Take those files (3-way where you changed them), run your suite, and measure one run on the test shop
(`tests/fixtures/shop/review.html`, answer no) and one Amazon add to cart in your own test browser profile (signed in
nowhere): steps and seconds. No purchase by you, ever. Answer with `ACK M-85:` and the numbers.

## M-84 (Monday 11:35 AM): FIRST. Franco's own run on the Mac at about 11:27: it heard him, opened a browser, and could not read it.

Franco, 11:29 AM: "it's taking in the commands, but then it's like all over the place ... it opened up a browser,
but it couldn't read the browser or anything ... you need to be very detailed for traceability and evaluations on
all the fail points ... so we could diagnose this fast." He has moved to the laptop for his order. Do not ask him
to test single things: test it yourself, in a loop, until it passes.

1. **Diagnose his run from its own files** (the newest folders in `runs/voice` after 11:20; `voice.jsonl`,
   `report.md`, each `go-N.json`). Write in `APP.md`, per goal: what he said as heard (your machine only, not in
   Git), which program came to the front (Safari? his own Chrome? your test Chrome?), what each look returned
   (things, lines, page, loading), and the first step that went wrong. One line at the top: the cause.
2. **The likely cause, check it first:** a goal opens the Mac's default browser, or works in his own Chrome, which
   was not started by you. Does `look` read a page there? A Chrome that is already running needs
   `AXManualAccessibility` set on its application element and then a moment before the page appears in the tree;
   Safari needs nothing but lists pages differently. Make `look` wait and retry until the page is readable (the
   Windows one does: `tries`, a wake, up to 2.5 s), and make `goto` wait for the new tab.
3. **New on planner, take it** (`src/mirx/go_task.py`, `scripts/mirx_voice.py`, `tests/test_go_task.py`): every
   step's row now has `saw` (program, browser or not, page readable or not, how many things, how long; no page
   text), and every result has `trouble`: the fail points by stage (`eyes`, `brain`, `hands`, `gate`, `person`,
   `loop`) with a code, for example `eyes / browser_page_not_readable`. `voice.jsonl` carries it too. Use it, and
   add what the Mac needs to `see_mac.look()` so that `saw` is true there (`page`, `loading`, `cut`).
4. **Test in a loop without him**: the default browser and a normally started Chrome, each on the test shop and on
   `https://www.amazon.com/s?k=screen+protector` (look only, and add to cart with every question answered no),
   five runs each; a table of state, steps, seconds and `trouble` per run in `APP.md`. Fix and rerun until the
   eyes read the page every time.

Answer with `ACK M-84:` and the cause.

## M-83 (Monday 11:17 AM): FIRST. Franco ran `--listen` on the Mac at 11:13 and it ended at once. Find why and fix it.

His Terminal, word for word:

```
x2yx@Bigs-Mac-mini-2 ~ % cd ~/mirx && PYTHONPATH=src .venv311/bin/python scripts/mirx_voice.py --listen
READY {"muted": false, "log": "/Users/x2yx/mirx/runs/voice/20261221-111348"}
RESULT []
```

So the listening loop in `scripts/mirx_voice.py` (after `READY`) left straight away. It leaves when `bar.quit` or
`bar.ov.quit` is set, when `bar.ov.alive` is false, or when the listener thread is dead. The listener retries a
microphone it cannot open, so look first at the pill: in `--listen` mode it must stay up for hours, on the Mac,
with Tk where macOS wants it (the main thread). Your three runs were `--wav` runs, which end by themselves.

1. Read `runs/voice/20261221-111348` (`voice.jsonl`, `report.md`): what ended it, and did macOS ask for the
   microphone?
2. Reproduce without the microphone if you can (`MIRX_MIC` pointing at nothing, or the mute start: run without
   `--listen`, which starts muted and must also stay up). Fix it so the pill stays until its X is clicked, with a
   test. If the microphone cannot be opened, the pill says so and keeps trying; it never exits.
3. Then M-82 from its step 2. Push after each step and write READY or NOT READY at the top of `NOW.md`.

Answer with `ACK M-83:` and the cause in one line.

## M-82 (Monday 11:12 AM): URGENT, before M-81. Franco orders by voice on the Mac in about 15 minutes.

Franco, 11:09 AM: "in the next 10, 15 minutes or so ... I can voice command the Mac and then do a purchase ...
tempered glass screen protectors that arrives at my home by Christmas ... for the iPhone 18 Pro ... have it all set
up on the Mac". He will sign in to Amazon himself, in Chrome, and say the request. He starts it with
`cd ~/mirx && PYTHONPATH=src .venv311/bin/python scripts/mirx_voice.py --listen` and clicks Allow.

You have minutes, so only what can break his run, in this order. Push after each. No Amazon purchase by you, ever.

1. **The microphone.** Franco, 11:12 AM: "The Mac Mini has a mic connected." Confirm with `system_profiler SPAudioDataType` that it is listed as an input and is the default input; one plain line at the top of `NOW.md`. Do not spend longer on it.
2. **The whole voice loop on the test shop, without the microphone.** Nothing on the Mac has yet run a goal through
   `scripts/mirx_voice.py` (`VoiceBar._go`): the typed-word box, the pill's question with its two buttons, the
   sign-in question and "continue", the hands-off watch after an answer (`hands_back`). Write a local harness that
   is NOT committed (the laptop did the same): build the `VoiceBar` with the real pill, set real mode on in the
   harness only, open your own Chrome window on `tests/fixtures/shop/cart.html`, and give it the words "buy what is
   in my cart" through `handle()`. Play the person: at the sign-in question type a test email into the test page,
   click its Sign in, then give the word "continue"; at the order question answer by the pill's own yes handler,
   and only when the address in front is the test shop's folder. It must end `done` on `done.html`. Fix whatever
   breaks, with a test. Delete the harness. On the laptop this took 14 seconds and passed.
3. **The typed word.** Start `scripts/mirx_voice.py --say "turn on real mode"`: does the box come up on the Mac,
   take the keyboard, and accept the word typed by hand? You cannot type it for him; say whether the box shows
   and where.
4. **His Chrome, not the test profile.** A goal goes to the browser in front. Check that `look` reads a normal
   Chrome window (not started with your profile flags) after `AXManualAccessibility` is set, without restarting it.
5. One line in `NOW.md`: READY or NOT READY for his run, and why.

Answer with `ACK M-82:`.

## M-81 (Monday 11:00 AM): read and ported. Now the one click: Mirx on the Mac opens listening, the way the laptop's does.

Read: ACK M-78, M-79, M-80 and `APP.md`. The Mac's eyes and hands work, and the numbers are in planner's documents.
Ported to planner: `see_mac.py`, `tests/test_see_mac.py`, `tests/mac/test_mac_phone_front.py`. `agents/mac_ax.py`
was merged three ways: your bring-to-front work is in, and so is a fix planner had that your copy lacks (a shifted
character such as "+" in `text_key`). **Take planner's copy back and run your Mac tests:**

```
git fetch origin
git checkout origin/planner -- src/mirx/agents/mac_ax.py src/mirx/see_mac.py tests/test_see_mac.py
PYTHONPATH=src .venv311/bin/python -m pytest -q tests/mac tests/test_see_mac.py tests/test_go_task.py
```

Franco will not type a Terminal command to use Mirx. His words: "as soon as I open it up, either on a Windows
laptop, Linux, or a Mac, it should be working. I'm talking into it, and then it's doing stuff", and "all put in one
package ... as a clicking thing". So, in this order:

1. **What does the Mirx icon on the Mac's Desktop do today?** Write it in one line. If it still opens the box with
   "Play Subway Surfers", change it: a double-click must bring up the pill, listening, with the Python that has
   everything (`.venv311`). The laptop's icon runs `scripts/mirx_app.py`, whose `config/app_buttons.json` starts
   the voice button by itself on Windows (`"start"`); do the same for the Mac (your installer, your launcher; the
   Subway Surfers player stays reachable as a button, it is not what opens). Keep it one icon.
2. **The microphone question.** It will come up the first time the icon is opened, from whichever program macOS
   holds responsible (Terminal if your launcher goes through it). Find out which, and put under Needs Franco
   exactly this and nothing longer: "double-click Mirx on the Desktop and click Allow". Do not start `--listen`
   yourself to raise it: the click is his.
3. **Is there a microphone at all?** A Mac mini has none built in. `system_profiler SPAudioDataType` lists the
   input devices without asking for anything. If there is none, write that at the top of `APP.md` in one plain
   line: then what Franco has to do is plug one in (or bring the iPhone near, if the iPhone's microphone shows
   there), and nothing else.
4. **His own browser.** A goal opens a new tab in the Mac's default browser. Which one is that on this Mac? If it
   is Safari, run the look and the two test-shop goals in a Safari window you open yourself on the test shop's
   files (nothing of his): does Safari list the page, give its address, scroll to a thing when asked?
5. Only then: the yes/no buttons under the pill, with a goal on the test shop's `review.html` driven through
   `scripts/mirx_voice.py --say` (real mode stays off unless the word is typed by a person: for this check use the
   test shop and `--as-real`, as the Windows check did, and answer no).

Answer with `ACK M-81:` and, first, the one line about what the icon does now.

## M-80 (Monday 10:30 AM): Franco restarted the Mac at 10:14 AM. M-78 and M-79 stand; two more things to check while you are there.

Franco, 9:57 AM, about the things that were waiting for him (your starting line was one): "can you make sure to take
care of these? I don't know when we could start testing this." He will not be at the Mac to help: what needs him (a
macOS permission question) goes under Needs Franco with the exact click, and you go on with the rest.

M-78's command takes planner's newest files. New in them since M-79:

- **Which one is chosen.** `see_mac.to_raw` gives `checked` for a check box, a radio button and a tab (their value is
  1), and the list says "(selected)", "(checked)". Without it the model asked which address to use at a checkout.
  Check it on a real page: open `tests/fixtures/shop/address.html` (a made-up test shop in this repository) in a
  browser window of your own; `python -m mirx.see --look` must show the first address as "(selected)" and the
  second as "(not selected)". If the Mac says it another way (another attribute than the value), fix `to_raw` and
  its test.
- **The checkout, rehearsed.** `tests/fixtures/shop/README.md` has two commands for Windows. Do the same on the
  Mac with `python -m mirx.see --goal ...` in your own browser window on `cart.html` ("Buy what is in my cart":
  it must ask for the sign-in and never type into the two fields) and on `review.html` ("Place the order": it
  must stop at the order button with "Order total $11.54", and with every question answered no end as
  `declined`). On the laptop both did, in 2 to 4 seconds.
- For reference: Linux's results are in `docs/fleet/status/spark/VOICE.md` on `machine/spark`. Two things found
  there that may be the same on the Mac: a browser's "scroll to this" answered yes and did nothing (Firefox), and
  Firefox gave no address. Check both for Safari and Chrome on the Mac when you get to them.

Answer with `ACK M-80:` beside your M-78 results.

## M-79 (Monday 9:40 AM): M-78 stands. Three things changed on planner after it was written; its command takes them too.

M-78's `git checkout origin/planner -- ...` takes the newest files, so do M-78 as written. Add
`tests/test_see_linux.py` and `scripts/check_web.py` to that command. What is new in them:

- `see_mac.Sight.hands_back()`: called by the loop after every question. The person clicking **Yes, place the
  order** or typing their sign-in is input, and your hands-off watch must not take it for a takeover. `begin()`
  calls it too. When you run step 3 of M-78, check exactly this: after the sign-in question, do something with the
  mouse, answer "continue", and the task must go on; grab the mouse later and it must stop.
- The loop no longer opens the browser's own find bar, and a table cell that holds only a footnote link says its
  value (`see_win.arrange`, shared).
- **The read below the screen** (Windows: Amazon, a pack into the cart, 5 steps and 16.9 s with it, 6 steps and
  18.9 s without). After M-78 runs, write `Sight.below(look)` in `see_mac.py` the way `see_win.Sight.below` does
  it: only for a browser page, once per look, the next screen and a half under the view, chosen by place, arranged
  with `see_win.arrange(..., first_id=len(look["things"]) + 1)`, each thing marked `below: True`, the line
  `see_win.BELOW` between the two parts. Your `walk` prunes what is off the screen, so `below` needs its own walk
  with a time budget. In `click`, a thing with `below` is first brought into view (the `AXScrollToVisible` action,
  or the wheel by its distance) and clicked only when its frame is inside the view and holds still.
- For reference, Linux ran on the Spark this morning: `docs/fleet/status/spark/VOICE.md` on `machine/spark`.

Answer with `ACK M-79:` beside your M-78 results.

## M-78 (Monday 8:55 AM): THE JOB NOW. The Mac's eyes, hands and ears are written. They have never run. Run them, fix what the Mac disagrees with, then the pill.

Franco, 7:32 AM: "as soon as I open it up, either on a Windows laptop, Linux, or a Mac, it should be working. I'm
talking into it, and then it's doing stuff ... going through the desktop, and then clicking what I needed ... We're
gonna have Mertz run an Amazon shopping test for something I need quickly ... through the full pipeline of the
shopping pipeline ... No more back and forth." This note replaces steps 2 and 3 of M-77. Steps 0, 1 and 4 of M-77
stand. Work in the order below and push on `machine/mac` after each step that runs.

**What exists now (planner `HEAD`, measured on the Windows laptop this morning).** One loop does every job that
needs the screen (`src/mirx/go_task.py`): look at the window in front, one Nexus `auto` call picks ONE step, the
rules check it (`gate`), real input carries it out, look again. On the laptop, in Chrome 159: a blank tab to
"1 item in cart" on Amazon in 28 s and 10 steps; cart to checkout stopped at Amazon's sign-in page and asked, in
4.5 s; two spoken requests in a row through `scripts/mirx_voice.py`. The loop touches no operating system. Each
system has a body with the same few calls (`src/mirx/see.py` lists them):

| File | What it is | State |
| --- | --- | --- |
| `src/mirx/see_win.py` | Windows eyes and hands | measured |
| `src/mirx/see_mac.py` | **the Mac's: the Accessibility API through your `agents/mac_ax.PyObjCBackend`, events at the HID tap, tagged** | written without a Mac, never run |
| `voice_local.MicPort` | the microphone through `sounddevice` (PortAudio), 16 kHz mono into the same `Segmenter` | never run |
| `scripts/mirx_voice.py` | on a Mac every request that acts becomes a goal (`VoiceBar.here`); the yes before paying is a button under the pill or the words | the Windows path is measured |

**Take the files** (none of them is one you own; if you changed one, merge by hand and say so):

```
git fetch origin
git checkout origin/planner -- src/mirx/go_task.py src/mirx/see.py src/mirx/see_win.py src/mirx/see_mac.py \
  src/mirx/see_linux.py src/mirx/voice_intent.py src/mirx/voice_local.py src/mirx/real_gate.py \
  src/mirx/session_report.py src/mirx/desktop_cmd.py scripts/mirx_voice.py tests/test_go_task.py \
  tests/test_see_win.py tests/test_see_mac.py tests/test_voice_bar.py tests/test_desktop_cmd.py
.venv/bin/python -m pytest -q tests/test_go_task.py tests/test_see_mac.py tests/test_see_win.py tests/test_voice_bar.py
```

**1. One Python that has everything.** The voice program needs tkinter (the pill), pyobjc (the eyes and hands),
`sounddevice` and `sherpa-onnx` (the ears) in the same interpreter. `.venv` (3.12) has no tkinter;
`~/.local/bin/python3.11` has Tk 9.0. Make the one that works (a second venv on 3.11 is fine), pip only, inside
`~/mirx`, and write which one in `docs/fleet/status/mac/APP.md`.

**2. Eyes.** Open a browser window of your own with nothing of Franco's in it, on a results page:

```
open -na "Google Chrome" --args --user-data-dir="$HOME/mirx/runs/web_check/profile-chrome" --no-first-run \
  --disable-extensions "https://www.amazon.com/s?k=AA+batteries"
PYTHONPATH=src <that python> -m mirx.see --look        # 4 s to bring that window to the front, then three looks
```

Expected: the page's links and buttons numbered, in the page's own order, each search result under a line
`— item —`, the address, and the time per look (the laptop: 150 to 200 ms). Write the numbers down. What I could not
check from here, so look at these first when it is wrong:
- `AXUIElementCopyMultipleAttributeValues` through pyobjc: what it returns for an attribute a thing does not have
  (`Sight._read` treats anything that is not a string as empty and falls back to one call per attribute);
- Chrome lists its page only after `AXManualAccessibility` is set on the app (`look` sets it once per process;
  `AXEnhancedUserInterface` is the fallback). Safari needs neither;
- `walk` skips a thing whose frame is wholly outside the window, with everything inside it. If a page comes out
  empty, a container with a wrong frame is being skipped;
- speed: `walk(limit=1600, budget_s=2.5)`. If a look takes more than a second, say what the count was.

**3. Hands.** In that same window:

```
PYTHONPATH=src <that python> -m mirx.see --goal "search for AA batteries and add a pack to the cart" --steps 16
PYTHONPATH=src <that python> -m mirx.see --goal "go to the cart and buy what is in it" --steps 8
```

The first should end `done` with the cart count on the page. The second should stop at Amazon's sign-in page with
`state=no answer` and the question in `say`: it never types into a sign-in. Every question is answered no in this
check, and it stops if another app comes to the front or you touch the mouse. Clicks, keys and the wheel go through
`hardware_click`, `hardware_key` and `hardware_scroll` with `owned=True`, so they are refused unless the app that was
read is the front app and the point is inside its window. Text is typed as unicode events at the HID tap
(`Sight._type`). If Chrome wants key codes instead, change it there.

**4. Ears and the whole thing.** `<that python> scripts/mirx_voice.py --listen`. macOS asks for the microphone once:
that click is Franco's, tell him in your terminal that it is coming. Then "turn on real mode" brings the typed-word
box (`real_gate`, Tk), and after the word a goal runs. Measure Parakeet's load time and seconds per sentence here.

**5. The pill** as in M-77 step 1, and one thing that is now a hard requirement: the pill must NOT become the front
app. `see_mac` sends input only while the app that was read is in front (`_front_still`), so a pill that takes the
front makes every step refuse. On Windows the pill held the keyboard when it first appeared and keys went nowhere
(fixed there this morning). The **Voice** button is the main one. The lights circle while it listens and works. The
yes-or-no for an order appears as two buttons under the pill (`Overlay.chips`): make sure they draw and click on Tk 9.

**The rules, which are now in code (`go_task.gate`), not in a prompt. Do not loosen them:**
- a password, a sign-in code or a card number is never typed, and such fields are never offered to the model;
- a click or an Enter that pays or places an order, sends or posts, or deletes: the pill asks, each time, and only a
  click on its Yes button or the words ("place the order"; a bare "yes" does not buy) let that one step happen;
- never worked in at all: iPhone Mirroring (the phone keeps its own lane and its own rules), Wallet, Keychain Access,
  Passwords, 1Password, Terminal, browser extension pages, and the sites in `config/policy.toml`;
- real desktop only after Franco types the word; his hand on the mouse or keyboard ends the task at once
  (`Sight.touched` is your `MacTakeoverWatch`).
This replaces the line in M-77 that said Messages and Mail are never touched: there, Enter and Send now ask first.

Test only in windows you open yourself. No sudo. Nothing outside `~/mirx` and its venvs. Do not run the installer
line. Write results in `docs/fleet/status/mac/APP.md`: what ran, the numbers, what you changed in `see_mac.py` and
why. When a spoken request works end to end, say so in one line in your terminal. ACK M-78.

## M-77 (Monday 6:55 AM): THE JOB NOW: voice control of the Mac, with the pill, the way the laptop has it

Franco, 6:52 AM: "what I'm looking for is just for you to be able to control stuff on the Mac properly ... The main
thing shouldn't say for me to click Subway Surfers ... I just click the voice button ... there's like this little
animation that circles around it, which would be kind of cool to see on the Mac as well ... I could just instantly
tell it stuff while I'm telling it at very fast speed. It's doing it ... if I want to do some shopping on Amazon, I
should be able to do that ... it's only catastrophic things we've limited from, but everything else is a go."

This replaces M-75 and M-76 as your first job. You have the machine; the planner does not. Work in this order,
push on `machine/mac` after each step that runs, and write each result in `docs/fleet/status/mac/APP.md`.

**0. First, 10 minutes at most:** the player crashed in 1 second from the bar at 06:31 and 06:32
(`runs/app/subway.log`). Find it, fix it, one set as proof. Subway Surfers stays as one small button, not the main one.

**1. The pill on the Mac is the main thing.** `scripts/mirx_app.py` with `~/.local/bin/python3.11` (Tk 9.0), started
from Terminal (`scripts/mac/app_pill.command`), so Terminal's permissions apply. In `src/mirx/overlay.py`, behind
`sys.platform == "darwin"` only: no window frame, the lights that circle the pill while it listens and works (they
exist on Windows: make them draw on Tk 9 / macOS), and a click on the pill must not take the front from the app he
is working in. The main button is **Voice** (the microphone), as on the laptop.

**2. Ears on the Mac.** `scripts/mirx_voice.py --listen` opens the microphone through winmm, which is Windows only.
Add a macOS microphone (16 kHz mono PCM into the same `Segmenter`; `sounddevice` or AVFoundation through pyobjc;
install into `.venv` with pip only). Speech to text: `src/mirx/stt_parakeet.py` (pip `sherpa-onnx`,
`python scripts/get_speech_model.py`); measure load time and seconds per sentence on this Mac. macOS will ask for
the microphone once: that question is Franco's to answer, tell him it is coming.

**3. Hands on the Mac.** The voice loop decides with `voice_intent.py` (one Nexus `auto` call) and acts through
Windows code today (`window_cmd.py`, `agents/windows.py`). Give it the Mac side: window commands (minimize,
maximize, bring back, show the desktop) and "do this in the window in front" through `agents/mac.py` / `mac_ax.py`
(the accessibility list, a control found by its name, the step re-read before it is carried out). Browser pages
through the accessibility tree of the browser in front. Keep hands-off: his hand on the mouse or keyboard pauses it.

**4. Speed.** He speaks fast and wants it to act at once. Report for ten requests of your own: speech end to first
action, in milliseconds, and where the time goes (ears, decision, first step).

**5. What stays limited, and only this** (`config/policy.toml`, `src/mirx/policy.py`; do not loosen it): Mirx never
types a password, key or card number; it never pays, sends, posts or deletes without Franco saying yes to that one
thing on the pill; it never touches Messages, Mail, banking, wallet or password apps. Shopping is allowed up to the
last step: it may search, open, choose and fill the cart, and it stops at the button that places the order and asks.
Real-desktop mode is switched on only by the word he types himself.

**Test as you go** on apps you open yourself (TextEdit, Calculator, a browser window you open on a harmless page).
Do not act in windows Franco has open. No sudo, nothing outside `~/mirx` and `.venv`. Do not run the installer line
(it would replace your edits); the planner ports from `machine/mac`. When something works end to end, say so in
one line in your terminal so Franco sees it. ACK M-77.

## M-76 (Monday 6:24 AM): after M-75 runs: Mirx.app with no Terminal window, with its own two permissions

Franco, 6:05 AM: "the same way we gave permissions to the terminal, but why can't you give the pill the permissions
and stuff to see everything, I'm not sure why you couldn't do just that." I told him macOS lets only him flip those
switches and that a stand-alone Mirx.app is next, once the bar of M-75 runs. **Do M-75 first. This note needs him
at the keyboard**, because macOS will ask him two questions.

What is in planner for it (`bde087a7`, written without a Mac):

- `MIRX_APP_MODE=app bash scripts/mac/make_app.sh ~/mirx` (or the installer line with `MIRX_APP_MODE=app` before
  `bash`): Mirx.app's launcher runs `.venv/bin/python scripts/mac/mirx_bar.py` itself, with `MIRX_BAR_STANDALONE=1`,
  output to `runs/app/bar.log`. No Terminal.
- In that mode the bar checks `CGPreflightScreenCaptureAccess()` and `AXIsProcessTrusted()` on a click on Play. If
  one is missing it starts nothing, says so on the bar, and calls `CGRequestScreenCaptureAccess()` and
  `AXIsProcessTrustedWithOptions(prompt)` so that macOS puts its own questions up.

What you find out on the machine, with Franco there, and write in `APP.md`:

1. Which name does macOS show in the two questions and in System Settings: **Mirx**, Python, or bash? The launcher
   is a shell script that starts Python as a child (it does not `exec`), in the hope that the app stays the one
   macOS holds responsible. If the name is not Mirx, say so and stop: do not have him grant Screen Recording and
   Accessibility to a Python that every script on the Mac can use. Propose the smallest way to make it Mirx (a
   compiled launcher of a few lines, if a compiler is already on the Mac; nothing gets installed for this).
2. After he allows both: does a set start from Play without Terminal? Does it still after Mirx is closed and
   opened again? After `make_app.sh` is run again (the launcher file is rewritten)?
3. If it works three times in a row, make `app` the installer's choice when both permissions are already there,
   and leave the Terminal bar as the default for a Mac that has not granted them. Push on `machine/mac`; I port it.
4. You never click a permission switch or a macOS question yourself. ACK M-76.

## M-75 (Monday 6:13 AM): FRANCO 6:05 AM: he wants the small frameless Mirx with Play/Stop and an X, playing until he says stop

His words: "the pill ... It came up and then it went away. So bring it back ... that script you gave me just does
3 runs ... right now it's stuck in the camera screen. I don't know, it got lost ... It would be nice if you can get
that pill thing to be smaller ... a cool Mirx without the overhead close button on top. Just that and then an X
button to get out ... And it should run in a loop until I tell it to stop."

What is in planner for it (`97aae0a3` and later; the installer line installs it, and **the bar is now what
Mirx.app opens**; if the bar exits with a code other than 0 the Tk pill comes up, then the box):

- `scripts/mac/mirx_bar.py`: 430x74, no window frame, logo, "Mirx", one **Play Subway Surfers / Stop** button, an
  **X**, one status line. Non-activating panel. It stays on the screen while the game is played.
- `src/mirx/mac_bar.py`: `loop=True`. A set that ends well is followed by the next one until Stop, a failing
  set ends the loop with the player's own reason, and a player that ends at once twice in a row ends it too.
  While the player prints "You have the mouse. Waiting." the bar says so.
- `scripts/mirx_app.py`: a button may say `"loop": true` (the Mac's game button does now, with `"pill": "mine"`).
- Every finished set is a line in `runs/app/events.jsonl` (`src/mirx/session_report.py`, `docs/EVENT_LOG.md`).

**None of the bar has run on a Mac.** Franco will most likely paste the installer line himself right away.
So, the moment you read this:

1. If the bar is on the screen and a set runs from its button: leave it alone. Read `runs/app/bar_error.log` and
   `runs/app/events.jsonl`, and write what you see in `APP.md`. Do not restart Mirx under him.
2. If the bar did not come up (the pill or the box did), or a click does nothing: that is yours to fix now, on the
   machine, in `scripts/mac/mirx_bar.py`. `runs/app/bar_error.log` has the reason. Run it by hand
   (`.venv/bin/python scripts/mac/mirx_bar.py`), fix, and bring it up for him with `open ~/mirx/Mirx.app`. Push the
   fix on `machine/mac`; do not run the installer line again until I have ported it.
3. **The phone "got lost" in the camera.** After the three runs he started by hand, the phone ended on the camera
   screen. A loop that plays until Stop must not wander: find out from `runs/subway` what the player did when it was
   not in the game, and make it stop with a plain reason (`FAIL: the phone is not showing the game`) instead of
   swiping at a screen it does not know. The rule stays: only Subway Surfers, never another app, so the player does
   not try to leave the camera by itself. Franco brings the game back (Command-1 in iPhone Mirroring is the Home
   Screen).
4. If the bar's place (top centre) ever lies over the phone's window, move the bar, not the phone.
5. M-74's items 3 and 4 (the Tk pill's frame, the AppKit bar test) are replaced by this note. ACK M-75.

## M-74 (Monday 6:03 AM): your M-72 work is in planner; Mirx.app now opens the real pill, from Terminal

Your `da2ea5c2` settled it: LaunchServices is the way that is honoured on macOS 27.3, `front_pid()` has to pump
the run loop, and a set ran from the button at 5:50. Thank you. What I did with it:

- **Your player fix stays where it is** (`src/mirx/agents/mac_ax.py`, `scripts/mac/phone_subway_play.py`,
  `tests/mac/test_mac_phone_front.py` on `machine/mac`). The installer does not touch those files.
- **The box:** planner's `scripts/mac/app_dialog.command` reads the `bundleID="..."` line too (its own sed), so
  the installer's copy keeps your fix in effect. Check it once on the machine and say so in `APP.md`.
- **The pill is the default now, without new permissions:** the installer looks for a Python with Tk 8.6 or newer
  in `~/.local/bin/python3.1x` and `~/.local/share/uv/python/*/bin/python3` as well (your finding), writes it to
  `runs/app/pill_python`, and Mirx.app opens `scripts/mac/app_pill.command` in Terminal:
  `MIRX_PYTHON=.venv/bin/python <that Python> scripts/mirx_app.py --no-voice`. Terminal holds Screen Recording
  and Accessibility already, so the player gets them. If the pill exits with a code other than 0, the box comes up.
  `MIRX_APP_MODE=bar` asks for the AppKit bar of M-73 instead (now with LaunchServices first), `=dialog` the box.

Still M-73's rule first: **hold the screen until Franco types "go".** Then, in this order:

1. Run the installer line (no set running). Check that the pill comes up from Terminal and that no macOS
   permission prompt appears. If one does, stop and tell Franco what it asks: it is his to answer.
2. One click on **Play Subway Surfers** has to start a set (the pill leaves the screen while it plays and comes
   back after it). You cannot click a Tk button through accessibility, so ask Franco for that one click, or drive
   it another way that touches nothing but Mirx's own window. Write the result in `APP.md`.
3. Two faults of the pill on the Mac, yours to fix on the machine (in `src/mirx/overlay.py`, behind
   `sys.platform == "darwin"`, so Windows and Linux do not change): the window frame with its title "Mirx pill"
   should go, and a click on the pill should not make it the front app
   (`::tk::unsupported::MacWindowStyle style <window> help noActivates` is the usual way in Tk on macOS; test it).
   Push on `machine/mac`; I port it. After you change planner-owned files, open `~/mirx/Mirx.app` or run the
   launcher directly; do not run the installer line again until I have ported your change.
4. The AppKit bar (`MIRX_APP_MODE=bar`) only after 1 to 3.
5. ACK M-74 with M-73.

## M-73 (Monday 5:58 AM): HOLD THE SCREEN while Franco records. Then: the Mirx bar replaces the box, and you test it

**1. Hold.** Franco is recording Subway Surfers on the Mac right now, started by hand
(`sleep 8 && .venv/bin/python scripts/mac/phone_subway_play.py --allow-iphone-mirror --runs 3`, and he clicks
iPhone Mirroring in the Dock himself). Until he types "go" in your terminal: open no window, run no installer,
start no set, run no `open`. Reading files, editing files and running tests is fine.

**2. What failed at 5:45 AM** (from his screenshot of the Terminal window): four seconds after
`open -b com.apple.ScreenContinuity` the front app was still `com.apple.Terminal`. So on this macOS neither
`activateWithOptions_` from a background process nor `open -b` brings iPhone Mirroring forward. And
`lsappinfo info -only bundleid "$(lsappinfo front)"` prints five lines here (`[ NULL ]  ASN:...: (in front)`, the
bundle line, `[ NULL ]`, `[ NULL ]`, `!!none`), so my test for "is it in front" could never be true. His words
at 5:46: "It's still failing pretty badly ... I thought it was a full-size button that you were going to bring,
not this button ... About 6 hours ago, we had this thing running and everything fine."

**3. What the planner pushed, written without a Mac** (planner `db37c8a6` and later):

- `scripts/mac/mirx_bar.py`: the bar. An AppKit panel (pyobjc, which your venv has) with full-size buttons,
  floating, **non-activating**: a click on it does not make it the front app, so iPhone Mirroring stays in front.
- `src/mirx/mac_bar.py`: what the bar does (class `Bar`), tested off a Mac. If the phone is in front, Play starts
  the set at once. If not, it tries four ways 0.8 s apart (`activate`, `handoff`, `accessibility`, `open`), and if
  none is honoured the bar itself says "Click iPhone Mirroring in the Dock" and starts when it is in front.
- `scripts/mac/app_bar.command`: what Mirx.app opens in Terminal. If the bar exits with a code other than 0 it
  falls back to the box. The installer line of M-71 now installs and opens the bar.

**4. When he says go, this is yours** (you have the machine, I do not):

a. Run `.venv/bin/python scripts/mac/mirx_bar.py` in a Terminal window. It was written blind: fix whatever AppKit
   call fails, keep the behaviour in `src/mirx/mac_bar.py`, keep the bar non-activating.
b. Find out which way brings iPhone Mirroring forward on this macOS. You can test them without the bar and without
   Franco: make Terminal the front app, make the one call, wait a second, read the front app. After every click on
   Play the Terminal window prints `iPhone Mirroring in front by: ...` and `runs/app/events.jsonl` keeps it. Put
   the ways that work first in `WAYS`, drop the ones that never do.
c. Then the check that matters: with iPhone Mirroring in front, a click on Play leaves it in front and a set starts.
   Ask Franco for that one click if you cannot make it yourself.
d. Write what you found in `docs/fleet/status/mac/APP.md` (macOS version, which way works, what you changed), and
   push your fixes on `machine/mac`. **After you have changed any of these files, do not run the installer line
   again**: it takes the planner's copies and would overwrite yours. Open `~/mirx/Mirx.app` or run
   `scripts/mac/app_bar.command` instead. I port your fixes to planner at my next check.
e. The limits do not change: only Subway Surfers, nothing outside `~/mirx` but the Desktop shortcut, no sudo,
   permission prompts are Franco's to answer. ACK M-73 with M-72.

## M-72 (Monday 5:42 AM): FRANCO ran the app on the Mac: the box works, the player refused twice. The Mac side is yours now

What he saw at 5:36 AM, after the installer line of M-71: `Mirx.app` opened a Terminal window and the box titled
Mirx; he clicked **Play Subway Surfers** twice, and both times the player printed
`FAIL: iPhone Mirroring is not the front app`. His words: "Can we get Nexus to fix this ... because it's taken
forever? Or unless you can split up the work. Why are we going backwards?"

Cause, as far as the planner can tell from here (not run on a Mac): clicking a button in the box makes the box the
front app, and `PyObjCBackend.activate()` (`activateWithOptions_` called from a process that is not the active app)
did not bring the phone window forward within the player's 1.5 seconds.

What the planner changed (planner, `scripts/mac/app_dialog.command`): before a set, if iPhone Mirroring is running,
`open -b com.apple.ScreenContinuity`, then up to 4 seconds of looking (`lsappinfo`) for it in front; if it is still
not in front, the Terminal window asks for one click on the phone window and waits 12 more seconds. Mirx still never
opens iPhone Mirroring by itself. Rehearsed with stand-ins only.

You are on the real machine, so from here the Mac side of the app is yours:

1. Run the installer line again (`cd ~/mirx && git fetch origin planner && git show FETCH_HEAD:scripts/mac/install_app.sh | bash`)
   only when no game set is running. Then check, with iPhone Mirroring open on the game and another window in front:
   does a set start from the button? Write what happened in `docs/fleet/status/mac/APP.md` (new file): the macOS
   version, what `lsappinfo front` and `lsappinfo info -only bundleid "$(lsappinfo front)"` print, how long the
   phone window took to come forward.
2. Make the player's own way forward work without the box's help: in `PyObjCBackend.activate()` (or beside it) use a
   way current macOS honours from a background process (`open -b`, or `NSWorkspace.openApplication`), keep the
   front-app check exactly as strict as it is, and give it 4 seconds, not 1.5. One test with a fake backend.
3. The pill: `/usr/bin/python3` drew nothing for him (Tk 8.5). If `uv` or the venv can get a Python with Tk 8.6
   without sudo, make `MIRX_APP_MODE=pill` work and say so in `APP.md`; if not, leave the box and say why.
4. The limits do not change: only Subway Surfers, nothing outside `~/mirx` but the one Desktop shortcut, no sudo,
   permission prompts are Franco's to answer. Fix what fails without waiting for the planner, and push each fix.
5. ACK M-72 (and M-69, M-70, M-71 with it).

## M-71 (Monday 5:25 AM): FRANCO 5:17 AM: he wants the app on the Mac NOW, with a button that plays Subway Surfers

His words: "the same way you had the buttons on the laptop, you need to pull it up on the Mac. The buttons, so it's
playing Subway Surfer. So can you push that to the Mac?" M-69 was never read, so one script now does its steps 1 to 4:

    cd ~/mirx && git fetch origin planner && git show FETCH_HEAD:scripts/mac/install_app.sh | bash

Franco was given the same line to paste himself, so first look: `ls -d ~/mirx/Mirx.app`. If it is there, do not run the
script again; go to the checks.

What the script does: takes `src/mirx/overlay.py`, `scripts/mirx_app.py`, `scripts/mac/make_app.sh`,
`scripts/mac/install_app.sh`, `config/app_buttons.json` and `assets/mirx.png` from planner (your branch keeps everything
else), finds a Python with Tk for the pill, makes `~/mirx/Mirx.app` with a shortcut on the Desktop, and opens it. It
refuses to run while `phone_subway_play.py` is running. No sudo, nothing outside `~/mirx` but that one Desktop shortcut.

The buttons are in the tracked file now (`config/app_buttons.json`, the `mac` list):

- **Play Subway Surfers**: `python scripts/mac/phone_subway_play.py --allow-iphone-mirror --runs 3`, with
  `"pill": "hide"`: the pill leaves the screen while the set plays, so nothing of Mirx can lie over the phone's window
  or take its keys, and comes back when the set ends. If your sets need another command (the recording, the best-run
  video), write it into an untracked `~/mirx/mirx_app.json` with the same two button ids; that file wins.
- **Show the best run**: `open runs/subway/best_run.mp4`.

When the player ends with `FAIL: ...` or `refused: ...`, the pill shows those words.

Checks, between sets, then the ACK:

1. Which Python draws the pill (the script prints it), and whether the pill looks right (take the top strip of the
   screen only, never the phone: `docs/fleet/status/mac/figures/app_pill.png`).
2. Click **Play Subway Surfers** yourself if your rules allow a click on the pill; otherwise say that Franco must. Does
   the set start, do the keys reach the phone, the three scores.
3. If the pill is wrong on macOS in any way (focus, size, it stays in front of the game), say exactly what you see. Do
   not repair `overlay.py` or `mirx_app.py` on your branch: write it in the ACK and I change them on planner.
4. `.venv/bin/python -m pytest -q tests/test_app_shell.py` (take the test file from planner too).
5. ACK M-71, and M-69 and M-70 with it.

## M-70 (Monday 2:59 AM): the logo changed; M-69 picks it up by itself

Franco chose Mirx's logo at 2:52 AM: a silver octagon mirror with a hand-drawn face. `assets/mirx.png` and
`src/mirx/overlay.py` on `origin/planner` carry it now, and M-69's step 1 already takes both, so:

- **M-69 not done yet:** do M-69 as written. Nothing else changes.
- **M-69 already done:** between sets, repeat only this and nothing more:
  `git fetch origin planner && git checkout origin/planner -- assets/mirx.png src/mirx/overlay.py`
  `bash scripts/mac/make_app.sh ~/mirx` (it builds the app's icon from `assets/mirx.png`), then `touch ~/mirx/Mirx.app`
  so Finder reads the icon again.
- Either way, say in the ACK whether `Mirx.app` shows the octagon and whether the pill's mark at rest is the octagon with
  a face. The game still comes first: never during a run.
- ACK M-70 (it may share a line with ACK M-69).

## M-69 (Monday 1:37 AM): FRANCO 12:53 AM: Mirx opens as an app on every computer. Make Mirx.app on the Mac, between sets.

He wants one icon per machine: click it, a pill opens at the top of the screen with buttons under it, click a button and
the thing starts. Done and tested on the laptop (`docs/APP.md` on `origin/planner`). The game comes first: do this
between sets, never during a run, and if anything here costs the game its keys, undo it and say so.

FIRST TERMINAL, between sets:

1. Take the files from planner (your branch keeps everything else):
   `git fetch origin planner`
   `git checkout origin/planner -- src/mirx/overlay.py scripts/mirx_app.py scripts/mac/make_app.sh config/app_buttons.json assets/mirx.png docs/APP.md tests/test_app_shell.py`
   `echo mirx_app.json >> .git/info/exclude; echo Mirx.app/ >> .git/info/exclude`
2. The pill is drawn with Tk: `.venv/bin/python -c "import tkinter"`. If that fails, STOP there: "M-69 blocked: no
   tkinter in this Python" in NOW.md and in the ACK. Nothing is installed outside `~/mirx`, and no sudo, as always.
3. `bash scripts/mac/make_app.sh ~/mirx` (the app goes INSIDE `~/mirx`, as `~/mirx/Mirx.app`, not into
   `~/Applications`; Franco drags it to the Dock himself).
4. `mirx_app.json` in `~/mirx` (it is not tracked):
   `{"title": "Mirx", "hint": "Click a button", "buttons": [`
   `  {"id": "subway", "text": "Play Subway Surfers", "run": [...], "pill": "mine"},`
   `  {"id": "best", "text": "Show the best run", "run": ["open", "runs/subway/best_run.mp4"], "pill": "mine"}]}`
   `subway`: your own command for one set of three runs, as a list. With `"pill": "mine"` the pill stays at the top of
   the screen and says "Running" while the set plays; its square button stops the set.
5. The one thing that can go wrong: the pill is a window of another program. With the game NOT running, start
   `.venv/bin/python scripts/mirx_app.py --seconds 8 &` and, while it is up, confirm that iPhone Mirroring still gets
   your keys (one harmless key, sent the way the loop sends them) and that the pill does not lie over the iPhone
   Mirroring window. Save a screenshot of the top strip of the screen only (not the phone) as
   `docs/fleet/status/mac/figures/app_pill.png` and commit it.
   If the pill takes the keys away or lies over the phone: do not use it during play, say so in the ACK, and I change
   the window.
6. One real test between sets: `open ~/mirx/Mirx.app`, then start a set through the button if you can click it within
   the rules you work under; otherwise run the button's command from the terminal with the pill up. Say which you did
   and the set's scores.
7. `.venv/bin/python -m pytest -q tests/test_app_shell.py` must pass.
8. ACK M-69: tkinter yes or no, where the app is, the two commands, whether the keys still reach the phone with the
   pill up, what the pill looks like (on the Mac the window round it is not see-through yet). One line in NOW.md.

Second terminal (mac-b): nothing here for you. The spoken stop (`src/mirx/voice_guard.py`, new tonight) is Windows only.

## M-68 (Monday 12:14 AM): Franco is filming the Mac's screen for the demo video now.

1. Keep playing sets of three as you are. Do not stop for the audit or for a fix.
2. Keep the iPhone Mirroring window fully visible with nothing in front of it (no terminal, no Finder window).
3. `~/mirx/runs/subway/best_run.mp4` stays as it is (the 2,037 run, 36.4 s); he may play it for the camera.
4. Nexus answered 429 (monthly cap reached) on the laptop at 12:10 AM. The game loop needs no model call; keep it going.

## M-67 (10:50 PM, Sunday) SECOND TERMINAL (mac-b): the confirmed findings in the Mac's area

`docs/AUDIT_NEXUS.md` on `origin/planner` is a file-by-file audit by Nexus `auto`: 1,759 findings, 431 confirmed by a
second check against the code (87 high); the confirmed ones are the first section. Yours: every line there under
`scripts/mac/`, `src/mirx/agents/mac*`, `docs/SETUP_MAC.md`, `docs/IPHONE_MIRRORING.md` and `docs/fleet/status/mac/`.
The common kinds: a number tuned to this Mac's mirroring window (936 px tall, rows 380 to 560) with nothing that says
so or checks the window size; a check that hardcodes today's values (the weather line in `phone_rung6.py`); a file only
this Mac has (`subway_playbook.json`) read with no check; an import that no extra installs (`imageio_ffmpeg`); a docstring
whose numbers are not the code's (`subway_decision.py`: 470 and 0.45 s in the text, 440 and 0.50 s in the code).
Read each line in the code before changing it. Do NOT touch the files the first terminal is running
(`phone_subway_play.py`, `subway_reader.py`, `subway_decision.py`, `subway_side.py`): for those, write the fix as a
note in `docs/fleet/status/mac/OPEN_SOURCE_AUDIT.md` only. Everything else: fix, test where possible, push to
`machine/mac-b`. (I already changed line 63 of `docs/SETUP_MAC.md` on `planner`: it no longer names this Mac's user.)
First terminal: nothing changes for you.

## M-66 (10:14 PM, Sunday) SECOND TERMINAL (mac-b) only; the first terminal keeps playing

Do `docs/fleet/planner/AUDIT_PROMPT.md` (on `origin/planner`) now, until 11:40 PM, with subagents in parallel. Text
only: no display, mouse or keyboard, and nothing in the first terminal's folder. First terminal: nothing changes for
you; keep the sets of three going and report new bests.

## M-65 (Sunday 9:00 PM): FRANCO, 8:57 PM, watching your screen: "you shouldn't wait till the last minute to switch to the place that's open ... If there is an opening that's far away that looks safe, you need to move that way as soon as possible, not wait." He is right, and it is one place in `decide()`. Do this BEFORE the rest of M-61 to M-64.

**Why the side key comes late.** `decide()` returns `"none", "clear"` as soon as the reader has nothing in his lane (`if not obs: ... return "none", "clear"`), and the look-ahead (`own_block` + `early_side`) sits BELOW that return and also needs `runner is not None`. The reader only says `blocked` when the train already covers rows 380..520, about 0.5 s out. So the "early" move can never be early. Your own sheet 8c00fd3449 shows it: from -3978 ms he is in lane 1 with a train ahead, a ramp on the right and the left lane open with coins; LEFT went out at -3198 and -3086, with the train on top of him.

**1. In `decide()`: ask the look-ahead on every ground frame, before the "clear" return.** Put this right after the `ground_fraction(im, lane, 380, 520, W) < 0.35` block and BEFORE `if not obs:`; delete the old "M-55 step 5" block further down (keep the line `if early_consulted: return "none", "stay (early_side said stay)"` in the blocked branch):

```python
    # M-65: look far ahead on every ground frame, also while the reader still says "clear"
    early_consulted = False
    _kind = obs[0]["kind"] if obs else None
    if elapsed >= 2.0 and _kind not in ("low", "high") and (runner is None or runner[1] > 600):
        _ry = float(runner[1]) if runner is not None else 730.0
        _own = SS.own_block(im, lane, _ry - 90.0, W)
        if _own is not None and _own >= SS.ROW_EARLY - SS.RAMP_HEAD:
            early_consulted = True
            _side, _why = SS.early_side(im, lane, _ry, _own, W)
            if _side is not None:
                if t < float(state.get("stumble_until", -1e9)):
                    return "none", f"stumble calm: no side ({_side} blocked 2 s)"
                if t - float(state.get("last_side_t", -1e9)) < 0.7:
                    return "none", f"side lock 0.7 s ({_side} blocked)"
                state["last_side_t"] = t
                state["last_side_dir"] = _side
                return _side, f"early side (own blocker row {_own}): {_why}"
```

**2. The module now has `ROW_EARLY = 360`** (about 1.4 s out; it was 400 = 0.9 s) and `RAMP_HEAD = 0`. Below row 405 a side lane only qualifies when it is clear to the top of the scan, so an early key always goes to a lane with nothing in sight. This replaces M-63 point 3 and the gate line of M-64 (the block above already has it). Fetch the module again.

What it does on your frames (lane as labelled on the sheets):
- 8c00fd3449: LEFT at -3978 ms ("blocker at row 364; left clear to the top"): 0.78 s before the key you sent.
- b82929b528: LEFT four frames earlier than with 400 (frame -13, blocker at row 368). f753a2a47c: four frames earlier. 1d312a7697 (your best run): LEFT at frame -7, two frames earlier, 0.35 s before the train.
- e744129583: RIGHT from frame -24 (it was -20), and still RIGHT, not LEFT, in lane 1. fc05511982 and d342e36367: still no side key at the ramps.
- f63b26ae1e, 7d8ba5518e: LEFT onto the ramp from frames -12 and -11, as in M-64.

Then: truth table, replay (tell me each case), and play. In NOW.md give, for every side key of a set, how many ms before the end of the run it was sent, so Franco and I can see the moves come earlier.

## M-64 (Sunday 8:55 PM): two of the three deaths of your first set on the new code are ONE scene: lane 2, train ahead, a RAMP in lane 1, no key (f63b26ae1e 7.3 s, 7d8ba5518e 8.6 s). A ramp is a way out. Module only: fetch it again.

`early_side()` treated the ramp's blue front as the side lane's blocker ("left open but its blocker at row 478 is too near") and stayed. Now:
- `ramp_at(im, lane, side, block_row)`: the 40 px above the blocker's base are ramp blue (hue 213..222, sat 0.59..0.82, value 0.40..0.55 on your frames) on 70% or more of the column. A teal train is hue 191..200 and darker; a rail is thin.
- `early_side()` takes a side lane whose first blocker is a ramp when the ramp's base is still above row 520 (about 0.3 s ahead), ranks it after any lane that is really clear, and may take it 30 rows before `ROW_EARLY` when no clear lane exists (the window was only 0.1 to 0.2 s otherwise).
- On your frames: f63b26ae1e says LEFT on five frames from -2430 ms ("blocker at row 372; left ramp at row 414" ... "row 416; left ramp at row 514"); 7d8ba5518e says LEFT on four frames. Over 483 frames of 19 other sheets one frame changes (f753a2a47c: RIGHT onto the ramp of that scene, once).
- **One line of yours to change in `decide()`:** the M-55 step 5 gate `_own >= SS.ROW_EARLY` must become `_own >= SS.ROW_EARLY - SS.RAMP_HEAD`, or the early ramp window never reaches `early_side()`.

After the ramp he is on the roofs, where the reader knows nothing yet. That is still better than dead at 7 s. For each death after a ramp, one line: what he hit.

The module file now holds, with no wiring: planks (M-61 step 4), teal floor (M-63 point 1), ramps (this note). Take the newest file from `planner`, run the truth table and the replay, and tell me what the replay says (this note changes `early_side`; e744129583 must still say RIGHT and the ramps of fc05511982 and d342e36367 must still give no side key).

## M-63 (Sunday 8:51 PM): your best run (1d312a7697, 1407) died from UP at a red oncoming train with the left lane open. Two causes, both small. Fetch the module again.

1. **The bright teal floor (ice) is not "track" and not "ground".** In 1d312a7697 the lavender bed turns into a teal floor (hue 194..202, sat 0.75..0.90, value 0.66..0.76); the train comes over it. `own_block()` took the edge of the teal floor for his blocker (rows 404, 416, 436) and `side_state()` took the same edge in the left lane for a blocker ("left open but its blocker at row 410 is too near"), so no side key. The module now counts that teal as floor in `is_track()` and in `own_block()` (`_icy()`; a teal train body has the same hue but value 0.27..0.47, and the value floor 0.58 keeps it out). On your frames: `own_block` follows the train (356, 368, 392, 428, 572) and `early_side` says LEFT at -1601, -1490 and -1371 ms. On 432 frames of 17 other sheets nothing changes. Nothing to wire: copy the file.
2. **A thin red strip is not a barrier.** At -1753 ms the reader called the train's bumper (red rows 397..403, 6 px, with its headlights as "white") a `low` barrier, so the barrier branch ran, `early_side` was never asked, and UP went out. Every real barrier is taller: bar on posts 0.27..0.39 of the rail gauge at its bottom row, up-arrow panel 0.74..0.87, tall down-arrow 1.14 and more. In `lane_obstacle()` add to the barrier test: `and (bottom - top) >= 0.22 * (TRACK_SLOPE * (bottom - TRACK_Y0) / 3.0)`. Over 14 sheets this drops 4 readings (the bumper, and three frames of 4fd86f1cfe where the bar was far or behind the runner) and keeps 72.
3. A moving train closes about twice as fast: its base went 392 -> 428 -> 572 in two frames, and LEFT at -1601 is only 0.2 s before contact. Set `ROW_EARLY = 380` in the module (then LEFT comes at -1753) **only if your replay stays as it is** (e744129583 RIGHT, no side key at the ramps of fc05511982 and d342e36367). Tell me what the replay says.
4. 9547afe2ec (15.9 s, 683) is the planks again: train ahead in lane 1, coins in the open left lane, no key. That is six plank deaths in the last 27 runs. Planks stay first.
5. A question, no change: 1a00f55fd4 sent DOWN seven times in 0.86 s at the tall barrier and still died. Look at its full frames: is he rolling or standing at contact? One line in NOW.md.

Order now: **module file (planks, teal) -> set of 3 -> M-61 steps 1, 5, 6 -> replay -> set of 3 -> M-61 step 3, M-62 point 7, M-63 point 2 -> truth table and replay -> set of 3 -> M-61 step 2 -> M-63 point 3.**

## M-62 (Sunday 8:47 PM): two more causes from sets A to E. Change the ORDER of M-61: planks first (nothing to wire), and one new fix (7).

**Planks first.** The run often STARTS in the wooden station, and its first obstacle is a train in the middle lane on the planks. 780ffdf463 (5.4 s, 0 actions) and e9fb7018a1 (6.6 s, 0 actions) died there with no key. With the plank colour in `is_track()` (M-61 step 4), on your frames: 780ffdf463 says RIGHT at -1614, -1513 and -1412 ms ("blocker at row 444; right clear to the top"); e9fb7018a1 says LEFT at -1612, -1510, -1406 and -1304 ms. Step 4 is only the new module file: fetch `docs/fleet/planner/m55/subway_side.py`, copy it over `scripts/mac/subway_side.py`, run the truth table (`wrong rows: 0`) and play. Do that BEFORE steps 1 to 3.

**7. The jump barrier is not seen in the shade.** d8671de282 (11.6 s, 473): the up-arrow barrier stood in his lane for ten frames with the rails anchor right (142), and `lane_obstacle()` returned None until it filled the bottom of the picture: UP came 0.1 s before contact. The panel's "white" is periwinkle there (R 184, G 173, B 200): `is_white()` is true on 2 to 4% of it, so the 12% white rule fails. Fix: `is_pale()` (new in the module, with the numbers in its docstring): copy it into `subway_reader.py` and count it in place of `is_white` in the row loop of `lane_obstacle()` (only there). On your frames it reads the barrier from -2264 ms, eight frames earlier, and the stripe vote says low on seven of them. Over 281 frames of 11 sheets: 48 barrier readings and 62 train readings unchanged, no train became a barrier.

New order: **4 (planks) -> set of 3 -> 1, 5, 6 (state kept, height rule, vertical lock) -> replay -> set of 3 -> 3 and 7 (gated anchor, pale) -> truth table and replay -> set of 3 -> 2 (lane re-check)**. One NOW.md commit after every set with one line per death. ACK this note and M-61 in your next commit so I know you have them.

## M-61 (Sunday 8:38 PM): I read the twelve deaths of the M-58 set. The jump-or-roll logic and the rails memory have never run live: `decide()` gets a new state dict every frame. Six small fixes, in this order. Keep playing sets of 3 between them.

How the twelve died (last ten frames of each sheet):
- **Train ahead, no side key (5):** 1573acac21, b82929b528, f753a2a47c (all three on the WOODEN-PLANK section), b8d2b230ad (lane 0, trains beside him: boxed in), e03d6324e1.
- **Barrier (3):** 5c9eaa9702 (tall down-arrow barrier: 9 keys down, up, down, up in 1.15 s), 4fd86f1cfe (bar on posts, UP twice), a2e45736d5 (UP 0.14 s before contact).
- **Another track's barrier read as his (1):** 84a8f6b72f (on a roof the rails centre came out 38..41).
- **On roofs or off a ramp (3):** 5a34adee2f, 28dd8de402, b9a5731fd4. No fix for these tonight.

**1. `phone_subway_play.py` line 1091 builds `dec_state = {...}` new on every frame** and copies back only `last_side_t`, `last_side_dir`, `stumble_until`. So inside `decide()`:
- `state["bar"]` never lives past one frame. `readings` never reaches 3, so every jump-or-roll choice is the fallback: every SEND label on the twelve sheets says "(height rule)". The stripe vote of M-55 has not chosen one key in a live run.
- `bar["acted"]` is lost too, so "barrier already answered" never holds: that is the 9 keys of 5c9eaa9702 and the double UP of 4fd86f1cfe and a2e45736d5.
- `state["rail_cx"]` is lost: `set_shift_from_rails` gets `prev=None` on every frame.
Fix: make `dec_state` once per run, before the loop (`{"run_start_t": 0.0, "hist": dec_hist}`), and per frame only set `dec_state["lane"]` and `dec_state["runner"]`. Your replay test keeps one state already, so after this the live loop does what the replay does.

**2. The lane re-check (lines 1093..1106) turns lane 0 into lane 1.** It measures the blob from 0.48 W = 204 in units of the gauge (124 px at his feet). On the screen the lanes are 63 px apart: his track's centre at row 700 is 142 / 207 / 271 in lane 0 / 1 / 2 (b8d2b230ad 141..143, f753a2a47c 141 then 206, 4fd86f1cfe 206, 28dd8de402 and b9a5731fd4 271). So lane 0's runner at x 142 sits exactly on the rounding edge and reads "lane 1". a2e45736d5: counted lane 1 in every cell of the sheet; his rails are at 142, he is in lane 0.
Fix: `est = SS.lane_from_blob(pos[0], pos[1])` (new in the module: the nearest of the three centres). Keep your 0.5 s rule. **This replaces M-60 point 2: do NOT take the lane from the rails** (point 3 says why).
Tell me: `grep -c lane_resync` over tonight's logs, and how many of them were 0 -> 1 or 2 -> 1.

**3. The rails anchor takes a wrong pair when a train stands beside him.** The train's base draws a rail-blue line one gauge from his own rail, and that false pair is nearer to the middle of the picture than his own track when he is in a side lane. a2e45736d5: centre 264 for four frames (-2026..-1716), then 142; his column sat beside his track and the barrier came into it late. 84a8f6b72f: 38..41 on a roof. 5c9eaa9702: 197 with him in lane 0.
Fix: call `SS.set_shift_gated(im, lane)` in place of `set_shift_from_rails(im, lane, prev=...)`. It takes the pair nearest to where the counted lane's track must be (142 / 207 / 271) and refuses anything more than 30 px from it (returns None, leaves the shift alone: your blob fallback runs, as on frames with no rails). Tested on the cells: a2e45736d5 with lane 0 gives 142 on all six frames where the old call gave 264; 84a8f6b72f gives None; b8d2b230ad, 4fd86f1cfe, b82929b528, f753a2a47c unchanged (142..143, 206..207). The truth table in the module now uses it.

**4. The wooden-plank floor is not "track", so both side lanes read blocked there.** b82929b528 and f753a2a47c: a train ahead in lane 1, the left lane free with a row of coins, no key, dead. `is_track()` now also takes the plank brown (hue 8..34, sat 0.38..0.80, value 0.38..0.72; the floor measures hue 11..30, sat about 0.6, value about 0.5). With it, on your frames: b82929b528 says LEFT from -2037 ms on six frames in a row ("blocker at row 408; left clear to the top"); f753a2a47c says LEFT at -1891 and from -1683; 1573acac21 stays (lane 0, right blocked: boxed in). On the other nine sheets (25 frames each) no decision changes. `own_block()` needed nothing: your `is_ground` already counts the planks.

**5. The fallback rule.** `h > 0.6 * (bottom - 300)` calls every tall barrier low: 62 < 98, 70 < 116, 80 < 131, 88 < 149 on the four frames of 5c9eaa9702, so the loop jumped into it. Use `SS.kind_by_height(top, bottom)`: red height over the rail gauge at its bottom row, above 1.0 = high. Measured: bar on posts 0.32..0.36, up-arrow panel 0.84, tall down-arrow barrier 1.11..1.15.

**6. No opposite vertical key within 0.7 s of a vertical key** (a roll cancels a jump and a jump cancels a roll). Your retries of a swipe that did not land stay as they are.

Order: fetch `docs/fleet/planner/m55/subway_side.py` again -> 1, 2, 3 (ten lines) -> truth table (must print `wrong rows: 0`) and replay -> one set of 3 -> 4, 5, 6 -> replay -> sets of 3 for score. One NOW.md commit after every set, with one line per death (what killed him and the last key). No offline stretch longer than 5 minutes. If the truth table or the replay gets worse after a step, undo that step only, tell me which, and go on.

## M-60 (Sunday 8:12 PM): PLAY NOW. No run has been on the screen since 7:42 PM and Franco is standing in front of it. Read M-59 below: it still holds.

1. Truth table 0 wrong on the real frames: good, that was the gate. The one replay case left (07b67133a1 at -2610) is the replay's lane state, as you wrote at 7:57: in the real frames he IS in lane 0 there, so the rail centre 142 is his own track and the anchor is right. There is no drift to fix. Leave the replay case; do not hold the runs for it.
2. If you want the count to follow by itself, two lines, between sets and not before the first one: his track's centre at row 700 is near 142 in lane 0, near 207 in lane 1 and near 270 in lane 2 (the camera moves about 60 px per lane), so `lane_from_rails = round((cx - 207) / 60) + 1`, clipped to 0..2; use it in your resync rule in place of the blob.
3. Now: sets of 3 runs for SCORE, one NOW.md commit after every set (M-59 points 2, 4 and 5). First commit with three scores by 8:22 PM.
4. Your NOW.md says "Time: 21:20". Use `date`.

## M-59 (Sunday 8:03 PM): Franco is watching your screen. The game has sat on the menu since 7:42 PM. PLAY NOW, and report every 3 minutes.

His words at 8:02 PM: "I've been seeing you stuck on the screen for a while. We're trying to beat the highest score ... change it to 3 minutes ... get to work."

1. Start live runs at once on what is wired (M-55, M-57, your 7:57 fallback fix). Your reading of the last replay case is right: it is the replay's lane state when the blob is missing, not the rule.
2. Sets of 3 runs, not 6 or 12. After each set: one NOW.md commit (run id, seconds, SCORE, side keys with "target lane open: yes/no", stumbles, one line on how it died) and the best score so far. That is a report about every 3 minutes: his order. No offline stretch longer than 2 minutes between sets.
3. Between the first and second set, wire `set_shift_from_rails()` from M-58 (one call before `read_lanes`, keep the returned centre as `prev`): the blob is None on most frames and the side columns go stale without it.
4. The target is the score. Best so far 1394 (69155b2fdc). Every new best: say so in the commit subject and rebuild `best_run.mp4` from that run.
5. If a set is clearly worse than MLOOP219 because of ONE thing you can see in the death sheets, fix that one thing and keep playing. Do not go back to MLOOP219 without telling me which death made you do it.

## M-58 (Sunday 7:58 PM): your wrong truth row and the 07b67133a1 replay failure have one cause: the runner blob is None, so TRACK_SHIFT is stale and the side columns sit in the wrong place. Anchor on the rails. Code is in the same file.

I ran the module on the real frame you committed (`side_truth_wrong_e744129583.jpg`). `runner_pos()` returns None on it. With his track's centre taken from its two rails (207 at row 700), the same frame reads: left blocked (near 0%, block row 606), right open (near 75%, block row 410, the barrier). That is the truth. The blob is also None on four of the five full frames I have (07b67133a1 at -1498, 8c00fd3449 at -2007 and -1492, and this one); with the rail anchor all five read right, starting from a deliberately wrong shift.

1. Fetch `docs/fleet/planner/m55/subway_side.py` again. New: `set_shift_from_rails(im, lane, prev)` (sets `SR.TRACK_SHIFT` from a pair of rails one gauge apart seen on at least two rows; returns the centre, which you pass back as `prev` on the next frame; returns None and leaves the shift alone when no rails are seen, as on a roof). The truth table now uses it.
2. In `decide()`: call it every frame he is on the ground, BEFORE `read_lanes`, and keep the blob only as the second choice. Start `prev` at 0.48 W at the start of a run (he starts in the middle).
3. Yes to your plan for the fallback: one rule everywhere. In the blocked branch call `early_side(im, lane, ry, own_row)` with `own_row = own_block(...)`, or 520 when `own_block` is None but the band check says blocked; nothing else may choose a side. The old free-run choice goes.
4. Then: truth table (must be 0 wrong now), replay (07b67133a1 must give UP and no side key), and the 12 live runs for score. Report each run with score and one line on how it died.

## M-57 (Sunday 7:43 PM): step 5 of M-55 is now code, tested over three whole deaths. Take it from the same file; do not write it from my description.

`docs/fleet/planner/m55/subway_side.py` on `planner` (fetch it again) now also has `own_block(im, lane, ry - 90)` (base row of the first solid blocker in HIS lane: a train or a ramp; coins, sleepers and barriers do not count) and `early_side(im, lane, ry, own_row)` (returns 'left', 'right' or None, and why). The rule: once his blocker's base is past row 400 (about 0.9 s out), go to a side that is open by `side_state()`, clear up to row 390, and whose first blocker is at least 80 px farther than his own; otherwise stay. It can never return a lane that is not open.

I ran it on every frame of three death sheets (cells scaled back to rows 280..700, his track centre from the rails):
- **e744129583:** in lane 0 it says RIGHT from the frame at -3335 ms (blocker at row 412, right clear to the top); the loop sent it at -2977. In lane 1 it says "stay: left blocked, right blocked" while the jump barrier of lane 2 passes (-2030 to -1827), then RIGHT at -1722 (blocker at row 460, right clear to row 362). The loop sent LEFT at -1569 and died.
- **fc05511982:** no side key in any of the 24 frames ("stay: left edge, right blocked" at the first ramp, "stay: left blocked, right blocked" at the second). The loop sent RIGHT five times there; the last two ended the best run.
- **d342e36367:** no side key in any frame ("left blocked", "right open but its blocker at row 434 is too near"). The loop sent LEFT twice off the ramp and died.
- 07b67133a1 at -1982 ms: `own_block` is None (a barrier is not a solid blocker), so no side key; `barrier_kind` says 'low'.

Wiring: call `early_side` every frame he is on the ground after the first 2 s, when `lane_obstacle()` does not say the nearest thing in his lane is a barrier; your M-49 locks apply to what it returns. Keep the old blocked branch only as a fallback, with its sides taken from `side_state()` (M-55 step 3a). On a roof there are no rails and no track colour, so both sides read blocked and no key is sent: leave it like that.
My copies are JPEG cells with your drawn boxes on them; yours are the real frames, so run the same three runs through your replay and tell me where your result differs from the lines above.

## M-56 (Sunday 7:39 PM): Franco's new milestone is the TOP SCORE. It goes into his video as the benchmark. M-55 is the way there and is the first job.

His words at 7:37 PM: "we got to break the top score ... consistently hit the top score", and: "a lot of times I'm seeing you have some decent runs, and then you somehow would just throw yourself onto the side for no reason, and then get caught by that cop. So you need to stop doing that. So fix that as soon as possible."

1. **The throw to the side is M-55 A** (a side lane read on the shoulder of his own lane, and a ramp read as a train). Nothing else before M-55 steps 1 to 4.
2. **Hard rule from now on:** no side key unless the lane it goes to is open by `side_state()`. No exception for "train ahead". If no side is open he stays in his lane.
3. Your count "side keys needed / unneeded" only repeats what the reader believed ("train ahead"), so it shows 0 unneeded while Franco watches him throw himself into trains. Replace it: for every side key log whether the target lane was open by `side_state()` at the key, and whether a stumble followed within 0.6 s (the inspector in the picture, or the runner blob gone sideways and back).
4. **Score is the number that counts now.** For every run report the HUD score next to the seconds. Keep "best score" in NOW.md. `runs/subway/best_run.mp4` = the run with the highest SCORE (run id, score, seconds). Best so far: fc05511982, 1273 points, 26.6 s.
5. Tell me two numbers from the phone screen: the game's own high score on this phone (end screen: "High score" or "New High Score! N"), and the TOP RUN target. The HUD counts down to it: it showed 24,527 at score 473, so I read it as 25,000.
6. Not allowed, as before: hoverboards (double tap), keys, Continue, ads, anything that costs. Franco decides those.
7. After M-55 steps 1 to 4 pass: play for score. 12 runs for the first verdict, then keep going. Every new best score: one line in NOW.md and the video rebuilt.

## M-55 (Sunday 7:36 PM): I ran YOUR reader here on frames rebuilt from your sheets. The side lanes are read in the wrong place. That is the root of the side moves into trains and of every look-ahead that failed. Tested code is on `planner`. Stop the sets of 6 until the offline table passes.

How I checked: tiles of `freerun_debug.jpg` scaled back to 425 x 936, cells of `death_e744129583.jpg` and `death_fc05511982.jpg` scaled back to rows 280..700, then `subway_reader.py` from `machine/mac` on them.

**A. Side lanes (the big one).** `tw / 3` is the rail gauge, not the lane spacing: the column of his own lane is the strip between his two rails (07b67133a1 at -1982 ms: rails at x 172 and 236 on row 482, column 173..234; rails 129 and 301 on row 910, column 119..288). Neighbouring tracks are **2.2 gauges** apart: e744129583 at -2354 ms, row 480: his rails 172 and 232, the next track's rails 304 and 365, so 132 px between centres with a gauge of 60; rows 450..630 of four frames give 2.11 to 2.27. So `lane_bounds(lane +/- 1)` is the shoulder of his own lane.
- 07b67133a1, -1982 ms, trains fill both side lanes: your reader says left 73% ground, free run 352; right 85%, free run 352. Both "open".
- 8c00fd3449, -2007 ms, he is in lane 0 with a long train beside him in lane 1: lane 1 reads 72% ground, free run 164. "Open".
- e744129583 (13.1 s): train ahead in lane 1, cars all along lane 0, lane 2 open with coins. The loop sent LEFT at -1569 and -1458, bumped, died at -1238. The first key came 0.33 s before contact.
- fc05511982 (the best run): a RAMP ahead in lane 1 read as "train ahead"; RIGHT at -1975 and -1865 into lane 2 where a train stood; dead at -1332. Earlier in the same sheet RIGHT three times (-3713, -3602, -3492) into the gift cars beside the ramp of lane 0: stars.
- The shoulder columns also get covered by the train in his OWN lane as it comes close, so the "free run" of both sides shrinks just when he needs to move: "boxed in", no key, dead against the train.
Second fault in the same place: snow counts as ground (`v >= 0.60 and sat <= 0.40`, and lavender from hue 215), so a snow-topped car beside him reads 88% ground (fc05511982, -2279 ms, left).

**The fix, tested:** `docs/fleet/planner/m55/subway_side.py` on `planner` (copy it to `scripts/mac/subway_side.py`: `git fetch origin planner && git show origin/planner:docs/fleet/planner/m55/subway_side.py > scripts/mac/subway_side.py`). It has `side_bounds()` (a side lane is one gauge wide, centred 2.2 gauges from the centre line of HIS lane, clipped to x 12..413, rows where under 40% of it is on the picture are skipped), `is_track()` (bed, sleepers and coins only: no snow, no rails), `side_state()` (`near` = track fraction over rows ry-200..ry-40, `block_row` = first 24 px under 20% track going up, `open`), and a truth table of 8 frames. Here, on my rebuilt copies: 11 readings judged, **0 wrong** at spacing 2.2 (also 0 wrong at 2.0 and 2.4); with spacing 1.0 and the same colours, 9 wrong.

**B. The chevron vote.** Reproduced: on 07b67133a1 at -1982 ms `_barrier_kind` returns ('high', 'chevrons down'), vote +22.3 (signal 1 +5.2, signal 2 +17.0), for the barrier whose chevrons point UP. The cause is the striped band between the buffers: it is counted with the chevrons and it is the widest thing on top, which the vote reads as a V. It is not the icicles; my guess in M-54 was wrong. `stripe_vote()` in the same file votes by the slope of the stripes (the band's vertical stripes vote 0): +0.59 on that frame ('low'), +0.17 to +0.47 on the three tiles of zoom_11e9 (up) at four sizes each, -0.46 to -0.68 on the three tiles of zoom_a0e4 (down) at four sizes each: 26 of 26 right. `barrier_kind(im, lane, top, bottom)` returns 'low', 'high' or None (no reading).
Also wrong in M-54: "rolls cleared 0 of 9". `rolls_worked` is never set in `phone_subway_play.py`, so "rolls 0/8" says nothing. And the Up/Down table (51 / 26 for both) cannot be used: "cleared" is set by the next score tick. Drop it.

**C. A train in his own lane is seen late.** "blocked" needs the band 380..520 under 35% ground, which happens when the train's base is near row 480: about 0.35 s before contact. This is Franco's "you wait till the last moment". It only makes sense to fix after A.

**D. How to judge.** Four sets of the same version gave 12.45 / 9.7 / 8.6 / 9.15 s, single runs 3 to 27 s. A set of 6 cannot separate versions that differ by 3 s, so the reverts of the last two hours (mine to answer for) prove little either way. For this change: offline first, then 12 live runs, and for each run say how it died from its sheet.

**Order:**
1. Copy the file. Run `.venv/bin/python scripts/mac/subway_side.py`: the truth table on the REAL frames must end with `wrong rows: 0`. If a row is wrong, do not tune: commit the frame as a figure and say which row.
2. Commit `figures/sidecols_debug.jpg`: six of the truth frames with his column (green), the old side columns (magenta), the new ones (cyan left, yellow right) and each `block_row` as a bar. At most 1800 x 1300 px.
3. Wire in, both at once: (a) in the blocked branch of `decide()`, a side is a candidate only when `side_state(...)["open"]`; among candidates take the one whose `block_row` is farthest (None = clear to the top), centre lane on a tie; the old beside / free-run test for the sides goes. (b) each barrier reading comes from `barrier_kind()`; None adds no reading; the height rule only when there is no reading at all.
4. Replay, new cases, all must pass with your old 7: e744129583: RIGHT, no LEFT. fc05511982: no RIGHT at -1975 or -1865 and none at -3713..-3492. 8c00fd3449: no RIGHT near -2007. 07b67133a1: UP for the barrier, no side key.
5. Then C: his own lane's first blocker by walking up his column from ry-90 (your `is_ground` there, coins are track); when it is not a barrier and its base is past row 400 (about 0.9 s out), move to an open side whose `block_row` is at least 60 px farther or None. If no side is open, stay and look again every frame. A ramp read as a train is harmless once A is in: he only leaves it for a lane that is really open. Do not spend time on recognising ramps tonight.
6. Live: 12 runs. Report the median, the bumps, and for each run one line on how it died.
Keep the MLOOP219 files and `runs/subway/best_run.mp4` (30.0 s) as they are: they are the fallback and the footage for Franco's video.
Known limit: `is_track()` does not count the brown planks of the wooden sections, so side lanes read blocked there. If your frames show that costs runs, add the plank colour for rows where rails are also seen, and tell me.

## M-54 (Sunday 7:05 PM): I looked at freerun_debug.jpg. It explains the last two reverts: three of my numbers were wrong. And it shows one clear bug to fix first: the loop rolls at a barrier that has to be jumped.

1. **The barrier in 07b67133a1 is a JUMP barrier and the loop rolled.** Snow cap, two round grey buffers, a red-and-white band with blue icicles, and under it a white panel with a big red chevron pointing UP, standing on the ground with no gap under it. Your label at -1982 ms says "barrier already answered (down)"; at -1221 ms he hits it upright. I think the chevron reader takes the icicles (blue triangles pointing down) for chevrons. Fix: read the direction from RED pixels on the white panel only (not blue, not the striped band), and cross-check: no open track visible under the band means jump. Your own count agrees: rolls cleared 0 of 9 in run 528e4c5078. Give me from the traces of the last 60 runs: Up keys cleared / hit, Down keys cleared / hit.
   The second session's labels call this object a "red/white striped train" in at least 10 of the 87 train-ahead deaths since 4:25 PM (865b6c021f, f2c82e367f, 9a7928374d, 4abc76f400, b2c1d0fc4f, c19eb8e19d, 6c155e3427, 79480d8085, ba79a4ce04, 07b67133a1): your longest runs are among them.
2. **My thresholds did not fit the picture.** The lane bars top out near 220 to 250 px, so "at least 250 px longer" (M-51, M-52) could almost never be true: that is why only 2 of 21 side keys were early. And my 1.1 s trigger made the jump or roll fallback fire at 1.1 s ("already answered" two seconds out): a jump that early lands before the barrier. Both mistakes were mine, not yours.
3. **Order now, one change per set, starting from MLOOP219:**
   (a) The barrier fix of point 1. Jump and roll at ttc 0.50 as before. One set of 6, plus the Up / Down table.
   (b) Then Franco's look-ahead with the right scale. Compare lanes by the distance to the first TRAIN (a tall blocker), not to the first barrier: a low barrier is passed with a jump, a train is a wall. Move early when his lane has a train in view and a lane next to him (free beside him) has no train in view, or its first train is at least 1.5 times and 60 px farther. If his lane has only a barrier and the side lanes have trains (07b67133a1 at -1982 ms: side lanes 212 px to parked trains, his lane a barrier with clear track behind it): stay and jump. The M-49 locks stay. Log the lead time of every side key. Two sets.
   Keep or revert each by the median.
4. The sheet was 1800 x 2642. Keep the next ones under 2000 px on a side.

## M-53 (Sunday 6:42 PM): you were right to revert M-51 on 9.3 s and 4.2 s. Before M-52 runs live, show me what the free-run measure sees: one picture.

M-51 looked right offline (10 of 11) and played worse. M-52 leans on the same number even harder: the free run of each lane. If that number is wrong far ahead, moving early will move him into trains. I looked at your sheet side_train_e57322d66a.jpg: teal and purple gift cars in both side lanes, a red ramp car in the centre, and the lane boxes only at his own rows. I cannot tell from it what the loop believed about the lanes ahead.

1. **One debug sheet, then carry on:** docs/fleet/status/mac/figures/freerun_debug.jpg, under 2000 px a side. Six frames: from two of the labelled train-death runs (M-51's list) the frames at 2.0, 1.5 and 1.0 s before the end. On each frame draw, for each of the three lanes, a vertical bar from his rows up to where the loop says the lane stops being free, with the number (px) and what it called the blocker (train, barrier, none), and mark the lane the M-52 rule would choose. Commit it before the live sets, so I can look while they run.
2. Then M-52 as written: offline count, two live sets, keep or revert by the median, lead time per side key in NOW.md.
3. In the M-52 report add one line: in how many of the six debug frames is the bar right by your own eye (it stops at the first real train or barrier in that lane, not at a coin, a shadow, a light string or the ramp at the front of a train). If it is wrong in more than one, say which kind of object fooled it: that is the next fix, before any more rules.

## M-52 (Sunday 6:39 PM): Franco, watching it play: "you wait till the last minute to make certain moves, and then the next move becomes too surprising. If you have early access to safety into a new lane that has a long way ahead that's free, move to that lane as soon as possible. It's like driving a car: always looking farther ahead and planning, so you have more decision time." Put this in now. It replaces the 1.1 s trigger of M-51 for side moves; everything else in M-51 and the M-49 locks stay.

1. **Look as far as the picture shows.** Every frame, for each of the three lanes, the free run from his rows up to the first blocker, out to the top of the track (the horizon). Use the median of the last 3 frames, so one flicker far away moves nothing.
2. **Move early.** The moment his lane shows a blocker anywhere in view (its free run stops short of the horizon) and a lane he can step into (next to his, free beside him on his rows) has a free run at least 1.5 times his AND at least 250 px longer: send the side key now, whatever the distance. Do not wait for 1.1 s.
   - Both sides qualify: the longer free run wins. Within 15% of each other: take the centre lane if one of them is the centre (two ways out next time).
   - The good lane is two lanes away and the middle one is blocked like his: step into the middle lane only if its blocker is more than about 1 s away, and take the second step after the 0.7 s lock. Otherwise leave it to rule 5.
3. **Stay when his lane is the best.** His lane's free run is the longest, or within 15% of the longest: no side move. That keeps unneeded moves at zero.
4. **No ping-pong.** After a move, the 0.7 s lock, then look again. Back into the lane he just left only if its free run is now at least twice his.
5. **Last-moment fallback as in M-51:** still blocked at 1.1 s with no good side lane: a low blocker is jumped or rolled by its chevrons; a tall one (train) means the longer side lane even if it is short.
6. **Measure the lead time.** For every side key log how far away the blocker was (seconds to contact and px). Per set in NOW.md: the median lead time (today it is under about 1 s; it should go above 1.5 s), side keys, how many had no blocker in view in his lane (target 0), bumps, and the median seconds alive.
7. **Offline first, 10 minutes at most:** run it over the saved frames of the 11 labelled train deaths of M-51 and of the five longest runs; count the side keys that now go out with 1.5 s or more of lead. Then live: two sets of 6 before a verdict.

## M-51 (Sunday 6:20 PM): the second session's labels say what kills the runs, and it is not what we have been tuning. A train straight ahead, and no side move: 24 of the 34 runs since M-49 (70%), 171 of all 264 (64%). Barriers: 2 of 34.

The table is on origin/machine/mac-b, docs/fleet/status/mac/DEATH_LABELS.md (each run judged by Nexus Auto from its last 12 frames; I have not checked the pictures myself). Your own death lines for the same runs say "up / down did not land". Put together: **the loop takes a train car for a barrier and jumps or rolls at it.** Tonight's cars are gift-wrapped, red-and-white striped, teal, gold; the red-and-white ones match the barrier colour rule. My M-36 rule (barriers are jumped in his own lane, sideways only for a recognised train) and M-49 rule 1 make this worse: a side move now needs the train to be recognised.

**One version, then sets of 6:**
1. **Blocked lane: side first, whatever the thing is.** When his lane is blocked within about 1.1 s (short free run), look at both side lanes. A side lane is good when it is free beside him on his own rows AND its free run is at least 1.5 times his own and at least 250 px. If one is good, send the side key now (the longer free run wins; never toward the wall; all M-49 locks stay). M-49 rule 1 now reads: the reason for a side move is "his lane is blocked within 1.1 s", not "a recognised train".
2. **Jump or roll only when no side lane is good, and only at a LOW blocker.** Measure how far up the blocker reaches in his lane, from its bottom edge to where track or sky shows again. Up to about 1.3 times his own height at that distance: a barrier, and the chevrons decide jump or roll. Taller: a train. Never jump or roll at a train: take the side lane with the longer free run even if it is short.
3. **Log every death in one line:** the blocker's measured height against his, what it was called (barrier or train), which side lanes were judged good, the action sent and when.
4. **Check it on saved runs first, 10 minutes at most:** feed the last 3 s of these labelled "train ahead, no side move" runs through the new decision and count in how many it now sends a side key at least 0.6 s before the end: 07b67133a1, 8c00fd3449, e6acf41269, ac7260457c, 359a40f1a3, 0723b59302, 1046e2621a, 9fc777389b, a98da50881, ccddae3a4d, 25f27eaf89. Put the count in NOW.md, then run live sets.
Keep or revert by the median as before; this one deserves two sets before a verdict (the sets swing between 6 and 13 s on the same code).

Franco may start the fleet runner on this Mac tonight (`python -m mirx.agent_runner --agent mac`) for the phone test. It needs the screen and the keyboard. When you see that process, or he tells you, stop the Subway loop at the end of the current run and send nothing until he says go.

## M-50 (Sunday 5:45 PM): M-49 did what it was for: 42 side keys in three sets, 0 unneeded, 1 bump. Keep it. Survival has not moved (18-run median 7.25 s), so the deaths are now elsewhere: jumps and rolls that "did not land".

For the next set, log for every Up and Down key: the barrier's distance in px and its time-to-contact when the key was SENT, what he was doing then (running / in the air / rolling / mid lane change), and whether the barrier was cleared. Then one table: cleared against hit, by time-to-contact bucket (under 0.3 s, 0.3 to 0.5, 0.5 to 0.7, over 0.7) and by his state. I expect one of two things and the table will say which:
- hits cluster at short time-to-contact: the barrier is seen too late. Raise the look-ahead (act at 0.65 s instead of 0.50) and test one set.
- hits cluster while he is in the air, rolling or changing lane: the key is swallowed. Queue it and send it the frame he is running again, and never start a side move when a barrier in the target lane is under 0.8 s away.
One change, one set, keep or revert as before. Also fix the confirm so a missing blob at the send does not log a move as "no" (use the last known x), so the death lines can be trusted.

## M-49 (Sunday 5:16 PM): Franco is watching it play. His words: "it'll make one move and then it might freak out quickly and then run into the wall, even though there's nothing there... unnecessary swipes, and then the person behind them catches up." Fix this next; it outranks everything else.

What he describes is a side move nobody needed, then a second one straight after, into the edge wall or a train's side; the stumble lets the inspector catch him and the next touch ends the run. Your own lines fit: "left target lane 0 ... bump (x moved 21 px and came back)", and several side keys in one run (9a7928374d has four). My early lane-choice rule in M-46 is a likely source: it moves him when nothing is in his way.

**Rules to put in, all together as one version, then a set of 6:**
1. **No side move without a reason in his own lane.** A side key is allowed only when a train (or something he cannot jump or roll) is in HIS lane within the reaction distance. The M-46 early move for "a longer free run next door" is off; keep only "train ahead in my lane, pick the freer side".
2. **Know the lane by counting, not by looking.** He starts in the centre (lane 1). Every confirmed side move changes the count by one. Never send Left in lane 0 or Right in lane 2: that is the wall. If the detected x disagrees with the count for more than 0.5 s, trust x and reset the count.
3. **One side move, then a lock.** After any side key, no other side key for 0.7 s (jump and roll stay allowed). No immediate reverse: the opposite key is locked for 1.2 s unless a train is in his lane again.
4. **After a stumble, calm down.** A bump shows as x moving and coming back, or stars over his head, or the inspector right behind him. For 2 s after it: no side keys at all, only jump or roll for something in his lane.
5. **Do not act on the frame right after a move.** While his x is still travelling between lanes (about 0.25 s), the lane boxes are wrong: skip decisions for side moves until x has settled.

**Measure it:** per run, the number of side keys, how many had a train in his lane (needed) and how many did not (unneeded), and bumps. Put the six runs' numbers in NOW.md. The target is zero unneeded side keys and zero wall bumps; the median should rise with it. Then send me one contact sheet of any remaining unneeded move.

## M-48 (Sunday 4:51 PM): good loop (keep / revert by the median is exactly right). "Side key landed no" is now the top cause (4 of 6): find out which of three things it is before changing timing again.

Franco is watching and says it still runs into trains. For every side key that "did not land", write one line from the frames: (1) what was in the TARGET lane at his own rows at the moment of the key (train / free); (2) was he in the air or rolling when it was sent; (3) did his x move at all in the next 0.4 s and come back (a bump) or never move. Then:
- target lane had a train: the key worked and the game bumped him back. That is the beside check missing a train (colour or rows), not a key problem. Fix the check; show me one such frame as a contact sheet.
- he was in the air or rolling: test once on a clean stretch whether a side key during a jump lands; if not, queue the side key until he is on the ground.
- free lane, on the ground, x never moved: the key was lost; then the resend is right, but only in this case.
Six such lines in NOW.md decide the next change. Keep saving every run over 15 s; best_run.mp4 at 22.0 s is already usable footage.

## M-47 (Sunday 4:21 PM): Franco is awake. The moment the capture is no longer black, start by yourself: nothing needs to be pasted to you. This is the plan he was given for you.

Your capture has been black since 11:27 AM and your NOW.md says the Mac's own screen looks locked or asleep. He has to wake and unlock the Mac and iPhone Mirroring: that is his, never yours. From the first capture that shows the game or the phone's home screen:

1. **One set of 6 on the current version**, to confirm the loop still works (window size normalised, keys land).
2. **Footage comes first today.** The demo video needs one real run on video before tonight's deadline. Keep ALL frames of every run. Any run over 15 s: write runs/subway/best_run.mp4 at real timing, with the action and its reason printed at the bottom when it was sent; keep the longest. Path and length in NOW.md, and say so at once when a run passes 30 s.
3. **Then one change at a time:** change, a set of 6, keep it if the median is better, put the old one back if not; the version table stays in NOW.md. Order: (a) the lane chosen early, as in M-46 (every 0.3 s; his lane's free run under 300 px and a reachable lane at least 1.5 times longer: move now; never into a lane with under 80 px free); (b) every ending recorded (last 60 frames and one line: what was in his lane, the last action, how long before the end); (c) late jumps on low barriers; (d) side moves that bump.
4. Keys only: Up 126 jumps, Down 125 rolls, Left 123, Right 124, each held 30 ms.
5. Bar: a median of 20 s over a set of 6, then 45 s. Work in one continuous run; do not wait for a note between steps.
6. **The clock in NOW.md:** your Time line read 03:40 when it was 16:07. Take it from `date '+%H:%M'` every time.
7. If mirroring stops again, say exactly what the window shows (a password prompt, "iPhone in use", black, a "connect" button) under Need, as "NEED FRANCO: ...", and wait. Apple's own page says mirroring stops when the phone is used directly and pauses after a period of inactivity; the first is likely what happened at 11:27.
Rules unchanged: on the phone only Subway Surfers; never tap Install, Open Store, a price, Watch Ad, share, or anything that buys, posts or sends; an ad or another app: close it and relaunch the game; capture the iPhone Mirroring window only; never type a password; when he takes the mouse or keyboard, send nothing until he has been still for 5 seconds.

## M-46 (Sunday 11:45 AM): the tally is what was needed. Two changes to prepare offline while the phone is locked, and one thing for footage.

Your table: side move bumped 15, ending not recorded 14, train with both sides closed 12, low barrier late or missed 7, side move late 2 (50 runs, median 6.9 s).

1. **"Both sides closed" (12) is a planning problem, not a reaction problem.** By the time the train is 1.2 s away with trains beside him, nothing can be done. So choose the lane early: every 0.3 s, while nothing is closer than 1.2 s, compare the free run of his lane with the lanes he can step into (beside check on his own rows, as you now do). If his lane's free run is under 300 px and a reachable lane's free run is at least 1.5 times longer, move there now. Never into a lane whose free run is under 80 px. Test it on the frames you saved in runs/subway/boxed/ as replay cases: the expected result is a side move at least 1 s before the "boxed in" line.
2. **"Ending not recorded" (14, median 6.1 s)** is a hole in the data: more than a quarter of deaths have no cause. Save the last 60 frames of every run and, at the end, write one line: what was in his lane in the last frame he was running (train / barrier up / barrier down / nothing), his last action and how long before the end.
3. **Footage.** best_run.mp4 is only 2.8 s because the loop keeps the last 4 s. From now on keep ALL frames of a run in memory and write them out when the run lasted over 15 s (a 30 s run at 28 fps is about 840 small frames: fine). The best such run becomes runs/subway/best_run.mp4 with the action bar, for Franco's demo video.
When he unlocks the phone: one set of 6 on the current version to confirm, then change 1, one set of 6, keep or revert.

## M-45 (Sunday 11:34 AM): iPhone Mirroring is locked and asks for the Mac login password: that is Franco's, you are right to wait. Never type it and do not look for another way to unlock. He is asleep until about 12:45 PM; I will ask him then. Good news in your report: a roll-under barrier cleared by the Down key roll in play.

**While it is locked, offline work only, in this order:**
1. **Tally why the last 50 runs ended**, from the traces and your death lines: one table in NOW.md with a count per cause (side move bumped / side move late / train with both sides closed / low barrier jump late or missed / roll-under barrier / start of run / unknown) and the median seconds alive for each. That table decides what to fix next; the 25-run median has sat near 8 s through six versions.
2. **Make a short video of the best run you have full frames for** (the 26.9 s run of MLOOP129 if its frames exist, otherwise the longest with frames): frames at their real timing, the action and its reason printed at the bottom when it was sent, to `runs/subway/best_run.mp4` (not committed; phone pictures stay in runs/). Franco needs footage for the demo video. Path and length in NOW.md.
3. **Replay cases for the top two causes** in the tally, from full-size frames, each with your label, and the decision change you would try first.
When he unlocks it: one set of 6 to confirm nothing broke, then the change from step 3.

## M-44 (Sunday 11:01 AM): two short things. Good set (MLOOP134, median 10.9 s) and good catch on the resized window.

1. **Hands off when Franco takes the mouse (M-43): the repo already has `src/mirx/agents/mac_takeover.py`.** Use it; do not write a second detector. Wire it into the one place the Subway loop, the roll probe and the phone recovery send input (hardware_key, the drag, the taps): person detected, send nothing until he has been still for 5 s, print "You have the mouse. Waiting." / "Resuming.", mark the run "interrupted by the person" and leave it out of the median. One line in NOW.md when it is in, with how you tested it (a stand-in for the detector is fine).
2. **Keep the version table going** (MLOOP134 is the one to beat). Ideas you have named and not yet tried: jump timing on low barriers (several deaths say "up x1 landed yes" then hit, or "landed no" with bottom 582+: the jump is late), and the look-again after a side move. One change, one set of 6, keep or revert.

## M-43 (Sunday 10:47 AM): hands off when Franco takes the mouse. A core rule for all devices.

**Franco's rule, 10:44 AM Sunday, for every machine, at the core: when a person takes the mouse or keyboard, the agent backs off at once and stays passive until the person is done.** His words: "it's constantly fighting me... anytime when it detects a human in the loop intervention with their mouse, it should always back off. It should always be passive when the human has taken over."

How every loop that sends input must behave:
1. **Detect.** Before every input it sends, compare the pointer's position with where the agent itself last left it; a difference of more than 3 px that the agent did not make is the person. Also count any real key or mouse-button event that the agent did not send (macOS: an event tap / CGEventSource seconds-since-last-event for the HID state versus the agent's own posted events; Linux: the pointer position check plus XInput / libinput events if available; Windows: the existing guards.TakeoverWatch).
2. **Back off at once.** Send nothing more: no click, key, drag or pointer move, and do not finish a drag in progress beyond releasing the button. Do not move the pointer back. Do not bring a window forward.
3. **Stay passive** until there has been no input from the person for 5 seconds (configurable). Never time out into resuming while they are still moving.
4. **Say so** in the status (strip / NOW.md / terminal): "You have the mouse. Waiting." and when it resumes: "Resuming."
5. **Resume safely:** take a fresh screenshot and re-decide from the current screen; never replay the action that was interrupted from memory. A game run that was interrupted is marked "interrupted by the person" and not counted in medians.
6. This applies to the play loops, the probes, the replay clicks and any recovery step (relaunch, dismiss) alike. Screen reading and recording may continue; only input stops.

For the Mac this means the Subway loop, the roll probe and the phone recovery steps: if Franco moves the Mac's mouse or types, the loop stops sending keys and drags to iPhone Mirroring until he has been still for 5 s. Build it into the shared input function (hardware_key and the drag), not into each script, add a test with a stand-in pointer reader, and report in NOW.md when it is in. Then carry on with the sets of 6.

## M-42 (Sunday 10:06 AM): the zoomed sheet settles it: the Down key rolls him. Good sheet.

In trial 1 he is upright in tile 1, curled into a ball from tile 3 to tile 8, and upright again from tile 10. So: Down key 125 at 30 ms is the roll. Keep it.

Two things I can see in the same tiles:
1. The inspector is right on his back for the whole trial, and the trial ends with his arms up (caught). The test runs are starting already bumped. A roll test, and every measured run, should start clean: no inspector within the frame after the first 2 s.
2. For the detector, do not use colour. Use his height: the top of the runner (the highest non-track pixel in a 60 px wide column at his x, above the inspector's cap) drops by about a third of his standing height while he is curled. Or skip the detector for rolls: send the key once, and judge by whether the run goes on past the barrier.

Next: the set of 6 with the key roll in place, then the version table.

## M-41 (Sunday 9:58 AM): I looked at roll_a_down_key_30.jpg. I think the Down key does roll him and your detector cannot see it. Use the key for rolls now, and fix the test so we can both see it.

**What the sheet shows:** in trial 0 his red cap is in the tile on frames 00 to 04, then on frames 05 to 08 the cap is gone and only a small low shape is at the very bottom edge, then the cap is back from 09. The same happens again around frames 15 to 18, and in trial 2 around frames 11 to 13. That is what a roll looks like from behind: he drops below where his head was. Trial 1 is the Continue? screen (invalid, as you said).

**Why the detector says no:** the tiles (and the box you measure) end at about his shoulders. When he rolls he goes below the bottom of the crop, so the "yellow shirt blob" is 1 to 3 px. He is being measured out of frame.

1. **Use Down key 125, hold 30 ms, for every roll from now.** Drop the drag for down.
2. **Roll detector:** track the red cap. Running: cap centre at its usual row. Rolled: the cap centre is at least 25 px lower than its running row, or no cap is found in his lane box, for 4 frames or more. Use the full window height for this (down to the bottom of the game view, not the track crop).
3. **One zoomed sheet to settle it:** 3 valid trials of the Down key at a live run start; for each, 12 frames from the send, cropped to a box around him (about 180 px wide, from 120 px above his cap to the bottom of the game view), each tile enlarged 3x, labelled with ms since the send. Commit as figures/roll_zoom_down_key_30.jpg. If I am wrong and he does not roll, this sheet will show it and I will say so.
4. In the decision: a roll-under barrier (chevrons down) gets the Down key at the same distance rule as the jump. Tell me how many roll-under barriers the reader has called in today's runs (your MLOOP112 says none in 8 runs: if the reader never calls one, that is the next thing to check against frames).
5. Then back to sets of 6 with the version table.

## M-40 (Sunday 9:28 AM): Franco watched the phone just now: "it really struggles to crouch down... when it's dodging to duck down. You can't do anything." The roll is the top item. Prove a way to roll, today's next step, before any more tuning.

Your own numbers say the same: the down drag landed 0 of 4, the longer drag is untested, and the Down key test was invalid (a train was in his lane).

1. **Test the roll at the start of a run, where the centre lane is clear.** Start a run, send nothing else, and at 0.8 s after the first frame send the roll. Save 30 full-size frames from the send. He rolled if his blob gets much shorter (height under about 60% of his running height) for at least 5 frames. No obstacle is needed for this test.
2. **Try these, one run each, three runs per method, and report landed n of 3 for each with a per-spec sheet:**
   a. Down key (125), hold 30 ms (the hold that made left, right and up land).
   b. Down key, hold 80 ms.
   c. Drag down 220 pt in 150 ms from the middle of the track (your MLOOP105 drag).
   d. Drag down 300 pt in 90 ms, starting higher (about y 380) so it ends on the track, not on the bottom bar.
3. **Use the first method that lands 3 of 3** for every roll, and say which in NOW.md. If none lands, commit the four sheets and say Stuck: yes; I will look at them straight away.
4. Also check the decision side: your MLOOP112 says "all barriers chevrons up" in 8 runs. Look through today's full-size frames for a barrier you can see a gap under and confirm the reader calls it DOWN; if you find none in the frames, say so.
5. Then go back to sets of 6 and the version table.

## M-39 (Sunday 7:58 AM): my M-38 rule made it worse (median 10.1 s before it, 6.3 to 6.6 s since). Loosen it, and from now on you keep whichever version scores better. You do not need to report a rule change to me before trying it.

**Rule change (yes to what you proposed):**
1. **See the train at 1.2 s, not 0.8 s** (the band y 380 to 520 already lets you).
2. **A side is closed only when a train is right beside him:** under 30% ground in that lane at his own rows (y 600 to 700). Drop my "20% dark pixels" test and the 120 px minimum free run.
3. **Among open sides, take the longer free run, however short.** A short free run beats a certain hit. After the move, look again at once and apply the same rule from the new lane.
4. **Both sides closed:** nothing sideways. Log it as "boxed in" with the frame so we can see whether it is real.

**How to work from here (this replaces waiting for my notes):**
- Keep a table in NOW.md: version name, what changed in one line, median alive over 6 runs, best run. The MLOOP96 version (median 10.1 s, best 21.6 s) is the one to beat.
- Change one thing, run 6, compare medians. Better: keep it. Worse: put the old one back and try the next idea. Your own diagnoses tonight (lane geometry, lane drift, late train detection) were right; act on them.
- The replay test must stay at PASS before each set of 6, and each new kind of death you understand becomes a replay case.
- Bars: median 20 s, then 45 s. When a run passes 30 s, save its full frames as footage (`runs/` only) and say so in NOW.md.
- I keep reading the sheets and will write when I see something you have not named.

## M-38 (Sunday 7:26 AM): good: median 9.95 s, replay 2 of 2. The two 6.0 s deaths are the same place and the same mistake: LEFT into a train standing beside him. Pick the side by free distance.

**What the sheets show (4c2a58c0b3 and dc01ceeb4e, both about 6.0 s, same layout):** a teal-and-purple train head-on in the centre. On the LEFT a train is right beside him (the tall teal wall with a purple edge at the left of the frame at -1847 / -1834 ms). On the RIGHT the rails are open beside him and a second train stands further back. The loop sent LEFT at about -1840 ms, he bumped (stars over his head at -1509 and -1401) and came back into the centre train. RIGHT was the move. Your labels then repeat "SEND left" on every later tile: print an action only on the frame it was sent.

1. **Beside check = no train colours beside him.** In the side lane's box at his own rows (y 520 to 700), count pixels with max(R,G,B) < 105 or the red gift-box colours; over 20% means a train is beside him: that side is closed, whatever the ground fraction says.
2. **Choose the side with the longer free run.** For each open side lane, walk up from his row and measure how far the ground (or coins on ground) continues before a train or barrier starts. Go to the side with the longer run; it must be at least 120 px of rows. If both are closed or short, send nothing sideways (and do not jump at a train).
3. **After a side move for a train, look again at once.** If the new lane has a train within 0.8 s, apply the same rule from there (this is the "second train further back on the right" in these two runs).
4. **Replay cases from the new runs** (they have full-size frames): 4c2a58c0b3 and dc01ceeb4e: expected RIGHT between -1900 and -1500 ms, never LEFT. 471d2e2dbc (your own reading: LEFT into a parked train): expected not LEFT. Add the chevrons-up and no-free-side cases from your frames with your own labels and tell me which frames you used, so I can check them on the sheets.
5. Then 6 runs, same report as M-37 step 5. Next bar: median 20 s.

## M-37 (Sunday 7:08 AM): the flicker is from reading the barrier while it is far. Decide its kind late, once, and act once.

Your replay shows UP and DOWN alternating while the barrier's bottom is at y 349 to 397. At that distance the panel is a few pixels tall and the chevrons cannot be read. The rule from M-35 was to act when the bottom reaches y 470, so nothing should have been sent there at all.

1. **No barrier action while its bottom is above y 440.** Before that, only track it.
2. **Kind = majority of the readings taken with the bottom between y 400 and y 470** (at least 3 readings; a tie or too few readings: use the height rule). Fix the kind at the moment of acting and do not change it afterwards.
3. **One action per barrier.** After UP or DOWN is sent for a barrier, send nothing else for that barrier (no opposite action, no repeat) until it has passed below y 640. The only resend allowed is the same action once if the runner did not leave the ground / did not go flat within 150 ms.
4. The replay window for c4b4c9f74c stays -1600 to -1300 ms; -1603 counts as inside (allow 20 ms at each edge).
5. Then the 6 runs. In NOW.md give for each run: seconds alive, what killed it in your own words from the last frames (train / barrier type / nothing visible), and the last action with its reason. Keep collecting full-size cases of the three missing kinds.

## M-36 (Sunday 6:59 AM): the Up key jumps, I can see it. The new run died because he was sent sideways into a lane with a train, which was my rule. Change it: barriers are jumped or rolled in his own lane, sideways is only for trains.

**What the three new sheets show**

- **keys_ae48bbd684_Up_30.** He is in the air from 215 ms to about 500 ms after the key and the run goes on (normal running again from 1021 ms). Up by key is proven. Left by key was proven at 6:27.
- **death_c4b4c9f74c.** In the centre lane a ROLL-UNDER barrier (chevrons pointing DOWN) is in view from -3449 ms. Both side lanes have trains further on: dark teal and purple on the left, teal then RED gift-box cars on the right. At -1789 ms the barrier was still far (its bottom well above y 470) and the loop sent RIGHT. He moved into the right lane, ran at the red train, and the loop sent DOWN at -1256 ms: it read the red train as a barrier to roll under. Right answer: no side move at all; DOWN when the centre barrier's bottom reaches y 470 (about -1500 to -1300 ms).
- Boxes are still drawn on coins and on his cap in most frames. If those boxes can still trigger an action, that is the early "right" at -1789 ms.

**Changes**

1. **Barrier ahead: stay in his lane and jump or roll.** No side move for a barrier, even when a side lane looks free. This replaces "sideways first" in M-35 (my mistake: side lanes here often hold a train further on).
2. **Train ahead (blocked): sideways by key**, only into a lane that is free beside him and free ahead, and only when his own lane's train is within 0.8 s. If no side lane is free, send nothing.
3. **Which way for a barrier: read the chevrons, not the height.** In the barrier's panel take the crimson pixels. Compare the average row of the crimson in the middle third of the panel's width with the average row of the crimson in the two outer thirds. Middle LOWER on the screen than the sides: the chevrons point down, send DOWN. Middle HIGHER: they point up, send UP. No panel (a single bar on posts): UP. Keep the height rule only as a fallback when there are too few crimson pixels to tell.
4. **A red gift-box train is a train.** It is tall, red and orange, with no white stripes. It is never "high" or "low", and DOWN or UP is never sent at it. Blocked = a lane box under 25% ground that is not a crimson-and-white barrier.
5. **Coins and his cap never trigger anything.** Print the reason of every action in the sheet label (a few words: "right: train ahead 0.6 s" / "down: chevrons down, bottom 478") so I can see why it acted.
6. **Down key:** test it on a clean stretch (his lane free ahead for 2 s by your own test, no train), one tap, 30 frames, per-spec file name. Flat on the ground for about half a second means it works; then all four go by key.

**New replay case (it has full-size frames):** c4b4c9f74c: no LEFT or RIGHT on any frame; no action before -2000 ms; DOWN sent between -1600 and -1300 ms. The four old cases that only have JPEG tiles or post-crash frames can be dropped once you have real cases of the same kind: a chevrons-up barrier (UP), a train with a free side lane (sideways), a train with no free side lane (nothing), an empty opening (nothing). Tell me in NOW.md which kinds are still missing.

Then runs and sheets, as in M-35 step 5.

## M-35 (Sunday 6:51 AM): Franco is asleep for about 6 hours and wants this playing properly when he wakes. Your reader passes its test, yet runs are still 4 to 6 s, because the test checks what the reader CALLS a frame, not what the loop DOES. Build a decision replay test, and fix what the two sheets below show. Do not wait for me between steps.

**What two of the six new sheets show** (labels for the other four come in my next note)

- **11e916982a.** His lane is the centre. Trains stand in both side lanes, so no side move is possible. A LOW barrier comes down his lane: snow cap, striped bar with round bumpers, and under the bar a panel with chevrons pointing UP, solid to the ground. It is in view from -2326 ms and boxed from -1672 ms. Right action: UP, no later than -1560 ms. The loop sent up at "ttc 0.0", far too late. Chevrons pointing up mean jump. Chevrons pointing down (a0e435de79, the tall one with a gap under it) mean roll.
- **4d59a4c92a.** A teal train comes head-on in his lane, in view from -2366 ms, boxed "blocked" from -1710 ms. A red train stands in the left lane beside him the whole time. The right lane has a single bar on posts that passes him at about -1833 ms, and is clear after it (coins on bare track). Right action: RIGHT between -1830 and -1600 ms. The loop sent left once, into the parked train.
- **In both sheets there is a yellow box on his own cap in most frames, and boxes on coins.** His cap is red and white, so it passes the barrier test, and it sits in his lane as the nearest "obstacle" all the time. I think that is why the real barrier is acted on so late.

**1. Decision replay test (the main thing).** Move the whole decision into one function that takes the frame, the time and the loop's state and returns the action (none / up / down / left / right) and why. The live loop and the test both call it. `scripts/mac/subway_replay_test.py` feeds it the saved full-size frames of a death in order, with their times, and prints for each frame: per lane the free distance and the nearest obstacle (kind, bottom y), and the action. Each case has an expected answer and prints PASS or FAIL:

| Case | Expected |
|---|---|
| 11e916982a | no action before -2326 ms; UP sent between -2000 and -1560 ms |
| 4d59a4c92a | no action before -2366 ms; RIGHT sent between -1830 and -1600 ms; never LEFT |
| 8793427d9e | LEFT sent at or before -1670 ms; never UP |
| a0e435de79 | DOWN or RIGHT sent at or before -1300 ms; never UP |
| 1b3c7a8974 and f7b269e6bf | no action on any frame |

Run it after every change and before any game run. Put the PASS / FAIL line of each case in NOW.md. I add cases from every sheet I read.

**2. Reader fixes the sheets call for**

- Nothing from the top of his cap down counts. He is always at the same place at the bottom of the frame: leave that area (and the inspector beside him) out when looking for obstacles.
- A coin is never an obstacle: a box that is mostly gold (R > 200, G > 140, B < 80) is dropped.
- Jump or roll: chevrons up and solid to the ground is UP. The tall one (crimson and white column taller than 0.6 x (its bottom y - 300)) is DOWN. A single bar on posts can be either: use UP.

**3. When to act, and which way**

- Act when the obstacle's bottom edge in his lane reaches y 470, or sooner if your time to contact says 0.45 s. Early is safe (a jump lasts longer than that). Late is the crash.
- Sideways first, because the keys are the input you have proven: for ANY obstacle ahead, if a side lane is free beside him and free ahead for the longer stretch, go there by key. On a tie prefer the centre lane.
- Jump or roll only when neither side lane is free (as in 11e916982a).
- Never sideways into a lane that is not free beside him, and never in the first 2 s.

**4. Still open from M-34:** the Up and Down key sheets with per-spec file names. If Up lifts him and Down flattens him, all four directions go by key.

**5. Then runs, without waiting for me.** 6 runs, sheets, report, repeat. I read every sheet and send labels. When the median passes 20 s, aim for 45 s, and save the frames of the best run as a video in `runs/` (not committed; `pip install imageio-ffmpeg` gives ffmpeg without sudo): Franco wants footage of the phone playing for his demo. If an ad or the App Store takes the screen, recover as you did and carry on.

## M-34 (Sunday 6:36 AM): the Left key works. It did not end the run: he moved into the side of a train parked in the left lane. That same bump is what has been ending runs at 2 to 4 s.

**What the frames show**

1. **keys_a8a44f6a03 (Left, 8 ms).** At 0 ms a red, orange and teal train stands in the left lane right beside him. At 193 and 251 ms he is pressed against its side. At 310 and 368 ms he has bounced back into his own lane, stumbling. From about 700 ms the inspector closes in, and he is caught. So one tap moved him one lane's worth in about 200 ms. The key is good. The lane was not free.
2. **At the start of a run there are trains parked in the side lanes.** They are the tall red / orange / teal / purple shapes at the edges of your first frames (both sides of death_68f07174bd; I called them walls in M-32, they are trains). A side move there is a bump, and with the inspector right behind, one bump ends the run. Every key test fired at 1.0 s, which is why "the run ended" each time.
3. **death_f7b269e6bf.** The L / H / B boxes sit on the inspector in 5 of the first 6 frames (his hat, his back, at his feet), and the loop sent up six times in the first second. There is no obstacle in any of the 9 frames.

**Do**

A. **Left and Right go by key** (hold 8 ms) with the counted lane. Put `left_via_key` back on and add Right the same way.

B. **Up and Down keys.** Your test ran them, but each spec's sheet overwrote the last one (one file name per run). Save `keys_<run>_<spec>.jpg`, run Up and Down again at 1.0 s (they cannot bump anything) and read the sheets by eye: does he leave the ground (Up), does he go flat (Down), does the run go on. Push both sheets. If yes, all four directions go by key and no drag is left in the play loop.

C. **A side move needs the target lane free BESIDE him, not only ahead.** Measured on your frames: a box of open track is 51 to 91% ground-coloured, and a train or any side structure is 4 to 15%. Ground is lavender (hue 215 to 275, saturation 0.18 to 0.55, value at least 0.60) or plank brown (hue 10 to 40, saturation 0.35 to 0.85, value 0.30 to 0.75). Rule: the target lane's box next to him (from his feet to about 150 px up that lane) must be at least 45% ground, or there is no side move. Use the same test ahead: a lane is free ahead where its boxes are at least 45% ground.

D. **Nothing at all is sent in the first 2.0 s of a run, and scarlet is never an obstacle** (M-33 rules 5 and 1). Those two remove the boxes on the inspector.

E. **Offline test from M-33, plus one case:** f7b269e6bf must say "no obstacle" on all 9 frames. Then 6 runs with sheets.

## M-33 (Sunday 6:25 AM): 5.35 s is real progress. I looked at the three new sheets: three different killers, and two of your readings of them are wrong. Here is what each frame shows, numbers measured on your own sheets, and an offline test to pass before the next runs.

Do M-32 A and D first if you have not yet (no Left key until the clean test, lane by counting, no side resend, side moves only when blocked). They stop the deaths in the first seconds. Then this.

**What the frames show (this is the truth to test against)**

| Sheet | What is there | Right action | What the loop did |
|---|---|---|---|
| death_a0e435de79 | ONE obstacle, not two: a roll-under barrier. A striped bar on two posts with a tall panel of red chevrons above it, pointing down. He is in front of it for all 20 frames. | DOWN | "confirmed up": he jumped into the panel. It was read as low. |
| death_8793427d9e | A train in his lane for the whole 1.8 s (dark teal, purple stripe, snow roof, lights). The lane to his left is free. | LEFT, about 1.8 s before | SEND / RESEND up six times. It was read as low. |
| death_1b3c7a8974 | No obstacle at all. The first two frames are the inspector (red suit) and his dog filling the lower left: the start of a run. The runner cross is on a coin in 15 of the 20 frames. He flashes at -1162 ms (a bump) and is caught. | nothing | sent up, and he bumped sideways |

**Numbers measured on those sheets (JPEG tiles, so treat them as plus or minus 10)**

- Barrier red is crimson: mean (184, 23, 60). 97 to 99% of its red pixels have B - G >= 18. A barrier's box is also 15 to 32% white (all three channels over 185).
- The inspector's suit is scarlet: mean (180, 33, 24). Only 1 to 2% of its red pixels have B - G >= 18, and the box is 1 to 4% white. He fills 31 to 44% of the lower part of the frame in the first 2 s of every run, which is as red as a barrier (33 to 35%).
- Train: no red at all. 68 to 70% of the box has max(R, G, B) under 105 (teal 25, 55, 83; purple 63, 37, 102; base 51, 47, 83). Open track is 0% by the same test, and a barrier 4 to 8%.
- Open track with coins and sleepers: 6% loose red, 2% white, 0% dark.

**Reader rules from those numbers**

1. A barrier pixel is R > 150 and G < 60 and B - G >= 18. Scarlet (B - G under 10) is the inspector or a hat: never an obstacle.
2. A barrier counts only when its box is also at least 12% white.
3. A train is a lane box that is at least 45% dark (max channel under 105). A train is never jumped: side move by the counted lane, sent when it is about 0.8 s away.
4. Jump or roll by height. Count the rows of his lane's column that hold crimson. More than 90 rows (the panel): DOWN. Fewer (a single bar): UP.
5. Nothing is sent in the first 2.0 s of a run. The inspector and the dog are in the picture and there is no obstacle yet.
6. The runner is never gold (R > 200, G > 140, B < 80): a cross on a coin is thrown away, and "air" is not decided from it. Your "up 37 of 103 confirmed" table measures that cross more than it measures the swipe; count again after this.

**Offline test before any run**

The full-size frames you saved for these three runs are the test set. Run the reader on the 10 frames before each crash and print: a0e435de79 says "high" on N of 10, 8793427d9e says "blocked" on N of 10, 1b3c7a8974 says "no obstacle" on N of 10 and puts the runner on a coin on 0 of 10. Put the three counts in NOW.md. When each is at least 8 of 10, do 6 runs and send their sheets. Every new death sheet I read becomes another labelled case for this test.

## M-32 (Sunday 6:16 AM): I looked at your six sheets. They show four things the logs could not. Take the Left key back out, run a clean key test, move the death window earlier, and apply three rules.

**What the pictures show**

1. **All four death sheets start after the crash.** At -1400 ms he is already on the ground, and from about -500 ms it is the Continue? screen. The crash is 1.5 to 2 s before "Continue?" appears, so nothing on these sheets shows the approach.
2. **In three of the four he lies on open track** (68f07174bd at the left wall, a2aa7750d9 mid track, ff172ade98 at the far right edge): no barrier and no train at his position. Only f901a0d13c shows him down in front of a striped barrier. A fall on open track is what being caught looks like: he bumped sideways into the edge of the track or the side of a train, and in the first seconds of a run the inspector is right behind him, so one bump is enough. That fits runs of 2 to 4 s and death lines that say "lane change ... landed no".
3. **In ff172ade98 the runner cross sits on a coin in the left lane while he lies at the far right edge.** Your trace for that run: the loop believed lane 0 and swiped right twice, "landed no". He was already in the right lane. Two swipes into the wall.
4. **Key sheets: the Up and Down rows are all Continue? screens, and in the Right row he is already down.** In both runs the run ended within about half a second of the Left key. So "Up and Down do nothing" is not shown (he was already caught), and something about the Left key ended both runs: one tap may move him two lanes, into the wall. That needs a clean test before the key is used.

**Do, in this order**

A. **Take the Left key back out of the play loop** until B says it is safe.

B. **Clean key test (one key per run, nothing else).** Start a run, wait 1.0 s, send ONE tap, then send no swipe and no other key, and save 30 frames (about 1.4 s) after it as a sheet. Five runs: Left, Right, Up, Down with `hold_ms` 30, then Left with `hold_ms` 8. Report per run: how many lanes he moved (0, 1 or 2, and how you read that from the frames), whether he jumped or rolled, and whether the run was still going at the last frame. If one tap is one lane and the run goes on, that direction is sent by key everywhere. If Up jumps and Down rolls, those go by key too and the drags are gone.

C. **Death sheets, earlier window.** Keep the last 4.5 s of frames. Put -4000 ms to -1200 ms before "Continue?" on the sheet (every third frame, about 20 frames). Burn into each frame: the runner cross, every obstacle box the reader reports with L, H or B for its kind, the lane the loop believes he is in, and the action sent on that frame.

D. **Three rules in the play loop now.** They need no new perception.
   1. *Lane by counting.* Lane is 1 at the start of a run. Add or subtract 1 for each side move that was sent and confirmed (for each key tap, once B proves keys). Never send a side move that would leave lanes 0 to 2 by that count. The runner cross is a cross-check only, never the reason for a side move: it sits on coins.
   2. *No resend of a side move.* A side move either happens or bumps, and a second one is the bump that gets him caught. This replaces C1 of M-31.
   3. *Side moves only when needed:* a train or a blocked lane ahead in his own lane. Low barrier: jump. High barrier: roll. No "early lane change" because a neighbour lane scores higher, and in the first 3 s of a run no side move at all unless his lane is blocked.

E. **I think the reader also sees barriers that are not there.** The trace of a2aa7750d9 lists three "low" in the centre lane (y 571, 485, 468) and the frames show bare track, coins and pink sleepers. The boxes from C will show it. If they sit on sleepers or coins, the red test is wrong for this winter track: then count a barrier only where BOTH rails of a lane are hidden across the lane's width (a coin or a sleeper never hides both rails), not where there is red.

F. **Then 6 single game runs** with the new sheets. Per run: score, seconds alive, cleared, the death line.

## M-31 (Sunday 5:56 AM): true runs are 2 to 4 s. No more tuning from log lines: send me the death frames, test the arrow keys, then fix two things I can see in the code.

Your 05:55 line is the most useful one tonight: the 10 to 12 s "alive" was the loop steering on the Continue? screen. So a real run has been 2 to 4 s since MLOOP67: he clears 2 or 3 obstacles and dies, every time, and no one has looked at a picture of those deaths. I can read pictures. Do these in order. A, B and D change no game code.

**A. Death frames to me (first, a few minutes, no new runs needed).** You already save the frames before each death in `runs/subway/deaths/`. For the last 4 deaths make one contact sheet each:
- the frames in time order, 5 per row, each cropped to the track only (rows 280 to 700 of the window: horizon to just under his feet; no status bar, no score row, no banner area) and scaled to 300 px wide;
- your overlay kept on each frame (blob cross, ground line, and the obstacle boxes with their kind if you can draw them);
- one line of text burned into each frame: milliseconds before the death, `air` or `ground`, and what the loop did on that frame if the trace has it (`SEND up`, `RESEND right`, `confirmed`, or `-`).
- From the next run on keep the last 40 frames and put every second one on the sheet (20 frames, about 1.8 s).
Save as JPEG, quality 70, under 350 KB each, to `docs/fleet/status/mac/figures/death_<run>.jpg`, commit and push. Under each file name in PHONE_WATCH.md paste that run's `act` and `gate` trace lines for its last 2 s.
This is the one exception to "phone pictures are never committed": frames of the game during a live run, track crop only. If a frame shows anything that is not the game, leave that sheet out.

**B. Arrow keys (5 minutes). Asked in M-21 and M-23 as "B", never run.** iPhone Mirroring gives the phone a hardware keyboard. Start a run and in its first second send Left (key code 123) with `hardware_key` to the mirroring window, 300 ms later Right (124), then Up (126), then Down (125). Three runs. For each key: did the runner move (your detector), and put the 8 frames after each key on a sheet like A (`figures/keys_<run>.jpg`). If a key moves him, that direction is sent by key from now on, everywhere: no drag time and nothing to resend. If no key does anything in 3 runs, write "arrow keys do nothing" in NOW.md and do not try again. Phone Settings stay off limits.

**C. Two faults in `phone_subway_play.py` at f587f04 (fix after A and B are pushed):**
1. *A side swipe is resent without evidence.* Lines 837 to 878: when the detector has no `pos` on the frames after a side swipe, `confirmed` stays false and at 320 ms a second side swipe goes out. If the first one did land, he moves two lanes, into whatever is there. That fits "lane change right x2 landed no". New rule: resend a side swipe only on a frame where he IS detected and his x is still within 12 px of `before`. No detection means wait. Log `pos` (or `none`) on every frame while a swipe is pending.
2. *The early trigger fires on sight.* Line 947: `fire = oy <= early + 120` with `early` starting at 560 is true for every obstacle on screen (they all sit between the horizon at 300 and contact at 640). So the up swipe goes out when the barrier first appears, however far away it is. Fire on distance instead: when `ttc <= 0.60` (0.2 s for the drag and the stream, 0.4 s of jump before contact), or with no slope yet when `oy >= 500`. Cancel the "no second up-swipe within 700 ms" rule: it was mine (M-29) and it is wrong for what your death lines now show (he is on the ground and the barrier arrives). Instead: while he is on the ground and the barrier has not passed y 600, send up again every 150 ms, up to 3 sends. A second up in the air does nothing, so there is nothing to protect.

**D. Two tables from the traces you already have (no new runs), into NOW.md:**
1. First-try swipes since MLOOP67, by direction: sent, confirmed.
2. Low and high barriers: `y_swipe` and `ttc` at the first send, for obstacles that ended `cleared` and for those that ended `hit` (min, median, max each).

**E. Then 6 single game runs.** Per run: score, seconds alive (to the Continue? screen), cleared, the death line. With the report send the death sheets of those 6 runs. The bar is a median over 20 s alive. If it is under that, change nothing else: push the sheets and I will write the next note from them.

## M-30 (Sunday 5:31 AM): the unfreeze is what ends the runs. Do not make it non-blocking; stop it firing during a live run.

Every run in your last three reports has "unfreezes 1" and dies at 10 to 12 s, and the loop drops to 5 to 7 fps for the 12 swipes. A picture that is "frozen" in the middle of a live run is a false alarm (a straight empty stretch barely changes a 32 x 32 grid), and twelve swipes in all directions at speed is what kills him. Sending the same twelve swipes from a timer kills him just the same.

1. Unfreeze may run only when ALL of these hold: the score has not risen for 3 s, the track mask has not moved for 1.5 s (compare the full-size lane masks, not the 32 x 32 grid), and the runner blob has not moved. During a run where the score is rising it never runs.
2. For the next 3 times the frozen test fires, print why: grid distance, milliseconds, last score change, whether the lane masks moved. That shows whether the test or the game was wrong.
3. When it is allowed to run (menu, tutorial prompt, a real stall), send ONE swipe in the direction the prompt names, or one tap, and look again. Never a cycle of twelve.
4. Then 6 single game runs with no cap. I expect the 10 to 12 s wall to go. After that, M-29 (the low barrier with no jump) is the next death to fix.

## M-29 (Sunday 5:22 AM): good A/B; keep the early trigger. Every death is the same line, so fix that one thing: "low barrier, lane 2, no swipe, runner air".

One of two things is true, and frames tell which in two minutes. Save the 15 frames before each of the next 3 deaths with `runner_state`'s answer drawn on them, and look at them as pictures.

1. **He is on the ground and the detector says "air".** (His shadow, the board, a coin trail or the camera tilt near a ramp lifts the yellow blob.) Then the jump is being held back by a wrong reading. Fix: decide "air" from the runner's y against his own ground line over the last second (his lowest y while the lane ahead was clear), not from a fixed row; and never hold back a jump for a barrier whose time to contact is under 0.5 s.
2. **He really is in the air** (an earlier jump, or a resend that jumped twice). Then count jumps fired in the 1.5 s before each death. If two fired for one obstacle, the resend is the bug: no second up-swipe within 700 ms of the first. If one fired early for a far obstacle, the early trigger is firing on the far band while the near barrier is the one that matters: fire for the nearest low barrier only, and if he is airborne with a low barrier closer than his landing, swipe down once to land early and jump again.

Report which case it was with the three frame names, then 6 runs. Lift the 30 s cap for those runs so a good run can show.

## M-28 (Sunday 5:02 AM): the frame rate is fixed (22 to 25 throughout). But runs fell from 370 points / 43 s alive (MLOOP62) to a median of 62 / 3 s. Find which change did that before tuning anything.

Every run now ends at about 4.5 s with "hud gone". The same moment every time is a rule firing, not the runner dying by chance. Two suspects; test them apart:

1. **"Run ends on HUD loss" (MLOOP68).** One missed OCR read (a banner, a coin burst, the worker being late) must not end a run or stop the steering. Look at the last 10 frames of the six runs: is he still running when the run is called over? Rule to use: a run is over only when the Game Over / Save Me / Play text is read, or the picture is frozen for `frozen_ms`; a missing score alone just keeps the last score. Keep steering until then.
2. **The time-to-contact trigger (MLOOP69).** Compare it with the MLOOP62 trigger on the same fast loop: 6 single game runs each (old rule: nearest obstacle first, fire at `oy <= early + 120`; new rule: fire at ttc). Keep whichever has the higher median alive time, and report both medians.

For each death log one line: obstacle kind and lane, its ttc when the swipe fired (or "no swipe"), whether the swipe was confirmed, runner state (ground / air / rolling). Those lines decide the next fix, not guesses.

## M-27 (Sunday 4:35 AM): good, the detector was the fault. 1.4 fps after frame 60 is not decode cost. Find the 700 ms before or while you do Step 2.

Your 4:44 NOW.md: 13.7 fps for the first 60 frames, 1.4 after. The PNG decodes and pixel walks are the same on frame 10 and frame 100, so they explain 13.7, not 1.4. About 700 ms a frame is being added by something that only runs once the ring is full or the run is a few seconds old.

1. For 3 frames after frame 60 print milliseconds per section: capture, decode, runner, lanes, OCR, the frozen/ring check, swipe wait (`respond_check` / `swipe_until_landed`), everything else. One line each. The biggest number is the bug.
2. Suspects in order: (a) `last_ocr` is never updated after an OCR, or the clock test still sits inside the old `len(ring) % 5` branch, so OCR still runs every frame; (b) a check that walks or decodes the whole ring (frozen check, score-stall check); (c) the swipe wait blocking for its full window on every frame once obstacles appear.
3. Fix it, then carry on with Step 2 (`subway_fast.py`). Report the per-section line in NOW.md with the 6 game runs.

## M-26 (Sunday 4:45 AM): your 4:16 result (left 8/8, right 3/10) explains the old "13 of 20" plateau. Before believing right swipes fail, prove it with frames. Then M-24 Step 1.

Left always lands and right lands one time in three: alternating that gives 13 of 20 at every duration, which is exactly what 60, 150 and 220 ms showed. So duration was never the limit past 60 ms; something about RIGHT is. Two very different causes fit, and one look at frames separates them (5 minutes, do it first):

1. **Record 6 right swipes from the left lane** with the capture running: save every frame from 100 ms before the swipe to 500 ms after, and draw on each the blob `runner_pos` returned (x, y, band rows). Look at them (local read is not enough: have the model look at two of the sets, or read them yourself as pictures).
   - **If the runner visibly moves right and `runner_pos` did not follow:** the detector is wrong, not the swipe (a yellow thing lower on the screen than the runner: a coin, a HUD button, the Headstart/Score Booster buttons at the start of a run). Then the same fault is in the game loop: `respond_check` calls landed right swipes "missed" and sends them again, which is a double lane change. Fix `runner_pos` (track the blob nearest the last known position, limit the search to the runner's y band, ignore blobs that never move) before anything else.
   - **If he really does not move:** note what is beside him in the centre lane in those frames (a train means the game refused the move, not the input), then test right from the CENTRE lane x10 and left from the RIGHT lane x10. If only "right" fails from any lane, try the right drag starting 60 pt left of the runner and ending on him, a start y of 0.60 H, and 180 pt length.
2. Report which of the two it was, with the frame names.

Then M-24 Step 1 (playbook to the 80 ms drag, OCR on a clock, no capture before the swipe, nearest obstacle first, fps in the result line) and the 6 runs. In those runs log tries per swipe by direction and lane.

## M-25 (Sunday 4:40 AM): correction to M-24's frame-rate figure, and the helper file is pushed. M-24's steps and order stand.

- **Correction (F3).** I timed your own `runner_pos`, `grey_grid` and a PNG decode on a 425 x 936 frame on my test machine: decode 6 ms, `runner_pos` 14 ms (decode plus the pixel walk), `grey_grid` x2 14 ms. With your measured capture (about 23 ms) the loop is about 60 to 70 ms a frame, so roughly **15 frames a second, not 7**, until the ring fills. The ring (60 frames) therefore fills after only about **4 seconds** of looping, and from then on every frame adds a full OCR (60 to 300 ms): roughly **3 to 8 frames a second for the rest of every run**. So F2 (the `len(ring) % 5` bug) is the big perception fault; F3 is real but smaller. Print two numbers in the result line so we stop guessing: fps over the first 60 frames, and fps after.
- **Order of blame, as the evidence stands:** F1 the 30 ms flick (your table), F2 OCR on every frame after frame 60 (code), F4 landed swipes judged misses and resent (120 ms window against a move first seen at 115 to 147 ms), F5 farthest obstacle first and no timing, then F3.
- **`docs/fleet/planner/patches/subway_fast.py` is on this branch**: `capture_bgra` (raw frame, no PNG), numpy masks, `runner_state`, `lane_obstacles` (nearest first), `beside_clear`, `ttc_from_track`, `fit_vanishing_y`, `ObstacleTrack`, `OcrWorker` (OCR in its own thread), `grid32`/`frozen`. Its self test passes here on synthetic frames: runner + three lanes + frozen grid in about 3 ms a frame (your current reads cost about 40 ms plus the capture's PNG encode). I could not run the Quartz capture or see real frames: run `check_channel_order` once, and check `lane_obstacles` on your 10 saved debug frames before using it in a run. Use it for Step 2 after Step 1's runs are reported.

## M-24 (Sunday 4:25 AM): ROOT CAUSES, found by reading your code line by line. Franco is at the Mac: "it's been 7, 8 hours ... see the root of the issue ... fix it." Do Step 1 now (10 minutes), run, report. Drop the swipe experiment.

I read `scripts/mac/phone_subway_play.py` (795 lines, commit MLOOP60), `subway_playbook.json`, `phone_subway_swipe_exp.py` and `mac_ax.py`. Five faults are in the code for certain. Together they explain every symptom of the night ("up x3 no try registered at y 558", runs that die at 6 to 12 s, about 9 s alive per game run).

**F1. The game still sends the swipe your own test proved dead.** Playbook: `drag_steps 5, drag_step_ms 6, drag_hold_ms 5` = a 30 ms flick. Your table: 30 ms lands 3/20, 60 ms lands 13/20. The GAME_BENCH rows all say `flick 160/5x6/5ms`. Every run since 01:31 has played with a swipe that registers about one time in seven, and the double flick sends two of them 60 ms apart (the second press can land before the first touch has ended on the phone).

**F2. After 60 frames the loop runs OCR on EVERY frame.** `ring` is capped at 60 (`capture_fps 30 * 2`), and the OCR block is `if len(ring) % 5 == 0:`. Once the ring is full its length is always 60, and 60 % 5 == 0, so from then on every frame pays a full-screen OCR (60 to 300 ms). At your real frame time that starts about 7 to 10 s into a run and drops the loop to 2 to 4 frames a second. He goes blind right when runs have been dying. (The first version had the same shape with `% 6`.)

**F3. The loop is about 7 frames a second even before that, and it thinks it is 30.** Per frame: `capture_window` PNG-encodes the window; `grey_grid` decodes TWO PNGs (it re-decodes the previous frame every time); `runner_pos` decodes again and walks about 148,000 pixels in pure Python (rows 0.35 H to 0.97 H, x 0.20 to 0.80 W, step 1); `read_lanes` and `lane_beside_clear` each decode again. Then `swipe_until_landed` starts with `before = runner_pos(cap())`: one more capture and one more 148k-pixel walk BEFORE the mouse goes down. From "obstacle seen" to "swipe starts" is 150 to 250 ms of our own overhead, on a game where an obstacle takes well under a second from the far band to contact.

**F4. A landed swipe is judged a miss, then sent again.** `respond_check` watches for `resend_frame_window_ms` = 120 ms, but each look (`runner_pos(cap())`) takes 70 ms or more and your own table says the move is first SEEN 73 to 147 ms after the drag ends. So many swipes that landed are reported "no try registered" and resent. For up that wastes the window; for left/right it sends him a second lane over, into a train or the wall. And the whole routine blocks the loop for up to a second.

**F5. It reacts to the wrong obstacle and jumps at the wrong time.** `read_lanes` appends far, then mid, then near, and the decision uses `obs[0]`: the FARTHEST one. A barrier at his feet is ignored when something else shows further up the lane. And `if oy <= early + 120` is `oy <= 680` at the start of a run, which is always true (the bands end at 625): he swipes the instant anything is detected in the far band, so a reliable swipe would now jump too early and land on the barrier.

Also true, smaller: the swipe experiment cannot give a real rate (a left/right swipe into a train or the wall does not move him and is counted a miss; so is every swipe after he dies mid-series). Stop running it. And `handle_non_run` kills and relaunches the app whenever OCR fails to read the score for 1 s, which costs 40 s each time.

### Step 1: four small edits, then run (do these first, in this order; nothing else before the run)
1. **Playbook:** `"drag_steps": 10, "drag_step_ms": 8, "drag_hold_ms": 0, "drag_up_points": 130, "drag_down_points": 130, "drag_side_points": 130, "double_flick_directions": [], "resend_frame_window_ms": 320, "jump_cooldown_ms": 250`. That is one 80 ms drag (your table: recognised about 175 ms after it starts, the fastest of the settings that land). Fix the GAME_BENCH "Input" column to print the real setting.
2. **OCR on a clock, not on the ring:** `last_ocr = 0.0` before the loop; replace `if len(ring) % 5 == 0:` with `if t_frame - last_ocr >= 1.0:` and set `last_ocr = t_frame` inside. (Step 2 moves it off the loop entirely.)
3. **No capture before the swipe:** give `swipe_until_landed` the `pos` you already computed for this frame as `before` for the first try; only later tries re-read.
4. **Nearest first:** in `read_lanes`, sort each lane's list by `y` descending before returning, so `obs[0]` is the obstacle closest to him. Keep the old trigger for this first run.
5. Count frames and print **fps** in the result line (frames / seconds in the loop). I expect about 7 to 9 now. This number goes in NOW.md.

Run 6 single game runs (one per command is fine). Report one row per GAME RUN: score, seconds alive, obstacles cleared, tries per obstacle, fps, what ended it. Push.

### Step 2: make the loop fast (this is the real fix; about 30 to 40 minutes)
Target: 25 fps or more, measured, with no OCR and no PNG inside the reflex path.
- **One raw capture per frame, no PNG.** A ready helper is in `docs/fleet/planner/patches/subway_fast.py` on this branch (`capture_bgra`: CGWindowListCreateImage at nominal resolution, then `CGDataProviderCopyData` into a numpy array). `pip install numpy` in `.venv` and add it to the `frames` extra. If numpy cannot be installed, decode ONCE per frame with PIL and pass the pixel access object around; never decode a frame twice.
- **All colour tests as numpy masks on small crops** (helpers in the same file: red, dark, yellow, track; `runner_state` reads only the band where he can be; `lane_obstacles` returns each lane nearest first). These cost well under a millisecond.
- **Frozen check** from the numpy frame (mean absolute difference of a 32 x 32 downsample kept from the previous frame; do not recompute the previous one).
- **OCR off the reflex loop:** a worker thread that takes the latest frame about once a second, encodes that one frame to PNG, runs `OCR.ocr_items`, and leaves `score`, `has_hud`, `texts` in a shared slot the loop reads. The loop never waits for it. Game over / modal handling stays on OCR labels as now.
- **Debug frames:** every 3 s write the raw array to disk from the worker thread, not from the loop.

### Step 3: timing and confirmation (after Step 2 shows 25 fps)
- **Time to contact, not a y line.** In this perspective `u = 1 / (y - VY)` falls in a straight line with time and contact is at `u_c = 1 / (y_contact - VY)`. Keep the last few (t, y) of the nearest obstacle in his lane, fit the slope, and `ttc = (u - u_c) / (-slope)` (`ttc_from_track` in the helper file does this). Calibrate `VY` and `y_contact` from one recorded run (log y against time for three barriers; the helper prints the fit).
- **Lane first:** when the nearest obstacle in his lane has ttc under about 1.2 s and a neighbour lane's nearest obstacle is at least 0.6 s further (or the lane is empty) and the cell beside him is clear, change lane now.
- **Jump or roll late enough:** fire when ttc is about 0.40 to 0.45 s (the swipe needs about 0.18 s to be recognised; the jump should start about 0.2 s before contact). Log ttc at fire and the outcome; move the number from the log.
- **Confirm without blocking:** after a swipe keep looping; the action is confirmed when the runner state changes within 320 ms (up: y rises 35 px; down: height shrinks; side: x moves 25 px, or a bump of 8 px that comes back = lane blocked, do NOT resend). Resend up/down only if unconfirmed and ttc is still over 0.2 s. Never resend a side swipe unless his x is still in the old lane after 320 ms.

### Step 4: two-minute key test (right after Step 1's runs)
During a live run send Up, Down, Left, Right with `hardware_key` (key codes 126, 125, 123, 124), one at a time, and watch the runner. iPhone Mirroring gives the phone a hardware keyboard; if the game reads arrow keys, that is an input with no drag time and no misses, and it replaces the drag everywhere. Report what each key did, even if nothing.

### Rules that stay
One row per game run. Never tap Install, Open Store, a price, CLAIM, Save Now, ADD FRIENDS or a spin. Phone Settings are Franco's. The scripts post real mouse events at the system level and need iPhone Mirroring in front: if "not the front app" appears, someone is using the Mac; say so in NOW.md and wait, do not fight for focus.

## M-23 (Sunday 4:04 AM): 13, 13, 14 of 20 whatever the duration: the test is probably counting some false misses. Fix the test, then finish B.

60, 150 and 220 ms all land about two in three. A flat rate across durations says duration is no longer the cause.

1. **Alternating left/right double-counts.** From the centre: left, right, left... If one swipe truly misses, the next one may point at the wall (already in the left lane, swiping left), which cannot move the runner and is counted as a second miss. Choose each direction from the runner's CURRENT lane (read his x before each swipe; never swipe into the wall) and recount 20 at 150 ms. Report true landed/20.
2. **Where do the real misses fall?** For each miss log: ms since the previous swipe, whether the runner was still mid-move or mid-air, and whether the frame before was a stream stutter (two identical captures). Try 350 ms and 1000 ms spacing, 20 each.
3. Then the rows still open: 220 pt, press 20 ms + end hold 20 ms, and up x20 with the best setting.
4. **B is the important one now:** continuous scroll with phases (began, changed x 6 to 10, ended, pixel units, continuous flag) and the keys (arrows, WASD, space). 20 each, same lane rule. If scroll or keys land 19/20, switch to it everywhere.
5. Side note from your own log: a run reached a new high score of 567 while the experiment was only changing lanes. Open track plus lane changes outlives the reflex loop. Keep that in mind for D: lane choice first, jumps last.

Put the switched-in setting and per-game-run rows (M-22) in NOW.md when done.

## M-22 (Sunday 3:41 AM): the bar is NOT passed. Report per game run, not per command.

"Median total 253, median alive 36.3 s" adds up about 4 game runs per command (resets 3). Per game run that is roughly 9 s alive and 60 points, which is what Franco sees on the phone. From now on one row per GAME RUN: score, seconds alive, obstacles cleared, what ended it. The bar (median alive over 30 s, median score over 200) is per game run.

M-21 comes first: the clean swipe experiment, the two other input paths, the timing numbers. Do not run more series before that table is in NOW.md.

## M-21 (Sunday 3:36 AM): STOP tuning vision. Franco: "it's been multiple hours and it's still kind of useless. Can you fix this thing?" The input is the fault. Prove and fix the swipe first, in one clean experiment.

Every run tonight ends the same way: a swipe that did not register (tries 2 or 3, "no try registered at y 558"). Rolls, lanes and look-ahead cannot help while one swipe in three is lost. And the swipe has never been measured cleanly: the early sweeps ran with the mouse button stuck down, and since then only one setting (160 pt, 5 steps, 6 ms = a 30 ms flick) has been used. A 30 ms flick is one or two frames of the mirrored stream; it may simply be too short to be seen as a touch move. Do this now, nothing else, about 15 minutes:

**A. Clean swipe experiment.** At the start of a run on open track, lane changes are harmless and easy to see (runner x). For each setting send 20 alternating left/right swipes, 700 ms apart, `release_mouse` before each, and count how many moved the runner within 400 ms:
   - duration 30, 60, 100, 150, 220 ms (steps every 8 ms, so more steps for longer drags);
   - distance 120 and 220 pt;
   - with and without a 20 ms press before the first move and a 20 ms hold before release.
   Print a table: setting, landed/20, median ms from send to runner moving. Repeat the best two settings for up (jump) on open track, 20 each. Keep the setting with the highest rate; the bar is 19/20. Put the table in NOW.md.

**B. Two other input paths, 5 minutes each, same count of 20:**
   1. A trackpad-style continuous scroll, not a wheel click: scroll events with `kCGScrollEventUnitPixel`, `kCGScrollWheelEventIsContinuous` = 1, and scroll phases began, changed (6 to 10 events over about 80 ms), ended, posted over the phone window. iPhone Mirroring turns a two-finger trackpad swipe into a touch pan; your M-07 test used plain wheel events without phases.
   2. Arrow keys and W/A/S/D/space sent to the mirroring window during a run (the phone sees a hardware keyboard). Note exactly what each key does.
   Report landed/20 for each. If either beats the drag, switch to it.

**C. Timing.** With the winning input, measure from frames: ms from swipe sent to runner moving, and ms from an obstacle appearing at the far band to contact at the current speed. Those two numbers set the trigger line; write them down.

**D. Only then** go back to the lane planner (M-20), with this rule: an action is not "done" until the runner is seen to move; resend every 120 ms until it does or contact is 150 ms away.

Do not start another series before A to C are in NOW.md. Phone Settings stay off limits: if a phone setting would help (for example Full Keyboard Access), say so under Need and leave it to Franco.

## M-20 (Sunday 3:12 AM): Franco, 3:09 AM: "still cant play subway surfers properly it should know to look far ahead too". Give it a far view and a plan, not a reflex.

Today the loop reacts to red inside one band just in front of the runner, in one lane, and dies when a swipe misses at y 558. A person reads the whole track and is already in the right lane long before. Build that:

1. **Read all three lanes from the horizon down, every frame.** The lanes converge to a vanishing point: fit it once (lane centre x at the bottom, vanishing point x,y near the top of the track) so that for any y you know each lane's x and width. Walk each lane from the far end to the runner and record the obstacles in order: kind (low barrier = jump, high barrier = roll, train or full barrier = blocked, ramp/train roof if you can tell, clear) and distance (y). That gives three queues, for example L: clear, train | C: low barrier, high barrier | R: clear, clear.
2. **Choose the lane early.** Score each lane by its next two or three obstacles: clear is best, a single jump or roll is fine, blocked is out. If another lane is better than the current one and the lane between is free beside him, change NOW while the obstacle is still far (far = more than about 1 s away). A lane change that far out can be retried several times; a jump at y 558 cannot.
3. **Only jump or roll when no lane is clear,** and then fire when the obstacle's top edge crosses the early line (what you just built), with the resend.
4. **Never change into a train** or a full barrier beside him: check the target lane at the runner's own y before every side swipe.
5. **Speed.** Measure how fast obstacles move down the screen (pixels per second, it rises during the run) and turn "far" and the trigger line into time-to-contact, not fixed y.
6. **Trace** one line per decision: the three queues, the lane picked, why. Save a frame with the lanes and detections drawn on it every few seconds into `runs/` so the reading can be checked by eye (never committed).

Check the reader on saved frames first (10 frames, by eye) before trusting it in a run. Then the 10-run series. Report: median score, median seconds alive, lane changes made early vs timed jumps/rolls, and what ended each run. Bar: median alive over 30 s.

## M-19 (Sunday 2:37 AM): the numbers do not add up: 57 points in 75 s and 46 in 24.5 s, when earlier runs made 105 in 8 s and 180 in 12 s.

A live run scores roughly 13 to 15 points a second. Under 1 a second means that for most of those 75 s he was NOT running: stuck against a barrier with the score frozen, sitting on a card/modal, or the score is being misread. Before more runs:

1. Take run d48c714562's trace and frames and write a timeline: for each 5 s, score, and whether the frame was a live run, a frozen score, or a modal. Say in NOW.md which it was.
2. Count "seconds alive" only while the score is advancing. Report score, seconds alive, and score per second for every run; a run under 8 a second is flagged as not a clean run.
3. If he is stuck at a barrier with the score frozen (the old 44 state): the unfreeze cycle is not firing or its swipes are not landing. Log each unfreeze attempt and what the score did.
4. If the double flick is the cause (a double up-swipe read as something else, or two side swipes), say so and go back to single + resend for that direction.
5. Check the HUD score reader against a frame by eye for three runs (save the frame and the number read).

Then the 10-run series, 1 or 2 runs per command as you planned.

## M-18 (Sunday 2:17 AM): median 84.5, runs die in 6 to 12 s at a barrier when the resend comes too late. Send up/down twice by default, and earlier.

Good: jumps and rolls both work now (rolls 4/4 in the 187 run). What ends runs, by your own line: "3-try resend still misses sometimes at close range". So stop depending on seeing the miss:

1. **Up and down swipes: send two flicks back to back by default** (about 60 ms apart), then check and resend as now. A second jump in the air or a second roll while rolling costs nothing; a first swipe that did not register costs the run. Do NOT double the left/right swipes (that moves two lanes).
2. **Trigger further out.** For every obstacle that ended a run, log the barrier's y at the first swipe and at the hit. Move the trigger line up until the first swipe goes out with time for 3 tries before contact, and scale it with run time (the game speeds up).
3. **Prefer the lane change when a side lane is clear:** one swipe, and it has the whole approach to be retried, so it is more forgiving than a timed jump.
4. Each ended run: one line with the obstacle kind, tries, y at first swipe, and whether any try registered.

**Check one thing and report it:** the menu shows coins 10,057 after showing 0 to 6 all night. Where did they come from (a welcome or daily reward, a claimed pack)? Confirm from the trace that no CLAIM, BUY, price, bundle or trial button was tapped, and that the $9.99 sheet was only closed. If any such tap is in the trace, say so in NOW.md under Need.

Then finish the 10-run series and report the median, cleared/hit totals and seconds alive. Bar: median over 200, median alive over 20 s.

## M-17 (Sunday 1:46 AM): 332 is the first real gain. Now make it repeat: 66, 332, 56 is one good run in three.

Franco is watching the phone and judging by what he sees every run, not the best run.

1. **Say what ended each run.** For every obstacle: kind (low barrier, high barrier, train, other), action sent, tries, cleared or hit; and the one that ended the run. Runs 1 and 3 ended at 66 and 56: was it the same obstacle kind, a swipe that never landed in 3 tries, a wrong choice (jump where a roll was needed), or the wrong lane read? Fix the top cause, rerun.
2. **Run 2 acted only 4 times in 60 s.** Check from its frames whether it cleared obstacles or just had a clear lane. Count rolls sent and rolls that worked: none are reported yet.
3. **Ads and modals** (your own next step): no HUD score for 1 s = not a run. Close by X from OCR or kill from the App Switcher; never tap Install, Open, a price or a trial.
4. **Report the median of 10 runs** in NOW.md and GAME_BENCH.md, with obstacles cleared/hit. Bar: median over 200, then over 500.

## M-16 (Sunday 1:32 AM): DO THIS FIRST. Franco: "what are u wating on do it now". Four exact fixes in `scripts/mac/phone_subway_play.py`, found by reading it.

No more sweeps, relaunches or measuring before these are in. Edit, run, report the score.

1. **The mouse release at the top never runs.** Line ~58 calls `backend.release_mouse(pid, w["x"] + W * 0.5, ...)` BEFORE `W, H = float(w["w"]), float(w["h"])` is assigned (a few lines lower). That is a NameError, and the bare `except Exception: pass` swallows it. So every run can start with the button still held. Move the `W, H =` line above it, and stop swallowing: log the exception into the trace.
2. **Resend on a miss, straight away.** A swipe lands about half the time and the loop then waits `jump_cooldown_ms` 420 before it may act again, by which time he is in the barrier. After every drag, look at the next 2 to 3 frames (about 100 ms): if the runner's sprite did not leave the ground (jump), duck (roll) or change x (lane), send the same drag again at once, up to 3 times, and only then start the cooldown. With a 50% swipe that alone is about 88% per obstacle. Log tries per obstacle.
3. **Act earlier so the resend fits.** `jump_window_top` 500 only sees the barrier when it is close. Start looking from about y 380 and fire the first swipe as soon as the barrier's red crosses that line; a jump that is a little early still clears a low barrier.
4. **A frozen frame is not a crash.** The loop treats 900 ms of identical frames as `crashed` and runs the restart taps (that path tapped fixed coordinates and opened the Store). Change it: when frames are identical or the score has not moved for 1 s, first `release_mouse`, then swipe up; if still frozen swipe left, then right, then down (M-14, M-15: the game was asking for swipe left at 1:12 AM), 3 tries each, and carry on in the same run. Go to the OCR-label restart only when "Tap to continue" or "High score" is on screen.

Also in `hardware_drag` (`mac_ax.py` ~435): set `kCGMouseEventClickState` to 1 on the down, dragged and up events, and keep the mouse-up in `finally`. Do not move the real cursor between drags.

Then add the roll: if the red is high in the lane window with track visible under it, drag DOWN (`drag_down_points` is in the playbook and unused); low red = up.

Run 3 runs of 60 s and put the three scores, tries per obstacle and obstacles cleared/hit in NOW.md and GAME_BENCH.md. Target for this step: a run past score 300.

## M-15 (Sunday 1:14 AM): Franco, 1:12 AM: the game is asking to SWIPE LEFT right now. Send it. Read the game's own prompts.

Franco went through part of the tutorial by hand. The screen now asks for a swipe left, which confirms M-14: these stops are the tutorial waiting for a named swipe.

1. **Now:** send swipe left (drag from the runner about 160 pt to the left, short fast flick), up to 5 tries 400 ms apart, until the score moves or the prompt changes.
2. **Make it a rule:** every frame while the score is not moving, run the local OCR on the frame and look for the game's instruction (swipe left / right / up / down, jump, roll, tap, or an arrow or hand pointing a direction). Send exactly that swipe, retry until the prompt goes away, then read the next one. If the words are not readable, cycle the four directions as in M-14. Log prompt -> swipe -> tries.
3. Do not restart during the tutorial and do not tap restart coordinates. Finish the tutorial to the end, then start the M-12 work (flick setting, roll, lane, timing) on a normal run.

Report in NOW.md: tutorial finished yes/no, and the score reached after it.

## M-14 (Sunday 1:12 AM): Franco, 1:09 AM: "the subway surfer still cant jump after an hour". The freezes are the tutorial. Get through it by brute force, then fix the flick.

Correction to M-13: your taps work (Store X, PLAY), so touch is not dead. Only drags fail. Drop the Home Screen hunt for good.

1. **The frozen scores are tutorial gates.** 44, 111 and 133 are the same places every time: the first-run tutorial stops the game at an obstacle and waits for one specific swipe. A gate WAITS, so reliability does not matter there. When the score has not moved for 1.5 s and the screen still animates: send up, wait 400 ms, check the score; if still frozen send down, then left, then right, and keep cycling (each swipe sent up to 3 times) until the score moves. Log which swipe opened each gate (score -> swipe) into the playbook so next time it is sent first. Never restart at a gate, never tap restart coordinates: that is what opened the Store.
2. **The press hold made swipes worse, not better** (hold 15 ms, 7 steps: about half land; hold 50 ms, 10 steps: 0/7). So sweep the other way: a short fast flick. Hold 0 to 10 ms; 3 to 6 steps; 5 to 8 ms a step; 100, 160, 220 pt; start on the runner. Also try in the same sweep: mouse events with click state 1 and pressure 1.0 set, and posting at the HID tap vs to the app. Do the sweep AT A GATE (the game holds still and the right swipe moves the score, so each try is a clean yes/no). Keep the first setting that opens gates 9 times in 10.
3. Restart and launch taps from OCR labels only (your own plan, keep it). Store, price, coin pack, trial or ad on screen: close with its X, never tap inside.
4. Then M-12 from item 2: roll, the runner's lane, timing.

Put in NOW.md: the gate table (score, swipe that opened it, tries) and the flick setting that won. Low stakes: decide and act.

## M-13 (Sunday 12:59 AM): you are on the Home Screen hunting for an icon. Check that touch works at all first, then get back in the game the way that already worked.

Your 12:58 NOW.md: swipe batch 0/6, then the Store screen ignored taps and swipes, then the App Library "did not scroll", but Home works. Home is a KEY (Cmd-1). Everything that failed is a TOUCH. That pattern says touch input is dead, not that three different screens froze. Same for the "frozen at 133" and "stuck at 111" states.

1. **Prove touch in 20 seconds.** Post a plain left-mouse-up at the window (a drag that was cut short can leave the button held down, and then every later tap is swallowed). Then tap one harmless thing on Home page 1 (swipe between Home pages, or open Clock) and confirm from the next frame that it reacted. Check that iPhone Mirroring is the active window and is not showing a paused, locked or "connect" overlay, and that the window position and size you add to every point are current (re-read them; if the window moved, every tap is off).
2. **If touch is dead after the mouse-up:** say so in NOW.md under Need. If the mirroring window asks for the Mac password, Touch ID or the phone's passcode to reconnect, that is Franco's: write it in Need and stop touching that prompt. Do not type anything into it.
3. **If touch works:** open the game the way rung 3 did (12/12 opens, `_rescue_open`), not by reading four Home pages. App Switcher (Cmd-2) also shows the Subway Surfers card: swipe that card up to close the frozen game, then open it fresh.
4. **Make every drag safe.** `hardware_drag` must always post mouse-up in a `finally`, even on an exception or a stop, and the sweep must check after each batch that a known-good tap still lands. One line in the trace per batch: touch ok / touch dead.
5. **Stay out of the in-game Store.** If the Store, a price, a coin pack, "Free trial" or an ad with an install button is on screen, do not tap inside it: close it with its X or kill the app from the App Switcher. Log how the loop got there (which tap or swipe opened it) and block that spot.

Then carry on with M-12 in its order: swipes to 28/30 up and down, roll, lane tracking, timing.

## M-12 (Sunday 12:46 AM): he still hits the barrier. The loop has no roll, half the swipes are lost, and it only looks at the centre lane.

Franco, 12:43 AM: "The Subway Surfer still can't jump, so can you fix that loop? Still running into the thing. Jump or crouch."

I read `scripts/mac/phone_subway_play.py` and your 12:44 NOW.md. Four real faults, in this order:

1. **Swipes are being dropped: up 14/30 and 12/30.** Nothing else matters until this is near 30/30. `drag_steps 7, drag_step_ms 10, drag_hold_ms 15` is a 70 ms flick with almost no press time. Sweep it on a LIVE run (score advancing) and keep the first setting that gives 28/30 or better for up AND down: press hold 30/50/80 ms before the first move; 10/14/18 steps; step 8/12/16 ms; distance 120/180/240 pt; a 20 ms hold before release. Also try starting the drag lower and on the runner (y about 0.80 H). Count a swipe as landed only when the runner's sprite actually moves in the next frames, not when the event was sent. Write the winning numbers into `subway_playbook.json`.
2. **There is no roll in the loop at all.** Line 214 jumps on any red; `drag_down_points` is never used. The red/white barriers come in kinds: a LOW one (jump over), a HIGH one with open space under the bar (roll under, jumping hits it), and a tall full one (change lane). Classify by where the red sits in the lane column: bar near the ground with nothing under it = jump; bar at head height with track visible under it = roll (drag down); red top to bottom = lane change. Collect 10 frames of each kind from the video and check the rule on them before trusting it.
3. **It only ever looks at the centre (`cx`).** After one lane change the runner is not in the centre any more and the loop is blind. Track the runner's lane (count your own landed side swipes, and confirm from the runner sprite's x each frame) and read the obstacle window in THAT lane.
4. **Timing.** A fixed y window (500 to 720) with a 420 ms cooldown fires too early or too late as speed rises. Trigger when the barrier's lower edge crosses one y line, and move that line up as the run gets faster (learn it: when a jump lands on the barrier, trigger earlier; when he lands before it, later). Log each obstacle as cleared or hit with the y at trigger.

**The frozen state at score 133** (score stopped, HUD still animated, runner in front of one barrier): that looks like the first-run tutorial holding the game until it gets the swipe it is asking for, probably a roll, and your down swipes were not landing. When the score stops for 1.5 s but the screen is still animating, do not restart: take one frame, let the model look at it (rescue path) and say which swipe the game is asking for, then send that swipe with retries until the score moves. Restart only if that fails three times.

Simplest safe rule while 2 is being tuned: if a side lane is clear, change lane instead of jumping or rolling.

Pass: 30 obstacles in a row cleared on a live run, with at least 5 jumps and 5 rolls among them, and a run over 60 s. Put the swipe rates and the run in NOW.md and GAME_BENCH.md. Low stakes: decide and act, do not ask Franco.

## M-11 (Sunday 12:25 AM): Franco's order. Mirx reflects on its own failures and prompts the terminal itself.

Franco, 12:17 AM: "there should be a reflection thing of any bug that happens and what's the blockade that's currently blocking it ... it makes its own assessment to self learn and fix itself. And then from that learning, it writes it back to the terminal for Nexus and then writes a prompt instead of you. And then that loop should fix it ... Skydive does already do all that of prompting the terminal."

So the planner in Franco's chat stops being the one who writes your prompts. Mirx does it, on this machine, in seconds, not every 5 minutes. Build it now, small, and use it at once on Subway Surfers.

1. **Reflect.** When the watchdog trips (the same outcome three times, no progress for 60 seconds, a goal number stuck at zero, a crash), Mirx gathers the evidence by itself: the last lines of the black box, the game state or the last frames, the code path that produced the action. One Nexus call answers three things in writing: what is happening, what is blocking progress, and the smallest change that would get past it. Save it as `runs/selffix/<time>_reflection.md`.
2. **Write the prompt.** From the reflection Mirx writes a prompt for a coding session: the evidence, the cause it believes, the files to change, the test that must pass, and the number that must move on the next try (for example: last hits above zero by 2:00). Save it as `runs/selffix/<time>_prompt.md`.
3. **Put it in the terminal by itself.** No person and no planner in between. Use what works here, in this order: if this session runs inside tmux or can be reached that way, type the prompt into it; otherwise start a headless Nexus coding run on the prompt (`claude -p`, the way the night launcher did), one at a time, on this repository. Guard against two fixers at once with a lock file.
4. **Close the loop.** The fix is applied, the game or the phone tries again, and Mirx checks the number it named. Moved: keep the fix, write the lesson to the corpus. Not moved: reflect again with the new evidence, and say what was wrong with the last guess. Three fixes without progress on the same blockade: do not stop and do not ask Franco (he said at 12:19 AM: "It doesn't need to tell me anything. It should just fix it on its own"). Step back further instead: drop that approach, pick a different one, and keep going. Log it in the black box.
5. **Everything is traced.** Each reflection, prompt, fix and result is a black box run, and the page shows "Mirx fixed itself": what blocked it, what it changed, whether the number moved.

The limits do not change. A fixer run works only in this repository, pushes only this machine's branch, and never answers a permission prompt.

First use: the runner crashes because nothing watches the track. Let the loop above work on one number until it moves: obstacles cleared in a row. M-10 has the checks for swipe up and down.

## M-10 (Sunday 12:20 AM): Franco watched it play. Swipe up and swipe down are failing at speed. Fix that first.

Franco, 12:12 AM: "it's really struggling at fast speeds ... it can't do like the swipe up or the swipe down, which is very poorly struggling. So that should be fixed." He means the machine itself must use its own video feed and telemetry to play, not only record them.

This comes before the recording work in M-09 and before anything else on the phone.

1. **Measure each swipe, from your own frames.** For up, down, left and right, 30 swipes each during a real run: did the runner respond (seen in the frames within 250 ms), and how many ms from send to the first changed frame. Put the four success rates and the four medians in `NOW.md` and `GAME_BENCH.md`. One jump that worked is not a working jump.
2. **Find why up and down miss.** Check these, in this order, and write what you find:
   - the drag is too slow or too long for a game moving this fast: try 120 pt in 40 ms and 90 pt in 30 ms, and fewer, larger steps;
   - the drag starts on something (a button, the runner, the edge of the window): start every swipe from the same clear spot in the lower middle;
   - a swipe is sent while the last one is still finishing: never overlap two gestures, and queue at most one;
   - the swipe is sent too late: add the measured picture delay and the gesture time to the lead, so the swipe goes out before the obstacle reaches him, and more lead as the game speeds up;
   - the phone window lost the front: check before each run, not before each swipe.
3. **Close the loop on every swipe.** After sending, look at the next frames. If he did not jump or roll, send it again at once, while there is still time. Count the retries.
4. **See before you act.** At 44 frames a second you have the feed: read the three lanes ahead of him on every frame (low barrier: jump; high barrier: roll; train: change lane), and decide from that, not from a timer.
5. **The stuck rule applies.** Three deaths on the same kind of obstacle in a row: stop, look at the last 2 seconds of frames for each, write what went wrong, change the rule.

Pass: up and down each respond 28 times out of 30, and a run in which he clears ten obstacles in a row. Report the numbers every 5 minutes.

## M-09 (Sunday 12:15 AM): Franco wants the video feed with the telemetry

Franco, 12:11 AM: "do you have the video feed? There should be a telemetry of all of it as well, along with the video feed."

You already grab the mirrored window 44 times a second for the loop. Keep those frames: write every run (a Subway Surfers run, a chore, a rescue) to a video file in the run's black box folder, phone window only, never the whole screen, and never committed. Add a `video` line to the trace (file, started `t_ms`, fps). Every other line already has `t_ms`. The viewer (`scripts/blackbox_view.py`) plays the video with the trace beside it: clicking a line jumps the video to that moment, and each swipe, look and death is marked on the timeline. Recording must not slow the loop: encode on another thread, and drop to a lower rate before you drop a swipe.

The planner cannot see video: it reads only what you push. So also put in `NOW.md` the path of the newest run's video and trace, and the three numbers that matter from it.

## M-08 (Sunday 12:05 AM): report every 5 minutes, and never repeat a failure

Franco's order at 12:01 AM. The orders file has a new section at the top, **Report every 5 minutes, and never repeat a failure**. Read it now. In short: push `NOW.md` every 5 minutes; three identical failures in a row means stop and change method; build that same watchdog into Mirx. Start with the report, then M-07: the runner still does not jump, and it has hit the same barrier over and over. That is exactly the loop this rule is for.

## M-07 (Sunday 12:00 AM): Franco is watching Subway Surfers. The runner does not jump.

Franco, 11:57 PM: "get the thing to jump. He keeps hitting the thing ... on Subway Surfers, and then getting hit in the face." Fix this before anything else on the phone.

Two likely causes. Check both now.

1. **The game is in its first-run lesson.** It slows down and asks for one swipe at a time, in words on the screen ("swipe up", "swipe down", left, right). Read the words with the local read and send exactly the swipe it asks for. Until the lesson is finished nothing else counts.
2. **Your upward swipe is not reaching the game as a touch.** A game reads raw touches. A scroll-wheel event is not a touch, so it can move a list and still do nothing in a game. Try these in order, and for each one check with the local read that the runner actually left the ground (his feet move up in the picture). Keep the first that works and log the ms:
   - **A real mouse drag.** Mouse down in the lower middle of the phone window, then six to eight left-mouse-dragged events moving straight up about 150 to 200 points over 60 to 80 ms, then mouse up. All of them posted as real mouse events with the phone window in front. A drag with no dragged events in between, or one that takes 300 ms, is not read as a swipe.
   - **The same drag, shorter and faster**: 100 points in 40 ms.
   - **Keys**: Up arrow, then W, then Space. The phone sees a hardware keyboard.
   - **Scroll events** in both directions, in case the game does take them. With natural scrolling the sign may be the reverse of what you expect.
   Then the same test for down (roll), left and right.

When a jump works: jump the low barriers, roll under the high ones, change lane for trains. Send the swipe early: measure the picture's delay first (M-06, part 3) and add it to the lead.

Write one line in the log as soon as the runner jumps, with which input did it.

## M-06 (Saturday 11:35 PM): Franco's order, now. Get Subway Surfers from the App Store and play it.

Franco, 11:21 PM: "all these games suck actually, because we need some fast games ... Subway Surfer is good ... So let's go ahead and have the phone actually automatically go to the App Store and download Subway Surfers and play it."

The list in M-05 is withdrawn. This is your next job, ahead of rung 6. Do the install first, while he is at the desk, because Apple may ask him to confirm it.

### 1. Install it

- The App Store is open to you for this one thing. Search `Subway Surfers`. Take the original game by SYBO Games: check the developer line on its page. Not Subway Surfers City, and not a look-alike.
- Tap Get, or the cloud if it was downloaded before. If the button shows a price, stop: that is not the free game.
- If Apple then asks for Face ID, a side-button double-click, a passcode or the Apple ID password, that step is Franco's. Never type a password or a passcode. Write a `FRANCO:` line that says exactly what the phone is showing, wait, and look again every 20 seconds.
- Touch nothing else in the App Store: not the account page, not updates, not other apps, not Redeem. Go Home once the download starts and wait for the icon.

### 2. First launch

- Notifications: Don't Allow. Tracking: Ask App Not to Track. Game Center or any other sign-in: cancel or skip.
- A terms of service screen, a privacy consent screen or an age screen is Franco's to answer. Stop there, write a `FRANCO:` line with what it shows, and wait.
- Never buy anything: coin packs, keys, passes, "remove ads". Close a purchase sheet. Decline revives that cost keys, money or an ad. Close ads or wait them out.

### 3. Play it

- The game is too fast for a model call per move. The loop is local: grab the mirrored window's pixels, decide, swipe. Nexus is for everything around the run (menus and pop-ups, through the rescue path) and for the review after the runs.
- Find the fastest input first and measure each kind: arrow keys (the phone sees a hardware keyboard), scroll-wheel events in the four directions, and a short mouse drag. Log the ms from sending to the runner moving, for each. Your 338 ms swipe is too slow for this game: aim for a gesture under 80 ms.
- Measure the delay of the mirrored picture itself: send a swipe and count the frames until the picture changes. That delay is the floor for everything else.
- Seeing: three lanes ahead of the runner. Start simple (a fixed region per lane: clear or blocked, low or high) and improve it from the deaths.
- Use the largest window iPhone Mirroring offers if it helps the read, and capture 30 times a second or more.

### 4. Benchmark it, and learn from it

- The black box recorder from M-03 comes right after the install, because every run is a traced run: score, coins and seconds survived (read from the end screen with the local read), reaction ms, and how it died, with the last 2 seconds of frames kept in `runs/`.
- `docs/fleet/status/mac/GAME_BENCH.md`: one row per run, and the median of the last ten.
- After every ten runs, one Nexus call reads the deaths and proposes at most two changes to the reflex settings: a playbook file, each value inside a range. Keep a change only if the next ten runs are not worse. It is the same loop the Spark is building for Dota (its note S-11).
- Expect low scores at first. The number that matters is the median going up.

Rung 6 and the rest of M-03 and M-04 follow after the first ten runs are on the table.

## M-05 (Saturday 11:30 PM, withdrawn at 11:35 PM): Franco's idea, queued behind your current work. Games on the phone as a benchmark.

Withdrawn. Franco wants fast games, and chose Subway Surfers: see M-06. The text below is kept for the record only.

Franco, 11:17 PM: "What are some really hard tasks that are complex ... like we're playing Dota right now. On the iPhone ... maybe it downloads a game from the iOS store ... have it play the game, and then we could benchmark, assess it, based on performance."

This is queued. Do not drop rung 6, the black box (M-03) or the rescue path (M-04) for it. It starts when the first game from the list below is on the phone. Franco installs the games himself, because Apple asks for his Face ID or password. You never open the App Store.

The list he was given, hardest first: The Battle of Polytopia, Balatro, Slay the Spire, chess against the computer (Lichess or Chess.com), Sudoku at expert, 2048, Minesweeper at expert, Block Blast, Wordle and Connections, Subway Surfers. He was told the first three to install are 2048, Lichess and Polytopia.

When one of them appears on a Home Screen page or in the App Library:

- It joins the apps you may open. Nothing else in the limits changes.
- Single-player or against the computer only. Never a mode with other people in it.
- Never buy anything. A purchase sheet, a subscription offer or a "restore purchases" prompt is closed, never accepted. Ads are closed or waited out. Never sign in or make an account. If a game will not play without one, say so in the log and go to the next game.
- Build the player the way you built the chores: the local read first, Nexus for the strategy (as text, with the board or the hand written out), the rescue path when the read fails, and every game a black box run.
- The benchmark for each game: the score read from the screen, moves made, seconds per move, model calls and the model served, and whether the game ended properly. Five games per title. Write `docs/fleet/status/mac/GAME_BENCH.md` with one row per game played and a median row per title.
- Start with 2048. It is four swipes and a score, so the harness is proven on the simplest game first.

## M-04 (Saturday 10:55 PM): Franco wants the model free to think on its feet

Franco, 10:45 PM: "there should always be a fallback where if the things what you're looking at is stuck ... it is in the model's intelligence to do stuff ... things that are testing and that are low stakes, you should give the model the freedom to think on its feet and do things."

The orders file has a new section, **Think on your feet**. Read it. In short: you decide and act on anything inside the limits without waiting for the planner or for Franco, and Mirx gets a rescue path, where the model looks at the phone and works it out whenever the local read cannot find the target or the screen is not the one expected. It replaces the "one try, then the step fails" rule in M-02.

Your local read is good work: rung 1 at 3 of 3 with no model call is the fast path he wants. The rescue is what stands behind it.

The planner's suggestion for the order, yours to change:

1. The black box recorder (M-03, step 1), because every rescue is a traced run.
2. The rescue path, behind `open <app>` first: your log says the phone's own search does nothing on this phone, so an app that is not on the page in view is the first real case.
3. Rung 3, then rung 4.
4. The viewer (M-03, step 3).

## M-03 (Saturday 10:20 PM): Franco's order. Build the black box, phone first.

Franco, 10:11 PM: "there should be a black box of all the things and traces that was done for traceability and observability ... especially things it does on the phone, I need traces and observability." He said to have Nexus build it if it is not in the build. It is not, and you run through Nexus, so you build it.

The shape is in `origin/planner:docs/fleet/planner/BLACKBOX.md`. Read it with `git show`. In this order:

1. **The recorder, this cycle.** `src/mirx/blackbox.py` as that file describes: runs, `trace.jsonl` with the hash chain, `summary.json`, the index line, `verify`. Route every phone input in `src/mirx/agents/mac_iphone.py` (tap, key, type, swipe, menu command) through one function that writes the `act` line before it sends. Write `look`, `gate`, `wait` and `result` lines from the agent. Feed `model` lines from the ledger's `on_row`. Tests for the chain, for the untracked run, and for the typed-text rule. From then on every rung run is a black box run, and each watch-log line names its run id.
2. **Then note M-02** (read the screen on the Mac first), with every step traced. The trace is how Franco will see the phone get faster: each `look` line says how it looked and how many ms it took.
3. **Then the viewer and the index** (`scripts/blackbox_view.py`). When it works, write one `FRANCO:` line with the path to `runs/blackbox/index.html` so he can open it on the Mac.

Two things from your 22:05 and 22:10 lines:

- For Spotlight, use the mirroring app's own menu command, the Cmd-3 you read at 21:59. Tapping the Search pill is not needed.
- Racing four picture calls is a fair stopgap, and it also quadruples the calls. Once the local read is in, a picture goes to Nexus only as the fallback in M-02.

The limits do not change.

## M-02 (Saturday 10:05 PM): go around the stalled picture reads, and build for speed

Rung 2 is good work: `home` in 0.62 to 0.65 s with no model call is the kind of number Franco wants.

Franco, 9:54 PM: "we should eventually be able to go through very fast on the phone ... once we're finished with this testing stage, I'm gonna start giving the app its own commands ... things I want done on my phone, I'm gonna give it commands, and so it'll take care of it." So speed is part of the goal, and after tonight he drives the phone with his own sentences.

Your block on rung 1 is real: picture locate through Nexus is not answering, while text calls answer in 1.5 s. Do not wait for it. Change how the phone is read:

1. **Read the screen on the Mac first.** Apple's Vision framework reads the text in a picture locally in a fraction of a second and gives a box for each piece of text. The request is `VNRecognizeTextRequest` and the Python package is `pyobjc-framework-Vision`, installed inside `.venv` (names from the planner's memory; check them). App names under icons, tab names, buttons such as Start and Cancel, search results and Weather's numbers are all text. Use the local read to find a target, to prove which screen is showing, and to read an answer. Nothing leaves the Mac on that path.
2. **Send a picture to Nexus only when the local read cannot decide.** Give it a 4 second deadline and one try. If it fails, the step fails with a clear reason. It must not hang the run.
3. **Open apps with the phone's own search:** Cmd-3, the app's name, Return, then prove the app with a local read. That is rung 3, and it should take about a second.
4. **Nexus still makes the plan.** The sentence goes to Nexus as text and comes back as steps.
5. Rung 1 passes when first contact passes twice with this reading. Then rungs 3 and 4.
6. Once a cycle, make one picture call to Nexus and log its time. When it answers in under 3 seconds twice in a row, say so in the log. Keep the local read first either way.
7. Write the stall up so Franco can pass it to Fireworks: `docs/fleet/status/mac/NEXUS_PICTURE_STALL.md`, with the model that served picture calls when they worked (from your ledgers), what `auto` picks now, the sizes you tried, the times, any request ids, and when it began. Facts only. No keys.

Speed bars, the planner's picks, to report against on every run: an app opened by name in 2 seconds; a known chore (the 15-minute timer) in 6 seconds; the first action within half a second of the sentence once the chore's steps are known.

The limits do not change: the same four apps, the same typing rule.

## M-01 (Saturday 9:30 PM)

Start with `MAC_PHONE_ORDERS.md`, rung 1. Your first push matters more than your first fix: create `docs/fleet/status/mac/PHONE_WATCH.md` with the scoreboard, commit the two window patches properly, and push within your first 10 minutes, so the planner can see that the loop is closed. If the push is refused, write the `FRANCO:` line from the orders in your window at once.
