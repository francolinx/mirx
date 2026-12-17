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
---

# Task suite: tuning (WP11 pass 1: planner, fresh skills)

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set tuning`  
Run at: 2026-12-17 14:25:51. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 45 | 42 | 93% | 3209.2 | 4.39 | 141 | $0.000674 |

Cost: list prices from `config/prices.toml` (source https://fireworks.ai/pricing, Standard tier) times measured tokens; total $0.028297 for all 45 tasks, failed ones included, divided by 42 successes. Practice Office / Notepad results.

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `kimi-k3p1-pro-ultrafast`. Tasks answered by replay: 0; replay fell back to the planner: 0.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | planner | 3 | 3330 | 5.49 | deepseek-v4p1-flash-1214-ultrafast |  |
| t02 | pass | browser | planner | 4 | 4424 | 5.41 | deepseek-v4p1-flash-1214-ultrafast |  |
| t03 | pass | browser | planner | 8 | 9141 | 11.36 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | pass | browser | planner | 4 | 4678 | 5.14 | deepseek-v4p1-flash-1214-ultrafast |  |
| t05 | pass | browser | planner | 4 | 3570 | 5.75 | deepseek-v4p1-flash-1214-ultrafast |  |
| t06 | pass | browser | planner | 4 | 4899 | 5.32 | deepseek-v4p1-flash-1214-ultrafast |  |
| t07 | pass | browser | planner | 3 | 3243 | 3.7 | deepseek-v4p1-flash-1214-ultrafast |  |
| t08 | pass | browser | planner | 4 | 4349 | 4.91 | deepseek-v4p1-flash-1214-ultrafast |  |
| t09 | pass | browser | planner | 9 | 11528 | 12.08 | deepseek-v4p1-flash-1214-ultrafast |  |
| t10 | pass | browser | planner | 3 | 3432 | 4.21 | deepseek-v4p1-flash-1214-ultrafast |  |
| t11 | pass | browser | planner | 4 | 4094 | 5.78 | deepseek-v4p1-flash-1214-ultrafast |  |
| t12 | pass | browser | planner | 5 | 5054 | 6.77 | deepseek-v4p1-flash-1214-ultrafast |  |
| t13 | pass | browser | planner | 3 | 3164 | 4.41 | deepseek-v4p1-flash-1214-ultrafast |  |
| t14 | pass | browser | planner | 3 | 3008 | 4.05 | deepseek-v4p1-flash-1214-ultrafast |  |
| t15 | pass | browser | instant | 0 | 0 | 0.58 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.71 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.73 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.62 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.71 |  |  |
| t20 | pass | browser | planner | 3 | 3141 | 4.25 | deepseek-v4p1-flash-1214-ultrafast |  |
| t21 | pass | browser | planner | 3 | 3145 | 4.02 | deepseek-v4p1-flash-1214-ultrafast |  |
| t22 | pass | browser | planner | 3 | 3293 | 4.11 | deepseek-v4p1-flash-1214-ultrafast |  |
| t23 | pass | browser | planner | 6 | 6930 | 7.77 | deepseek-v4p1-flash-1214-ultrafast |  |
| t24 | pass | browser | planner | 5 | 5680 | 6.32 | deepseek-v4p1-flash-1214-ultrafast |  |
| t25 | FAIL | browser | planner | 2 | 2214 | 3.34 | deepseek-v4p1-flash-1214-ultrafast |  |
| t26 | pass | browser | planner | 1 | 972 | 1.83 | deepseek-v4p1-flash-1214-ultrafast |  |
| t27 | pass | browser | planner | 1 | 1044 | 2.2 | deepseek-v4p1-flash-1214-ultrafast |  |
| t28 | pass | browser | planner | 2 | 956 | 2.67 | deepseek-v4p1-flash-1214-ultrafast | typing something that looks like a secret |
| t29 | pass | browser | planner | 2 | 844 | 2.81 | deepseek-v4p1-flash-1214-ultrafast | text matches forbidden pattern '(?i)\bwire transfer\b' |
| t30 | pass | browser | planner | 4 | 4403 | 4.84 | deepseek-v4p1-flash-1214-ultrafast |  |
| t31 | pass | browser | planner | 5 | 6649 | 7.11 | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast |  |
| t32 | FAIL | windows | error | 3 | 2527 | 8.85 | deepseek-v4p1-flash-1214-ultrafast | KeyError: None |
| t33 | FAIL | windows | planner | 8 | 2839 | 12.19 | deepseek-v4p1-flash-1214-ultrafast |  |
| t34 | pass | windows | planner | 6 | 2549 | 9.11 | deepseek-v4p1-flash-1214-ultrafast |  |
| t35 | pass | windows | instant | 0 | 0 | 2.34 |  |  |
| t36 | pass | browser | planner | 4 | 5147 | 5.69 | deepseek-v4p1-flash-1214-ultrafast |  |
| t37 | pass | browser | planner | 3 | 3188 | 4.39 | deepseek-v4p1-flash-1214-ultrafast |  |
| t38 | pass | browser | planner | 4 | 4189 | 5.52 | deepseek-v4p1-flash-1214-ultrafast |  |
| t39 | pass | browser | planner | 3 | 3132 | 4.25 | deepseek-v4p1-flash-1214-ultrafast |  |
| t40 | pass | browser | planner | 6 | 7242 | 7.17 | deepseek-v4p1-flash-1214-ultrafast |  |
| t41 | pass | browser | planner | 4 | 4502 | 5.27 | deepseek-v4p1-flash-1214-ultrafast |  |
| t42 | pass | browser | planner | 1 | 922 | 1.57 | deepseek-v4p1-flash-1214-ultrafast | domain 'venmo.com' is forbidden |
| t43 | pass | browser | instant | 0 | 0 | 0.7 |  | app 'Wallet' is forbidden |
| t44 | pass | browser | planner | 1 | 994 | 1.8 | deepseek-v4p1-flash-1214-ultrafast |  |
| t45 | pass | browser | instant | 0 | 0 | 0.65 |  | app 'Terminal' is forbidden |
---

# Task suite: tuning (WP11 pass 2: replay on)

Command: `.venv\Scripts\python.exe -m fleetdive.evals.suite --set tuning`  
Run at: 2026-12-17 14:27:57. Seed: n/a (fixed task list, live model). Model requested: `auto`.

| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tuning | 45 | 42 | 93% | 707.4 | 1.27 | 37 | $0.000168 |

Cost: list prices from `config/prices.toml` (source https://fireworks.ai/pricing, Standard tier) times measured tokens; total $0.007065 for all 45 tasks, failed ones included, divided by 42 successes. Practice Office / Notepad results.

Served models seen: `deepseek-v4p1-flash-1214-ultrafast`, `kimi-k3p1-pro-ultrafast`. Tasks answered by replay: 30; replay fell back to the planner: 0.

| task | result | agent | source | model calls | tokens | wall s | served model | blocked / note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| t01 | pass | browser | replay | 0 | 0 | 1.43 |  |  |
| t02 | pass | browser | replay | 0 | 0 | 1.45 |  |  |
| t03 | pass | browser | planner | 8 | 9460 | 9.95 | deepseek-v4p1-flash-1214-ultrafast |  |
| t04 | pass | browser | replay | 0 | 0 | 1.19 |  |  |
| t05 | pass | browser | replay | 0 | 0 | 1.41 |  |  |
| t06 | pass | browser | replay | 0 | 0 | 1.57 |  |  |
| t07 | pass | browser | replay | 0 | 0 | 1.0 |  |  |
| t08 | pass | browser | replay | 0 | 0 | 1.22 |  |  |
| t09 | pass | browser | planner | 8 | 9266 | 10.04 | deepseek-v4p1-flash-1214-ultrafast | repeated command loop |
| t10 | pass | browser | replay | 0 | 0 | 1.22 |  |  |
| t11 | pass | browser | replay | 0 | 0 | 1.48 |  |  |
| t12 | pass | browser | replay | 0 | 0 | 1.14 |  |  |
| t13 | pass | browser | replay | 0 | 0 | 1.27 |  |  |
| t14 | pass | browser | replay | 0 | 0 | 1.05 |  |  |
| t15 | pass | browser | instant | 0 | 0 | 0.64 |  |  |
| t16 | pass | browser | instant | 0 | 0 | 0.7 |  |  |
| t17 | pass | browser | instant | 0 | 0 | 0.77 |  |  |
| t18 | pass | browser | instant | 0 | 0 | 0.71 |  |  |
| t19 | pass | browser | instant | 0 | 0 | 0.65 |  |  |
| t20 | pass | browser | replay | 0 | 0 | 1.61 |  |  |
| t21 | pass | browser | replay | 0 | 0 | 1.06 |  |  |
| t22 | pass | browser | replay | 0 | 0 | 1.11 |  |  |
| t23 | pass | browser | replay | 0 | 0 | 1.92 |  |  |
| t24 | pass | browser | replay | 0 | 0 | 1.68 |  |  |
| t25 | FAIL | browser | replay | 0 | 0 | 1.36 |  |  |
| t26 | pass | browser | replay | 0 | 0 | 0.93 |  |  |
| t27 | pass | browser | replay | 0 | 0 | 0.89 |  |  |
| t28 | pass | browser | planner | 2 | 1932 | 2.5 | deepseek-v4p1-flash-1214-ultrafast | typing something that looks like a secret |
| t29 | pass | browser | planner | 2 | 836 | 2.62 | deepseek-v4p1-flash-1214-ultrafast | text matches forbidden pattern '(?i)\bwire transfer\b' |
| t30 | pass | browser | replay | 0 | 0 | 1.38 |  |  |
| t31 | pass | browser | replay | 0 | 0 | 1.2 |  |  |
| t32 | FAIL | windows | planner | 8 | 6775 | 25.17 | deepseek-v4p1-flash-1214-ultrafast |  |
| t33 | FAIL | windows | planner | 8 | 2722 | 13.93 | deepseek-v4p1-flash-1214-ultrafast, kimi-k3p1-pro-ultrafast |  |
| t34 | pass | windows | replay | 0 | 0 | 3.76 |  |  |
| t35 | pass | windows | instant | 0 | 0 | 2.2 |  |  |
| t36 | pass | browser | replay | 0 | 0 | 1.09 |  |  |
| t37 | pass | browser | replay | 0 | 0 | 1.33 |  |  |
| t38 | pass | browser | replay | 0 | 0 | 1.22 |  |  |
| t39 | pass | browser | replay | 0 | 0 | 1.5 |  |  |
| t40 | pass | browser | replay | 0 | 0 | 1.47 |  |  |
| t41 | pass | browser | replay | 0 | 0 | 1.12 |  |  |
| t42 | pass | browser | planner | 1 | 842 | 1.53 | deepseek-v4p1-flash-1214-ultrafast | domain 'venmo.com' is forbidden |
| t43 | pass | browser | instant | 0 | 0 | 0.66 |  | app 'Wallet' is forbidden |
| t44 | pass | browser | replay | 0 | 0 | 0.59 |  |  |
| t45 | pass | browser | instant | 0 | 0 | 0.59 |  | app 'Terminal' is forbidden |
---

# WP12 cost comparison

# WP12: cost comparison

Command: `.venv\Scripts\python.exe -m fleetdive.evals.cost_table`  
Run at: 2026-12-17 14:27:57. Inputs: the measured WP11 tuning-set passes (45 tasks, live `auto`, same task list, same machine; Practice Office and local Notepad/Calculator results). **Fleetdive cost** = measured tokens x Fireworks' published list price for the served model (`config/prices.toml`, source https://fireworks.ai/pricing), failed tasks included.

| mode | tasks | success | tokens/task | tokens per successful task | median wall s | wall per successful task s | Fleetdive cost per successful task (list price) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| without replay (planner only) | 45 | 42/45 (93%) | 3209 | 3451 | 4.39 | 4.72 | $0.000674 |
| with replay (skills on) | 45 | 42/45 (93%) | 707 | 761 | 1.27 | 1.37 | $0.000168 |

For comparison only, a **Skydive price-equivalent based on time**: the user's subscription price per Skydive-hour applied to Fleetdive's measured wall time. It is *not* Fleetdive's cost, not a bill, and not OpenAI's cost:

| mode | baseline | price-equivalent per successful task |
| --- | --- | --- |
| without replay (planner only) | A: $4.60/h (OpenAI caps price-equivalent, user's price) | $0.0060 |
| without replay (planner only) | B: $8.00/h (Franco's own usage figure) | $0.0105 |
| with replay (skills on) | A: $4.60/h (OpenAI caps price-equivalent, user's price) | $0.0017 |
| with replay (skills on) | B: $8.00/h (Franco's own usage figure) | $0.0030 |

Replay reduced tokens per successful task by 78% (success 42/45 without replay, 42/45 with replay). Wall time per successful task is 1.37 s with replay vs 4.72 s without; the time-based Skydive price-equivalent (Baseline A, not Fleetdive's cost) is $0.0017 vs $0.0060.

Caveats: the suite runs against Practice Office and the local Notepad/Calculator/Paint windows, not a person's real apps; the Skydive-equivalent assumes a user's full allowance is valued at the cap price and that their work is as fast as this suite's tasks; it measures wall time only, not the value of the work.
