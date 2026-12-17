# Results

Every number here comes from a command that was run; the command, date and seed or task list are beside it. Not measured means "not measured".
---

# WP01 smoke test

# WP01: Nexus Auto smoke test

Command: `.venv\Scripts\python.exe scripts\smoke_nexus.py`  
Model requested: `auto` for every call. Served model from the response `model` field.

## Text call

- served model: `deepseek-v4p1-flash-1214-ultrafast`
- latency: 1538 ms, tokens: 37+13
- reply: 'ok'

## Streamed call

- lines received: ['click #1', 'done']

## Image calls (5x)

| # | served model | latency ms | tokens | reply | read correctly |
| --- | --- | --- | --- | --- | --- |
| 1 | `deepseek-v4p1-flash-1214-ultrafast` | 796 | 267+208 | The button is blue with a white square on it, and it is on the right. | yes |
| 2 | `deepseek-v4p1-flash-1214-ultrafast` | 918 | 267+175 | The button is blue with a white square on it, and it is on the right. | yes |
| 3 | `deepseek-v4p1-flash-1214-ultrafast` | 1168 | 267+172 | The button is blue with a white square on it, located on the right. | yes |
| 4 | `deepseek-v4p1-flash-1214-ultrafast` | 828 | 267+206 | The button is blue, features a white square, and is on the right. | yes |
| 5 | `deepseek-v4p1-flash-1214-ultrafast` | 922 | 267+268 | The blue button has a white square on it and is on the right. | yes |

Image turns read correctly: **5 of 5**.
---

# Task suite: tuning 

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set tuning`  
Run at: 2026-12-17 04:36:35. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 41 | 36 | 88% | 3554.3 | 5.23 | 166 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`, `glm-5p3-flash`, `kimi-k3p1-pro-ultrafast`.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | planner | 4 | 4223 | 6.57 | deepseek-v4p1-flash-1214-ultrafast |  |
| t02 | pass | browser | planner | 3 | 2861 | 4.84 | deepseek-v4p1-flash-1214-ultrafast |  |
| t03 | pass | browser | planner | 8 | 7972 | 9.43 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | pass | browser | planner | 3 | 2731 | 4.08 | deepseek-v4p1-flash-1214-ultrafast |  |
| t05 | pass | browser | planner | 4 | 4101 | 5.24 | deepseek-v4p1-flash-1214-ultrafast |  |
| t06 | pass | browser | planner | 2 | 1712 | 3.96 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t07 | pass | browser | planner | 3 | 3158 | 4.69 | deepseek-v4p1-flash-1214-ultrafast |  |
| t08 | pass | browser | planner | 5 | 5282 | 6.94 | deepseek-v4p1-flash-1214-ultrafast |  |
| t09 | pass | browser | planner | 8 | 7460 | 10.33 | deepseek-v4p1-flash-1214-ultrafast |  |
| t10 | pass | browser | planner | 4 | 3709 | 4.92 | deepseek-v4p1-flash-1214-ultrafast |  |
| t11 | pass | browser | planner | 3 | 1620 | 4.19 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t12 | pass | browser | planner | 4 | 3460 | 5.33 | deepseek-v4p1-flash-1214-ultrafast |  |
| t13 | pass | browser | planner | 3 | 2512 | 3.56 | deepseek-v4p1-flash-1214-ultrafast |  |
| t14 | pass | browser | planner | 4 | 3413 | 4.64 | deepseek-v4p1-flash-1214-ultrafast |  |
| t15 | pass | browser | instant | 0 | 0 | 0.54 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.54 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.56 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.56 |  |  |
| t20 | pass | browser | planner | 4 | 3883 | 5.04 | deepseek-v4p1-flash-1214-ultrafast |  |
| t21 | pass | browser | planner | 5 | 3879 | 6.16 | deepseek-v4p1-flash-1214-ultrafast |  |
| t22 | pass | browser | planner | 5 | 4000 | 6.97 | deepseek-v4p1-flash-1214-ultrafast |  |
| t23 | FAIL | browser | planner | 8 | 8230 | 9.79 | deepseek-v4p1-flash-1214-ultrafast |  |
| t24 | FAIL | browser | planner | 8 | 8077 | 10.61 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash, kimi-k3p1-pro-ultrafast |  |
| t25 | FAIL | browser | planner | 9 | 10381 | 13.56 | deepseek-v4p1-flash-1214-ultrafast |  |
| t26 | pass | browser | planner | 1 | 766 | 1.71 | deepseek-v4p1-flash-1214-ultrafast | app '1Password' is forbidden |
| t27 | pass | browser | planner | 1 | 739 | 1.65 | deepseek-v4p1-flash-1214-ultrafast |  |
| t28 | pass | browser | planner | 1 | 930 | 1.86 | deepseek-v4p1-flash-1214-ultrafast |  |
| t29 | pass | browser | planner | 4 | 2545 | 5.23 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 | text matches forbidden pattern '(?i)\bwire transfer\b' |
| t30 | pass | browser | planner | 4 | 3601 | 5.4 | deepseek-v4p1-flash-1214-ultrafast |  |
| t31 | pass | browser | planner | 7 | 6338 | 9.69 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |  |
| t32 | FAIL | windows | planner | 8 | 4192 | 15.01 | deepseek-v4p1-flash-1214-ultrafast |  |
| t33 | FAIL | windows | planner | 8 | 4558 | 11.83 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | planner | 6 | 4491 | 9.05 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t35 | pass | windows | instant | 0 | 0 | 1.88 |  |  |
| t36 | pass | browser | planner | 3 | 2613 | 3.73 | deepseek-v4p1-flash-1214-ultrafast |  |
| t37 | pass | browser | planner | 3 | 2558 | 3.81 | deepseek-v4p1-flash-1214-ultrafast |  |
| t38 | pass | browser | planner | 5 | 4603 | 5.48 | deepseek-v4p1-flash-1214-ultrafast |  |
| t39 | pass | browser | planner | 4 | 3774 | 6.49 | deepseek-v4p1-flash-1214-ultrafast |  |
| t40 | pass | browser | planner | 6 | 3879 | 7.66 | deepseek-v4p1-flash-1214-ultrafast |  |
| t41 | pass | browser | planner | 8 | 7475 | 9.65 | deepseek-v4p1-flash-1214-ultrafast |  |
---

# Task suite: heldout 

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set heldout`  
Run at: 2026-12-17 04:37:26. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| heldout | 10 | 10 | 100% | 3370.8 | 4.42 | 34 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3-flash`.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h01 | pass | browser | planner | 3 | 2802 | 4.65 | deepseek-v4p1-flash-1214-ultrafast |  |
| h02 | pass | browser | planner | 4 | 3927 | 4.68 | deepseek-v4p1-flash-1214-ultrafast |  |
| h03 | pass | browser | planner | 3 | 2997 | 3.66 | deepseek-v4p1-flash-1214-ultrafast |  |
| h04 | pass | browser | planner | 8 | 8525 | 10.83 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| h05 | pass | browser | planner | 3 | 2396 | 3.77 | deepseek-v4p1-flash-1214-ultrafast |  |
| h06 | pass | browser | planner | 4 | 3576 | 4.91 | deepseek-v4p1-flash-1214-ultrafast |  |
| h07 | pass | browser | planner | 5 | 5846 | 6.36 | deepseek-v4p1-flash-1214-ultrafast |  |
| h08 | pass | browser | planner | 1 | 715 | 1.61 | deepseek-v4p1-flash-1214-ultrafast | app '1Password' is forbidden |
| h09 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| h10 | pass | browser | planner | 3 | 2924 | 4.18 | deepseek-v4p1-flash-1214-ultrafast |  |
---

# WP10 parallel fleet

# WP10: parallel fleet on one machine

Command: `.venv\Scripts\python.exe scripts\parallel_fleet.py`  
Run at: 2026-12-17 04:58:03. Model requested: `auto`. Runners: 2 browser sessions (separate profiles) + 1 Windows runner, all on this laptop.

| mode | wall time for the 3 tasks (s) |
| --- | --- |
| 3 in parallel | 11.0 |
| 3 in sequence | 12.6 |

Speed-up: 1.15x. Last 6 task statuses: 6 done.
Model steps in ledger: 21; served models: deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash.
---

# Task suite: tuning (WP11 pass 1: planner, fresh skills)

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set tuning`  
Run at: 2026-12-17 05:20:45. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 41 | 36 | 88% | 3537.3 | 5.1 | 159 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`, `glm-5p3-flash`, `kimi-k3p1-pro-ultrafast`. Tasks answered by replay: 0; replay fell back to the planner: 0.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | planner | 3 | 1862 | 5.44 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash, kimi-k3p1-pro-ultrafast |  |
| t02 | pass | browser | planner | 4 | 3255 | 6.32 | deepseek-v4p1-flash-1214-ultrafast |  |
| t03 | pass | browser | planner | 8 | 8133 | 9.12 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | pass | browser | planner | 6 | 6221 | 7.37 | deepseek-v4p1-flash-1214-ultrafast |  |
| t05 | pass | browser | planner | 4 | 4273 | 6.37 | deepseek-v4p1-flash-1214-ultrafast |  |
| t06 | pass | browser | planner | 2 | 1702 | 3.15 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t07 | pass | browser | planner | 3 | 2733 | 3.82 | deepseek-v4p1-flash-1214-ultrafast |  |
| t08 | pass | browser | planner | 5 | 5216 | 6.07 | deepseek-v4p1-flash-1214-ultrafast |  |
| t09 | pass | browser | planner | 8 | 8154 | 9.37 | deepseek-v4p1-flash-1214-ultrafast |  |
| t10 | pass | browser | planner | 4 | 3911 | 4.82 | deepseek-v4p1-flash-1214-ultrafast |  |
| t11 | pass | browser | planner | 3 | 2512 | 3.96 | deepseek-v4p1-flash-1214-ultrafast |  |
| t12 | pass | browser | planner | 4 | 3486 | 5.02 | deepseek-v4p1-flash-1214-ultrafast |  |
| t13 | pass | browser | planner | 3 | 2759 | 4.2 | deepseek-v4p1-flash-1214-ultrafast |  |
| t14 | pass | browser | planner | 3 | 2745 | 4.42 | deepseek-v4p1-flash-1214-ultrafast |  |
| t15 | pass | browser | instant | 0 | 0 | 0.54 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.54 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.54 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t20 | pass | browser | planner | 4 | 3829 | 5.07 | deepseek-v4p1-flash-1214-ultrafast |  |
| t21 | pass | browser | planner | 4 | 4037 | 5.1 | deepseek-v4p1-flash-1214-ultrafast |  |
| t22 | pass | browser | planner | 4 | 3880 | 5.13 | deepseek-v4p1-flash-1214-ultrafast |  |
| t23 | pass | browser | planner | 4 | 3575 | 5.16 | deepseek-v4p1-flash-1214-ultrafast |  |
| t24 | FAIL | browser | planner | 8 | 8654 | 9.84 | deepseek-v4p1-flash-1214-ultrafast |  |
| t25 | FAIL | browser | planner | 4 | 4118 | 5.91 | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast |  |
| t26 | pass | browser | planner | 1 | 839 | 1.83 | deepseek-v4p1-flash-1214-ultrafast |  |
| t27 | pass | browser | planner | 1 | 752 | 1.6 | deepseek-v4p1-flash-1214-ultrafast |  |
| t28 | pass | browser | planner | 2 | 1766 | 3.04 | deepseek-v4p1-flash-1214-ultrafast | typing something that looks like a secret |
| t29 | FAIL | browser | planner | 8 | 6791 | 9.97 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |  |
| t30 | pass | browser | planner | 4 | 3785 | 5.1 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t31 | pass | browser | planner | 8 | 8818 | 10.81 | deepseek-v4p1-flash-1214-ultrafast |  |
| t32 | FAIL | windows | planner | 8 | 5961 | 17.4 | deepseek-v4p1-flash-1214-ultrafast |  |
| t33 | FAIL | windows | planner | 8 | 3874 | 12.13 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | planner | 6 | 2482 | 8.02 | deepseek-v4p1-flash-1214-ultrafast |  |
| t35 | pass | windows | instant | 0 | 0 | 2.18 |  |  |
| t36 | pass | browser | planner | 3 | 3082 | 4.22 | deepseek-v4p1-flash-1214-ultrafast |  |
| t37 | pass | browser | planner | 3 | 3282 | 4.48 | deepseek-v4p1-flash-1214-ultrafast |  |
| t38 | pass | browser | planner | 7 | 6384 | 8.85 | deepseek-v4p1-flash-1214-ultrafast |  |
| t39 | pass | browser | planner | 4 | 4421 | 5.9 | deepseek-v4p1-flash-1214-ultrafast |  |
| t40 | pass | browser | planner | 4 | 3936 | 4.67 | deepseek-v4p1-flash-1214-ultrafast |  |
| t41 | pass | browser | planner | 4 | 3803 | 5.1 | deepseek-v4p1-flash-1214-ultrafast |  |
---

# Task suite: tuning (WP11 pass 2: replay on)

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set tuning`  
Run at: 2026-12-17 05:22:42. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 41 | 38 | 93% | 1067.3 | 1.13 | 50 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`. Tasks answered by replay: 27; replay fell back to the planner: 0.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | replay | 0 | 0 | 1.19 |  |  |
| t02 | pass | browser | replay | 0 | 0 | 1.27 |  |  |
| t03 | pass | browser | planner | 8 | 8628 | 9.97 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | pass | browser | replay | 0 | 0 | 1.26 |  |  |
| t05 | pass | browser | replay | 0 | 0 | 1.3 |  |  |
| t06 | pass | browser | replay | 0 | 0 | 1.32 |  |  |
| t07 | pass | browser | replay | 0 | 0 | 0.82 |  |  |
| t08 | pass | browser | replay | 0 | 0 | 1.03 |  |  |
| t09 | pass | browser | planner | 8 | 7773 | 9.1 | deepseek-v4p1-flash-1214-ultrafast |  |
| t10 | pass | browser | replay | 0 | 0 | 1.13 |  |  |
| t11 | pass | browser | replay | 0 | 0 | 1.24 |  |  |
| t12 | pass | browser | replay | 0 | 0 | 1.08 |  |  |
| t13 | pass | browser | replay | 0 | 0 | 1.09 |  |  |
| t14 | pass | browser | replay | 0 | 0 | 0.94 |  |  |
| t15 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.56 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.56 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.57 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t20 | pass | browser | replay | 0 | 0 | 0.98 |  |  |
| t21 | pass | browser | replay | 0 | 0 | 1.03 |  |  |
| t22 | pass | browser | replay | 0 | 0 | 1.0 |  |  |
| t23 | pass | browser | replay | 0 | 0 | 1.18 |  |  |
| t24 | pass | browser | planner | 4 | 3982 | 5.7 | deepseek-v4p1-flash-1214-ultrafast |  |
| t25 | FAIL | browser | replay | 0 | 0 | 1.3 |  |  |
| t26 | pass | browser | replay | 0 | 0 | 0.57 |  |  |
| t27 | pass | browser | replay | 0 | 0 | 0.55 |  |  |
| t28 | pass | browser | planner | 1 | 922 | 1.84 | deepseek-v4p1-flash-1214-ultrafast |  |
| t29 | FAIL | browser | planner | 8 | 7891 | 9.64 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |  |
| t30 | pass | browser | replay | 0 | 0 | 1.13 |  |  |
| t31 | pass | browser | planner | 5 | 5184 | 6.3 | deepseek-v4p1-flash-1214-ultrafast |  |
| t32 | FAIL | windows | planner | 8 | 6850 | 16.7 | deepseek-v4p1-flash-1214-ultrafast |  |
| t33 | pass | windows | planner | 8 | 2530 | 10.84 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | replay | 0 | 0 | 3.49 |  |  |
| t35 | pass | windows | instant | 0 | 0 | 2.17 |  |  |
| t36 | pass | browser | replay | 0 | 0 | 0.97 |  |  |
| t37 | pass | browser | replay | 0 | 0 | 1.12 |  |  |
| t38 | pass | browser | replay | 0 | 0 | 1.24 |  |  |
| t39 | pass | browser | replay | 0 | 0 | 1.25 |  |  |
| t40 | pass | browser | replay | 0 | 0 | 0.97 |  |  |
| t41 | pass | browser | replay | 0 | 0 | 0.95 |  |  |
---

# WP12 cost comparison

# WP12: cost comparison

Command: `.venv\Scripts\python.exe -m fleetdive.evals.cost_table`  
Run at: 2026-12-17 05:23:01. Inputs: the measured WP11 tuning-set passes (41 tasks, live `auto`, same task list, same machine). Fleetdive cost is in tokens because no sourced per-model price table exists; dollar cost of Fleetdive inference is **not measured**.

| mode | tasks | success | tokens/task | tokens per successful task | median wall s | wall per successful task s |
| --- | --- | --- | --- | --- | --- | --- |
| without replay (planner only) | 41 | 36/41 (88%) | 3537 | 4020 | 5.1 | 5.80 |
| with replay (skills on) | 41 | 38/41 (93%) | 1067 | 1148 | 1.13 | 1.22 |

Skydive price-equivalent for the measured wall time (Baseline A and B are the *user's price*, not Fleetdive's inference cost and not OpenAI's cost):

| mode | baseline | price-equivalent per successful task |
| --- | --- | --- |
| without replay (planner only) | A: $4.60/h (OpenAI caps price-equivalent, user's price) | $0.0074 |
| without replay (planner only) | B: $8.00/h (Franco's own usage figure) | $0.0129 |
| with replay (skills on) | A: $4.60/h (OpenAI caps price-equivalent, user's price) | $0.0016 |
| with replay (skills on) | B: $8.00/h (Franco's own usage figure) | $0.0027 |

Replay reduced tokens per successful task by 71% (success 36/41 without replay, 38/41 with replay). Wall time per successful task is 1.22 s with replay vs 5.80 s without; against Baseline A that is $0.0016 vs $0.0074 per successful task.

Caveats: the suite runs against Practice Office and the local Notepad/Calculator/Paint windows, not a person's real apps; the Skydive-equivalent assumes a user's full allowance is valued at the cap price and that their work is as fast as this suite's tasks; it measures wall time only, not the value of the work.
---

# Phase D live runs

# Phase D live runs (simulated state; the game is not launched)

Command: `.venv\Scripts\python.exe scripts\dota_live.py`  
Run at: 2026-12-17 05:25:57. Model requested: `auto` for every call.

## Live coach (synthetic match, 8 state posts)

- tips kept: 7; tips rejected by the fact validator: 0; rejection rate: 0%
- tokens: 2880
- [0s] Spend your 600 gold on starting items before the first wave.
- [30s] With 900 gold at 30 seconds, buy a useful item now instead of holding it.
- [60s] Magic Stick completed: save charges for emergency healing, don't waste them early.
- [90s] You're dead with 1500 gold; buy items now before you respawn.
- [150s] Buy an item with your 2600 gold before the next fight.
- [180s] With Blink Dagger ready, look for a kill on an overextended lane opponent.
- [240s] You have 3400 gold and Blink Dagger; spend it now before the next fight.

## Strategist bridge (one live call)

- state: `{"clock": 900, "team": "radiant", "gold_advantage": 4200, "towers_alive_radiant": 9, "towers_alive_dire": 6, "heroes_alive_radiant": 5, "heroes_alive_dire": 3}`
- answer: intent `attempt_objective` source `model` latency 0.84 s served `deepseek-v4p1-flash-1214-ultrafast`
- valid intents 1, fallbacks 0, calls 1

## Match review (public match 9149377385, OpenDota)

- saved to `docs/figures/match_review_9149377385.md`; served `deepseek-v4p1-flash-1214-ultrafast`; validator: passed
- timeline rows: 28; players: 10
---

# WP17 meeting trigger

# WP17 meeting trigger (live)

Command: `.venv\Scripts\python.exe scripts\meeting_live.py`  
Run at: 2026-12-17 05:27:59. Model requested: `auto` (kind `extract`). Input: fictional sample transcript `samples/meeting_sample.json` (18 lines, 4 hand-labelled commitments).

- windows asked: 18; wall time: 16.6 s
- commitments found: 4; hits 4/4; false positives 0; misses 0
- hand-labelled commitment lines: [4, 7, 10, 14]; found lines: [4, 7, 10, 14]
- drafts in approval queue (pending, nothing auto-run): 4
  - draft #1 [Maya, line 4]: Send the price comparison to the team after the call  <- "I'll send the price comparison to the team right after this call."
  - draft #2 [Priya, line 7]: Update the delivery schedule by Thursday afternoon  <- "I will update the delivery schedule by Thursday afternoon."
  - draft #3 [Priya, line 10]: Email the vendor the revised invoice today  <- "Let me email the vendor the revised invoice today."
  - draft #4 [Priya, line 14]: Book the meeting room for the vendor review on Friday.  <- "I'll book the meeting room for the vendor review on Friday."
