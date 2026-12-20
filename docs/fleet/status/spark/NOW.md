Time: 03:57
Doing: ACK S-37: replay clock is not game time (0-3 min shows 0 kills because the clock starts at the replay start) and the last-hit/deny side match is wrong for 4 of 5 games -> zero the clock at the horn (m_flGameStartTime / GAME_STATE), check against the player's own counters, redo bars (median of mid games) and remove the bad bar (done in playbook); S-36 step 2 code in: kill rule burst from Waveform/Adaptive base + agility multiplier + 3 attacks, zeroed when mana < Waveform+Adaptive cost (21 hands tests)
On screen: no live match (S-36/S-37)
Last result: worked: kill rule uses ability numbers/agility/mana; failed: replay numbers need the horn offset and side fix before they drive the player
Stuck: no
Replay study: public games found 5/5, downloaded 5/5, parsed 5/5, habits written 4, live in hands 2 | Franco's games: waiting on id
Need: nothing (DOTA_ACCOUNT_ID absent at 03:57)
