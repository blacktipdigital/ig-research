"""localhost HTTP server: JSON API + static frontend (stdlib only)."""
import hashlib
import json
import mimetypes
import re
import statistics
import threading
import traceback
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import apify, breakdown, metrics, notes, transcribe
from .core import APP_DIR, now_iso, parse_dt, save_config, load_config, find_claude, read_env, write_env

WEB = APP_DIR / "web"
WHISPER_MODELS = ["tiny", "base", "small", "medium", "large-v3", "distil-large-v3"]


class ApiError(Exception):
    def __init__(self, msg, status=400, extra=None):
        super().__init__(msg)
        self.status = status
        self.extra = extra or {}


class App:
    def __init__(self, ctx):
        self.ctx = ctx
        self.worker = transcribe.Worker(ctx)
        self.batch = breakdown.BatchRunner(ctx)
        self.refresh_state = {"running": False, "message": "", "error": None, "result": None}
        self.notes_lock = threading.Lock()

    # ----- helpers -----
    def regen(self):
        with self.notes_lock:
            try:
                notes.regenerate(self.ctx)
            except Exception:  # noqa: BLE001
                traceback.print_exc()

    def block_demo(self, what):
        if self.ctx.demo:
            raise ApiError(f"Demo mode: {what} is disabled. Demo data never calls Apify, whisper or Claude.", 409)

    # ----- reels -----
    def reel_card(self, r):
        return {
            "id": r["id"], "shortcode": r["shortcode"], "handle": r["handle"],
            "caption": (r["caption"] or "")[:200], "posted_at": r["posted_at"], "duration": r["duration"],
            "views": r["views"], "likes": r["likes"], "comments": r["comments"], "er": r["er"],
            "outlier": r["outlier"], "approx": bool(r["outlier_approx"]), "brand_deal": bool(r["brand_deal"]),
            "transcribed": r["tx_status"] == "done", "tx_status": r["tx_status"],
            "broken_down": r["bd"] is not None, "shortlisted": bool(r["sl"]),
            "hook_text": r["hook_text"], "hook_category": r["hook_category"],
        }

    def list_reels(self, qs):
        def g(k, d=None):
            v = qs.get(k)
            return v[0] if v else d

        where, params = ["1=1"], []
        accts = [a for a in (g("accounts") or "").split(",") if a]
        if accts:
            where.append(f"r.handle IN ({','.join('?' * len(accts))})")
            params += accts
        for key, col, op in (("omin", "r.outlier", ">="), ("omax", "r.outlier", "<="), ("vmin", "r.views", ">=")):
            v = g(key)
            if v not in (None, ""):
                where.append(f"{col} {op} ?")
                params.append(float(v))
        ermin = g("ermin")
        if ermin not in (None, ""):
            where.append("r.er >= ?")
            params.append(float(ermin) / 100.0)
        days = g("days")
        if days not in (None, ""):
            cutoff = datetime.now(timezone.utc) - timedelta(days=float(days))
            where.append("r.posted_at >= ?")
            params.append(cutoff.isoformat())
        status = [s for s in (g("status") or "").split(",") if s]
        if "transcribed" in status:
            where.append("t.status='done'")
        if "broken" in status:
            where.append("b.reel_id IS NOT NULL")
        if "shortlisted" in status:
            where.append("COALESCE(n.shortlist,0)=1")
        if g("nobrand") == "1":
            where.append("r.brand_deal=0")
        if g("shortlist") == "1":
            where.append("COALESCE(n.shortlist,0)=1")
        kw = (g("q") or "").strip()
        if kw:
            like = "%" + kw.replace("%", "").replace("_", "") + "%"
            where.append("(r.caption LIKE ? OR t.text LIKE ?)")
            params += [like, like]
        order = {"outlier": "(r.outlier IS NULL), r.outlier DESC",
                 "views": "r.views DESC", "er": "(r.er IS NULL), r.er DESC",
                 "newest": "r.posted_at DESC"}.get(g("sort", "outlier"), "(r.outlier IS NULL), r.outlier DESC")
        sql = f"""SELECT r.*, t.status AS tx_status, b.reel_id AS bd, b.hook_text, b.hook_category,
                         COALESCE(n.shortlist,0) AS sl
                  FROM reels r
                  LEFT JOIN transcripts t ON t.reel_id=r.id
                  LEFT JOIN breakdowns b ON b.reel_id=r.id
                  LEFT JOIN user_notes n ON n.reel_id=r.id
                  WHERE {' AND '.join(where)} ORDER BY {order}, r.id DESC"""
        rows = self.ctx.q(sql, params)
        total = len(rows)
        limit = int(g("limit", 200))
        offset = int(g("offset", 0))
        return {"total": total, "reels": [self.reel_card(r) for r in rows[offset:offset + limit]],
                "ids": [r["id"] for r in rows]}

    def reel_detail(self, rid):
        r = self.ctx.one(
            """SELECT r.*, t.status AS tx_status, t.segments, t.words, t.language, t.error AS tx_error,
                      b.data AS bd, b.created_at AS bd_at,
                      COALESCE(n.shortlist,0) AS sl, n.visual_hook, n.onscreen_text, n.editing, n.other,
                      e.cuts AS e_cuts, e.cut_count, e.avg_shot, e.cuts_per_min, e.first_cut
               FROM reels r LEFT JOIN transcripts t ON t.reel_id=r.id LEFT JOIN breakdowns b ON b.reel_id=r.id
               LEFT JOIN user_notes n ON n.reel_id=r.id LEFT JOIN editing e ON e.reel_id=r.id WHERE r.id=?""", (rid,))
        if r is None:
            raise ApiError("Reel not found", 404)
        card = self.reel_card({**dict(r), "bd": r["bd"], "hook_text": None, "hook_category": None})
        card.update({
            "caption": r["caption"], "url": r["url"],
            "hashtags": json.loads(r["hashtags"] or "[]"),
            "comments_list": sorted(json.loads(r["latest_comments"] or "[]"), key=lambda c: -(c.get("likes") or 0)),
            "music": json.loads(r["music"]) if r["music"] else None,
            "sponsors": json.loads(r["sponsors"] or "[]"),
            "view_fields": {"play": r["video_play_count"], "view": r["video_view_count"]},
            "owner_full_name": r["owner_full_name"],
            "transcript": {"status": r["tx_status"], "language": r["language"], "error": r["tx_error"],
                           "segments": json.loads(r["segments"]) if r["segments"] else [],
                           "words": json.loads(r["words"]) if r["words"] else []},
            "breakdown": json.loads(r["bd"]) if r["bd"] else None,
            "notes": {"visual_hook": r["visual_hook"] or "", "onscreen_text": r["onscreen_text"] or "",
                      "editing": r["editing"] or "", "other": r["other"] or ""},
            "can_act": not self.ctx.demo,
            "editing": None if r["cut_count"] is None else {
                **transcribe.editing_stats(json.loads(r["e_cuts"] or "[]"), r["duration"]),
                "cut_count": r["cut_count"], "avg_shot": r["avg_shot"], "cuts_per_min": r["cuts_per_min"],
                "first_cut": r["first_cut"]},
        })
        return card

    def save_notes(self, rid, body):
        self._ensure_notes_row(rid)
        fields = {k: str(body.get(k, "")) for k in ("visual_hook", "onscreen_text", "editing", "other") if k in body}
        if fields:
            sets = ",".join(f"{k}=?" for k in fields)
            self.ctx.run(f"UPDATE user_notes SET {sets}, updated_at=? WHERE reel_id=?",
                         list(fields.values()) + [now_iso(), rid])
        self.regen()
        return {"ok": True}

    def _ensure_notes_row(self, rid):
        if self.ctx.one("SELECT id FROM reels WHERE id=?", (rid,)) is None:
            raise ApiError("Reel not found", 404)
        self.ctx.run("INSERT OR IGNORE INTO user_notes(reel_id, updated_at) VALUES(?,?)", (rid, now_iso()))

    def set_shortlist(self, rid, value):
        self._ensure_notes_row(rid)
        self.ctx.run("UPDATE user_notes SET shortlist=?, updated_at=? WHERE reel_id=?",
                     (1 if value else 0, now_iso(), rid))
        self.regen()
        return {"shortlisted": bool(value)}

    # ----- libraries -----
    def hooks(self):
        rows = self.ctx.q(
            """SELECT r.id, r.handle, r.shortcode, r.views, r.outlier, r.outlier_approx, b.data
               FROM breakdowns b JOIN reels r ON r.id=b.reel_id ORDER BY (r.outlier IS NULL), r.outlier DESC""")
        items, cats = [], {}
        for r in rows:
            d = json.loads(r["data"])
            h = d["spoken_hook"]
            items.append({"reel_id": r["id"], "handle": r["handle"], "shortcode": r["shortcode"],
                          "views": r["views"], "outlier": r["outlier"], "approx": bool(r["outlier_approx"]),
                          "text": h["text"], "template": h["template"], "category": h["category"],
                          "why": h.get("why_it_works", "")})
            cats[h["category"]] = cats.get(h["category"], 0) + 1
        return {"hooks": items, "categories": dict(sorted(cats.items(), key=lambda kv: -kv[1])),
                "seed_categories": breakdown.HOOK_CATEGORIES}

    def rehooks(self):
        rows = self.ctx.q(
            """SELECT r.id, r.handle, r.shortcode, r.duration, r.outlier, r.outlier_approx, b.data
               FROM breakdowns b JOIN reels r ON r.id=b.reel_id""")
        groups, pcts, hi_counts, hi_pcts, hi_reels = {}, [], {}, [], 0
        for r in rows:
            d = json.loads(r["data"])
            dur = r["duration"] or 0
            hi = (r["outlier"] or 0) >= 2
            hi_reels += 1 if hi else 0
            for x in d["rehooks"]:
                pct = (x["time"] / dur * 100) if dur else None
                key = x["technique"].strip().lower()
                groups.setdefault(key, []).append({
                    "reel_id": r["id"], "handle": r["handle"], "shortcode": r["shortcode"],
                    "time": x["time"], "pct": pct, "line": x["line"], "purpose": x["purpose"],
                    "outlier": r["outlier"], "approx": bool(r["outlier_approx"])})
                if pct is not None:
                    pcts.append(pct)
                    if hi:
                        hi_pcts.append(pct)
                if hi:
                    hi_counts[key] = hi_counts.get(key, 0) + 1
        return {
            "groups": dict(sorted(groups.items(), key=lambda kv: -len(kv[1]))),
            "avg_pct": statistics.mean(pcts) if pcts else None,
            "total": sum(len(v) for v in groups.values()),
            "hi": {"reels": hi_reels, "avg_pct": statistics.mean(hi_pcts) if hi_pcts else None,
                   "techniques": sorted(hi_counts.items(), key=lambda kv: -kv[1])},
        }

    # ----- accounts -----
    def accounts(self):
        out = []
        for a in self.ctx.q("SELECT * FROM accounts ORDER BY handle"):
            rs = [dict(x) for x in self.ctx.q("SELECT posted_at, views, outlier FROM reels WHERE handle=?", (a["handle"],))]
            outs = [x["outlier"] for x in rs if x["outlier"] is not None]
            ed = self.ctx.one("""SELECT AVG(e.avg_shot) s, AVG(e.cuts_per_min) c, COUNT(*) n FROM editing e
                                 JOIN reels r ON r.id=e.reel_id WHERE r.handle=? AND e.avg_shot IS NOT NULL""",
                              (a["handle"],))
            out.append({"handle": a["handle"], "full_name": a["full_name"], "active": bool(a["active"]),
                        "backfilled": bool(a["backfilled"]), "reels": len(rs),
                        "median90": metrics.median_views_recent(rs, 90),
                        "best_outlier": max(outs) if outs else None, "last_refreshed": a["last_refreshed"],
                        "avg_shot": round(ed["s"], 1) if ed["n"] else None,
                        "cuts_per_min": round(ed["c"], 1) if ed["n"] else None,
                        "pace": transcribe.pace_label(ed["s"]) if ed["n"] else ""})
        return out

    def add_accounts(self, text):
        added, invalid, existing = [], [], []
        for tok in re.split(r"[\s,;]+", text or ""):
            if not tok:
                continue
            h = apify.parse_handle(tok)
            if not h:
                invalid.append(tok)
                continue
            if self.ctx.one("SELECT id FROM accounts WHERE handle=?", (h,)):
                existing.append(h)
                continue
            self.ctx.run("INSERT INTO accounts(handle, added_at) VALUES(?,?)", (h, now_iso()))
            added.append(h)
        self.regen()
        return {"added": added, "invalid": invalid, "existing": existing}

    def remove_account(self, handle):
        with self.ctx.tx() as con:
            ids = [r[0] for r in con.execute("SELECT id FROM reels WHERE handle=?", (handle,))]
            for i in ids:
                for t in ("snapshots",):
                    con.execute(f"DELETE FROM {t} WHERE reel_id=?", (i,))
                for t in ("transcripts", "breakdowns", "user_notes"):
                    con.execute(f"DELETE FROM {t} WHERE reel_id=?", (i,))
            con.execute("DELETE FROM reels WHERE handle=?", (handle,))
            con.execute("DELETE FROM accounts WHERE handle=?", (handle,))
        self.regen()
        return {"removed": handle, "reels_deleted": len(ids)}

    def pause_account(self, handle, active):
        self.ctx.run("UPDATE accounts SET active=? WHERE handle=?", (1 if active else 0, handle))
        return {"active": bool(active)}

    # ----- refresh -----
    def estimate(self):
        plan = apify.build_plan(self.ctx)
        cfg = self.ctx.cfg()
        usage = {"limit": cfg["free_credit_usd"], "used": None, "remaining": None, "error": None}
        if not self.ctx.demo:
            u = apify.usage_info(self.ctx)
            usage.update({k: u.get(k) for k in ("limit", "used", "remaining", "error", "cycle_end")})
        last = self.ctx.one("SELECT SUM(cost_usd) c FROM runs WHERE started_at >= ?",
                            (datetime.now(timezone.utc).strftime("%Y-%m-01"),))
        return {"plan": plan, "usage": usage, "app_spend_month": (last["c"] or 0.0),
                "has_token": bool(apify.get_token()),
                "over_budget": (usage["remaining"] is not None and plan["estimate"]["usd"] > usage["remaining"])}

    def start_refresh(self, confirm):
        self.block_demo("refresh")
        if self.refresh_state["running"]:
            raise ApiError("A refresh is already running", 409)
        if not apify.get_token():
            raise ApiError("No Apify key yet. Paste it on the Settings page first.", 400)
        plan = apify.build_plan(self.ctx)
        if not plan["groups"]:
            raise ApiError("No active accounts to refresh. Add accounts first.")
        # Check budget up front so the UI can ask for confirmation synchronously.
        try:
            usage = apify.Apify().limits()
        except apify.ApifyError as e:
            raise ApiError(str(e), 502)
        if plan["estimate"]["usd"] > usage["remaining"] and not confirm:
            raise ApiError("Estimated cost exceeds the remaining free credit. Confirm to continue.", 402,
                           {"needs_confirm": True, "estimate": plan["estimate"], "remaining": usage["remaining"]})
        self.refresh_state.update(running=True, message="Starting", error=None, result=None)

        def work():
            try:
                res = apify.refresh(self.ctx, confirm=True,
                                    progress=lambda m: self.refresh_state.update(message=m))
                self.refresh_state["result"] = res
                self.regen()
                if self.ctx.cfg().get("auto_transcribe") and transcribe.have_whisper():
                    self.worker.start()
            except Exception as e:  # noqa: BLE001
                self.refresh_state["error"] = str(e)
            finally:
                self.refresh_state["running"] = False

        threading.Thread(target=work, daemon=True, name="refresh").start()
        return {"started": True}

    # ----- settings -----
    def get_settings(self):
        cfg = self.ctx.cfg()
        try:
            persona = (self.ctx.notes_dir / "persona.md").read_text(encoding="utf-8")
        except OSError:
            persona = notes.DEFAULT_PERSONA
        return {"config": cfg, "persona": persona, "whisper_models": WHISPER_MODELS,
                "whisper_installed": transcribe.have_whisper(), "has_token": bool(apify.get_token()),
                "claude_path": find_claude(cfg), "demo": self.ctx.demo,
                "has_anthropic_key": bool(read_env("ANTHROPIC_API_KEY")),
                "ai_backend": breakdown.ai_backend(cfg),
                "notes_dir": str(self.ctx.notes_dir)}

    def save_keys(self, body):
        """Store API keys in .env. Blank leaves a key as is; "clear" removes it. Keys are never sent back."""
        for field, name in (("apify_token", "APIFY_TOKEN"), ("anthropic_key", "ANTHROPIC_API_KEY")):
            v = str(body.get(field) or "").strip()
            if v == "clear":
                write_env(name, "")
            elif v:
                if any(c.isspace() for c in v) or len(v) < 10:
                    raise ApiError("That key does not look right. Copy it again without spaces.")
                write_env(name, v)
        return {"has_token": bool(apify.get_token()), "has_anthropic_key": bool(read_env("ANTHROPIC_API_KEY")),
                "ai_backend": breakdown.ai_backend(self.ctx.cfg())}

    def save_settings(self, body):
        cfg = load_config()
        try:
            if "port" in body:
                p = int(body["port"])
                if not 1024 <= p <= 65535:
                    raise ValueError
                cfg["port"] = p
            if "whisper_model" in body:
                if body["whisper_model"] not in WHISPER_MODELS:
                    raise ValueError
                cfg["whisper_model"] = body["whisper_model"]
            if "breakdown_model" in body:
                cfg["breakdown_model"] = str(body["breakdown_model"]).strip() or "sonnet"
            if "auto_transcribe" in body:
                cfg["auto_transcribe"] = bool(body["auto_transcribe"])
            for k in ("backfill_limit", "refresh_limit"):
                if k in body:
                    v = int(body[k])
                    if not 1 <= v <= 500:
                        raise ValueError
                    cfg[k] = v
            if "free_credit_usd" in body:
                cfg["free_credit_usd"] = float(body["free_credit_usd"])
            if "prices" in body:
                for k in ("reel", "run_start"):
                    cfg["prices"][k] = float(body["prices"][k])
        except (ValueError, TypeError, KeyError):
            raise ApiError("One of the settings values is invalid")
        if not self.ctx.demo:
            save_config(cfg)
        if "persona" in body:
            p = self.ctx.notes_dir / "persona.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(str(body["persona"]), encoding="utf-8", newline="\n")
        return {"ok": True, "restart_needed": "port" in body and int(body["port"]) != self.current_port}

    current_port = 0

    def state(self):
        c = self.ctx
        counts = c.one("""SELECT (SELECT COUNT(*) FROM accounts) accounts, (SELECT COUNT(*) FROM reels) reels,
                          (SELECT COUNT(*) FROM transcripts WHERE status='done') transcribed,
                          (SELECT COUNT(*) FROM breakdowns) broken""")
        return {"demo": c.demo, "counts": dict(counts), "jobs": self.jobs(),
                "setup": {"apify": bool(apify.get_token()), "ai": breakdown.ai_backend(c.cfg()),
                          "whisper": transcribe.have_whisper()}}

    def jobs(self):
        return {"transcribe": self.worker.status(), "breakdown": self.batch.status(),
                "refresh": dict(self.refresh_state)}


# ---------- HTTP ----------

def placeholder_svg(key):
    h = hashlib.md5(key.encode()).hexdigest()
    h1, h2 = int(h[:2], 16) / 255 * 360, int(h[2:4], 16) / 255 * 360
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 640"><defs>'
            f'<linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="hsl({h1:.0f},45%,38%)"/><stop offset="1" stop-color="hsl({h2:.0f},50%,22%)"/>'
            f'</linearGradient></defs><rect width="360" height="640" fill="url(#g)"/>'
            f'<circle cx="180" cy="320" r="42" fill="rgba(255,255,255,.22)"/>'
            f'<path d="M168 298v44l36-22z" fill="rgba(255,255,255,.85)"/></svg>').encode()


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = "IGR/1.0"

        def log_message(self, fmt, *args):
            pass

        # -- plumbing
        def _send(self, status, body, ctype="application/json", extra=None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, status=200):
            self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if not n:
                return {}
            try:
                return json.loads(self.rfile.read(n).decode("utf-8"))
            except ValueError:
                raise ApiError("Bad JSON body")

        def _origin_ok(self):
            o = self.headers.get("Origin")
            if not o:
                return True
            host = urlparse(o).hostname
            return host in ("localhost", "127.0.0.1")

        def _dispatch(self, method):
            u = urlparse(self.path)
            path, qs = u.path, parse_qs(u.query)
            try:
                if method != "GET" and not self._origin_ok():
                    raise ApiError("Cross-origin request blocked", 403)
                if path.startswith("/api/"):
                    return self._api(method, path[5:], qs)
                if method == "GET":
                    return self._static(path)
                raise ApiError("Not found", 404)
            except ApiError as e:
                self._json({"error": str(e), **e.extra}, e.status)
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                self._json({"error": f"Server error: {e}"}, 500)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_DELETE(self):
            self._dispatch("DELETE")

        # -- static
        def _static(self, path):
            if path.startswith("/thumbs/"):
                m = re.fullmatch(r"/thumbs/([A-Za-z0-9_-]+)\.jpg", path)
                if not m:
                    raise ApiError("Not found", 404)
                f = app.ctx.thumbs_dir / f"{m.group(1)}.jpg"
                if f.exists():
                    return self._send(200, f.read_bytes(), "image/jpeg", {"Cache-Control": "max-age=86400"})
                return self._send(200, placeholder_svg(m.group(1)), "image/svg+xml")
            rel = "index.html" if path in ("/", "") else path.lstrip("/")
            f = (WEB / rel).resolve()
            if WEB.resolve() not in f.parents or not f.is_file():
                raise ApiError("Not found", 404)
            ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype.endswith("javascript"):
                ctype += "; charset=utf-8"
            self._send(200, f.read_bytes(), ctype)

        # -- api
        def _api(self, method, path, qs):
            a = app
            parts = path.strip("/").split("/")
            head = parts[0]
            if method == "GET":
                if path == "state":
                    return self._json(a.state())
                if path == "jobs":
                    return self._json(a.jobs())
                if path == "reels":
                    return self._json(a.list_reels(qs))
                if head == "reels" and len(parts) == 2:
                    return self._json(a.reel_detail(int(parts[1])))
                if path == "hooks":
                    return self._json(a.hooks())
                if path == "rehooks":
                    return self._json(a.rehooks())
                if path == "accounts":
                    return self._json({"accounts": a.accounts()})
                if path == "refresh/estimate":
                    return self._json(a.estimate())
                if path == "settings":
                    return self._json(a.get_settings())
                raise ApiError("Not found", 404)
            body = self._body()
            if method == "POST":
                if head == "reels" and len(parts) == 3:
                    rid = int(parts[1])
                    act = parts[2]
                    if act == "notes":
                        return self._json(a.save_notes(rid, body))
                    if act == "shortlist":
                        return self._json(a.set_shortlist(rid, body.get("value", True)))
                    if act == "breakdown":
                        a.block_demo("breakdown")
                        if not breakdown.ai_backend(a.ctx.cfg()):
                            raise ApiError("Add an Anthropic API key on the Settings page to use AI breakdowns.")
                        row = a.ctx.one("SELECT status FROM transcripts WHERE reel_id=?", (rid,))
                        if not row or row["status"] != "done":
                            raise ApiError("Transcribe this Reel first")
                        a.batch.enqueue([rid])
                        return self._json({"queued": True})
                    if act == "retranscribe":
                        a.block_demo("transcription")
                        a.worker.force(rid)
                        return self._json({"queued": True})
                if path == "accounts":
                    return self._json(a.add_accounts(body.get("input", "")))
                if head == "accounts" and len(parts) == 3 and parts[2] == "pause":
                    return self._json(a.pause_account(parts[1], body.get("active", False)))
                if path == "refresh":
                    return self._json(a.start_refresh(bool(body.get("confirm"))))
                if path == "settings":
                    return self._json(a.save_settings(body))
                if path == "keys":
                    return self._json(a.save_keys(body))
                if path == "transcribe/start":
                    a.block_demo("transcription")
                    if not transcribe.have_whisper():
                        raise ApiError("The transcriber is not installed. Close the app and run the start file again.")
                    return self._json({"started": a.worker.start()})
                if path == "transcribe/pause":
                    a.worker.pause()
                    return self._json({"paused": True})
                if path == "breakdown/batch":
                    a.block_demo("breakdown")
                    if not breakdown.ai_backend(a.ctx.cfg()):
                        raise ApiError("Add an Anthropic API key on the Settings page to use AI breakdowns.")
                    ids = breakdown.untouched_outliers(a.ctx, int(body.get("n", 5)))
                    if not ids:
                        raise ApiError("No transcribed, unbroken outliers to process")
                    a.batch.enqueue(ids)
                    return self._json({"queued": len(ids)})
                if path == "notes/regenerate":
                    a.regen()
                    return self._json({"ok": True})
                raise ApiError("Not found", 404)
            if method == "DELETE":
                if head == "accounts" and len(parts) == 2:
                    return self._json(a.remove_account(parts[1]))
            raise ApiError("Not found", 404)

    return Handler


def make_server(app, port):
    app.current_port = port
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    srv.daemon_threads = True
    return srv
