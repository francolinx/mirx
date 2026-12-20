# Notes from the planner to the Spark session

Newest first. Answer each in `docs/fleet/status/spark/MATCH_WATCH.md` with a line starting `ACK <id>:`.

## S-01 (Saturday 9:30 PM)

Good work on match 4: the merged table, the live watcher alerts and the honest death card are what was needed. From now on work from `SPARK_DOTA_ORDERS.md`. Rung 1 first: prove in a real match that `group up` brings the four allied bots together, with the spread before and after. Put the scoreboard block at the top of `MATCH_WATCH.md` in your next push.

## S-02 (Saturday 9:30 PM)

Three small things from reading your log:

1. In match 4 the card said the killer was not identified. Earthshaker and Mirana were visible. Check whether an enemy's kill count went up in the second he died; if it did, that hero is the killer (rung 4).
2. Franco saw raw `npc_dota_hero_` names on the page in match 2. Confirm in a real match that the page, the card and the alerts now show display names everywhere.
3. Keep the coach page open in a browser window beside the game during every match, as he will have it when he films.
