# Mirx demo: shot list for your own voice (version 2, Sunday 6:14 PM)

Every number here was measured today; where something is not proven it says so. Record your own voice: an AI voice makes the entry ineligible. About 2 minutes 20 seconds.

| # | Screen | What you do | What you can truthfully say | About |
|---|---|---|---|---|
| 1 | Phone, with the three machines in view if you can | Open the cockpit, send one instruction to all machines | "This is Mirx: one control tower on my phone for my laptop, my Mac with my phone mirrored on it, and my DGX Spark. Every model choice is made by Fireworks Nexus Auto, and I see which model served each step and what it cost." Only say "three machines at once" if tonight's test showed it; otherwise show the laptop's three runners and say "three runners". | 25 s |
| 2 | Laptop, the strip at the bottom | Unmute (click the microphone or Ctrl+Alt+M), say "draw a monkey" | "By voice on the desktop: it plans the whole picture in one streamed call and starts drawing while the plan is still arriving." Measured with a typed request: first stroke 4.0 s, whole monkey 11.2 s (median of 3). Try your voice once before recording. | 20 s |
| 3 | Laptop | Start a drawing and grab the mouse | "If I take the mouse, it stops and waits for me." | 8 s |
| 4 | Spark | Play `FINAL_franco_deaths_review.mp4`: one card, its clip, then the patterns card | "On the Spark it reviews my own Dota replays, only my deaths. It finds each death in the replay by itself, clips it, and tells me what happened and what would have kept me alive." Patterns you can read out: 240 to 300 max hp on 5 of 8 deaths, under 400 damage killed me on 5 of 8, no Waveform in my last 20 seconds on 6 of 8. All nine death times were checked on proof sheets. | 30 s |
| 5 | Mac with the mirrored phone | Play `~/mirx/runs/subway/best_run.mp4` or a live run | "On my phone it plays Subway Surfers through iPhone Mirroring with keys: it jumps, rolls and changes lanes." Honest numbers: about 10 s a run at the median, best run 25 s. Do not say it plays well. | 15 s |
| 6 | Laptop: a Paint story GIF from `runs\story\` | Play one | "It painted every frame of this itself in Paint, one Nexus call per frame." 100 frames, five stories. The frames jump a little: each was planned on its own. | 12 s |
| 7 | Nexus dashboard | Scroll the usage chart and the model list | "All of it ran through the router: [your number] tokens this week, and the router chose among these models." | 12 s |
| 8 | The repo: `docs/fleet/planner/TO_SPARK.md` scrolling | Scroll | "The machines were run by notes in Git: a planner writes, each machine answers every few minutes, and nothing needs me to relay it." | 10 s |

Things not to say, because they are not true: that Subway Surfers is solved; that voice works end to end with your voice (until you have tried it); that the phone drove three physical machines (until tonight's test passes).

Where the files are: death video on the Spark at `~/mirx/runs/dota/review/FINAL_franco_deaths_review.mp4` (after the Spark writes DONE); Subway footage on the Mac at `~/mirx/runs/subway/best_run.mp4`; Paint stories on the laptop at `Downloads\mirx_planner\runs\story\`; the cockpit on the laptop at `http://127.0.0.1:8765`.
