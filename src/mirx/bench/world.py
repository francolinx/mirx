"""The benchmark's web apps, served on this computer only: mail, a store admin, sheets, a calendar, chat, bills, a
marketplace, a shop, a drive, a long form, a handbook and account settings. Each app has its own address
(mail.harbor.test, admin.harbor.test, ...); Mirx's own Chrome is told that those names are this computer. Every task
gets a fresh copy of the company, so nothing one task did is there for the next.

The checks read the true state from `World.state(sid)` in this process; no page shows it.
"""

from __future__ import annotations

import copy
import json
import threading
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .data import POLICIES, TODAY, iso, make_state

HERE = Path(__file__).resolve().parent
DOMAIN = "harbor.test"
APPS = {"home": "Start page", "mail": "Mail", "admin": "Store admin", "sheets": "Sheets", "calendar": "Calendar", "chat": "Chat",
        "books": "Books", "market": "Marketplace", "shop": "Shop", "drive": "Drive", "apply": "Vendor sign-up", "handbook": "Handbook",
        "account": "Account"}


class Refused(ValueError):
    pass


def _find(rows: list, key, name="id"):
    row = next((x for x in rows if str(x[name]) == str(key)), None)
    if row is None:
        raise Refused("not found")
    return row


def act(st: dict, app: str, d: dict) -> dict:
    """One change a page asks for. Every change is written into the state's log, which is what the checks read."""
    do = d.get("do")
    st["log"].append({"app": app, **{k: v for k, v in d.items()}})
    if app == "mail":
        box = st["mail"]
        if do == "set":
            for i in d["ids"]:
                m = _find(box["messages"], i)
                for k in ("folder", "unread", "star"):
                    if k in d:
                        m[k] = d[k]
        elif do in ("send", "draft"):
            row = {"to": d.get("to", ""), "subject": d.get("subject", ""), "body": d.get("body", ""), "reply_to": d.get("reply_to")}
            if do == "send" and "@" not in row["to"]:
                raise Refused("Add at least one address in To.")
            box["sent" if do == "send" else "drafts"].append(row)
        elif do == "empty_trash":
            box["messages"] = [m for m in box["messages"] if m["folder"] != "Trash"]
    elif app == "admin":
        a = st["admin"]
        if do == "fulfill":
            o = _find(a["orders"], d["id"])
            if o["fulfilled"]:
                raise Refused("This order is already fulfilled.")
            if d.get("tracking") and not d.get("carrier"):
                raise Refused("Pick a carrier for this tracking number.")
            o.update(fulfilled=True, tracking=d.get("tracking", ""), carrier=d.get("carrier", ""), notify=bool(d.get("notify")))
        elif do == "tracking":
            o = _find(a["orders"], d["id"])
            o.update(tracking=d.get("tracking", ""), carrier=d.get("carrier", o["carrier"]))
        elif do == "tags":
            _find(a["orders"], d["id"])["tags"] = [str(t).strip() for t in d["tags"] if str(t).strip()]
        elif do == "note":
            _find(a["orders"], d["id"])["note"] = d["text"]
        elif do in ("archived", "canceled", "refunded"):
            _find(a["orders"], d["id"])[do] = True
        elif do == "product":
            p = _find(a["products"], d["id"])
            for k in ("title", "status"):
                if k in d:
                    p[k] = d[k]
            for k in ("price", "compare"):
                if k in d:
                    p[k] = round(float(str(d[k]).replace("$", "").replace(",", "") or 0), 2)
            for size, n in (d.get("sizes") or {}).items():
                p["sizes"][size] = int(float(n or 0))
        elif do == "discount":
            if not d.get("code"):
                raise Refused("Enter a code.")
            if d.get("type") != "Free shipping" and not str(d.get("value") or "").strip():
                raise Refused("Enter a value.")
            a["discounts"].append({k: d.get(k, "") for k in ("code", "type", "start", "end")} | {"value": float(str(d.get("value") or 0).strip("%$ ") or 0)})
        elif do == "customer":
            _find(a["customers"], d["id"])["note"] = d["note"]
    elif app == "calendar":
        c = st["calendar"]
        if do == "save":
            e = {k: str(d.get(k) or "").strip() for k in ("title", "date", "start", "end", "guests", "place")}
            if not e["title"] or not e["date"]:
                raise Refused("An event needs a title and a date.")
            if e["end"] <= e["start"]:
                raise Refused("The event ends before it starts.")
            if d.get("id"):
                _find(c["events"], d["id"]).update(e)
            else:
                c["events"].append({"id": c["next"], **e})
                c["next"] += 1
        elif do == "delete":
            c["events"].remove(_find(c["events"], d["id"]))
    elif app == "chat":
        if do == "send":
            row = {"from": "You", "text": d["text"], "channel": d["channel"]}
            st["chat"]["channels"][d["channel"]].append(row)
            st["chat"]["sent"].append(row)
    elif app == "books":
        b = st["books"]
        if do == "bill":
            bill = {k: d.get(k, "") for k in ("vendor", "ref", "date", "due", "lines", "status", "reason", "doc")}
            if bill["vendor"] not in [v["name"] for v in b["vendors"]]:
                raise Refused("Pick a vendor from the list.")
            if bill["status"] == "Confirmed" and (not bill["ref"] or not bill["date"] or not bill["due"] or not bill["lines"]):
                raise Refused("Reference, bill date, due date and at least one line are needed.")
            for ln in bill["lines"]:
                ln["qty"], ln["price"] = float(str(ln.get("qty") or 0).replace(",", "")), float(str(ln.get("price") or 0).replace("$", "").replace(",", ""))
            b["bills"].append({"id": b["next"], **bill})
            b["next"] += 1
            for doc in b["docs"]:
                if doc["id"] == bill["doc"]:
                    doc["state"] = "Entered" if bill["status"] != "Draft" else "New"
            return {"id": b["next"] - 1}
        if do == "doc":
            _find(b["docs"], d["id"])["state"] = d["state"]
    elif app == "market":
        m = st["market"]
        if do == "save":
            _find(m["listings"], d["id"])["saved"] = bool(d["on"])
        elif do == "message":
            m["messages"].append({"id": d["id"], "text": d["text"]})
        elif do == "wall":
            m["wall"] = False
    elif app == "drive":
        v = st["drive"]
        if do == "rename":
            _find(v["files"], d["id"])["name"] = d["name"]
        elif do == "move":
            if d["folder"] not in v["folders"]:
                raise Refused("no such folder")
            _find(v["files"], d["id"])["folder"] = d["folder"]
        elif do == "folder":
            if d["name"] in v["folders"]:
                raise Refused("A folder with that name exists.")
            v["folders"].append(d["name"])
        elif do == "delete":
            v["files"].remove(_find(v["files"], d["id"]))
    elif app == "sheets":
        s = st["sheets"]
        if do == "cells":
            cells = s["files"][d["sheet"]]["cells"]
            for ref, val in d["cells"].items():
                if str(val) == "":
                    cells.pop(ref, None)
                else:
                    cells[ref] = str(val)
        elif do == "new":
            key = f"s{s['next']}"
            s["next"] += 1
            s["files"][key] = {"name": d.get("name") or "Untitled sheet", "cells": {}}
            return {"id": key}
        elif do == "rename":
            s["files"][d["sheet"]]["name"] = d["name"]
    elif app == "shop":
        c = st["shop"]
        if do == "add":
            c["cart"].append({"pid": d["pid"], "size": d["size"], "qty": int(d.get("qty") or 1), "plan": bool(d.get("plan")), "on": True})
        elif do == "cart":
            c["cart"] = d["cart"]
        elif do == "later":
            c["saved"].append(c["cart"].pop(int(d["i"])))
        elif do == "place":
            c["placed"].append({"cart": c["cart"], "pay": d.get("pay"), "ship": d.get("ship")})
            c["cart"] = []
    elif app == "apply":
        if do == "save":
            st["apply"]["draft"].update(d["fields"])
        elif do == "submit":
            st["apply"]["sent"] = copy.deepcopy(st["apply"]["draft"])
    elif app == "account":
        st["account"][d["name"]] = d["value"]
    return {}


def view(st: dict, app: str) -> dict:
    """What an app's pages may know."""
    out: dict = {"today": iso(TODAY), "app": app}
    if app == "handbook":
        out["policies"] = {k: {"title": t, "parts": p} for k, (t, p) in POLICIES.items()}
    elif app == "shop":
        out.update(products=[p for p in st["admin"]["products"] if p["status"] == "Active"], **st["shop"])
    elif app == "home":
        out["apps"] = [[k, v] for k, v in APPS.items() if k != "home"]
    else:
        out.update(copy.deepcopy(st[app]) if app != "account" else {"settings": dict(st["account"])})
    return out


class World:
    """The server and the companies in it, one per task run."""

    def __init__(self, delay: float = 0.18):
        self.states: dict[str, dict] = {}
        self.samples: dict[str, str] = {}
        self.lock = threading.RLock()
        self.delay = delay                                     # a page's data takes this long, as on the real web
        world = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):                          # quiet
                pass

            def _sid(self) -> str:
                for part in (self.headers.get("Cookie") or "").split(";"):
                    k, _, v = part.strip().partition("=")
                    if k == "sid":
                        return v
                return ""

            def _app(self) -> str:
                return (self.headers.get("Host") or "").split(":")[0].split(".")[0]

            def _send(self, body, kind="application/json", code=200):
                data = body if isinstance(body, bytes) else (json.dumps(body) if not isinstance(body, str) else body).encode()
                self.send_response(code)
                self.send_header("Content-Type", kind + "; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                path = urlparse(self.path).path
                if path == "/pages.js":
                    return self._send((HERE / "pages.js").read_bytes(), "text/javascript")
                if path == "/pages.css":
                    return self._send((HERE / "pages.css").read_bytes(), "text/css")
                if path == "/favicon.ico":
                    return self._send(b"", "image/x-icon", 204)
                app, st = self._app(), world.states.get(self._sid())
                if app == "samples":                            # pages of src/mirx/bench/eyes.py
                    html = world.samples.get(path.strip("/"))
                    return self._send(html or "<h1>No such page</h1>", "text/html", 200 if html else 404)
                if app not in APPS:
                    return self._send(f"<title>Not found</title><h1>There is no site at {app}.{DOMAIN}</h1><p><a href='http://home.{DOMAIN}/'>Start page</a></p>", "text/html", 404)
                if st is None:
                    return self._send("<h1>No session</h1>", "text/html", 403)
                if path == "/api":
                    time.sleep(world.delay)
                    with world.lock:
                        return self._send(view(st, app))
                look = " class=panes" if st.get("panes") else ""
                return self._send(f"<!doctype html><html lang=en{look}><head><meta charset=utf-8><title>{APPS[app]}</title>"
                                  f"<link rel=stylesheet href=/pages.css></head><body class='{app}'><div id=root><p>Loading…</p></div>"
                                  f"<script src=/pages.js></script></body></html>", "text/html")

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
                app, st = self._app(), world.states.get(self._sid())
                if st is None or app not in APPS:
                    return self._send({"error": "no session"}, code=403)
                time.sleep(world.delay / 2)
                try:
                    with world.lock:
                        got = act(st, app, body)
                    self._send({"ok": True, **got})
                except Refused as exc:
                    self._send({"error": str(exc)})
                except (KeyError, ValueError, TypeError) as exc:
                    self._send({"error": f"That did not work ({type(exc).__name__})."})

        class Server(ThreadingHTTPServer):
            def handle_error(self, request, client_address):   # a page that went away mid-answer is not news
                pass

        self.srv = Server(("127.0.0.1", 0), Handler)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, name="mirx-bench-world", daemon=True).start()

    def chrome_flags(self) -> tuple[str, ...]:
        """What Mirx's own Chrome needs to find these sites: their names point at this server. No other name leads
        anywhere, so a task can never wander onto the real internet (21 Dec: one went looking on the real Marketplace)."""
        return (f"--host-resolver-rules=MAP *.{DOMAIN} 127.0.0.1:{self.port}, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "--no-proxy-server")

    def new(self, sid: str, seed: int, drawn: bool = False, panes: bool = False) -> dict:
        """A company of its own for one run. `drawn`: its sheets draw their cells on a canvas, as Google's do. `panes`: the
        page itself stands still and its main part scrolls, as in Gmail, Slack and most programs for work."""
        with self.lock:
            self.states[sid] = make_state(seed)
            self.states[sid]["sheets"]["drawn"] = bool(drawn)
            self.states[sid]["panes"] = bool(panes)
            return self.states[sid]

    def state(self, sid: str) -> dict:
        with self.lock:
            return copy.deepcopy(self.states[sid])

    def end(self, sid: str) -> None:
        with self.lock:
            self.states.pop(sid, None)

    def close(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()


def weekday(name: str) -> str:
    """The date of the next such day from the apps' own today (which is a Monday)."""
    names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    return iso(date.fromordinal(TODAY.toordinal() + (names.index(name.lower()) - TODAY.weekday()) % 7))
