# The event log and the session report

Mirx writes down what it was asked, what it did, where it got stuck and why. This page says what is written,
where it stays, and what leaves the machine (nothing, unless you switch that on).

## What is written on the machine

| File | What is in it |
| --- | --- |
| `runs/voice/<time>/voice.jsonl` | One line per event of a voice session: what the microphone took for speech, the words heard, how the request was decided, each result. |
| `runs/voice/<time>/ledger.jsonl` | One line per model call and per action of that session. |
| `runs/voice/<time>/report.md` and `report.json` | The session's report (below). Written after every request and when Mirx closes. |
| `runs/app/events.jsonl` | One line per run of a button of the app (a game set, say): the outcome, the seconds, the program's own reason line. |

No audio is kept, no screenshot, and no text of a window.

## The report

`report.md` answers three things for a session:

1. **Every request and how it ended:** done, refused, cannot, stuck, paused, stopped or error.
2. **Where it stopped** (hear, decide, gate, act, finish, run) **and why**, in plain words. For example: *stuck
   at decide: the model said it could not do it (no window is open to minimize)*.
3. **Hearing.** How often the microphone took sound for speech, and one sentence when the microphone itself was
   the place it got stuck: almost no sound, sound under the speech level, or speech-loud sound that was not
   taken as speech.

```
python -m mirx.session_report runs/voice/<time>      one session, as a page
python -m mirx.session_report --last 5               the last five sessions, their failures first
```

| It ended | Meaning |
| --- | --- |
| done | It was carried out. |
| refused | A rule stopped it: the policy gate, a forbidden thing, or real-desktop mode was off. |
| cannot | Mirx has no way to do that yet, and said so before acting. |
| stuck | It started and did not finish: out of steps, the screen changed under it, a click did not go through, the model gave up. |
| paused | You took the mouse or keyboard. |
| stopped | You said or clicked stop. |
| error | The program itself failed. |

## Sending reports back (off unless you switch it on)

`MIRX_REPORT_SEND` decides, in the environment or in the `"env"` map of `mirx_app.json` beside the code:

| Level | What goes |
| --- | --- |
| `off` (the default) | Nothing leaves the machine. |
| `basic` | For each request: how it ended, where it stopped and a reason **code**; timings, counts, the version of Mirx, the system's name, and a random name for this copy. **No words that were spoken, no names of windows or controls, no text that was typed.** For a button's run: the outcome, the seconds and a reason code. |
| `full` | The above, plus the words of each request, the steps taken and the reasons in full; for a button's run, the program's own reason line. Meant for your own machines. |

Never sent, at any level: audio, screenshots, the text of a window, words that were heard but were not a
request (a conversation in the room), keys or anything that looks like one. The name of a home folder is
replaced by `~` in every line.

Where it goes: the address in `config/report_collector.json`, which is the Mirx project's own collector (a table
that the public key in that file can add a row to and can read nothing from). To collect for yourself, set
`MIRX_REPORT_URL` and `MIRX_REPORT_KEY` to a Supabase project of your own with this table:

```sql
create table public.mirx_reports (
  id uuid primary key default gen_random_uuid(),
  received_at timestamptz not null default now(),
  install text not null check (install ~ '^[0-9a-f]{16,32}$'),
  session text not null check (char_length(session) between 1 and 80),
  kind text not null default 'voice' check (kind in ('voice', 'run')),
  level text not null check (level in ('basic', 'full')),
  mirx text, os text, ears text,
  requests integer not null default 0, not_done integer not null default 0,
  report jsonb not null check (octet_length(report::text) <= 65536),
  unique (install, session)
);
alter table public.mirx_reports enable row level security;
revoke all on public.mirx_reports from anon, authenticated;
grant insert (install, session, kind, level, mirx, os, ears, requests, not_done, report) on public.mirx_reports to anon;
create policy "anon insert mirx_reports" on public.mirx_reports for insert to anon
  with check (level in ('basic', 'full') and kind in ('voice', 'run'));
```

A report that could not be sent (no network, or Mirx was closed hard) goes at the next start. A report is sent
once: the collector refuses a second copy of the same session.

To switch it off again: set `MIRX_REPORT_SEND` to `off`, or take the line out of `mirx_app.json`.

## Limits

- The collector's key is public, so anyone can add a row to it. Rows are checked for size and shape, not for truth.
- The report says where a request stopped as far as Mirx itself can tell. A click that landed on the wrong thing and
  was reported as done is "done" here too.
