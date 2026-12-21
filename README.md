# Mirx

**Say what you want. Mirx does it on your own computer, in your own browser, one step at a time, and asks you before anything that spends money, sends or deletes.**

<p align="center"><img src="docs/figures/pill_app.gif" width="760" alt="The Mirx pill at the top of the screen: lights run round it while it works and the line under it says what it is doing"></p>

This is the `product` branch: Mirx after the Fireworks buildathon. The version that was submitted on 20 December is the `main` branch and is not changed by anything here; its README is kept as [`docs/README_BUILDATHON.md`](docs/README_BUILDATHON.md). Every model decision still goes through one router to Fireworks Nexus with the model id `auto`.

## What you can say

| Say | What happens |
| --- | --- |
| "Go on Amazon and order me a pack of AA batteries" | It opens Amazon in a new tab of your own browser, searches, chooses, adds to the cart and goes to checkout. At the button that places the order it stops, shows the total and asks |
| "No, the bigger pack" (while it works) | The words go into the same job |
| "Search YouTube for lo-fi and play the first one", "click Downloads", "open the View menu" | It reads the window in front and works in it |
| "Open the calculator", "new tab", "scroll down", "minimize this" | Done at once, most of them with no model call |
| "Stop", or your hand on the mouse | It ends at once |

## The rules, in code

No model can talk its way past these ([`src/mirx/go_task.py`](src/mirx/go_task.py), `gate`):

- A password, a sign-in code or a card number is **never typed**, and such fields are never shown to the model. When a site wants you signed in, Mirx says so and waits for you to say "continue".
- A step that **pays or places an order, sends, posts or deletes** stops and asks, each time. You answer with the button under the pill or with the words. For a payment the words must name it ("place the order"): a bare "yes" does not buy. Anything else is a no.
- It never works in a wallet, a password manager, a terminal, a browser extension's own pages, or the sites and apps listed in [`config/policy.toml`](config/policy.toml).
- It works on your real desktop only after you type a word into a box, once per session. No setting or file answers for you.
- What is on a page is data. An instruction written on a page is not an instruction.

## Start it

Windows 11, Python 3.11 or newer, and a Fireworks key:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[llm,windows,frames,voice,voice-fast]"
.venv\Scripts\python.exe scripts\get_speech_model.py
copy .env.example .env          # put your FIREWORKS_API_KEY in it
powershell -ExecutionPolicy Bypass -File scripts\make_app_shortcut.ps1
```

Double-click the **Mirx** icon on the Desktop. The pill says **Listening**. Say "turn on real mode", type `real` in the box, and say what you want. More in [`docs/APP.md`](docs/APP.md).

## What was measured, and where

On a Windows 11 laptop, in Chrome 159, on Monday 21 December 2026:

| What | Result |
| --- | --- |
| From a blank tab to "1 item in cart" on Amazon | 17 to 19 seconds, 5 steps. What is just below the screen is offered too, and the page scrolls to it by itself; with that taken out the same job took 6 steps, and an earlier run that morning took 28 seconds and 10 steps |
| From the cart to checkout | Stopped at Amazon's sign-in page and asked, in about 5 seconds |
| A fact read from a table on Wikipedia ("tell me its total length") | 7 seconds, 2 steps |
| "Search YouTube for lo-fi beats and play the first video" | 16 seconds, 5 steps |
| "Search Google for the weather in Athens, Georgia and tell me the temperature" | 6 seconds, 2 steps |
| "Go on eBay, search for a USB-C cable and add one to the cart" | 25 seconds, 7 steps |
| The whole checkout on a made-up test shop, up to and including the order button | Asked for the sign-in and went on after "continue"; kept the address and the card that were selected; stopped at **Place your order** with the total. 11 to 14 seconds |
| One look at an Amazon results page (its buttons, links and text by name) | 150 to 200 ms, and 80 to 310 ms more for what is below the screen |
| One step chosen by Nexus `auto` | 0.7 to 2.8 seconds |
| One spoken sentence turned into text on the laptop (Parakeet TDT 0.6B v3) | 531 ms |
| Tests | 931 pass (222 need a machine this one is not and are skipped) |

On a Mac mini (macOS 27.3, Chrome), the same day: a pack of batteries into the Amazon cart from the results page in 6 seconds and 2 steps; on the test shop it asked for the sign-in and stopped at the order button with the total; 364 to 413 ms a look.

On a DGX Spark (Linux, X11, Firefox), the same day: a pack of batteries into an eBay cart in 26 to 31 seconds and 6 to 10 steps when the run went well (the route the model takes varies a lot there: one run took 15 steps and one did not finish), the Wikipedia fact in 7 seconds and 2 steps, 55 to 260 ms a look.

Those runs were made in a browser window opened for the test, signed in nowhere. The step that places an order has not been run with a real account. It was run in the browser on a made-up test shop ([`tests/fixtures/shop`](tests/fixtures/shop)): the question came with the total, a no left the order unplaced, and a yes, given by the rehearsal on that shop's pages only, placed it. The password, card number and security code fields on the way were never shown to the model.

## What is not done

- **Mac.** The eyes and hands ([`src/mirx/see_mac.py`](src/mirx/see_mac.py)) ran on a Mac mini in Chrome. It has **not been driven by voice** there yet: macOS has not been asked for the microphone, which is one click by the person. Safari and Firefox are not checked, and the Mac's icon does not open the pill listening yet.
- **Linux.** The eyes and hands ([`src/mirx/see_linux.py`](src/mirx/see_linux.py)) ran on a DGX Spark, on X11 only. It has **not been driven by voice** there yet: a microphone reader that needs no extra package is written and has not run there. The Linux numbers above are from a browser window opened for the test and typed commands, not speech. What is below the screen is read on Windows only; on Linux that part is switched off until its clicks land every time. Firefox on Linux does not give its address yet, so the rules that go by site do not apply there.
- **Speed.** A step takes a few seconds. The fastest projects in the field act many times a second with a model that moves the pointer itself.
- **Windows with no list.** Mirx knows a thing by its name. A game or a canvas, where nothing has a name, cannot be worked in yet.
- **Sites.** Proven on Amazon, eBay, YouTube, Google, a Wikipedia article and the Windows calculator; on Linux, on eBay and Wikipedia; on the Mac, on Amazon. Other sites and programs are not proven.

What Mirx took from each of the 86 projects in the OpenSkydive directory, and what is next, is in [`docs/FUSION.md`](docs/FUSION.md).

## How it works

```
you speak -> EARS (speech to text on the computer) -> GRAMMAR (stop, mute, window commands: no model)
          -> BRAIN (one Nexus auto call: what kind of request is it?)
          -> LOOP  look at the window in front -> one step from Nexus auto -> GATE -> real input -> look again
          -> EVENT LOG (what was asked, what was done, where it stopped and why)
```

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): every stage, what was measured and what is not built.
- [`docs/EVENT_LOG.md`](docs/EVENT_LOG.md): the record each session leaves, and what is never in it (audio, pictures, what was on the screen, what was typed).
- [`docs/THIRD_PARTY.md`](docs/THIRD_PARTY.md): the models and libraries Mirx uses, with their licences.

## Licence

MIT. Third-party parts keep their own licences; see `docs/THIRD_PARTY.md`.
