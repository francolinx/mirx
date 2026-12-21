# Dota 2 controls on the Spark (dummy account, local bot lobbies only)

Read 19 December 2026 at 22:25 from the active account's key file
(`Steam/userdata/128122372/570/remote/cfg/dotakeys_personal.lst`, preset "ARROW"),
`user_keys.vcfg`, `user_convars.vcfg` and the in-game Settings pages (Hotkeys, Game > Unit Orders,
Camera, Shop, Courier Auto Deliver, Miscellaneous), through `scripts/linux/dota_desktop.py`.
Franco approved changing Dota's own options and key bindings on this dummy account (planner note S-05).
The machine-readable copy the hands load is `runs/dota/controls.json`.

## Bindings the hands use

| Action | Key |
| --- | --- |
| Morphling (read from the HUD in match 9156111860, 22:38) | Waveform Q, Adaptive Strike W, Attribute Shift D (agi) / F (str, one shared level), Morph R; E is empty |
| Learn ability (then the ability key) | G; Ctrl + ability key also learns |
| Upgrade talents / left / right / attributes | U / 1 / 2 / 3 |
| Select hero / courier / courier burst | F1 / F2 / F3 |
| Deliver items (courier) | Space (Space is also bound to camera follow in `user_keys.vcfg`) |
| Attack move / move / hold / stop | A / M / 2 / S |
| Items slots 1-6, neutral, TP | Z X C V B, 5, T |
| Open shop / purchase quickbuy / purchase sticky | Tab / **F9** / F8 |
| Console | `\` |
| Move or attack (mouse) | right button; left button selects |

## Changes made (old -> new, why)

| Option | Old | New | Why |
| --- | --- | --- | --- |
| Hotkeys > Shop > Purchase Quickbuy | MWHEELDOWN | F9 | one keyboard press buys the quick-buy item without touching his mouse; a wheel scroll could buy by accident |
| Game > Unit Orders > Auto Attack | Always | Never | the hero swings only when told: last hits need it (S-05) |
| Game > Camera > Edge Pan | on | off | a pointer near the window edge must not move the camera the hands aim with |
| Game > Camera > Center Camera on Hero on Respawn | off | on | the camera is back on the hero after a death without a key |
| Game > Shop > Shop Search Gets Focus On Open | off | on | Tab then typing an item name searches at once (0b buy path) |
| Game > Courier Auto Deliver > starts enabled for Regular games | off | on | bought items reach him without a deliver key |
| Game > Miscellaneous > Enable console | off | on | `\` opens the console for `dota_bot_reload_scripts` in cheat lobbies |

Saved by Dota at 22:27:26 (`user_convars.vcfg`: `dota_player_units_auto_attack_mode 0`,
`con_enable true`, `dota_shop_search_autofocus true`, `dota_courier_autodeliver true`;
`dotakeys_personal.lst`: `PurchaseQuickbuy F9`).

## Camera on the hero (S-08 item 1)

`user_keys.vcfg` binds Space to `+dota_camera_follow`. What worked in match 9156123833: open the
console (`\`), type `dota_camera_lock 1`, Enter, close the console (`\`). Checked with no model:
after the command the hero's health bar stayed at the centre of the window (about 800, 380 on the
1600x900 window) while `xpos`/`ypos` changed walking up mid. The hands send this at the start of a
match and after every respawn (`hands.camera_lock_events()`). Typing it with the console not open
hit a hotkey and paused the game (P), so the console is opened and given 300 ms first.

## Stray-typing guard (S-21, 01:41)

In Settings > Hotkeys (Pause, Chat), saved by Dota at 01:41:20:

| Hotkey | Old | New | Why |
| --- | --- | --- | --- |
| Pause | P | F12 | a typed letter ("boots of speed") paused the game twice |
| Chat to Team | Enter | F10 | a stray Enter opened chat and swallowed later keys |
| Chat to Everyone | Shift+Enter | Shift+F10 | same |
| Chat Wheel 1 / 2 | Y / K | Home / End | letters the hands type ("magic stick" has K) |
| Hero Chat Wheel | K | Delete | same |

Enter is now free for console commands and shop buy; the hands never send F10-F12, Home, End or
Delete.

## Left as found

Quickcast abilities off; Right-Click Allies = To Deny (right-click on an allied creep denies);
camera zoom disabled; Toggle Autoattack Automatically on; Smart Attack Move on; Teleport requires
hold/cancel to stop on; camera speed 8000.

Not changed and never touched: the store, Dota Plus, account and Steam settings, matchmaking.
