# Fast hand for Dota: Dexter-1 0.8B and Lumine-2 9B measured on the Spark (S-94 B)

Measured 21 December 2026, 06:00-06:25 EST, on the Spark (NVIDIA GB10, CUDA 13.0), **with no game running**, on the
directory's own 19-target suite (`suite_720p/manifest.json`, 4 scenes at 1280x720, prompts used verbatim). Weights in
`~/mirx/models/` (not committed). Nothing here was wired into the agent or started Dota.

| Model | Runner (commit) | Setup that worked on GB10 | 19 targets: median step | p95 | Steps/s | VRAM | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Dexter-1 0.8B (SteelmanLabs/Dexter-1-0.8B) | Steelman-Labs/dexter `12c3601` (dexter-server 0.1.4) | Python 3.13 venv; torch 2.10.0+cu130 aarch64; transformers 5.3.0; lerobot 0.5.1; flash-linear-attention 0.5.0 (fast path unavailable, torch fallback) | **119.4 ms** | 122.3 ms | **8.4** | 2.25 GB after load, 2.64 GB peak, 2.8 GB in nvidia-smi | load 4.2 s. Direct `ModelRunner.run` on `cuda:0`; 2 frames (newest + previous), 60 cursor states, `Device: pc. Screen: 1280x720. Task: <prompt>`. |
| Lumine-2 9B (LumineResearch/Lumine2) | LumineResearch/Lumine2 `9dcc719` (sash 0.1.0) | Python 3.13 venv; torch 2.12.0+cu130 aarch64; transformers 5.14.1; triton 3.7.0; **`ATTENTION_BACKEND=portable KV_CACHE_DTYPE=bf16`** (the default fp8 paged Triton prefill kernel asks for 114,688 B shared memory; GB10 limit is 101,376 B, so it fails with OutOfResources); `--no-reasoning` (Instant) | **666.4 ms** | 707.0 ms | **1.5** | 16,481 MB in nvidia-smi | One request per target to `POST /v1/chat/completions` with the shipped `sash/assets/default_prompt.txt` (thinking_mode Instant), one 720p JPEG frame. Replies are valid actions (dx dy wheel + 6 key chunks). |

Both models answered every target without an error. Dexter's per-target spread was 117.3-122.9 ms (tight); Lumine's
466-749 ms (first request after warmup still slower).

## What it would take to put one between Mirx's planner and the Dota window

- **Dexter-1 0.8B (the realistic one for Dota).** 8.4 steps/s on the Spark is enough for mouse moves in Dota (the
  directory's claim is 30 moves/s on a 4090; here 119 ms a step). It needs: (1) a websocket server on 127.0.0.1
  (`dexter-server serve --host 127.0.0.1 --port <p> --device cuda:0`, model dir `~/mirx/models/Dexter-1-0.8B`), which
  speaks their protocol with JPEG frames + cursor states, or a thin in-process wrapper around `ModelRunner.run` as
  in `third_party/dexter/bench_spark.py`; (2) a frame source: the Dota window capture Mirx already has (1600x900
  frames, downscaled to 1280x720 or whatever `ServedSizes` compiles); (3) a bridge from its action chunk (dx, dy,
  click/button flags at 30 Hz) to the existing `DotaTarget.burst`/click calls, behind the same policy gate and
  `MIRX_DOTA_LOCAL_LOBBY=1` switch; (4) an allow-list of instructions: only "move the cursor to the creep", "click
  the target", "right-click the ground point", never menu/system actions. The planner (Nexus `auto`) would decide
  what to do and hand Dexter short, concrete mouse instructions (the model's own design: a manipulator for a planner).
- **Lumine-2 9B.** 1.5 steps/s (one action per 200 ms is its design; on a 5090 it does 136 ms, here 666 ms) and 16.5
  GB VRAM. As a motor it is too slow for real-time Dota clicks on this GPU, and it expects a game system prompt and
  a 24 s frame history with SASH state; it also needs the bf16 KV workaround. Useful as a research comparison, not
  as the hand.

## What I would not trust either model with

- **Dota account or Steam:** no menu, shop, settings, exit, Alt-Tab, Alt-F4 or any key outside the game window.
  Neither model knows the difference between "press B" (buyback/return to base) and "press B" (something else);
  Lumine emits whole keyboard chunks (WASD + modifiers) meant for 3D games, which in Dota can cast abilities or use
  items by accident.
- **The decision itself:** neither model should pick targets, use abilities, buy items or decide to fight; that stays
  with the planner and the policy gate. Dexter's pointer is a click position only (no confidence); its README says
  quality degrades when steps are slow, and here they are 3x slower than its 4090 figures.
- **Anything outside the Dota window:** both were given only one 720p frame and no window bounds; clicks must be
  clipped to the Dota window rectangle and checked by the same guard as `DotaTarget.click`.
- **Unattended play against people:** out of scope and refused by the project rules; local bot lobbies only.

Raw numbers: `runs/dota/motor_dexter.json`, `runs/dota/motor_lumine2.json`. Bench scripts:
`third_party/dexter/bench_spark.py`, `third_party/Lumine2/server/bench_spark.py` (both untracked, in third_party/).
