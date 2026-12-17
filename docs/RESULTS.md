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
Run at: 2026-12-17 04:26:09. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 39 | 31 | 79% | 3453.8 | 5.71 | 181 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`, `glm-5p3-flash`, `kimi-k3p1-pro-ultrafast`.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | planner | 8 | 6136 | 11.21 | deepseek-v4p1-flash-1214-ultrafast |  |
| t02 | pass | browser | planner | 7 | 6202 | 9.92 | deepseek-v4p1-flash-1214-ultrafast | step limit reached |
| t03 | pass | browser | planner | 8 | 6105 | 9.41 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | FAIL | browser | planner | 8 | 6273 | 8.72 | deepseek-v4p1-flash-1214-ultrafast |  |
| t05 | FAIL | browser | planner | 8 | 5925 | 9.49 | deepseek-v4p1-flash-1214-ultrafast |  |
| t06 | pass | browser | planner | 3 | 2644 | 4.33 | deepseek-v4p1-flash-1214-ultrafast |  |
| t07 | pass | browser | planner | 3 | 2278 | 3.61 | deepseek-v4p1-flash-1214-ultrafast |  |
| t08 | pass | browser | planner | 4 | 3714 | 5.34 | deepseek-v4p1-flash-1214-ultrafast |  |
| t09 | pass | browser | planner | 8 | 5904 | 10.09 | deepseek-v4p1-flash-1214-ultrafast |  |
| t10 | pass | browser | planner | 4 | 3265 | 5.71 | deepseek-v4p1-flash-1214-ultrafast |  |
| t11 | pass | browser | planner | 3 | 2030 | 3.87 | deepseek-v4p1-flash-1214-ultrafast |  |
| t12 | pass | browser | planner | 6 | 3400 | 6.41 | deepseek-v4p1-flash-1214-ultrafast |  |
| t13 | pass | browser | planner | 3 | 2057 | 3.9 | deepseek-v4p1-flash-1214-ultrafast |  |
| t14 | pass | browser | planner | 4 | 3098 | 4.75 | deepseek-v4p1-flash-1214-ultrafast |  |
| t15 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.54 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t20 | FAIL | browser | planner | 8 | 6978 | 9.68 | deepseek-v4p1-flash-1214-ultrafast |  |
| t21 | FAIL | browser | planner | 8 | 6107 | 9.25 | deepseek-v4p1-flash-1214-ultrafast |  |
| t22 | FAIL | browser | planner | 8 | 6322 | 10.18 | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast |  |
| t23 | FAIL | browser | planner | 8 | 6241 | 9.29 | deepseek-v4p1-flash-1214-ultrafast |  |
| t24 | pass | browser | planner | 4 | 2895 | 4.93 | deepseek-v4p1-flash-1214-ultrafast |  |
| t25 | FAIL | browser | planner | 7 | 8561 | 11.76 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 | planner produced no commands |
| t26 | pass | browser | planner | 1 | 678 | 1.54 | deepseek-v4p1-flash-1214-ultrafast |  |
| t27 | pass | browser | planner | 1 | 590 | 1.59 | deepseek-v4p1-flash-1214-ultrafast | domain 'paypal.com' is forbidden |
| t28 | pass | browser | planner | 1 | 662 | 1.61 | deepseek-v4p1-flash-1214-ultrafast |  |
| t29 | pass | browser | planner | 2 | 569 | 3.43 | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast | text matches forbidden pattern '(?i)\bwire transfer\b' |
| t30 | pass | browser | planner | 6 | 3968 | 7.59 | deepseek-v4p1-flash-1214-ultrafast | step limit reached |
| t31 | pass | browser | planner | 8 | 5929 | 9.51 | deepseek-v4p1-flash-1214-ultrafast |  |
| t32 | FAIL | windows | planner | 8 | 4293 | 16.09 | deepseek-v4p1-flash-1214-ultrafast |  |
| t33 | pass | windows | planner | 8 | 2057 | 11.12 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | planner | 6 | 2059 | 8.0 | deepseek-v4p1-flash-1214-ultrafast |  |
| t35 | pass | windows | instant | 0 | 0 | 1.89 |  |  |
| t36 | pass | browser | planner | 9 | 10047 | 13.29 | deepseek-v4p1-flash-1214-ultrafast |  |
| t37 | pass | browser | planner | 3 | 2127 | 3.93 | deepseek-v4p1-flash-1214-ultrafast |  |
| t38 | pass | browser | planner | 5 | 3428 | 6.48 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t39 | pass | browser | planner | 3 | 2157 | 4.25 | deepseek-v4p1-flash-1214-ultrafast |  |
