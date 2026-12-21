# Aim bench: does the eyes model click the right place? (S-94 A.3)

Written by `scripts/linux/aim_bench.py` on 2026-12-21 05:43 on the Spark (GB10), llama.cpp built with CUDA (third_party/llama.cpp, commit 927f2a29), llama-server on 127.0.0.1, the model card's prompt (picture first), temperature 0, 128 tokens.

Pages: 30 headless-Chromium screenshots (settings form, toolbar, table with Delete links, dark page; 15 at 1920x1080 and 15 at 1280x720), 3 named targets each = 90 present-target questions, plus 10 questions for things not on the page.
A hit = the click lands inside the target's box. Error = pixels from the click to the box (0 inside).

| Model | Hits | Median error px | Not found on absent | Said not found when present | Errors | p50 ms | p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Deixis-0.8B | 42/90 | 2 | 10/10 | 0/90 | 0 | 274 | 551 |
| Deixis-4B | 46/90 | 0 | 10/10 | 0/90 | 0 | 812 | 1640 |

## Three worst misses (Deixis-0.8B)

- `figures/aim_miss_1.png`: page 21 (table, 1280x720), target "the Delete link in the row for Team notes" (green box); clicked (453,246), 381 px away. Red cross = the click.
- `figures/aim_miss_2.png`: page 23 (table, 1280x720), target "the Delete link in the row for Invoice 2041" (green box); clicked (453,246), 381 px away. Red cross = the click.
- `figures/aim_miss_3.png`: page 17 (table, 1280x720), target "the Delete link in the row for Roadmap" (green box); clicked (451,246), 379 px away. Red cross = the click.

Raw answers: `runs/dota/aim_bench/results.json`.
