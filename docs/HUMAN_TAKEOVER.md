# When the person takes over

**The rule for every machine, at the core: when a person takes the mouse or keyboard, the agent backs off at once and stays passive until the person is done.** The requirement, in the maintainer's words: "it's constantly fighting me... anytime when it detects a human in the loop intervention with their mouse, it should always back off. It should always be passive when the human has taken over."

How every loop that sends input must behave:
1. **Detect.** Before every input it sends, compare the pointer's position with where the agent itself last left it; a difference of more than 3 px that the agent did not make is the person. Also count any real key or mouse-button event that the agent did not send (macOS: an event tap / CGEventSource seconds-since-last-event for the HID state versus the agent's own posted events; Linux: the pointer position check plus XInput / libinput events if available; Windows: the existing guards.TakeoverWatch).
2. **Back off at once.** Send nothing more: no click, key, drag or pointer move, and do not finish a drag in progress beyond releasing the button. Do not move the pointer back. Do not bring a window forward.
3. **Stay passive** until there has been no input from the person for 5 seconds (configurable). Never time out into resuming while they are still moving.
4. **Say so** in the status (strip / NOW.md / terminal): "You have the mouse. Waiting." and when it resumes: "Resuming."
5. **Resume safely:** take a fresh screenshot and re-decide from the current screen; never replay the action that was interrupted from memory. A game run that was interrupted is marked "interrupted by the person" and not counted in medians.
6. This applies to the play loops, the probes, the replay clicks and any recovery step (relaunch, dismiss) alike. Screen reading and recording may continue; only input stops.

Status by machine:
- **Laptop (Windows): in place on both input paths.** `guards.TakeoverWatch` reads only the "injected" flag of low-level mouse and keyboard events (never which key). Drawing (sketch_win.py) stops mid-stroke and waits until the person has been still for 5 s, with no time-out; a task run by the executor ends in the state "paused_by_user" and the strip says "Paused: you took the mouse or keyboard."
- **Mac: wired.** `MacTakeoverWatch` (`src/mirx/agents/mac_takeover.py`) is started by the PyObjC backend (`src/mirx/agents/mac_ax.py:134`); every click, key, drag and scroll calls `guard_input()` first and raises `HumanTakeover`, and the Subway loops catch it and `wait_for_human()` until the person has been still for 5 s.
- **Spark (Linux): not built.** `TakeoverWatch` is a no-op off Windows; the Linux agent checks the pointer position before every click.
