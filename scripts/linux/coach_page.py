"""Dota coach page for the Spark: one local service on 127.0.0.1 that hosts the GSI receiver, the
strategist bridge and a big readable status page to sit beside the game in a recording.

- Game State Integration posts to  http://127.0.0.1:<port>/gsi?token=<GSI_TOKEN>
- Bot script asks for an intent    http://127.0.0.1:<port>/intent   (header X-Bot-Token: <BOT_TOKEN>)
- Page (no token, loopback only)   http://127.0.0.1:<port>/
- Death cards page                 http://127.0.0.1:<port>/deaths
- Death clip (relative to /deaths) http://127.0.0.1:<port>/death_<n>.webm|mp4
- Machine-readable status          http://127.0.0.1:<port>/status

The page shows the latest tip, the current team intent, the game clock, how fast each strategy
decision came back (last, median and per decision), and for each model call the served model,
tokens and cost. It reads only the local receiver state and the local bridge stats.

Configuration (environment, or .env):
- GSI_TOKEN / BOT_TOKEN: loopback demo defaults `mirx-gsi` / `mirx-bot` when unset; set your own
  in .env to match gamestate_integration_mirx.cfg and strategy_bridge.lua.
- CAPTAIN_LABEL: label shown for the voice-captain override (default matches the bridge's
  DEFAULT_CAPTAIN_LABEL); the bridge's decider label uses the same variable.
- MIRX_CAPTAIN_TOKEN: optional token for POST /captain. When set, the request must carry it in the
  `X-Captain-Token` header or the `?token=` query parameter; when unset the route is open (loopback
  only, as before).

    GSI_TOKEN=... BOT_TOKEN=... .venv/bin/python scripts/linux/coach_page.py --port 8780
"""

from __future__ import annotations

import argparse
import json
import os
import re
import threading
import time
from pathlib import Path

from fastapi import Body, FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota import bridge, coach, gsi, memory  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.router import Router  # noqa: E402

CAPTAIN_RULES = [
    (r"\bgroup(?:\s+up)?\b|\bteam\s*fight\b|\bassemble\b", "group"),
    (r"\bpush(?:\s+(?:mid|middle|lane|the\s+lane|top|bot))?\b", "push_lane"),
    (r"\bdefend\b|\bdefence\b|\bdefense\b", "defend"),
    (r"\b(?:go\s+)?roshan\b|\brosh\b|\bobjective\b", "attempt_objective"),
    (r"\bback(?:\s+off)?\b|\bretreat\b|\bfall\s+back\b", "retreat"),
    (r"\bfarm(?:ing)?\b", "farm"),
]


def captain_label() -> str:
    """Label for the captain override, from CAPTAIN_LABEL (default matches the bridge)."""
    return bridge.captain_label_from_env()


def parse_captain(text: str) -> str | None:
    """Map a spoken or typed captain phrase to one of the six intents with no model call."""
    norm = re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()
    if not norm:
        return None
    for pattern, intent in CAPTAIN_RULES:
        if re.search(pattern, norm):
            return intent
    return None


PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Mirx Dota coach</title>
<style>
 body { margin: 0; background: #101418; color: #f2f5f7; font-family: system-ui, sans-serif; }
 .wrap { padding: 26px 34px; display: grid; grid-template-columns: 1.25fr 1fr; gap: 26px; }
 .big { font-size: 64px; font-weight: 800; line-height: 1.1; }
 .label { font-size: 19px; color: #8fa3b3; text-transform: uppercase; letter-spacing: 1px; margin-top: 16px; }
 .tip { font-size: 42px; font-weight: 700; color: #ffe07a; margin-top: 6px; }
 .intent { font-size: 56px; font-weight: 800; color: #7fe0a8; margin-top: 6px; }
 .clock { font-size: 72px; font-weight: 800; font-variant-numeric: tabular-nums; }
 .speed { font-size: 44px; font-weight: 800; color: #8cc8ff; margin-top: 6px; font-variant-numeric: tabular-nums; }
 table { width: 100%; border-collapse: collapse; font-size: 18px; margin-top: 8px; }
 td, th { text-align: left; padding: 5px 7px; border-bottom: 1px solid #26313a; }
 .small { font-size: 16px; color: #8fa3b3; }
 .botline { font-size: 24px; font-weight: 600; color: #cfe3f2; margin-top: 4px; font-variant-numeric: tabular-nums; }
 .botline.on { color: #7fe0a8; }
 .botline.off { color: #ff9a8a; }
 .decider { font-size: 34px; font-weight: 800; color: #7fe0a8; margin-top: 4px; }
 .decider.captain-override { color: #ffb86b; }
 .captain { display: flex; gap: 8px; margin-top: 8px; }
 .captain input { flex: 1; font-size: 22px; padding: 8px 10px; background: #1b232b; color: #f2f5f7;
                  border: 1px solid #33414d; border-radius: 6px; }
 .captain button { font-size: 20px; padding: 8px 14px; background: #263542; color: #f2f5f7;
                   border: 1px solid #3d5263; border-radius: 6px; cursor: pointer; }
 .captain button.listening { background: #8a3b2e; }
</style></head>
<body><div class="wrap">
 <div>
  <div class="label">Latest tip</div><div class="tip" id="tip">-</div>
  <div class="label">Current team intent</div><div class="intent" id="intent">-</div>
  <div class="label">Game clock</div><div class="clock" id="clock">-</div>
  <div class="label">Deciding</div><div class="decider" id="decider">Nexus</div>
  <div class="label">Voice captain (say or type: push mid, defend, group up, go Roshan, back, farm)</div>
  <div class="captain">
   <button id="mic" type="button">Speak</button>
   <input id="captainText" placeholder="e.g. group up" autocomplete="off">
   <button id="captainSend" type="button">Send</button>
  </div>
  <div class="small" id="captainMsg"></div>
  <div class="label">Decision speed (last / median)</div><div class="speed" id="speed">-</div>
  <div class="label">Bots</div><div class="botline" id="botline">-</div>
  <div class="label">Game state</div><div class="botline" id="gameline">-</div>
  <div class="small" id="meta"></div>
 </div>
 <div>
  <div class="label">Strategy decisions</div>
  <table><thead><tr><th>clock</th><th>strategy</th><th>source</th><th>came back</th><th>served model</th></tr></thead>
  <tbody id="decisions"></tbody></table>
  <div class="label">Model calls</div>
  <table><thead><tr><th>call</th><th>served model</th><th>tokens</th><th>cost</th><th>ms</th></tr></thead>
  <tbody id="calls"></tbody></table>
  <div class="small">Mirx · local receiver + bridge · 127.0.0.1</div>
 </div>
</div>
<script>
const CAPTAIN_LABEL = "Franco";
function fmtClock(s){ if(s===null||s===undefined) return '-'; s=Math.floor(s); const neg=s<0; s=Math.abs(s);
  return (neg?'-':'')+Math.floor(s/60)+':'+String(s%60).padStart(2,'0'); }
function fmtSec(s){ return (s===null||s===undefined) ? '-' : Number(s).toFixed(2)+' s'; }
function fmtAgo(s){ return (s===null||s===undefined) ? 'never' : Number(s).toFixed(1)+' s'; }
function esc(t){ return String(t).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c])); }
async function tick(){
  try {
    const s = await (await fetch('/status')).json();
    document.getElementById('tip').textContent = s.latest_tip ? s.latest_tip.text : 'waiting for a tip';
    document.getElementById('intent').textContent = s.intent || '-';
    const dec = document.getElementById('decider');
    if (s.decider === CAPTAIN_LABEL) {
      dec.textContent = CAPTAIN_LABEL + ' (override, ' + Math.ceil(s.override_remaining_s || 0) + ' s left)';
      dec.className = 'decider captain-override';
    } else {
      dec.textContent = 'Nexus';
      dec.className = 'decider';
    }
    document.getElementById('clock').textContent = fmtClock(s.clock);
    document.getElementById('speed').textContent = fmtSec(s.last_latency_s) + ' / ' + fmtSec(s.median_latency_s);
    const b = s.bot || {};
    const botEl = document.getElementById('botline');
    botEl.textContent = (b.connected ? 'connected' : 'not connected') +
      ' · last request ' + fmtAgo(b.last_request_age_s) + ' ago · ' + (b.requests_per_minute ?? 0) + ' req/min' +
      ' · last intent delivered: ' + (b.last_intent_delivered ? (b.last_intent_delivered.intent + ' (seq ' + b.last_intent_delivered.seq + ', ' + b.last_intent_delivered.source + ')') : '-');
    botEl.className = 'botline ' + (b.connected ? 'on' : 'off');
    const g = s.game_state || {};
    const gameEl = document.getElementById('gameline');
    gameEl.textContent = 'posts ' + (g.posts ?? 0) + ' · last post ' + fmtAgo(g.age_s) + ' ago';
    gameEl.className = 'botline ' + ((g.age_s !== null && g.age_s !== undefined && g.age_s <= 15) ? 'on' : 'off');
    document.getElementById('meta').textContent =
      'hero ' + (s.hero || '-') + ' · gold ' + (s.gold ?? '-') + ' · posts ' + s.posts +
      ' · strategy every ' + (s.strategy_interval_s ?? '-') + ' s' +
      (s.latest_tip ? ' · tip at ' + fmtClock(s.latest_tip.clock) : '');
    document.getElementById('decisions').innerHTML = (s.decisions || []).slice().reverse().map(d =>
      '<tr><td>' + fmtClock(d.clock) + '</td><td>' + esc(d.intent) + '</td><td>' + esc(d.source) +
      '</td><td>' + fmtSec(d.latency_s) + '</td><td>' + esc(d.served_model || '-') + '</td></tr>').join('');
    document.getElementById('calls').innerHTML = (s.calls || []).slice().reverse().map(c =>
      '<tr><td>' + esc(c.label) + '</td><td>' + esc(c.served_model || '-') + '</td><td>' + (c.tokens ?? '-') +
      '</td><td>' + (c.cost_usd === null || c.cost_usd === undefined ? 'not measured' : '$' + Number(c.cost_usd).toFixed(6)) +
      '</td><td>' + (c.latency_ms ?? '-') + '</td></tr>').join('');
  } catch (e) {}
}
async function sendCaptain(text){
  const msg = document.getElementById('captainMsg');
  if (!text.trim()) return;
  try {
    const r = await fetch('/captain', {method:'POST', headers:{'Content-Type':'application/json'},
                                       body: JSON.stringify({text: text})});
    const j = await r.json();
    if (j.ok) { msg.textContent = 'Captain call: ' + j.text + ' -> ' + j.intent + ' (' + CAPTAIN_LABEL + ' decides for ' + j.seconds + ' s)'; }
    else { msg.textContent = j.error || 'not understood'; }
  } catch (e) { msg.textContent = 'captain call failed'; }
  tick();
}
const capInput = document.getElementById('captainText');
document.getElementById('captainSend').onclick = () => { sendCaptain(capInput.value); capInput.value = ''; };
capInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') { sendCaptain(capInput.value); capInput.value = ''; } });
const micBtn = document.getElementById('mic');
let recog = null;
micBtn.onclick = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const msg = document.getElementById('captainMsg');
  if (!SR) { msg.textContent = 'microphone not available in this browser; type the command in the box'; return; }
  if (recog) { recog.stop(); recog = null; micBtn.classList.remove('listening'); micBtn.textContent = 'Speak'; return; }
  recog = new SR(); recog.lang = 'en-US'; recog.interimResults = true; recog.continuous = false;
  micBtn.classList.add('listening'); micBtn.textContent = 'Listening...'; msg.textContent = 'listening...';
  recog.onresult = (ev) => {
    let text = '';
    for (let i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript;
    msg.textContent = 'heard: ' + text;
    if (ev.results[ev.results.length - 1].isFinal) sendCaptain(text);
  };
  recog.onerror = (ev) => { msg.textContent = 'microphone error: ' + ev.error + '; type the command in the box'; };
  recog.onend = () => { recog = null; micBtn.classList.remove('listening'); micBtn.textContent = 'Speak'; };
  try { recog.start(); } catch (e) { msg.textContent = 'microphone could not start; type the command in the box'; }
};
tick(); setInterval(tick, 500);
</script></body></html>"""


class CoachService:
    def __init__(self, router: Router, ledger: Ledger, store: gsi.StateStore,
                 strategist: bridge.Strategist, min_interval_s: float = 20.0, every_n_posts: int = 2,
                 poster=None):
        self.store, self.strategist = store, strategist
        self.poster = poster                # optional callable(tip_dict): send the tip to the dispatcher as a card
        self.post_errors = 0
        self.coach = coach.LiveCoach(router, ledger, task_id="dota-live", min_interval_s=min_interval_s,
                                     every_n_posts=every_n_posts)
        self.calls: list[dict] = []
        self._last_row: dict | None = None
        self.latest_tip: dict | None = None
        self.tips_log: list[dict] = []
        self._last_ts = None
        self._lock = threading.RLock()
        ledger.on_row = self._on_row

    def _on_row(self, row: dict) -> None:
        if row.get("kind") not in ("strategy",):
            return
        with self._lock:
            entry = {
                "label": row.get("command") or row.get("kind"),
                "served_model": row.get("served_model"),
                "tokens": (row.get("prompt_tokens") or 0) + (row.get("completion_tokens") or 0),
                "cost_usd": row.get("cost_usd"),
                "latency_ms": row.get("latency_ms"),
                "task_id": row.get("task_id"),
                "at": time.strftime("%H:%M:%S"),
            }
            self.calls.append(entry)
            self.calls = self.calls[-12:]
            self._last_row = entry

    def poll_forever(self, stop: threading.Event) -> None:
        while not stop.is_set():
            st = self.store.current()
            ts = st.get("ts")
            if st and ts != self._last_ts:
                self._last_ts = ts
                try:
                    before = len(self.calls)
                    tip = self.coach.on_state(st)
                    if tip:
                        with self._lock:
                            new_rows = self.calls[before:]
                            last = new_rows[-1] if new_rows else (self._last_row or {})
                            self.latest_tip = {"text": tip, "clock": st.get("clock"),
                                               "served_model": last.get("served_model"),
                                               "cost_usd": last.get("cost_usd"),
                                               "tokens": last.get("tokens"),
                                               "latency_ms": last.get("latency_ms")}
                            self.tips_log.append(dict(self.latest_tip, ts=time.time()))
                            if self.poster is not None:
                                try:
                                    self.poster({"source": "dota-coach", "clock": st.get("clock"),
                                                 "text": tip, "served_model": last.get("served_model"),
                                                 "cost_usd": last.get("cost_usd")})
                                except Exception:  # noqa: BLE001 - the page keeps working without the phone
                                    self.post_errors += 1
                except Exception as exc:  # noqa: BLE001 - keep the page alive
                    with self._lock:
                        self.latest_tip = {"text": f"(coach error: {type(exc).__name__}: {exc})",
                                           "clock": st.get("clock")}
            stop.wait(0.5)

    def status(self) -> dict:
        st = self.store.current()
        bstats = self.strategist.stats()
        req_age = bstats.get("last_request_age_s")
        bot = {
            "connected": req_age is not None and req_age <= 15.0,
            "last_request_age_s": req_age,
            "requests": bstats.get("requests", 0),
            "requests_per_minute": bstats.get("requests_per_minute", 0),
            "last_intent_delivered": bstats.get("last_intent_delivered"),
            "last_intent_age_s": bstats.get("age_s"),
            "latest_state": bstats.get("latest_state"),
        }
        game_state = {"posts": len(self.store.history), "age_s": self.store.age()}
        with self._lock:
            return {
                "clock": st.get("clock"), "hero": coach.display_hero(st.get("hero")) or st.get("hero"),
                "gold": st.get("gold"),
                "posts": len(self.store.history), "age_s": self.store.age(),
                "intent": self.strategist.intent, "intent_calls": self.strategist.calls,
                "decisions": list(self.strategist.decisions),
                "last_latency_s": self.strategist.last_latency_s,
                "median_latency_s": self.strategist.stats()["median_latency_s"],
                "strategy_interval_s": self.strategist.min_interval_s,
                "latest_tip": self.latest_tip,
                "calls": list(self.calls),
                "bot": bot,
                "game_state": game_state,
                "decider": bstats.get("decider", "Nexus"),
                "override_remaining_s": bstats.get("override_remaining_s", 0.0),
                "override_intent": bstats.get("override_intent"),
                "memory": ({"match_id": self.store.memory.match_id,
                            "events": len(self.store.memory.events),
                            "types": sorted({e.get("type") for e in self.store.memory.events})}
                           if getattr(self.store, "memory", None) is not None else None),
            }


DEATH_BLOCK = """
 <div class="label">Latest death</div><div id="deathCard" class="small">no death yet</div>
 <div class="label">Watcher</div><div id="alerts" class="small">-</div>
 <div class="label">Item tip</div><div id="itemTip" class="small">-</div>
 <div class="label">Hands</div><div id="hands" class="small">-</div>
 <div class="label">Scoreboard</div><table><thead><tr><th>hero</th><th>team</th><th>level</th><th>k/d/a</th><th>net worth</th></tr></thead><tbody id="scoreboard"></tbody></table>
<script>
(function(){
  var HERO_NAMES = __HERO_NAMES__;
  function heroName(h){ if(h==null) return ""; var k=String(h).replace(/^npc_dota_hero_/,""); return HERO_NAMES[k] || HERO_NAMES[h] || k.replace(/_/g," ").replace(/\\b\\w/g, function(c){ return c.toUpperCase(); }); }
  function esc(s){ return String(s==null?"":s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }
  function clk(s){ s=Math.floor(s||0); return Math.floor(s/60)+":"+String(s%60).padStart(2,"0"); }
  async function pollDeaths(){
    try {
      const s = await (await fetch("/status")).json();
      const d = (s.deaths||[])[0]; const el = document.getElementById("deathCard");
      if (d && d.review) {
        const rv = d.review;
        el.innerHTML = "<b>Death at " + clk(d.death_t) + " in the " + esc(d.zone||"") + "</b><br>" + esc(rv.what_happened) +
          "<br><b>The moment:</b> " + esc(rv.moment) + "<br><b>Other choices:</b> " + (rv.other_choices||[]).map(esc).join("; ") +
          "<br><b>The habit:</b> " + esc(rv.habit) + "<br><span style='opacity:.6'>" + (d.served||"") + " " + (d.ms||0) + " ms</span>";
      } else if (d) { el.textContent = "Death at " + clk(d.death_t) + ": no review this time"; }
      document.getElementById("alerts").innerHTML = (s.alerts||[]).map(a => clk(a.t) + " " + esc(a.text) +
        (a.explain ? " - " + esc(a.explain) : "")).join("<br>") || "-";
      document.getElementById("itemTip").textContent = s.item_tip ? (s.item_tip.text + " (" + (s.item_tip.served||"") + ")") : "-";
      const hd = s.hands || {};
      const acts = (hd.actions||[]).slice(-5).map(a => clk(a.trigger_clock) + " " + esc(a.kind) +
        (a.sent ? " sent " + esc(a.ms_to_sent) + " ms" + (a.ms_to_seen!=null ? " -> seen " + esc(a.ms_to_seen) + " ms" : "") : " - " + esc(a.reason||"not sent")));
      document.getElementById("hands").innerHTML = "mode: <b>" + esc(hd.mode||"off") + "</b>" +
        (hd.feed_fresh === false ? " (feed not fresh: idle)" : "") +
        (hd.watchdog ? "<br><b style='color:#e66'>" + esc(hd.watchdog.text) + "</b>" : "") +
        (acts.length ? "<br>" + acts.join("<br>") : "");
      const rows = (s.team && s.team.rows) || [];
      document.getElementById("scoreboard").innerHTML = rows.map(r => "<tr><td>" + esc(heroName(r.hero)) + "</td><td>" + esc(r.team) +
        "</td><td>" + esc(r.level) + "</td><td>" + esc(r.kills) + "/" + esc(r.deaths) + "/" + esc(r.assists) + "</td><td>" + esc(r.net_worth) + "</td></tr>").join("");
    } catch (e) {}
  }
  setInterval(pollDeaths, 1000); pollDeaths();
})();
</script>
"""


def build_app(gsi_token: str, bot_token: str, service: CoachService, store: gsi.StateStore,
              strategist: bridge.Strategist) -> FastAPI:
    import hmac
    from fastapi import Header, HTTPException, Request
    from mirx.dota.live import clean_team_row
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def accept_team(body: dict) -> dict:
        """Validate and store a team table body (shared by POST /team and the path-less form)."""
        rows = body.get("rows") if isinstance(body, dict) else None
        if not isinstance(rows, list) or len(rows) > 10:
            raise HTTPException(400, "rows must be a list of at most 10 rows")
        if len(json.dumps(body)) > 16384:
            raise HTTPException(413, "team table too large")
        clean = [clean_team_row(r) for r in rows if isinstance(r, dict)]
        live = getattr(store, "live", None)
        if live is not None:
            return live.on_team({"clock": body.get("clock"), "rows": clean,
                                 "poster_team": body.get("poster_team")})
        return {"ok": True, "rows": len(clean)}

    app.include_router(gsi.create_app(gsi_token, store).router)
    def accept_creeps(body: dict) -> dict:
        live = getattr(store, "live", None)
        if live is None:
            return {"ok": True, "creeps": 0}
        return live.on_creeps(body if isinstance(body, dict) else {})

    app.include_router(bridge.create_app(bot_token, strategist, team_sink=accept_team,
                                         creeps_sink=accept_creeps).router)

    def bot_ok(tok: str | None) -> None:
        if not hmac.compare_digest((tok or "").encode(), bot_token.encode()):
            raise HTTPException(403, "bad bot token")

    @app.post("/team")
    async def post_team(request: Request, x_bot_token: str | None = Header(None)):
        """P7 point 7: the Python half of S-P2. Body {"clock": <game clock>, "rows": [...]}."""
        bot_ok(x_bot_token)
        raw = await request.body()
        if len(raw) > 16384:
            raise HTTPException(413, "team table too large")
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            raise HTTPException(400, "body must be JSON")
        return accept_team(body)

    @app.post("/creeps")
    async def post_creeps(request: Request, x_bot_token: str | None = Header(None)):
        """Rung 0: the creep feed. Body {"clock": <game clock>, "hero": {...}, "creeps": [...]}."""
        bot_ok(x_bot_token)
        raw = await request.body()
        if len(raw) > 16384:
            raise HTTPException(413, "creep feed too large")
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            raise HTTPException(400, "body must be JSON")
        live = getattr(store, "live", None)
        if live is None:
            return {"ok": True, "creeps": 0}
        return live.on_creeps(body)

    @app.get("/team")
    def get_team(x_bot_token: str | None = Header(None)):
        bot_ok(x_bot_token)
        live = getattr(store, "live", None)
        return live.team_status() if live is not None else {"rows": [], "age_s": None, "connected": False}

    @app.get("/status")
    def status():
        st = service.status()
        live = getattr(store, "live", None)
        if live is not None:
            ls = live.status()
            ts = live.team_status()
            st.update({"match": ls["match"], "hero_live": ls["hero"], "side": ls["side"],
                       "samples": ls["samples"], "deaths": ls["deaths"],
                       "alerts": ls["alerts"], "item_tip": ls["item_tip"], "team": ts,
                       "item_tips": ls.get("item_tips"), "creeps": ls.get("creeps"),
                       "creeps_age_s": ls.get("creeps_age_s"), "hands": ls.get("hands")})
        return st

    @app.post("/hands")
    def hands_mode(body: dict | None = Body(None)):
        """Rung 0 switch: {"mode": "off" | "assist" | "full"}."""
        mode = str((body or {}).get("mode") or "").strip().lower() if isinstance(body, dict) else ""
        live = getattr(store, "live", None)
        if live is None:
            return JSONResponse({"ok": False, "error": "no live match"}, status_code=400)
        got = live.set_hands_mode(mode)
        if got is None:
            return JSONResponse({"ok": False, "error": "mode must be off, assist or full"}, status_code=400)
        return {"ok": True, "mode": got}

    def captain_ok(tok: str | None, query_token: str | None) -> None:
        want = os.environ.get("MIRX_CAPTAIN_TOKEN", "").strip()
        if not want:
            return
        got = tok or query_token or ""
        if not hmac.compare_digest(got.encode(), want.encode()):
            raise HTTPException(403, "bad captain token")

    @app.post("/captain")
    def captain(body: dict | None = Body(None), x_captain_token: str | None = Header(None),
                token: str | None = None):
        captain_ok(x_captain_token, token)
        body = body if isinstance(body, dict) else {}
        text = str(body.get("text") or "").strip()
        intent = parse_captain(text)
        if intent is None:
            return JSONResponse({"ok": False, "text": text,
                                 "error": "no intent matched; say push mid, defend, group up, go Roshan, back or farm"},
                                status_code=400)
        seconds = body.get("seconds")
        try:
            seconds = float(seconds) if seconds is not None else strategist.override_seconds
        except (TypeError, ValueError):
            seconds = strategist.override_seconds
        seconds = max(1.0, min(600.0, seconds))
        res = strategist.set_override(intent, text=text, seconds=seconds,
                                      clock=store.current().get("clock"))
        return {"ok": True, "intent": intent, "text": text, "seconds": seconds,
                "decider": res.get("decider"), "override_remaining_s": res.get("override_remaining_s")}

    def deaths_match_dir() -> Path | None:
        """The folder holding the deaths.html being served: the live match first, else the newest run."""
        live = getattr(store, "live", None)
        live_page = live.deaths_html_path() if live is not None else None
        if live_page is not None:
            return live_page.parent
        root = ROOT / "runs" / "dota"
        pages = sorted(root.glob("*/deaths.html"), key=lambda p: p.stat().st_mtime, reverse=True) if root.exists() else []
        return pages[0].parent if pages else None

    @app.get("/", response_class=HTMLResponse)
    def page():
        hero_names = dict(coach._tables()[1])          # short name -> display name (OpenDota table)
        for npc, disp in list(hero_names.items()):
            hero_names[f"npc_dota_hero_{npc}"] = disp
        block = DEATH_BLOCK.replace("__HERO_NAMES__", json.dumps(hero_names))
        html = PAGE.replace('const CAPTAIN_LABEL = "Franco";',
                            'const CAPTAIN_LABEL = ' + json.dumps(captain_label()) + ';')
        return html.replace("</body>", block + "</body>") if "</body>" in html else html + block

    @app.get("/deaths", response_class=HTMLResponse)
    def deaths_page():
        """S-P5: the death cards of the newest match that has deaths (written by dota_deaths_demo.py)."""
        from mirx.dota import death_page as _dp
        match_dir = deaths_match_dir()
        if match_dir is not None:
            return HTMLResponse((match_dir / "deaths.html").read_text(encoding="utf-8"))
        return HTMLResponse(f"<!doctype html><html><head><meta charset='utf-8'><title>Mirx - deaths</title>"
                            f"<style>{_dp.STYLE}</style></head><body><main><h1>Deaths</h1><p>No death review yet: "
                            f"run scripts/linux/dota_deaths_demo.py on the fixture, or play a match with the coach page.</p>"
                            f"</main></body></html>")

    @app.get("/death_{filename}")
    def death_clip(filename: str):
        """S-P5 clip route: death_<n>.webm|mp4 beside deaths.html or in its deaths/ folder."""
        from fastapi.responses import FileResponse
        if not re.fullmatch(r"\d+\.(?:webm|mp4)", filename):
            raise HTTPException(404, "no such clip")
        match_dir = deaths_match_dir()
        if match_dir is None:
            raise HTTPException(404, "no such clip")
        for folder in (match_dir, match_dir / "deaths"):
            p = folder / f"death_{filename}"
            if p.is_file():
                media = "video/webm" if filename.endswith(".webm") else "video/mp4"
                return FileResponse(p, media_type=media)
        raise HTTPException(404, "no such clip")

    @app.get("/patterns", response_class=HTMLResponse)
    def patterns_page():
        """S-P8: the death-pattern note over the fetched matches (written by dota_patterns.py)."""
        p = Path(__file__).resolve().parents[2] / "runs" / "dota" / "patterns" / "death_patterns.html"
        if p.exists():
            return HTMLResponse(p.read_text(encoding="utf-8"))
        return HTMLResponse("<!doctype html><html><head><meta charset='utf-8'><title>Mirx - patterns</title></head>"
                            "<body style='background:#0b1120;color:#e2e8f0;font-family:system-ui'><h1>Patterns</h1>"
                            "<p>No note yet: run scripts/linux/dota_patterns.py --hero 10 --matches 20.</p></body></html>")

    return app


def dispatcher_poster(base_url: str, token: str):
    """POST each kept tip to the dispatcher's /api/tips so it shows as a card in the phone cockpit."""
    import urllib.request

    def post(tip: dict) -> None:
        req = urllib.request.Request(base_url.rstrip("/") + "/api/tips", method="POST",
                                     data=json.dumps(tip).encode(),
                                     headers={"Content-Type": "application/json", "X-Fleet-Token": token})
        with urllib.request.urlopen(req, timeout=5) as r:
            r.read()

    return post


def serve(port: int = 8780, interval: float = 20.0, every_n_posts: int = 2,
          strategy_interval: float = 5.0, ledger: str | Path | None = None) -> int:
    """Start the receiver, bridge, poller and page in this process until interrupted."""
    load_dotenv()
    gsi_token = os.environ.get("GSI_TOKEN", "mirx-gsi")
    bot_token = os.environ.get("BOT_TOKEN", "mirx-bot")
    mem = memory.GameMemory(root=ROOT / "runs" / "dota")
    led = Ledger(ledger or (ROOT / "runs" / "dota_coach_page.jsonl"), machine="coach-page")
    router = Router(led)
    from mirx.dota.live import LiveMatch, make_dota_sender
    from mirx.dota.hands import DEFAULT_SKILL_ORDER, default_build_parts
    def _capture():
        from mirx.agents import linux_dota as ld
        w = ld.find_dota_window()
        if w is None:
            raise RuntimeError("Dota 2 window not found")
        return ld.DotaTarget(xid=w["xid"], pid=w["pid"], x=w["x"], y=w["y"], w=w["w"], h=w["h"]).capture_png()

    live = LiveMatch(router, led, root=ROOT / "runs" / "dota", memory=mem,
                     hands_sender=make_dota_sender(), hands_capture=_capture,
                     hands_bindings_path=ROOT / "runs" / "dota" / "controls.json",
                     skill_order=DEFAULT_SKILL_ORDER, build_parts=default_build_parts(),
                     calibration_path=ROOT / "runs" / "dota" / "hands_calibration.json",
                     window_key="1600x900").start()   # P7 + rung 0
    hands_mode = os.environ.get("MIRX_HANDS_MODE", "").strip().lower()
    if hands_mode:
        live.set_hands_mode(hands_mode)
    store = gsi.StateStore(memory=mem, on_post=live.on_post)
    store.live = live
    intent_file = os.environ.get("MIRX_DOTA_INTENT_FILE") or (ROOT / "runs" / "dota_intent.json")
    strategist = bridge.Strategist(router, led, min_interval_s=strategy_interval, task_id="dota-bridge",
                                   captain_label=captain_label(), intent_file=intent_file,
                                   override_log=ROOT / "runs" / "dota_overrides.jsonl",
                                   override_seconds=45.0)
    fleet_url = os.environ.get("FLEET_URL", "").strip()
    fleet_token = os.environ.get("FLEET_TOKEN", "").strip()
    poster = dispatcher_poster(fleet_url, fleet_token) if fleet_url and fleet_token else None
    service = CoachService(router, led, store, strategist, min_interval_s=interval,
                           every_n_posts=every_n_posts, poster=poster)
    stop = threading.Event()
    threading.Thread(target=service.poll_forever, args=(stop,), daemon=True).start()
    app = build_app(gsi_token, bot_token, service, store, strategist)
    print(f"Coach page on http://127.0.0.1:{port}/  (GSI: /gsi?token=<GSI_TOKEN>, bridge: /intent); "
          f"strategy every {strategy_interval:g} s; tips every {interval:g} s; "
          f"tips to phone cockpit: {'yes' if poster else 'no (set FLEET_URL and FLEET_TOKEN in .env)'}",
          flush=True)
    import uvicorn
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    finally:
        stop.set()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--interval", type=float, default=20.0, help="minimum seconds between coach tips")
    parser.add_argument("--every-n-posts", type=int, default=2)
    parser.add_argument("--strategy-interval", type=float, default=5.0,
                        help="seconds between Nexus strategy calls (default 5)")
    parser.add_argument("--ledger", default=str(ROOT / "runs" / "dota_coach_page.jsonl"))
    args = parser.parse_args()
    return serve(args.port, args.interval, args.every_n_posts, args.strategy_interval, args.ledger)


if __name__ == "__main__":
    raise SystemExit(main())
