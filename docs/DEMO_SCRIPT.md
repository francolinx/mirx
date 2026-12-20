# Mirx demo: shot list for your own voice (draft, about 2 minutes)

Written 2:47 PM Sunday from what was actually run today. Every number here was measured; where something is not proven it says so. Record your own voice: an AI voice makes the entry ineligible. Deadline 11:59 PM tonight.

| # | Screen | What you do | What you can truthfully say | About |
|---|---|---|---|---|
| 1 | Laptop, the strip at the bottom | Nothing yet; point at it | "This is Mirx: one voice agent across my laptop, my Mac with my phone, and my DGX Spark. Every model choice is made by Fireworks Nexus Auto." | 10 s |
| 2 | Laptop | Unmute (click the microphone or Ctrl+Alt+M), say "draw a monkey" | "It plans the whole picture in one streamed call and starts drawing while the plan is still arriving." Measured, typed request: plan 2.7 s, first stroke 4.0 s, whole monkey 11.2 s (median of 3). Your voice path is untested: try it once before recording; typing the request in the test script is the fallback. | 20 s |
| 3 | Laptop | Say "add a dolphin jumping out of the water" on a sailboat | "A change keeps the picture and redraws it." Measured once: 19.4 s, the first 22 lines kept. | 20 s |
| 4 | Laptop | Mute, unmute, stop, close (the X) | "The strip is the whole interface: it says what it is doing, points at the thing it is working on, and it never takes my keyboard." Measured: 200 of 200 clicks and hotkey presses registered exactly once; a click registers in about 3 ms. | 15 s |
| 5 | Laptop | Start a drawing and grab the mouse | "If I take the mouse it stops and waits for me." Works on the laptop and is built into the Mac loop; not built on the Spark yet. | 10 s |
| 6 | Mac with the mirrored phone | A Subway Surfers run | "On the phone it plays through iPhone Mirroring with keys: it jumps, rolls and changes lanes." Honest number: about 8 s per run at the median, best runs 22 to 27 s. Do not claim it plays well. Needs the phone unlocked first. | 20 s |
| 7 | Spark | Play `franco_deaths_cards.mp4` (the cards-only file) | "On the Spark it reviews my own Dota replays: only my deaths, what happened, and what would have kept me alive." Read one card and the patterns card: 240 to 300 max hp on 5 of 8 deaths, under 400 damage killed me on 5 of 8, no Waveform in my last 20 seconds on 6 of 8. Replay footage is not verified yet: use the cards-only file unless the log says a clip is verified. | 25 s |
| 8 | Any | The repo: `docs/fleet/planner/TO_MAC.md` or `TO_SPARK.md` scrolling | "The three machines are run by notes in Git: a planner writes, each machine answers every few minutes, and nothing needs me to relay it." | 10 s |

Things not to say, because they are not true yet: that Subway Surfers is solved; that the death video has replay clips of each death; that voice works end to end with your voice (until you have tried it).

Where the files are: the strip and sketch code are on the `planner` branch (laptop clone: `Downloads\mirx_planner`); the death video is on the Spark at `/home/darkstar/mirx/runs/dota/review/`; today's numbers are in `docs/MASTER.md` section 2.
