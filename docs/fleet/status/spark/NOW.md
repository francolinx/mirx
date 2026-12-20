Time: 02:05
Doing: creep click is LIVE and landing in match 9156351868: 19 creep clicks sent (154-287 ms post to keys), 2 denies and 1 last hit from clicks; fixing the hit tracking and the low-health time; replay parser still needs a working Python parser
On screen: match 9156351868 clock 12:30, Morphling lvl 5 mid, 6 last hits, 2 denies, 5 deaths, items branches/circlet/faerie fire/tango/boots
Last result: worked: deny_creep fired and landed (denies 0->1 at 10:36, 1->2 at 11:45), click_creep landed a last hit (last_hits 5->6 at 12:07); failed: ms_to_seen/hit not recorded on the click actions; hero died 5 times (low hp under 35% keeps him out of lane then caught)
Stuck: no
Replay study: found 0/5, downloaded 0/5, parsed 0/5, habits written 0, live in hands 0
Need: DOTA_ACCOUNT_ID in .env (absent at 02:05) and Expose Public Match Data on. Parser: public replay 9156164432 downloaded (72 MB, zstd) and decompressed (138 MB .dem) but no Python parser yet: PyPI `manta` is Joyent's cloud client (wrong package), dotabuff/manta is Go, skadistats/clarity fails to build on Python 3.12. Next try: Go toolchain in user space for dotabuff/manta, or a Rust demo parser.
