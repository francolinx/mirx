#!/usr/bin/env bash
# Night launcher for the Mac and the Spark (also works for the hub on a Unix shell).
#
# Usage, from the repository folder:   bash scripts/night.sh mac      (or: spark, hub)
#
# What it does:
#   1. Proves the builder can act unattended (it must create runs/smoke_ok.txt). If it cannot,
#      it says so and falls back to one ordinary session, which does not restart by itself.
#   2. Starts the builder on its overnight orders and starts it again whenever it exits,
#      until 8 AM local time or until the file runs/STOP exists.
# Stop it: press Ctrl+C in this terminal, or `touch runs/STOP` from another one.

ROLE="${1:?give the role: mac, spark or hub}"
UPPER="$(printf '%s' "$ROLE" | tr 'a-z' 'A-Z')"
mkdir -p runs
rm -f runs/STOP
LOG="runs/night_${ROLE}.log"
BUILDER_LOG="runs/night_${ROLE}_builder.log"

say() { echo "[night $ROLE] $(date '+%Y-%m-%d %H:%M:%S')  $*" | tee -a "$LOG"; }
trap 'say "stopped by Ctrl+C"; exit 130' INT

if ! command -v claude >/dev/null 2>&1; then say "FAILED: the claude command was not found in this terminal."; exit 1; fi
if [ "$(uname)" = "Darwin" ]; then caffeinate -dimsu -w $$ & fi

if [ "$ROLE" = "hub" ]; then
  PROMPT="Read docs/fleet/OVERNIGHT.md and docs/fleet/OVERNIGHT_HUB.md and follow them until the stop time. Start now."
else
  PROMPT="Fetch origin and merge origin/main into your branch. Then read docs/fleet/OVERNIGHT.md and docs/fleet/OVERNIGHT_${UPPER}.md and follow them until the stop time. Start now."
fi

rm -f runs/smoke_ok.txt
say "smoke check: asking the builder to write one file with nobody approving"
claude -p "Create the file runs/smoke_ok.txt containing the single word ok. Then run the command: git log -1 --oneline and show its output." --permission-mode auto
if [ ! -f runs/smoke_ok.txt ]; then
  say "SMOKE CHECK FAILED: the builder could not write a file unattended."
  say "Falling back to one ordinary session. It works, but it will NOT restart by itself. Tell Claude in the chat that this happened."
  claude "$PROMPT" --permission-mode auto
  exit 1
fi
say "smoke check passed"

n=0
now_s=$(date +%s)
h=$(date +%H); m=$(date +%M); s=$(date +%S)
today_8=$(( now_s - (10#$h * 3600 + 10#$m * 60 + 10#$s) + 8 * 3600 ))
if [ "$today_8" -le "$now_s" ]; then today_8=$(( today_8 + 86400 )); fi
STOP_AT=$today_8
say "night loop will stop at $(date -d "@$STOP_AT" '+%Y-%m-%d %H:%M' 2>/dev/null || date -r "$STOP_AT" '+%Y-%m-%d %H:%M' 2>/dev/null || echo "$STOP_AT epoch") or when runs/STOP exists"
while [ ! -f runs/STOP ] && [ "$(date +%s)" -lt "$STOP_AT" ]; do
  n=$((n + 1))
  start=$(date +%s)
  say "launch $n"
  claude -p "$PROMPT" --permission-mode auto --verbose 2>&1 | tee -a "$BUILDER_LOG"
  mins=$(( ( $(date +%s) - start ) / 60 ))
  say "builder exited after ${mins} min"
  if [ "$mins" -lt 2 ]; then
    say "short run: waiting 2 minutes before the next launch"
    sleep 120
  else
    sleep 15
  fi
done
say "night loop ended (8 AM or runs/STOP)"
