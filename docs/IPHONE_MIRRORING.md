# iPhone Mirroring: plan for the Mac agent

The iPhone is driven through macOS's **iPhone Mirroring** window on the Mac Mini. The mirror is a video stream of the phone: it exposes **no accessibility tree**, so text-first observation is not available for it. This plan therefore depends on image turns, and WP01 measured that Nexus Auto reads them.

## What WP01 measured (17 December 2026, live)

- 5 of 5 image calls on `auto` were read correctly (a 96x48 PNG drawn in code: blue button, white square label, right side). Served model: `deepseek-v4p1-flash-1214-ultrafast`, about 0.7–1.2 s per call, ~170–270 completion tokens.
- With a tiny token cap (80) the served model spent the whole budget reasoning and returned empty text; with 600+ tokens and `reasoning_effort=low` every call worked.

So the screenshot path is enabled **behind a flag**: `fleetdive.agents.screenshot.observe_image(router, png_bytes, hint=...)` sends one PNG to `auto` (kind `decide`) and returns `{"app", "elements": {"#1": "Button: Send at (120,340)"}, "text"}`. It is off by default; the Mac agent uses it only when the accessibility observation is empty (i.e. inside the mirroring window).

## How the Mac agent would drive the mirroring window

1. On the Mac Mini, set up the `fleet` account (docs/SETUP_MAC.md) and pair iPhone Mirroring once by hand with a phone that has nothing sensitive on its lock screen. Keep Banking, Wallet and Password apps on the forbidden list in `config/policy.toml`.
2. The agent launches or focuses the iPhone Mirroring window (`open -a "iPhone Mirroring"`), records its window id in the allow-list, and captures the window with `screencapture -l <window-id> frame.png` only when the frame changed (change-gated frames: compare a hash of the PNG).
3. Observe: `observe_image(router, png_bytes, hint="iPhone home screen")` → numbered controls with (x, y) coordinates.
4. Act: `click #N` → move the pointer to the element's (x, y) inside the window and click (`cliclick c:x,y` or Quartz CGEvent); `type #N "text"` → click the field, then type; `scroll` → scroll wheel event; `press` → key events. Every command still passes the policy gate, so `send`, `delete` wait for approval on the phone and never-do rules block.
5. The mirrored phone must stay locked while it is controlled, which is why a second phone is the cockpit.

## Costs and limits

- Each observation is an image turn: ~270 prompt tokens plus ~200–400 completion tokens in WP01's test, i.e. roughly one order of magnitude more tokens than a Practice Office text observation. Use change-gated frames and observe only after an action changed the screen.
- Image turns were measured on a synthetic 96x48 PNG, not on a real phone screenshot; dense phone screens may be read less reliably. If they misroute or misread, fall back to text-only and use the mirror only for verification snapshots (the cut line in docs/HANDOFF.md).
- Not tested: the mirroring window itself, `screencapture`, Quartz clicks. Everything above the screenshot path (`observe_image`, `parse_screen`) has offline tests and was run live once through `auto`.

## Five sample phone tasks (tedious by hand, safe to demo)

1. **Unsubscribe from marketing texts**: open Messages, find the list of marketing senders, reply STOP to each one, one by one (each send asks for approval on the cockpit phone).
2. **Delete duplicate screenshots**: open Photos → Screenshots album, pick duplicates of the same image and delete them — approval required before each delete.
3. **Turn off notifications for five apps**: Settings → Notifications, find each app in the list and toggle it off.
4. **Sort the home screen**: move every game icon into one folder (click-and-hold, drag).
5. **Add six calendar events from a pasted schedule**: Calendar → new event for each line of the schedule (title, date, time).
