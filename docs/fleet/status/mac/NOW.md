Time: 15:30
Doing: tried a chevron height guard (short crimson box < 35 px = bar on posts -> UP): the two mis-called bars (09ae2969cd_death_48 h 24, 0780bddd59_death_64 h 20) then read "low", but the true chevron-down barrier in c4b4c9f74c (h 46 at -1529, ~35-40 at the decision frame -1603) flipped to "chevrons up" -> replay FAIL -> reverted (replay 5/5 PASS). Measured: bars white 0.03-0.05, panel white 0.16; the vote sign on the true panel is -4.8 at -1529 (flips). 3 runs: eab4da14ef 5.1 s 134 (2 actions, cleared 2); b500a09347 7.3 s 259 (7 actions, cleared 5, hit 2, rolls 0/2); 3d8096406a 7.3 s 245 (4 actions, cleared 4, hit 0, rolls 0/2)
On screen: Subway Surfers after run 3d8096406a (Continue? -> menu)
Last result: rolls are now being sent via key 125 (0/2, 0/2) but the confirm rule cannot see a roll (blob height 1-3 px, 0.7*height is 1 px) -> they are logged "landed no" even if they land
Stuck: no; next: the down confirmation should not use the blob height; treat a roll as landed if no crash follows within ~0.4 s (or leave it unconfirmed)
Need: nothing
