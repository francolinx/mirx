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
