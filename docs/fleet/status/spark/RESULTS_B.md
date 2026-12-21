# spark results B (second session, branch machine/spark-b, clone ~/mirx_b)

Loop: Linux browser tuning set + held-out set, live through `auto`, headless only
(`PYTHONPATH=src .venv/bin/python -m mirx.evals.suite --set tuning --no-write`, same for heldout;
then `--no-write` keeps hub-owned docs/RESULTS.md untouched). One line per pass below.

| time (EST) | set | passed | tokens/task | median s | served models |
| --- | --- | --- | --- | --- | --- |
| 20:06 | tuning | 60/63 | 6530.8 | 4.59 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 20:08 | heldout | 12/12 | 7797.9 | 5.89 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 20:13 | tuning | 62/63 | 7140.6 | 5.26 | deepseek-v4p1-flash-1214-ultrafast |
| 20:15 | heldout | 12/12 | 8252 | 5.21 | deepseek-v4p1-flash-1214-ultrafast |
| 20:20 | tuning | 62/63 | 7256.7 | 4.67 | deepseek-v4p1-flash-1214-ultrafast |
| 20:21 | heldout | 12/12 | 9021.2 | 4.85 | deepseek-v4p1-flash-1214-ultrafast |
| 20:26 | tuning | 62/63 | 7121.3 | 4.54 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 20:27 | heldout | 12/12 | 7744.2 | 4.46 | deepseek-v4p1-flash-1214-ultrafast |
| 20:33 | tuning | 62/63 | 7063.6 | 4.53 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 20:34 | heldout | 12/12 | 7105.8 | 4.72 | deepseek-v4p1-flash-1214-ultrafast |
| 20:39 | tuning | 62/63 | 7064.8 | 4.83 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |
| 20:40 | heldout | 12/12 | 8675.3 | 4.25 | deepseek-v4p1-flash-1214-ultrafast |
| 20:46 | tuning | 62/63 | 7006.8 | 4.39 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 20:47 | heldout | 12/12 | 8187.5 | 4.21 | deepseek-v4p1-flash-1214-ultrafast |
| 20:52 | tuning | 62/63 | 7029.5 | 4.75 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 20:53 | heldout | 12/12 | 10636.8 | 4.95 | deepseek-v4p1-flash-1214-ultrafast |
| 20:59 | tuning | 60/63 | 6592.7 | 4.34 | deepseek-v4p1-flash-1214-ultrafast |
| 21:00 | heldout | 12/12 | 9421.7 | 6.31 | deepseek-v4p1-flash-1214-ultrafast |
| 21:05 | tuning | 61/63 | 6687.2 | 5.09 | deepseek-v4p1-flash-1214-ultrafast |
| 21:07 | heldout | 12/12 | 9460.5 | 5.96 | deepseek-v4p1-flash-1214-ultrafast |
| 21:12 | tuning | 61/63 | 6977.2 | 4.88 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 21:13 | heldout | 12/12 | 10057.7 | 5.63 | deepseek-v4p1-flash-1214-ultrafast |
| 21:19 | tuning | 63/63 | 7344.1 | 5.0 | deepseek-v4p1-flash-1214-ultrafast |
| 21:20 | heldout | 11/12 | 8526.1 | 4.73 | deepseek-v4p1-flash-1214-ultrafast |
| 21:25 | tuning | 62/63 | 6687.1 | 4.46 | deepseek-v4p1-flash-1214-ultrafast |
| 21:27 | heldout | 11/12 | 9276.8 | 5.05 | deepseek-v4p1-flash-1214-ultrafast |
| 21:32 | tuning | 60/63 | 6821.9 | 4.5 | deepseek-v4p1-flash-1214-ultrafast |
| 21:33 | heldout | 11/12 | 8654.3 | 5.0 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 21:38 | tuning | 61/63 | 7363.7 | 4.66 | deepseek-v4p1-flash-1214-ultrafast |
| 21:40 | heldout | 11/12 | 9143.8 | 5.24 | deepseek-v4p1-flash-1214-ultrafast |
| 21:45 | tuning | 62/63 | 6563.0 | 4.61 | deepseek-v4p1-flash-1214-ultrafast |
| 21:46 | heldout | 11/12 | 8697.4 | 5.65 | deepseek-v4p1-flash-1214-ultrafast |
| 21:52 | tuning | 62/63 | 7389.9 | 4.95 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 21:53 | heldout | 11/12 | 8862.3 | 5.71 | deepseek-v4p1-flash-1214-ultrafast |
| 21:59 | tuning | 62/63 | 7129.7 | 4.72 | deepseek-v4p1-flash-1214-ultrafast |
| 22:00 | heldout | 12/12 | 8206.7 | 4.79 | deepseek-v4p1-flash-1214-ultrafast |
| 22:06 | tuning | 62/63 | 7052.2 | 4.85 | deepseek-v4p1-flash-1214-ultrafast |
| 22:07 | heldout | 12/12 | 7196.8 | 4.62 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 22:13 | tuning | 60/63 | 7532.6 | 5.05 | deepseek-v4p1-flash-1214-ultrafast |
| 22:15 | heldout | 12/12 | 9201.5 | 4.34 | deepseek-v4p1-flash-1214-ultrafast |
| 22:20 | tuning | 62/63 | 6990.7 | 5.08 | deepseek-v4p1-flash-1214-ultrafast |
| 22:22 | heldout | 11/12 | 9005.2 | 5.71 | deepseek-v4p1-flash-1214-ultrafast |
| 22:27 | tuning | 61/63 | 6623.7 | 4.76 | deepseek-v4p1-flash-1214-ultrafast |
| 22:29 | heldout | 11/12 | 8966.6 | 5.54 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 22:34 | tuning | 63/63 | 6670.4 | 5.0 | deepseek-v4p1-flash-1214, deepseek-v4p1-flash-1214-ultrafast |
| 22:36 | heldout | 12/12 | 8219.1 | 6.5 | deepseek-v4p1-flash-1214, deepseek-v4p1-flash-1214-ultrafast |
| 22:42 | tuning | 62/63 | 6344.2 | 5.52 | auto, deepseek-v4p1-flash-1214, deepseek-v4p1-flash-1214-ultrafast |
| 22:43 | heldout | 11/12 | 7217.4 | 5.3 | deepseek-v4p1-flash-1214, deepseek-v4p1-flash-1214-ultrafast |
| 22:50 | tuning | 61/63 | 6433.1 | 5.14 | auto, deepseek-v4p1-flash-1214, deepseek-v4p1-flash-1214-ultrafast, glm-5p3, glm-5p3-flash |
| 22:51 | heldout | 11/12 | 8670.1 | 6.22 | deepseek-v4p1-flash-1214-ultrafast |
| 22:56 | tuning | 63/63 | 6836.0 | 4.62 | deepseek-v4p1-flash-1214-ultrafast |
| 22:58 | heldout | 12/12 | 9419.1 | 5.55 | deepseek-v4p1-flash-1214-ultrafast |
| 23:04 | tuning | 61/63 | 7554.0 | 5.01 | auto, deepseek-v4p1-flash-1214-ultrafast |
| 23:05 | heldout | 12/12 | 7570.2 | 4.5 | deepseek-v4p1-flash-1214-ultrafast |
| 23:11 | tuning | 62/63 | 7308.3 | 4.9 | deepseek-v4p1-flash-1214-ultrafast |
| 23:12 | heldout | 12/12 | 8379.1 | 4.72 | deepseek-v4p1-flash-1214-ultrafast |
| 23:17 | tuning | 63/63 | 7063 | 4.52 | deepseek-v4p1-flash-1214-ultrafast |
| 23:18 | heldout | 11/12 | 8934.9 | 5.22 | deepseek-v4p1-flash-1214-ultrafast |
| 23:24 | tuning | 62/63 | 7494.5 | 4.87 | deepseek-v4p1-flash-1214-ultrafast, glm-5p3 |
| 23:25 | heldout | 12/12 | 8757.8 | 4.83 | auto, deepseek-v4p1-flash-1214-ultrafast |

30 passes (20:06-23:25 EST, 2026-12-20, machine/spark-b, ~/mirx_b, live `auto`, headless Playwright).
Tuning = 63 browser tasks (47 text + 16 picture), held-out = 12 browser tasks (10 text + 2 picture);
desktop tasks (t32-35, t52-53, l01-05) skipped because they need the screen. Tuning 60-63/63
(median 62), held-out 11-12/12 (median 12); served mostly deepseek-v4p1-flash-1214-ultrafast,
sometimes auto/glm-5p3/deepseek-v4p1-flash-1214. Offline suite: 548 passed, 183 skipped.
