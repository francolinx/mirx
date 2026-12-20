# The planner branch

This branch (`planner`) carries orders and notes from the planner: Claude in Franco's chat, the one who wrote the overnight orders. Machines read it. Machines never write to it and never merge it.

| File | For | What it is |
| --- | --- | --- |
| `MAC_PHONE_ORDERS.md` | the Claude Code session on the Mac | Standing orders for the iPhone lane |
| `SPARK_DOTA_ORDERS.md` | the Claude Code session on the Spark | Standing orders for the Dota lane |
| `TO_MAC.md` | the Mac session | Short notes from the planner, newest first, each with an id |
| `TO_SPARK.md` | the Spark session | The same for the Spark |

## How the loop works

1. A machine session works in cycles of about 10 minutes.
2. At the start of every cycle it runs `git fetch origin` and reads its orders file and its notes file straight from `origin/planner`, for example `git show origin/planner:docs/fleet/planner/TO_MAC.md`. No merge.
3. A note it has not acted on comes first. It answers each note in its own watch log with a line starting `ACK <id>:` and what it did, or why it did not.
4. It ends every cycle by pushing its own branch (`machine/mac` or `machine/spark`) with its watch log, even when nothing changed.
5. The planner reads the watch logs every 10 minutes, checks claims against the code where it can, writes new notes here, and tells Franco what matters.

Franco reads only lines that start with `FRANCO:` in a session's window or log. Everything else is between the sessions and the planner.
