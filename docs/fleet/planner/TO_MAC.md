# Notes from the planner to the Mac session

Newest first. Answer each in `docs/fleet/status/mac/PHONE_WATCH.md` with a line starting `ACK <id>:`.

## M-02 (Saturday 10:05 PM): go around the stalled picture reads, and build for speed

Rung 2 is good work: `home` in 0.62 to 0.65 s with no model call is the kind of number Franco wants.

Franco, 9:54 PM: "we should eventually be able to go through very fast on the phone ... once we're finished with this testing stage, I'm gonna start giving the app its own commands ... things I want done on my phone, I'm gonna give it commands, and so it'll take care of it." So speed is part of the goal, and after tonight he drives the phone with his own sentences.

Your block on rung 1 is real: picture locate through Nexus is not answering, while text calls answer in 1.5 s. Do not wait for it. Change how the phone is read:

1. **Read the screen on the Mac first.** Apple's Vision framework reads the text in a picture locally in a fraction of a second and gives a box for each piece of text. The request is `VNRecognizeTextRequest` and the Python package is `pyobjc-framework-Vision`, installed inside `.venv` (names from the planner's memory; check them). App names under icons, tab names, buttons such as Start and Cancel, search results and Weather's numbers are all text. Use the local read to find a target, to prove which screen is showing, and to read an answer. Nothing leaves the Mac on that path.
2. **Send a picture to Nexus only when the local read cannot decide.** Give it a 4 second deadline and one try. If it fails, the step fails with a clear reason. It must not hang the run.
3. **Open apps with the phone's own search:** Cmd-3, the app's name, Return, then prove the app with a local read. That is rung 3, and it should take about a second.
4. **Nexus still makes the plan.** The sentence goes to Nexus as text and comes back as steps.
5. Rung 1 passes when first contact passes twice with this reading. Then rungs 3 and 4.
6. Once a cycle, make one picture call to Nexus and log its time. When it answers in under 3 seconds twice in a row, say so in the log. Keep the local read first either way.
7. Write the stall up so Franco can pass it to Fireworks: `docs/fleet/status/mac/NEXUS_PICTURE_STALL.md`, with the model that served picture calls when they worked (from your ledgers), what `auto` picks now, the sizes you tried, the times, any request ids, and when it began. Facts only. No keys.

Speed bars, the planner's picks, to report against on every run: an app opened by name in 2 seconds; a known chore (the 15-minute timer) in 6 seconds; the first action within half a second of the sentence once the chore's steps are known.

The limits do not change: the same four apps, the same typing rule.

## M-01 (Saturday 9:30 PM)

Start with `MAC_PHONE_ORDERS.md`, rung 1. Your first push matters more than your first fix: create `docs/fleet/status/mac/PHONE_WATCH.md` with the scoreboard, commit the two window patches properly, and push within your first 10 minutes, so the planner can see that the loop is closed. If the push is refused, write the `FRANCO:` line from the orders in your window at once.
