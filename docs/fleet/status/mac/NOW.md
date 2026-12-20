Time: 10:50
Doing: tried reverting decision+reader to the MLOOP96 version (median 10.1 s): replay FAILS 3/5 (it sends LEFT at -3688/-3690 into the parked train in 4c2a58c0b3/dc01ceeb4e and LEFT at -1661 in 471d2e2dbc), so M-39 stays (replay 5/5 PASS). Tried the Down key on a clean stretch (new --wait-free in phone_subway_keys.py): no clean stretch found within 12 s and the tap landed on the Continue? screen (invalid test, sheet keys_e85720c29e_Down_30.jpg shows the menu)
On screen: Subway Surfers after the key test (menu)
Last result: version table unchanged: MLOOP96 10.1 s (fails replay), MLOOP97 6.65 s, MLOOP99 6.6 s, MLOOP101 6.3 s, MLOOP103 (M-39) 8.85 s best 16.2 s (642) replay 5/5
Stuck: no; next: keep M-39 and try the next idea: make the down roll land (the drag down lands 0/4) - e.g. longer drag for down, or the Down key once a clean test works; run 6 after the change
Need: nothing
