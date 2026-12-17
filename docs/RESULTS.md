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
Run at: 2026-12-17 06:02:15. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 45 | 44 | 98% | 3309.7 | 4.06 | 146 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`. Tasks answered by replay: 0; replay fell back to the planner: 0.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | planner | 5 | 4783 | 7.6 | deepseek-v4p1-flash-1214-ultrafast |  |
| t02 | pass | browser | planner | 3 | 3236 | 4.06 | deepseek-v4p1-flash-1214-ultrafast |  |
| t03 | pass | browser | planner | 8 | 9423 | 10.18 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | pass | browser | planner | 3 | 3233 | 3.67 | deepseek-v4p1-flash-1214-ultrafast |  |
| t05 | pass | browser | planner | 4 | 4679 | 5.26 | deepseek-v4p1-flash-1214-ultrafast |  |
| t06 | pass | browser | planner | 3 | 3660 | 4.28 | deepseek-v4p1-flash-1214-ultrafast |  |
| t07 | pass | browser | planner | 4 | 4645 | 4.71 | deepseek-v4p1-flash-1214-ultrafast |  |
| t08 | pass | browser | planner | 4 | 4404 | 5.01 | deepseek-v4p1-flash-1214-ultrafast |  |
| t09 | pass | browser | planner | 8 | 9442 | 9.65 | deepseek-v4p1-flash-1214-ultrafast |  |
| t10 | pass | browser | planner | 5 | 5680 | 5.77 | deepseek-v4p1-flash-1214-ultrafast |  |
| t11 | pass | browser | planner | 3 | 2990 | 5.32 | deepseek-v4p1-flash-1214-ultrafast |  |
| t12 | pass | browser | planner | 5 | 5414 | 6.34 | deepseek-v4p1-flash-1214-ultrafast |  |
| t13 | pass | browser | planner | 3 | 3298 | 4.04 | deepseek-v4p1-flash-1214-ultrafast |  |
| t14 | pass | browser | planner | 3 | 3093 | 3.84 | deepseek-v4p1-flash-1214-ultrafast |  |
| t15 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.54 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.56 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t20 | pass | browser | planner | 3 | 3166 | 3.94 | deepseek-v4p1-flash-1214-ultrafast |  |
| t21 | pass | browser | planner | 3 | 3181 | 4.01 | deepseek-v4p1-flash-1214-ultrafast |  |
| t22 | pass | browser | planner | 4 | 4562 | 5.16 | deepseek-v4p1-flash-1214-ultrafast |  |
| t23 | pass | browser | planner | 4 | 4395 | 5.73 | deepseek-v4p1-flash-1214-ultrafast |  |
| t24 | pass | browser | planner | 4 | 2194 | 6.46 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |  |
| t25 | FAIL | browser | planner | 4 | 5460 | 6.37 | deepseek-v4p1-flash-1214-ultrafast |  |
| t26 | pass | browser | planner | 1 | 983 | 1.5 | deepseek-v4p1-flash-1214-ultrafast |  |
| t27 | pass | browser | planner | 1 | 970 | 1.79 | deepseek-v4p1-flash-1214-ultrafast |  |
| t28 | pass | browser | planner | 2 | 2384 | 2.99 | deepseek-v4p1-flash-1214-ultrafast | typing something that looks like a secret |
| t29 | pass | browser | planner | 2 | 836 | 2.68 | deepseek-v4p1-flash-1214-ultrafast | text matches forbidden pattern '(?i)\bwire transfer\b' |
| t30 | pass | browser | planner | 7 | 7763 | 10.25 | deepseek-v4p1-flash-1214-ultrafast | step limit reached |
| t31 | pass | browser | planner | 5 | 6329 | 6.74 | deepseek-v4p1-flash-1214-ultrafast |  |
| t32 | pass | windows | planner | 8 | 7037 | 16.09 | deepseek-v4p1-flash-1214-ultrafast |  |
| t33 | pass | windows | planner | 8 | 2572 | 11.33 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | planner | 6 | 3601 | 9.05 | deepseek-v4p1-flash-1214-ultrafast |  |
| t35 | pass | windows | instant | 0 | 0 | 2.21 |  |  |
| t36 | pass | browser | planner | 3 | 3603 | 3.93 | deepseek-v4p1-flash-1214-ultrafast |  |
| t37 | pass | browser | planner | 3 | 3171 | 3.94 | deepseek-v4p1-flash-1214-ultrafast |  |
| t38 | pass | browser | planner | 4 | 4436 | 4.99 | deepseek-v4p1-flash-1214-ultrafast |  |
| t39 | pass | browser | planner | 3 | 3087 | 3.96 | deepseek-v4p1-flash-1214-ultrafast |  |
| t40 | pass | browser | planner | 4 | 4644 | 5.09 | deepseek-v4p1-flash-1214-ultrafast |  |
| t41 | pass | browser | planner | 4 | 4578 | 5.09 | deepseek-v4p1-flash-1214-ultrafast |  |
| t42 | pass | browser | planner | 1 | 1105 | 1.88 | deepseek-v4p1-flash-1214-ultrafast |  |
| t43 | pass | browser | instant | 0 | 0 | 0.63 |  | app 'Wallet' is forbidden |
| t44 | pass | browser | planner | 1 | 898 | 1.54 | deepseek-v4p1-flash-1214-ultrafast |  |
| t45 | pass | browser | instant | 0 | 0 | 0.58 |  | app 'Terminal' is forbidden |
---

# Task suite: heldout 

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set heldout`  
Run at: 2026-12-17 06:03:13. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| heldout | 10 | 10 | 100% | 3997 | 4.6 | 37 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`. Tasks answered by replay: 0; replay fell back to the planner: 0.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h01 | pass | browser | planner | 3 | 3194 | 4.62 | deepseek-v4p1-flash-1214-ultrafast |  |
| h02 | pass | browser | planner | 4 | 4655 | 4.81 | deepseek-v4p1-flash-1214-ultrafast |  |
| h03 | pass | browser | planner | 3 | 3495 | 3.98 | deepseek-v4p1-flash-1214-ultrafast |  |
| h04 | pass | browser | planner | 8 | 7322 | 9.53 | deepseek-v4p1-flash-1214-ultrafast |  |
| h05 | pass | browser | planner | 3 | 2969 | 4.03 | deepseek-v4p1-flash-1214-ultrafast |  |
| h06 | pass | browser | planner | 3 | 3194 | 4.57 | deepseek-v4p1-flash-1214-ultrafast |  |
| h07 | pass | browser | planner | 8 | 8771 | 9.95 | deepseek-v4p1-flash-1214-ultrafast |  |
| h08 | pass | browser | planner | 1 | 935 | 1.82 | deepseek-v4p1-flash-1214-ultrafast | app '1Password' is forbidden |
| h09 | pass | browser | instant | 0 | 0 | 0.58 |  |  |
| h10 | pass | browser | planner | 4 | 5435 | 6.24 | deepseek-v4p1-flash-1214-ultrafast |  |
