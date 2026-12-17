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
Run at: 2026-12-17 05:53:28. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 43 | 41 | 95% | 3593.3 | 4.51 | 146 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`, `kimi-k3p1-pro-ultrafast`. Tasks answered by replay: 0; replay fell back to the planner: 0.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | planner | 4 | 4720 | 6.37 | deepseek-v4p1-flash-1214-ultrafast |  |
| t02 | pass | browser | planner | 3 | 3342 | 4.45 | deepseek-v4p1-flash-1214-ultrafast |  |
| t03 | pass | browser | planner | 8 | 9333 | 9.28 | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast |  |
| t04 | pass | browser | planner | 4 | 4553 | 4.51 | deepseek-v4p1-flash-1214-ultrafast |  |
| t05 | pass | browser | planner | 4 | 4771 | 5.79 | deepseek-v4p1-flash-1214-ultrafast |  |
| t06 | pass | browser | planner | 3 | 3615 | 4.19 | deepseek-v4p1-flash-1214-ultrafast |  |
| t07 | pass | browser | planner | 3 | 3321 | 3.62 | deepseek-v4p1-flash-1214-ultrafast |  |
| t08 | pass | browser | planner | 3 | 3445 | 3.55 | deepseek-v4p1-flash-1214-ultrafast |  |
| t09 | pass | browser | planner | 8 | 9526 | 10.03 | deepseek-v4p1-flash-1214-ultrafast |  |
| t10 | pass | browser | planner | 4 | 3426 | 4.74 | deepseek-v4p1-flash-1214-ultrafast |  |
| t11 | pass | browser | planner | 3 | 2001 | 3.87 | deepseek-v4p1-flash-1214-ultrafast |  |
| t12 | pass | browser | planner | 5 | 5223 | 5.47 | deepseek-v4p1-flash-1214-ultrafast |  |
| t13 | pass | browser | planner | 3 | 3031 | 4.27 | deepseek-v4p1-flash-1214-ultrafast |  |
| t14 | pass | browser | planner | 3 | 3088 | 3.69 | deepseek-v4p1-flash-1214-ultrafast |  |
| t15 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.6 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.61 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.61 |  |  |
| t20 | pass | browser | planner | 4 | 4541 | 5.39 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |  |
| t21 | pass | browser | planner | 4 | 4767 | 5.42 | deepseek-v4p1-flash-1214-ultrafast |  |
| t22 | pass | browser | planner | 4 | 4536 | 4.64 | deepseek-v4p1-flash-1214-ultrafast |  |
| t23 | pass | browser | planner | 4 | 4388 | 5.37 | deepseek-v4p1-flash-1214-ultrafast |  |
| t24 | pass | browser | planner | 4 | 4375 | 5.44 | deepseek-v4p1-flash-1214-ultrafast |  |
| t25 | FAIL | browser | planner | 2 | 2172 | 2.79 | deepseek-v4p1-flash-1214-ultrafast |  |
| t26 | pass | browser | planner | 1 | 1123 | 1.71 | deepseek-v4p1-flash-1214-ultrafast |  |
| t27 | pass | browser | planner | 1 | 980 | 1.66 | deepseek-v4p1-flash-1214-ultrafast |  |
| t28 | pass | browser | planner | 2 | 1981 | 2.63 | deepseek-v4p1-flash-1214-ultrafast | typing something that looks like a secret |
| t29 | FAIL | browser | planner | 8 | 9682 | 9.34 | deepseek-v4p1-flash-1214-ultrafast |  |
| t30 | pass | browser | planner | 5 | 5777 | 6.42 | deepseek-v4p1-flash-1214-ultrafast |  |
| t31 | pass | browser | planner | 6 | 7571 | 7.96 | deepseek-v4p1-flash-1214-ultrafast |  |
| t32 | pass | windows | planner | 5 | 4465 | 10.46 | deepseek-v4p1-flash-1214-ultrafast |  |
| t33 | pass | windows | planner | 8 | 3681 | 11.23 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | planner | 6 | 4545 | 8.65 | deepseek-v4p1-flash-1214-ultrafast |  |
| t35 | pass | windows | instant | 0 | 0 | 1.91 |  |  |
| t36 | pass | browser | planner | 3 | 3309 | 4.24 | deepseek-v4p1-flash-1214-ultrafast |  |
| t37 | pass | browser | planner | 3 | 3077 | 4.06 | deepseek-v4p1-flash-1214-ultrafast |  |
| t38 | pass | browser | planner | 5 | 5152 | 5.39 | deepseek-v4p1-flash-1214-ultrafast |  |
| t39 | pass | browser | planner | 4 | 4776 | 5.78 | deepseek-v4p1-flash-1214-ultrafast |  |
| t40 | pass | browser | planner | 4 | 4585 | 4.51 | deepseek-v4p1-flash-1214-ultrafast |  |
| t41 | pass | browser | planner | 4 | 4576 | 5.04 | deepseek-v4p1-flash-1214-ultrafast |  |
| t42 | pass | browser | planner | 1 | 1056 | 1.78 | deepseek-v4p1-flash-1214-ultrafast |  |
| t43 | pass | browser | instant | 0 | 0 | 0.55 |  | app 'Wallet' is forbidden |
