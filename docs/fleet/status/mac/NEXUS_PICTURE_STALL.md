# Nexus picture calls stall (Mac session, Saturday 19 December 2026, Eastern time)

Facts only, from the ledgers in `runs/phone_watch_probe*.jsonl` and `runs/iphone_first_contact.jsonl` on the Mac mini (user `x2yx`). No keys or request ids are recorded by the ledger.

## When

- **Working until 21:44 EST.** Picture locate calls through `auto` answered in 1.5-3.8 s (e.g. 21:41: `locate`, 3.2 s, 273 completion tokens, served by `deepseek-v4p1-flash-1214-ultrafast`).
- **From 21:44 EST the picture calls began to hang** until their deadline: `served_model: "auto"`, `prompt_tokens: 0`, `completion_tokens: 0`, `note: "deadline_missed"`.
- **Intermittent since.** 22:00: one full-picture locate answered in 14.0 s (deepseek, 324 tokens). 22:00-22:05: mostly hangs. 22:11: 6 identical parallel locate calls, 2 answered in 2.8-2.9 s, 4 hung to the 20 s deadline; the next 12 raced calls all hung. 22:13-22:25: picture calls hung. 22:27-22:33: the phone lane switched to local OCR (Apple Vision) and needed no picture call.

## What `auto` serves

- When a picture call answers: `deepseek-v4p1-flash-1214-ultrafast`.
- When it hangs: the ledger row shows `served_model: "auto"` with 0 tokens (no response at all before the client timeout).
- Text-only calls through `auto` keep answering throughout in 1.0-3.1 s; they were served by `deepseek-v4p1-flash-1214-ultrafast` at 21:49 and by `glm-5p3` at 22:02-22:03.
- Some short text or picture calls served by `deepseek-v4p1-flash-1214-ultrafast` returned in ~1 s with empty content and the full token budget used (e.g. 5 completion tokens, text ""), so reasoning tokens appear to count against `max_tokens`.

## What was tried (probe ledger totals: 74 rows, 22 answered, 52 deadline_missed)

| Request | Result |
| --- | --- |
| Full phone picture 425x936 PNG (~211 KB), streamed locate, 8-25 s deadline | hung (many) or 14.0 s once |
| Same, half size (~54 KB) | 1.5 s once, then hung |
| Same, 160 / 240 / 320 px wide PNG (35 / 71 / 118 KB), non-streamed | all hung at 10 s |
| 64x64 PNG | 1.1 s, empty text |
| Plain short prompt instead of the locate system prompt | 2.7 s JSON once, then empty text, then hung |
| Non-streamed call, max_tokens 900, reasoning_effort low, 3 parallel | 1 of 3 answered in 9.4 s; 2 hung at 25 s |
| Streamed locate, 4-6 parallel racers, 12-25 s deadline | 2 of 6 answered in 2.8-3.3 s; 12 later raced calls all hung |
| Text-only call, same client | 1.0-3.1 s every time |

## Notes

- The client is the OpenAI SDK against `NEXUS_BASE_URL` with `model: "auto"`; timeouts are set per call with `with_options(timeout=deadline_s, max_retries=0)`.
- The ledger does not record an HTTP request id; the rows carry timestamp, kind, model, tokens, latency and note.
