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
| **The measure** | `src/mirx/bench/` | 65 spoken tasks in a made-up company, checked against its true state; four long ones with eight to ten items each; jobs in File Explorer and Notepad, and from one program to another. |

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

**In programs that are not web pages** (File Explorer, Notepad, Calculator; `src/mirx/bench/native.py`, the real mouse and keyboard, windows the check opened itself, checked on the files themselves), Monday evening:

| Said | Before | After |
| --- | --- | --- |
| "rename the notes file to delivery notes" | right, 6 s | right, 5 s |
| "move the invoice into the archive folder" | right, 7 s | right, 6 s |
| "make a new folder called Photos and put both photos in it" | right, 22 s | right, 18 s |
| "which photo in here is the biggest file" | gave up after 8 steps; a second time right, 7 s | right, 5 s |
| "what day and what time do the pallets come" (a note) | right, 3 s | right, 3 s |
| "add a line at the end that says order more tape, and save it" | **wrong: "order more aape"** | right, 3 s |
| "at the end of this note write: Order 12 rolls of tape (the wide one) for Dana's store by 3:30 PM, $4.95 each. Then save it" | not tried | right, 5 s |
| "work out 1234 times 56 in the calculator and tell me what it says" | right, 8 s | right, 6 s |

What made the difference:

- **Text is pasted into programs that are not browsers.** The Notepad of Windows 11 got 32 of 32 typed lines wrong, letters lost and doubled, also at 20 ms a key; a second run of the job, trying to repair its own line, spoiled the rest of the note. Every pasted line was right. Chrome took 30 of 30 typed lines right, so there it is still typed. The person's clipboard is put back once the text has arrived; a file that was cut stays cut.
- **The text being worked on is shown,** with the cursor in its place.
- **What a step changed in the same window is kept in mind.** The size of the first photo was forgotten when the second was clicked.
- **A row of a folder is one line,** with its date and kind behind the name.

**The practice tasks again** with this version of the loop, one run each: 39 of 40 without learned notes (it left one unpaid order out of "all the orders we still have to ship" and said so), 40 of 40 while it wrote its notes, 40 of 40 when it used them. The long jobs took 0.60 instead of 0.78 minutes with the notes. The notes come from the same tasks, so this says that they do no harm and save steps, not how they do on new work. With sheets drawn on a canvas, the three sheet jobs were right.

**On real sites, signed in nowhere,** read with the product's own Windows eyes: AA batteries under 20 dollars into the Amazon cart (7 steps, 46 s: 13 s went by before the first step in a browser just started, and 10 s on an error page of Amazon's); the cheapest kayak on Facebook Marketplace with its price and place (9 steps, 23 s).

## Later the same evening: long jobs, long lists, one program to the next

**Jobs with eight to ten items** (`--set big`), each item with pages of its own: ten orders marked as shipped from a sheet with their carriers and tracking numbers, without a mail to the customers; ten new prices from a sheet into the store; a draft reply to everybody who asked about wholesale; the payment terms of every vendor into a new sheet. A check wants every item right and nothing else touched.

| | First version | After |
| --- | --- | --- |
| Done right | 12 of 12 | 12 of 12, and 7 of 8 with two more companies |
| Twelve, four at a time | 7.4 min | 4.7 min |
| Slowest | 188 s | 122 s |

Six more rounds followed while the loop and the eyes changed, each with other companies: 59 of 64. What went wrong in the five is told further down, each with its repair. The last version did 12 of 12. An order takes 9 to 10 s, five model calls. The one that failed in the table stopped at its second draft: after a reply had been written and closed, "Reply" was taken for the button that sends, and the check answers every such question with no (fixed since). What the first runs showed:

- **Collect first, write once.** One run went to the sheet after every vendor and typed over its own rows; the others collected the terms and typed the table in one go. The plan now does the latter.
- **A letter is not sent by its line breaks.** "Click the message, then type" in a mail: typed as keys, a new line is Enter, so Mirx asked whether to send, and the no ended the job with five of eight drafts. A text of several lines now goes into the box that has the keyboard, where a new line is a new line. And in a chat the message is written first; only the key that sends it asks, so after a no the draft is still there.
- **A sheet on the web saves itself.** The last part, "save the spreadsheet", pressed Ctrl+S, Enter and Escape for a minute, each time from a screen that looked a little different, so it did not count as a circle. A key that changed nothing twice at one place is not pressed a third time.

**From one program to another,** with the real mouse, in windows the check opened itself (`bench/across.py`): seven jobs, 7 of 7 with the last company; 7 to 17 s each, but for the long one:

- "put the pallets from this note in my calendar", "look up the tracking number of order 1009 in the store admin, write it at the end of my note and save the note", "put the names of the photos in this folder into column A of the Scratch sheet", "write them a mail that we got this invoice and will pay it on time, and save it as a draft" and two like these.
- "go through the invoices in this folder and make a new sheet called Invoices with the number, who it is from and the total of each one": six files, each laid out another way, opened one after the other, then the table: 54 s.

The first try of the long one ended in Notepad's Open box, which starts in some other folder. That showed the next two faults.

**A folder with sixty files.** "Move all the invoices from October into the October folder" failed at first: File Explorer tells only of the files that are on the screen, so the model saw thirteen, looked for the folder October among them and gave up. Now a list in a program is asked for all its entries (61 names in 36 ms), a click on one that is not on the screen scrolls to it, and `read` goes through the whole list with its columns. With Ctrl and Shift held for a click, several are chosen at once: 30 s, right. The other eight jobs in File Explorer, Notepad and Calculator stayed right.

**A box over a window.** Text for the "File name" field of an Open or Save box never arrived: the window under the box was brought to the front first. The keyboard now stays with the box, and "Save as" works from the menu to the file on the disk. Its "Open" and "Cancel" stand outside the frame of the window below and were missing from the list; a question on top of another box was not seen at all. Both are read now, and a file can be chosen for a web page that asks for one.

**Followed only as far as it was seen.** Moving two photos into a new folder went wrong once: the answer went on for five steps after "new folder", about a screen nobody had seen yet, and cut the folder itself. After a step that brings a new screen (a new folder, another tab, back, a file box) only typing and Enter are still taken from the same answer; for the rest it looks again.

**What the eyes left out.** One of eight vendors went into a sheet without its payment terms: the model said its page had none, and the page said "Payment terms: Net 30". It looked like a slip of the model; a second call on the same case said the same twelve times out of twelve. The fault was in what the model is shown: of the pages before this one, every line that stands on the present page too was dropped as "the site's own menu", and the next vendor had the same terms. The same thought sat in the list of the screen itself, where a text that had just been said was not said again: a checkout with "Shipping $0.00", "Tax $0.00" was shown as "Shipping $0.00", "Tax", and its total was gone when it equalled the sum of the items. So there is now a check of the eyes alone (`bench/eyes.py`): 28 small pages built the ways real sites build theirs, and every page of the made-up company, each text on them held against what the model is shown, and counted. No model is asked.

| The product's Windows eyes, 28 pages | Before | After |
| --- | --- | --- |
| Texts shown, as often as they stand there | 580 of 644 | 629 of 644 |
| Pages with something missing | 14 | 4 |

The four that remain: the labels inside a chart that calls itself a picture, a time told as hours, minutes and PM, and two buttons that have another name for a screen reader than the sign on them. On all 97 pages, Mirx's own hidden Chrome shows 2,498 of 2,498. What it found, besides the above:

- **The wrong price.** Shops draw a price in pieces ("$", "15", "99") that are hidden from screen readers, and keep the whole price for those far off the left edge of the page. Only the crossed-out old price was shown.
- **Greyed-out fields and buttons** were not told at all, nor what stands in them. Now: `3 ComboBox "Status" = "Waiting for approval" (greyed out)`. A click on one is not done, and the model is told why; "type 7, click Save" in one answer works, although Save wakes up only once something was typed.
- **Number fields** (a quantity) were shown without their number.
- **Buttons that are only a picture,** and boxes to tick without a name, were left out. A button is now told by its tooltip or by what its page calls it (`(no name: remove line)`), a box by the words beside it. A click on a button about which nothing at all is known is asked first.
- **Rows that hide their words** from Windows (a list of mails built of plain boxes) are read a second time, whole.
- **A table with more than 170 cells on the screen was cut,** without a word: 17 rows of 30. The limit is now 400, and a list that is cut says so.
- **What stands side by side is on one line** when most of it is text: `Tax | $0.00`, `#1042 | Lena Ortiz | Paid | $20.00`, also in a table made of plain boxes.

The first version of this list cost three practice tasks of 80, each for a reason that could be read off: in "Chat | 1 Textbox | 2 Link" the box was taken for number 2 (a bar of controls is one to a line again, and typing into a link is refused with the names of the boxes there are); a greyed-out Save without a number was "clicked" by the number at the start of its line, which led away from the page; and a message was not sent because a colleague had already written much the same.

**Dates and sums.** A bill with "30 days" got a due date that was one day off. The model now writes `{{2026-12-21 + 30 days}}` or `{{3 * 14.50}}`, and the number is worked out in code before it is typed.

**A plan that was too long.** "Write a draft reply to everybody who mailed about wholesale" once left out one of eight people. The plan had been longer than one answer may be, was thrown away twice, and the third one forgot the first person; a note even said so, and nothing came of it. An answer that was cut off is now asked for again with more room, and when all parts are through, the person's words are held against them once more: what no part did becomes a new part.

**A list that is open already.** The model clicked a field, its list opened, then it chose an entry: nothing new appeared, so nothing was found, and the bill was saved without its account. The entry is now taken from the list that stands there.

**A look before something is saved.** "Take care of bill D5, check if we already have it first": the model searched for "D5", which is the name of the document, found nothing, and entered the bill a second time. A second call just before such a click was meant to catch that. Asked for a verdict, it let the click pass in 29 of 48 tries on three recorded cases, although its wording had done well on the first of them alone. Now it writes down what the thing is known by and what was searched for, and the two are compared in code: 48 of 48 held back. Of 138 clicks that had led to a right end it holds back 12; in seven of these the check for a duplicate that the handbook asks for had in fact not been made. The job then looks it up and clicks again.

**What is said not to be there** is held against the pages once more before it is told ("no such order", "shows no terms"): 6 of 272 last words were of that kind, so it costs next to nothing. With the page's own words in view the wrong answer above was held back 12 times out of 12, the right one never.

**A form filled in again is no circle.** Looking up whether a bill is there already empties the form. The look before the save asked for that search, then for one more by the vendor's name too, and the third filling-in was stopped as going in circles. A search by the bill's own number is enough now, and after a click was held back the count starts anew.

**What is said at the end.** One run could not save a listing (a "Log in" box took the click each time) and wanted to write to the seller instead. That click was held back, and it still said "so I messaged the seller". Last words are now checked against what was done whenever something was held back or did not happen on the way. A click that a box took is told as such, and no longer counts as going in circles. "Done" in the same answer as the step that changes something is not taken for a last word: the result is looked at first ("I put both names into column A", and one was missing). And what it made itself is not told as "already there".

**Pages whose main part scrolls by itself** (`--panes`), as in Gmail and Slack, and the product's own Windows eyes on them: five rounds of the forty practice tasks that evening, 40, 38, 40, 40 and 40 right, a typical one in 10 s. The same tasks twice over in Mirx's hidden Chrome, four at a time, with the last version: 80 of 80 in 5.3 min.

**The kept-back tasks** were scored nine times that evening, each time with two companies they had not been run on, while the loop and the eyes changed: 443 of 450 as scored, 50 of 50 with the last version. The seven: two right answers that the check refused, two that ran into the limit of 40 steps (it is 60 now), and three in the two rounds before the repairs above.

Three things about the measure itself were wrong and are put right: "9:00 AM" did not count as "9 AM"; "a Waxed Tote in Sand" did not count as "Waxed Tote Sand"; a form asked for the "legal company name" and wanted it without the "LLC" the person had mentioned (it now asks for the company's name).

## Run it

    python -m mirx.bench.run --set learn --workers 3 --env-file .env
    python -m mirx.bench.run --set held --seeds 101,102 --workers 3 --env-file .env
    python -m mirx.bench.run --set learn --eyes windows --workers 1 --env-file .env     the product's Windows eyes, on a desktop nobody sees
    python -m mirx.bench.sites --eyes windows --env-file .env                           real public sites, signed in nowhere
    python -m mirx.bench.native --env-file .env                                         File Explorer, Notepad, Calculator: the real mouse, in its own windows
    python -m mirx.bench.across --env-file .env                                         from one program to another: the real mouse, in its own windows
    python -m mirx.bench.eyes --eyes windows                                            does the model get to see what a page shows; no model, no window
    python -m mirx.bench.run --set big --seeds 1,2,3 --workers 4 --env-file .env        eight to ten items a job
    python -m mirx.bench.run --set learn --panes --env-file .env                        pages whose main part scrolls by itself
    python -m mirx.bench.run --tasks sheet-look,sheet-sum,sheet-table --drawn --env-file .env      the sheets drawn on a canvas, as Google's are

Only `native`, `across` and the one with `sites` need the screen or the internet; the others open no window and do not touch the mouse. `native` and `across` start only when nobody has touched the computer for a minute, stop when somebody does, and stay out of every folder but their own. Each stops when the battery is low; the web ones also when a file named `STOP` is in `runs/bench`.

## What it does not do yet

- The company is made up. Its apps are ordinary web apps with ordinary names on their buttons; real ones are messier.
- The kept-back tasks are the same 25 sentences each time, with other companies' data. They say something only while nobody reads their traces.
- Excel, Slack and Teams go through the same loop and the same list, and have not been measured (Excel and Slack are signed in to somebody's account). Programs built on a browser list what they show; reading one of that kind took 37 ms.
- Google Sheets and Google Docs draw their cells and text, so no list has them. Mirx reads them by copying (all of a public sheet in 0.6 s, rows and columns numbered, nothing left chosen, and the clipboard put back as it was). Writing into one has only been done in the made-up company's sheet.
- A window with no list at all (a game, a drawing) still needs the pointing model, and so does a chart that is only a picture.
- What the notes learned from past jobs bring on work that is new has not been measured.
