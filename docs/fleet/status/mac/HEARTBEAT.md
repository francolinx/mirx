# Mac heartbeat

- 2026-12-19 00:20 EST — MLOOP22: overnight packages M-N01..M-N05, M-N08 done (hardware click 20/20
  hits 65.1 ms hold; keys 11/11; takeover proven; tuning 12/12; held-out h11+h12 6/6; picture lane
  33/36 grid + 32/32 phone; first action 20/20 median 1325 ms). Offline 306 passed; mac+conformance
  122 passed. M-N06 kit + docs written; M-N07 Documents cleanup denied by classifier (Needs Franco).
- 2026-12-19 00:36 EST — MLOOP23: real hardware-click regression test added; test window exits reliably; probes re-run (20/20 clicks, 11/11 keys). 123 mac+conformance, 306 offline.
- 2026-12-19 00:31 EST — MLOOP24: merged main 33dcc3b (runner now wires MacTakeoverWatch + one_call); offline 340 passed, mac+conformance 123 passed, fleet_of_one ALL PASS.
- 2026-12-19 00:33 EST — MLOOP25: real hardware-key test (5 real backend tests); mac+conformance 124 passed, offline 340 passed.
- 2026-12-19 00:38 EST — BLOCKER: main 1a93b67 breaks suite.run_task_live on Mac (UnboundLocalError WindowsAgent, hub suite.py); REQUESTS item 11 filed. Tuning/held-out blocked; continuing other loop work.
- 2026-12-19 00:37 EST — MLOOP27: phone first-contact script matches checkpoint 2 (5/5 taps, 3/3 Weather, takeover check); join_check.sh delegates to hub join_fleet_check.py; first-action 6/6 median 1472.5 ms with runner takeover.
- 2026-12-19 00:38 EST — MLOOP28: E1 end-to-end via real runner: untagged mouse move -> task paused_by_user, executed [] (scripts/mac/takeover_pause_probe.py).
- 2026-12-19 00:41 EST — MLOOP29: Saturday kit offline tests (3), Retina scaling fix in first-contact; offline 345 passed.
- 2026-12-19 00:43 EST — MLOOP30: first-action desktop 20/20 median 1395 ms p90 1642 ms with runner takeover active.
- 2026-12-19 00:58 EST — MLOOP32: merged main 143f7e2; offline 367 passed, mac+conformance 129 passed. Suite WindowsAgent blocker (REQUESTS 11) still open.
- 2026-12-19 00:53 EST — REQUESTS 12: NOTES say #8/#10 done but main 143f7e2 still has max_tokens=120, no picture_mode in suite, and the WindowsAgent UnboundLocalError; edits look uncommitted. Tuning/held-out still blocked.
- 2026-12-19 01:05 EST — MLOOP35: tuning 4/4 x3 and held-out 2/2 x3 (h11 3/3, h12 3/3) via in-memory one-line workaround of hub suite.py WindowsAgent bug (REQUESTS 11; no repo file edited). Also MLOOP34 screen_capture_png added.
- 2026-12-19 01:00 EST — MLOOP36: join_check.sh clean FAIL without env; merged main 5c28ed6; requests 11-13 still open.
- 2026-12-19 01:05 EST — MLOOP37: offline 388 passed, mac+conformance 130 passed; first-contact no-window path FAILs cleanly (expected today).
- 2026-12-19 01:08 EST — MLOOP38: Mac one-call picture lane end-to-end on real Calculator 3/3 hits, median 1964 ms/tap (scripts/mac/picture_lane_probe.py).
- 2026-12-19 01:04 EST — MLOOP39: iPhone session + first-contact pick the largest mirroring window (test added, 13 iphone tests pass).
- 2026-12-19 01:08 EST — REQUESTS 14: ask hub to add the Windows "saved when title shows file name, finish with done" sentence to the Mac planner line (t54 repeats cmd+s; verified observation after save shows probe_saved.txt + full text).
- 2026-12-19 01:07 EST — MLOOP40: offline 389 passed, mac+conformance 131 passed; requests 11-14 open (suite bug still blocks stock eval CLI).
- 2026-12-19 01:12 EST — MLOOP41: picture probe re-measured: grid 34/36 median 1172 ms; phone 32/32 median 1322 ms. screen_capture_png real thread check OK.
- 2026-12-19 01:10 EST — MLOOP42: real Calculator Basic-mode test added (9 desktop tests).
- 2026-12-19 01:14 EST — MLOOP43: first-contact full flow tested offline on fake phone window (5 taps, 3 Weather, takeover, Wallet refused) -> PASS; kit tests 4.
- 2026-12-19 01:13 EST — MLOOP44: offline 390 passed, mac+conformance 132 passed. Waiting on hub merge for requests 11-14 (suite bug blocks stock eval CLI).
- 2026-12-19 01:22 EST — MLOOP45: lazy Calculator reset; first-action 20 runs 19/20 median 1313 ms p90 1486 ms (1 hub plan DeadlineMissed). Desktop+conformance 17 passed.
- 2026-12-19 01:20 EST — MLOOP46: merged main 62a6bf9; pending calc reset cleared on reset/close. Hub suite/screenshot fixes still not on main.
- 2026-12-19 01:35 EST — MLOOP47: hub fixes merged (414e0ef); requests 0 open. Stock CLI tuning 4/4, held-out 2/2. Stock locate: grid 36/36 1181 ms, phone 33/33 1325 ms, Mac picture lane 3/3 2330 ms. Tests 133 mac+conformance, 394 offline.
- 2026-12-19 01:35 EST — MLOOP48: stock CLI x3: tuning 4/4 x3 (t54 12.6-13.0 s), held-out 2/2 x3 (h11 3/3, h12 3/3). All requests answered.
- 2026-12-19 01:40 EST — MLOOP49: fleet_of_one ALL PASS; first-action 20 runs 19/20 median 1251 ms p90 1439 ms (1 model API timeout). Under-1-s desktop target not met (model ~0.8-0.9 s to first token).
- 2026-12-19 01:42 EST — MLOOP50: picture-mode pending reset test added (12 picture tests); live desktop re-check 3/3 frames, 0 errors.
- 2026-12-19 01:40 EST — MLOOP51: join_check.sh PASS path verified against local dispatcher (PASS, exit 0).
- 2026-12-19 01:40 EST — MLOOP51 final state for handoff: all packages done, requests 0 open, tests 133/394 green, stock evals green x3, probes measured. Night launcher restarts a fresh session; resume from STATUS Resume note.
- 2026-12-19 01:58 EST — MLOOP52: launch trims (mac_ax pid poll 0.02 s, no post-window sleep) -> overhead -40/-50 ms; first-action 20/20 median 1305 ms p90 1620 ms; fixed offline test posting a real mouse event; request #15 (runner takeover clear); tests 134/395 green.
- 2026-12-19 02:20 EST — MLOOP53: save-sheet path typing 2822 -> 1569-1813 ms; tuning 4/4, held-out 2/2 (median wall 15.22 -> 11.31 s); tests 134/396 green.
- 2026-12-19 02:25 EST — MLOOP54: save sheet observe 470 -> 50-60 ms (skip AXBrowser), cmd+s/Save polled; t54 12.6 -> 8.08 s; tuning 4/4, held-out 2/2; tests 134/396 green.
- 2026-12-19 02:45 EST — MLOOP55: merged e840869 (#15 takeover clear answered); tests 134/397; tuning 4/4, held-out 2/2 median 9.70 s; live 3/3 frames; picture grid 36/36, phone 11/33 (locate not_found intermittent -> request #16).
- 2026-12-19 02:35 EST — MLOOP56: picture_probe --surface phone re-run 35/35 hits, 1 not_found, median 1317.9 ms (MLOOP55's 24 not_found was intermittent locate answers); added --surface flag.
- 2026-12-19 02:45 EST — MLOOP57: merged aca250f; first-action 20/20 median 1245.5 ms p90 1427 ms; TextEdit type 312 -> 15-44 ms (poll AXValue); skip_role test added; tuning 4/4, held-out 2/2; tests 135/399 green.
- 2026-12-19 02:41 EST — MLOOP58: cmd+n polls for new window (667 -> 207-215 ms); tuning 4/4, held-out 2/2 median wall 8.46 s (h11 8.41 s, h12 8.51 s); tests 135/399 green.
- 2026-12-19 02:46 EST — MLOOP59: merged eb9ee3f (#16 locate retry answered); tests 135/400; tuning 4/4; held-out x3: 1/2, 1/2, 2/2 (h12 planner loop after correct save; h11 relative path refused); request #17.
- 2026-12-19 02:49 EST — MLOOP60: probes re-run: click 20/20 (hold 64.9 ms), keys 11/11, takeover pause PASS, fleet_of_one ALL PASS, picture grid 34/36 (0 nf) phone 35/36 (0 nf) with locate retries.
- 2026-12-19 02:53 EST — MLOOP61: merged 0b2130f (#17 answered, requests 0 open); tests 135/401; tuning 4/4; held-out 2/2 twice (median wall 9.01 s, 7.85 s).
- 2026-12-19 02:56 EST — MLOOP62: picture lane probe 3/3 median 2030.1 ms (was 2330); tests 135 passed, tuning 4/4, held-out 2/2.
- 2026-12-19 02:59 EST — MLOOP63: merged b69e3c7; tests 135/401; tuning 4/4; held-out 2/2 median wall 9.21 s.
- 2026-12-19 03:00 EST — MLOOP64: docs/SETUP_MAC.md test counts refreshed (401 offline / 135 real) and picture_probe --surface + locate retry noted.
- 2026-12-19 03:04 EST — MLOOP65: merged 34019e3; added type-poll offline test; tests 136/402; tuning 4/4, held-out 2/2.
- 2026-12-19 03:10 EST — MLOOP66: first-action 20/20 median 1313.5 ms p90 1604 ms (model first token median 995 ms; overhead calc 393.5 / te 284.0 ms); tests 136, tuning 4/4, held-out 2/2; DECISIONS updated.
