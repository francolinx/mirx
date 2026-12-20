Time: 02:21
Doing: S-27 parser proven: Go 1.27.5 in ~/go-sdk, dotabuff/manta built as runs/dota/tools/mirxdump_bin, parsed the 138 MB public pro replay 9156164432 (exit 0); next: hook combat log + hero entity fields for last hits/denies/toggles; creep click running in match 9156351868
On screen: match 9156351868 clock 26:48, Morphling lvl 10 at (-879,-614) mid, 22 last hits, 3 denies, hp 1510
Last result: worked: deny_creep (320 ms) and click_creep (171 ms) acts firing, Faerie Fire heal 23->189 hp, last hits 22; failed: click hit flags not recorded live
Stuck: no
Replay study: found 0/5, downloaded 0/5, parsed 0/5, habits written 0, live in hands 0 (parser proven on a public replay; his 5 games wait on the id)
Need: DOTA_ACCOUNT_ID in .env (absent at 02:21) and Expose Public Match Data on
