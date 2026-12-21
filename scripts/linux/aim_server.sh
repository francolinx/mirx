#!/usr/bin/env bash
# Local Deixis grounding server (eyes): llama-server on 127.0.0.1:8459 only.
#   scripts/linux/aim_server.sh start|stop|status
# Env: AIM_PORT (8459), AIM_MODEL_DIR (~/mirx/models/Deixis-0.8B), AIM_LLAMA_SERVER
#      (default ~/mirx/third_party/llama.cpp/build/bin/llama-server)
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
port="${AIM_PORT:-8459}"
mdir="${AIM_MODEL_DIR:-$root/models/Deixis-0.8B}"
bin="${AIM_LLAMA_SERVER:-$root/third_party/llama.cpp/build/bin/llama-server}"
pidfile="$root/runs/dota/aim_server_${port}.pid"
log="$root/runs/dota/aim_server_${port}.log"

running() { [ -f "$pidfile" ] && kill -0 "$(cat "$pidfile")" 2>/dev/null; }

case "${1:-status}" in
  start)
    if running; then echo "aim server already running (pid $(cat "$pidfile")) on 127.0.0.1:$port"; exit 0; fi
    [ -x "$bin" ] || { echo "no llama-server at $bin (build llama.cpp with CUDA in third_party/llama.cpp)"; exit 1; }
    [ -f "$mdir/Deixis-0.8B-Q8_0.gguf" ] || { echo "missing $mdir/Deixis-0.8B-Q8_0.gguf"; exit 1; }
    [ -f "$mdir/mmproj-Deixis-0.8B-F16.gguf" ] || [ -f "$mdir/mmproj-Deixis-0.8B-F16.gguf" ] || {
      echo "missing $mdir/mmproj-Deixis-0.8B-F16.gguf"; exit 1; }
    mkdir -p "$root/runs/dota"
    nohup "$bin" -m "$mdir/Deixis-0.8B-Q8_0.gguf" --mmproj "$mdir/mmproj-Deixis-0.8B-F16.gguf" \
      --host 127.0.0.1 --port "$port" -ngl 99 -c 4096 --temp 0 --reasoning-budget 0 --no-webui \
      > "$log" 2>&1 &
    echo $! > "$pidfile"
    for _ in $(seq 1 60); do
      if curl -s -m 2 "http://127.0.0.1:$port/health" | grep -q '"ok"'; then
        echo "aim server up on 127.0.0.1:$port (pid $(cat "$pidfile"))"; exit 0
      fi
      sleep 1
    done
    echo "aim server did not become healthy; see $log"; exit 1
    ;;
  stop)
    if running; then kill "$(cat "$pidfile")" 2>/dev/null || true; sleep 1; fi
    rm -f "$pidfile"; echo "aim server stopped"; ;;
  status)
    if running && curl -s -m 2 "http://127.0.0.1:$port/health" | grep -q '"ok"'; then
      echo "aim server running on 127.0.0.1:$port (pid $(cat "$pidfile"))"
    else echo "aim server not running"; exit 1; fi ;;
  *) echo "usage: aim_server.sh start|stop|status"; exit 2 ;;
esac
