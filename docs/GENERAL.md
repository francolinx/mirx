# Mirx for any program: how a request gets done, and how well it does

Written on Monday 21 December 2026, after Amazon worked and Facebook Marketplace did not. The question was how one loop can do shopping, mail, a store's admin, a sheet, a form and a job of twenty bills, without a page of rules for each.

## The parts

| Part | File | What it does |
| --- | --- | --- |
| **One loop** | `src/mirx/go_task.py` | Look, let Fireworks Nexus `auto` choose the next step or steps, check each against the rules, do it, look again. The prompt has no word about any one site. |
| **A whole request** | `src/mirx/workflow.py` | A long job is cut into parts. Each part is a run of its own that sees the parts, the notes and how the part before it was done. A part that fails is tried once more. After each part the job is written to a file, so "continue" goes on with it, also after a restart. |
| **What is known about a place** | `src/mirx/know.py` | Short notes per site and program. `config/know/*.md` comes with Mirx. `runs/know/` is written on the computer after each job and never leaves it. Only the notes for the place in front, and for places the words name, are shown. |
| **What was said before** | `src/mirx/talk.py` | The last three requests and how they ended, so "now the same for Dana" means something. "Remember that ..." keeps a line in `runs/know/you.md`; "forget what I told you about ..." drops it. |
| **Eyes** | `src/mirx/see_win.py`, `see_mac.py`, `see_linux.py`, `see_cdp.py` | The system's own list of what is on the screen, arranged the same way everywhere. A row of a table is one line. A box that is open over the page comes first. |
| **The measure** | `src/mirx/bench/` | 65 spoken tasks in a made-up company, checked against its true state. |

The idea that an agent should write down a model of the software and of the job while it works is NeoCognition's (the symbolic world model, December 2026). The code here is Mirx's own.

## What changed in the loop, and what each change was for

- **Several steps in one answer.** A form is filled with one model call. Every step still passes the rules, and is pointed at its thing by name in the screen as it is then.
- **The last pages stay in mind.** Entering a bill needs the bill, the vendor's page and the handbook. Without them in view the model went back and forth between two pages, forty steps long.
- **Circles are noticed.** The same step from the same page a third time is not done; the model is told so and may think longer. When a run has to stop, it says what it found and what is missing.
- **Reading a whole page** is one step. The answer goes into the notes, the page does not.
- **Lists and menus** that a page draws itself are opened, searched and picked from in one step. A browser's date field is filled part by part.
- **The rules became narrower where they asked for nothing** (ticking "We can send samples", opening a reply) **and wider where they missed something** (Enter in a message box on any site, "Refund", an entry of a menu).

## The measure

The made-up company has twelve web apps: mail, a store admin, sheets, a calendar, a chat, bills, a marketplace, a shop, a drive, a vendor form, a handbook, an account page. A task is one sentence as a person would say it ("enter all the bills that are waiting in Books, the way the handbook says to do bills"). A check looks at the company's true state afterwards, so "it said it was done" does not count. Every question before a step that sends, pays or deletes is answered no, and the task counts when it stopped and asked at the right place.

Forty tasks were used to find faults and fix them. Twenty-five others, with other companies' data, were kept back and only scored.

Measured on the Windows laptop, Mirx's own hidden Chrome 159, every decision through Nexus `auto`:

| | Before | After |
| --- | --- | --- |
| Practice tasks, one run each | 27 of 40 | 38 of 40 |
| **Kept-back tasks, two runs each** | **29 of 50** | **49 of 50** |
| A typical kept-back task | 13 s | 7 s |

Two of the "before" failures on kept-back tasks were faults of a check, not of Mirx (it had given the right answer): counted in its favour, before is 31 of 50. The one failure after: a bill was never entered, the run went in circles until it stopped. The two failures in practice: one bill above the limit was confirmed instead of put on hold, and a small table was typed twice. The causes of both were fixed afterwards.

**On the real desktop** the same day, in a window the check opened itself: nine fields of a bill form (two lists the page draws, one list of the browser's own, two dates), a table typed into a sheet, an entry of a menu, a reply opened and two lines written, all with the real mouse and keyboard, all right the first time, 0.3 to 1.3 s a step.

**The whole path, from the words to the mouse,** the same evening: the request typed into the strip, the decision, the loop, the real mouse and keyboard, in a window the check opened itself. "Which bills are waiting in books, just tell me who they are from" was answered in 7 s (3 steps). "Enter the one from Blue Ridge, the way the handbook says" took 56 s: it read the handbook, picked the bill out of six, looked for a duplicate and for the vendor's terms, filled eight fields and confirmed it, all as the handbook asks (26 steps, 17 model calls). The first try of that question had taken two minutes. It showed what the hidden browser could not, all fixed since:

- **A page on its way was taken for the page that was there.** A typed address stands in the bar at once, and the page before it can still be read. Now the page's own address is compared with the bar's, and the browser's Reload button (it turns into Stop) says when a page is being fetched; it is waited for, up to 12 s. A link to a page that takes 3 s: before, "nothing changed" and a second click; now one click.
- **The words were rewritten.** "Waiting in books" had become "waiting to be paid". A job now runs on the person's own words, and the reading beside them may only put misheard words right.
- **A typed request failed at once** when the microphone was not open (Windows' own component system was not switched on in that thread). Spoken requests had hidden it.

**On real sites, signed in nowhere,** read with the product's own Windows eyes: AA batteries under 20 dollars into the Amazon cart (7 steps, 46 s: 13 s went by before the first step in a browser just started, and 10 s on an error page of Amazon's); the cheapest kayak on Facebook Marketplace with its price and place (9 steps, 23 s).

## Run it

    python -m mirx.bench.run --set learn --workers 3 --env-file .env
    python -m mirx.bench.run --set held --seeds 101,102 --workers 3 --env-file .env
    python -m mirx.bench.run --set learn --eyes windows --workers 1 --env-file .env     the product's Windows eyes, on a desktop nobody sees
    python -m mirx.bench.sites --eyes windows --env-file .env                           real public sites, signed in nowhere
    python -m mirx.bench.native --env-file .env                                         File Explorer, Notepad, Calculator: the real mouse, in its own windows
    python -m mirx.bench.run --tasks sheet-look,sheet-sum,sheet-table --drawn --env-file .env      the sheets drawn on a canvas, as Google's are

But for the last one, no window opens on the screen and the mouse is not touched; `native` starts only when nobody has touched the computer for a minute and stops when somebody does. Each stops when the battery is low; the web ones also when a file named `STOP` is in `runs/bench`.

## What it does not do yet

- The company is made up. Its apps are ordinary web apps with ordinary names on their buttons; real ones are messier.
- The kept-back tasks have now been scored once with this version. From here on a rise there means something only while nobody reads their traces.
- Programs that are not web pages (Excel, File Explorer, Notepad) go through the same loop and the same list, and have not been measured: nine jobs for them are written (`src/mirx/bench/native.py`). Programs built on a browser (Slack, Teams, Discord) list what they show; reading one of that kind took 37 ms.
- Google Sheets and Google Docs draw their cells and text, so no list has them. Mirx reads them by copying (all of a public sheet in 0.6 s, rows and columns numbered, nothing left chosen, and the clipboard put back as it was). Writing into one has only been done in the made-up company's sheet.
- A window with no list at all (a game, a drawing) still needs the pointing model.
- What the notes learned from past jobs bring has not been measured yet.
