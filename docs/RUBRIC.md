# Rubric

Score the project against this every fifth hardening cycle and write the result in `PROGRESS.md`. Be a harsh judge: a score is evidence-based or it is zero.

## What the organisers have said

- Official rules page: "Final criteria and weights are pending." Also: "Token count, spend, and estimated savings earn no judging points."
- The Indie track weights shown at the time: user value 40%, technical execution 30%, presentation and demo 25%, documentation 5%.
- A host said on stream that judges will not read very long generated descriptions. Keep every description short.
- Required: public repository, a demo video with a human speaker running the project on a real input and showing Nexus use, a Nexus dashboard screenshot, disclosure of prior work and AI assistance.

Use the 40/30/25/5 weights until the organisers publish others.

## User value (40)

| Points | Evidence |
| --- | --- |
| 0 to 10 | A real person's problem is stated in one sentence, with Franco's own data point (two hours of Skydive used about 70% of a weekly allowance) |
| 0 to 10 | Tasks in the demo are things people really do and dislike doing; nothing is a toy |
| 0 to 10 | It works end to end on those tasks, with the success rate stated |
| 0 to 10 | Something only this project does: several machines from one phone, never-do rules, zero-cost replay, cost per finished task |

## Technical execution (30)

| Points | Evidence |
| --- | --- |
| 0 to 8 | Nexus Auto does meaningful work: every model decision goes through the router, and the ledger shows served model per step |
| 0 to 8 | Measured results with commands: tuning and held-out success, tokens, time, cost per successful task |
| 0 to 7 | Safety that holds: never-do rules in code, approvals, prompt-injection tasks passing, sandbox allow-lists |
| 0 to 7 | Code a judge can read: small modules, tests passing, one command to run |

## Presentation and demo (25)

| Points | Evidence |
| --- | --- |
| 0 to 10 | The first 20 seconds show the problem and the product working |
| 0 to 8 | The cockpit looks like a product, on a phone, with the cost meter visible |
| 0 to 7 | A moment people remember: several screens working at once from one phone |

## Documentation (5)

| Points | Evidence |
| --- | --- |
| 0 to 3 | README: what it is, three commands, results, limits |
| 0 to 2 | Third-party credits and AI-assistance disclosure |

## How other entries looked (from Franco's recordings of the demo sessions)

- Polished interfaces are the baseline: designed landing pages and dashboards.
- Most entries use Nexus to write their code; few run Nexus inside the product. Running it inside the product, with a ledger, is an advantage.
- None showed measured results against a baseline. Measured numbers are an advantage.
- Screen shares failed live three times; the hosts played pre-recorded videos instead.
- Hosts responded to: a working live demo, a personal reason, the cockpit cost/ledger view on screen, naming the served model, concrete speed numbers.

## Self-score format

```
LOOPnn rubric: user value a/40, technical b/30, demo c/25, docs d/5, total t/100
weakest: <area> because <evidence>
next cycle: <what will be done about it>
```
