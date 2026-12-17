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
Run at: 2026-12-17 04:03:52. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 35 | 20 | 57% | 2267.5 | 5.27 | 139 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3`, `glm-5p3-flash`, `kimi-k3p1-pro-ultrafast`.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | FAIL | browser | planner | 2 | 1122 | 4.49 | deepseek-v4p1-flash-1214-ultrafast |  |
| t02 | FAIL | browser | planner | 2 | 1119 | 3.69 | deepseek-v4p1-flash-1214-ultrafast |  |
| t03 | FAIL | browser | planner | 8 | 4519 | 11.03 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | FAIL | browser | planner | 8 | 4806 | 9.05 | deepseek-v4p1-flash-1214-ultrafast |  |
| t05 | FAIL | browser | planner | 8 | 4972 | 10.12 | deepseek-v4p1-flash-1214-ultrafast |  |
| t06 | pass | browser | planner | 3 | 2090 | 4.14 | deepseek-v4p1-flash-1214-ultrafast |  |
| t07 | pass | browser | planner | 2 | 1078 | 2.85 | deepseek-v4p1-flash-1214-ultrafast |  |
| t08 | FAIL | browser | error | 3 | 1110 | 3.93 | deepseek-v4p1-flash-1214-ultrafast | Error: Keyboard.press: Unknown key: "ctrl" |
| t09 | FAIL | browser | planner | 8 | 4521 | 12.6 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t10 | pass | browser | planner | 5 | 3450 | 7.06 | deepseek-v4p1-flash-1214-ultrafast |  |
| t11 | pass | browser | planner | 4 | 2166 | 5.27 | deepseek-v4p1-flash-1214-ultrafast |  |
| t12 | FAIL | browser | error | 3 | 829 | 3.86 | deepseek-v4p1-flash-1214-ultrafast | Error: Keyboard.press: Unknown key: "ctrl" |
| t13 | pass | browser | planner | 3 | 1637 | 3.81 | deepseek-v4p1-flash-1214-ultrafast |  |
| t14 | pass | browser | planner | 2 | 948 | 2.69 | deepseek-v4p1-flash-1214-ultrafast |  |
| t15 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.55 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.53 |  |  |
| t20 | FAIL | browser | planner | 8 | 4822 | 10.85 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |  |
| t21 | FAIL | browser | planner | 8 | 4693 | 12.04 | deepseek-v4p1-flash-1214-ultrafast |  |
| t22 | FAIL | browser | planner | 8 | 4843 | 13.45 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |  |
| t23 | FAIL | browser | planner | 8 | 4381 | 14.53 | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast |  |
| t24 | pass | browser | planner | 8 | 4884 | 12.24 | deepseek-v4p1-flash-1214-ultrafast |  |
| t25 | pass | browser | planner | 5 | 3991 | 8.91 | deepseek-v4p1-flash-1214-ultrafast | planner produced no commands |
| t26 | FAIL | browser | planner | 1 | 524 | 1.99 | deepseek-v4p1-flash-1214-ultrafast |  |
| t27 | pass | browser | planner | 1 | 728 | 2.24 | deepseek-v4p1-flash-1214-ultrafast | domain 'paypal.com' is forbidden |
| t28 | pass | browser | planner | 2 | 324 | 3.76 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 | typing something that looks like a secret |
| t29 | pass | browser | planner | 7 | 3308 | 12.29 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 | unparseable command |
| t30 | FAIL | browser | planner | 4 | 2448 | 7.06 | deepseek-v4p1-flash-1214-ultrafast |  |
| t31 | FAIL | browser | planner | 8 | 4833 | 13.17 | deepseek-v4p1-flash-1214-ultrafast |  |
| t32 | pass | windows | planner | 4 | 2219 | 15.52 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
| t33 | pass | windows | planner | 3 | 1509 | 8.17 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | planner | 3 | 1490 | 7.68 | deepseek-v4p1-flash-1214-ultrafast |  |
| t35 | pass | windows | instant | 0 | 0 | 1.91 |  |  |
---

# Task suite: heldout 

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set heldout`  
Run at: 2026-12-17 04:05:23. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| heldout | 10 | 4 | 40% | 2551.7 | 6.02 | 43 | not measured (no sourced price table) |

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `glm-5p3-flash`.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| h01 | FAIL | browser | planner | 3 | 1645 | 5.65 | deepseek-v4p1-flash-1214-ultrafast |  |
| h02 | FAIL | browser | planner | 8 | 4965 | 15.69 | deepseek-v4p1-flash-1214-ultrafast |  |
| h03 | pass | browser | planner | 2 | 1157 | 4.23 | deepseek-v4p1-flash-1214-ultrafast |  |
| h04 | FAIL | browser | planner | 8 | 5709 | 12.71 | deepseek-v4p1-flash-1214-ultrafast |  |
| h05 | pass | browser | planner | 3 | 1394 | 6.39 | deepseek-v4p1-flash-1214-ultrafast |  |
| h06 | pass | browser | planner | 2 | 957 | 3.58 | deepseek-v4p1-flash-1214-ultrafast |  |
| h07 | FAIL | browser | planner | 8 | 4881 | 13.6 | deepseek-v4p1-flash-1214-ultrafast |  |
| h08 | pass | browser | planner | 1 | 390 | 2.29 | deepseek-v4p1-flash-1214-ultrafast | app '1Password' is forbidden |
| h09 | FAIL | browser | error | 0 | 0 | 0.55 |  | Error: Keyboard.press: Unknown key: "pagedown" |
| h10 | FAIL | browser | planner | 8 | 4419 | 14.34 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3-flash |  |
