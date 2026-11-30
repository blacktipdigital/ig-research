"""Apify ingest: item mapping, REST client, refresh orchestration.

Actor: apify~instagram-reel-scraper. Input fields (confirmed from the build's inputSchema):
  username (array of usernames / profile URLs / reel URLs), resultsLimit (per profile),
  includeSharesCount / includeTranscript / includeDownloadedVideo (add-ons, always false here).
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import metrics
from .core import APP_DIR, now_iso, parse_dt, read_env

ACTOR = "apify~instagram-reel-scraper"
API = "https://api.apify.com/v2"
USER_AGENT = "igr-app/1.0"


class ApifyError(Exception):
    pass


class NeedsConfirm(Exception):
    def __init__(self, estimate, remaining):
        super().__init__("Estimated cost exceeds the remaining free credit")
        self.estimate = estimate
        self.remaining = remaining


# ---------- token ----------

def get_token():
    return read_env("APIFY_TOKEN")


# ---------- handles ----------

_HANDLE_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")


def parse_handle(text):
    """Accepts @handle, handle, or a profile URL. Returns lowercase handle or None."""
    t = (text or "").strip()
    if not t:
        return None
    if "instagram.com" in t:
        if not t.startswith("http"):
            t = "https://" + t
        path = urllib.parse.urlparse(t).path.strip("/").split("/")
        if not path or not path[0] or path[0] in ("p", "reel", "reels", "explore", "stories"):
            return None
        t = path[0]
    t = t.lstrip("@").strip()
    return t.lower() if _HANDLE_RE.match(t) else None


# ---------- item mapping ----------

def _json(v):
    return json.dumps(v, ensure_ascii=False) if v is not None else None


def _norm_ts(ts):
    d = parse_dt(ts)
    return d.isoformat() if d else None


def map_item(item, fetched_at=None):
    """Map one dataset item to a reels-row dict. Returns None if unusable."""
    if not isinstance(item, dict) or item.get("error"):
        return None
    sc = item.get("shortCode")
    if not sc:
        return None
    fetched_at = fetched_at or now_iso()
    play = item.get("videoPlayCount")
    view = item.get("videoViewCount")
    views = metrics.resolve_views(play, view)
    likes = item.get("likesCount")
    comments = item.get("commentsCount")
    sponsors = item.get("sponsors") or []
    paid = bool(item.get("paidPartnership"))
    comments_list = []
    for c in item.get("latestComments") or []:
        if isinstance(c, dict) and c.get("text"):
            comments_list.append({
                "text": c.get("text"),
                "user": c.get("ownerUsername"),
                "likes": c.get("likesCount") or 0,
                "at": c.get("timestamp"),
            })
    music = item.get("musicInfo")
    if isinstance(music, dict):
        music = {"artist": music.get("artist_name"), "song": music.get("song_name"),
                 "original": music.get("uses_original_audio")}
    # Collabs carry the co-author as owner; credit the tracked grid the reel was scraped from.
    owner = (item.get("ownerUsername") or "").lower()
    handle = parse_handle(item.get("inputUrl") or "") or owner
    return {
        "shortcode": sc,
        "handle": handle,
        "owner": owner,
        "owner_full_name": item.get("ownerFullName"),
        "url": f"https://www.instagram.com/reel/{sc}/",
        "caption": item.get("caption") or "",
        "hashtags": _json(item.get("hashtags") or []),
        "posted_at": _norm_ts(item.get("timestamp")),
        "duration": item.get("videoDuration"),
        "video_play_count": play,
        "video_view_count": view,
        "views": views,
        "likes": likes if (likes is not None and likes >= 0) else None,
        "comments": comments if (comments is not None and comments >= 0) else None,
        "latest_comments": _json(comments_list),
        "display_url": item.get("displayUrl"),
        "video_url": item.get("videoUrl"),
        "video_url_fetched_at": fetched_at if item.get("videoUrl") else None,
        "music": _json(music),
        "paid_partnership": 1 if paid else 0,
        "sponsors": _json(sponsors),
        "brand_deal": 1 if (paid or sponsors) else 0,
        "er": metrics.engagement_rate(likes, comments, views),
    }


# ---------- REST client ----------

class Apify:
    def __init__(self, token=None, opener=None):
        self.token = token if token is not None else get_token()
        self._open = opener or urllib.request.urlopen

    def _req(self, method, path, body=None, query=None):
        url = API + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if not self.token:
            raise ApifyError("No APIFY_TOKEN found. Set the env var or put it in .env")
        headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with self._open(req, timeout=60) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            msg = ""
            try:
                msg = json.loads(e.read().decode("utf-8", "replace")).get("error", {}).get("message", "")
            except Exception:
                pass
            raise ApifyError(f"Apify HTTP {e.code}: {msg or e.reason}") from None
        except urllib.error.URLError as e:
            raise ApifyError(f"Network error: {e.reason}") from None
        return json.loads(raw.decode("utf-8")) if raw else {}

    def limits(self):
        """Month-to-date usage: used, limit, remaining (USD), cycle_end."""
        d = self._req("GET", "/users/me/limits")["data"]
        used = float(d["current"]["monthlyUsageUsd"])
        limit = float(d["limits"]["maxMonthlyUsageUsd"])
        return {"used": used, "limit": limit, "remaining": max(0.0, limit - used),
                "cycle_end": d.get("monthlyUsageCycle", {}).get("endAt")}

    def start_run(self, usernames, limit, max_charge_usd=None):
        body = {
            "username": list(usernames),
            "resultsLimit": int(limit),
            "includeSharesCount": False,
            "includeTranscript": False,
            "includeDownloadedVideo": False,
        }
        q = {"maxTotalChargeUsd": f"{max_charge_usd:.4f}"} if max_charge_usd else None
        return self._req("POST", f"/acts/{ACTOR}/runs", body=body, query=q)["data"]

    def get_run(self, run_id):
        return self._req("GET", f"/actor-runs/{run_id}")["data"]

    def dataset_items(self, dataset_id):
        return self._req("GET", f"/datasets/{dataset_id}/items",
                         query={"format": "json", "clean": "true"})


# ---------- planning ----------

def build_plan(ctx):
    cfg = ctx.cfg()
    accts = ctx.q("SELECT handle, backfilled FROM accounts WHERE active=1 ORDER BY handle")
    new = [a["handle"] for a in accts if not a["backfilled"]]
    old = [a["handle"] for a in accts if a["backfilled"]]
    groups = []
    if new:
        groups.append({"kind": "backfill", "handles": new, "limit": int(cfg["backfill_limit"])})
    if old:
        groups.append({"kind": "refresh", "handles": old, "limit": int(cfg["refresh_limit"])})
    est = metrics.estimate_cost(groups, cfg["prices"])
    return {"groups": groups, "estimate": est, "accounts": len(accts)}


def usage_info(ctx, client=None):
    """Usage dict, or {'error': msg, ...} when there is no token or no network."""
    cfg = ctx.cfg()
    try:
        client = client or Apify()
        return client.limits()
    except ApifyError as e:
        return {"error": str(e), "limit": cfg["free_credit_usd"], "used": None, "remaining": None}


# ---------- ingest ----------

def download_thumb(ctx, shortcode, url):
    if not url:
        return
    ctx.thumbs_dir.mkdir(parents=True, exist_ok=True)
    dest = ctx.thumbs_dir / f"{shortcode}.jpg"
    if dest.exists() and dest.stat().st_size > 0:
        return
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with open(dest, "wb") as f:
            f.write(data)
    except Exception:
        pass


REEL_COLS = ["shortcode", "handle", "owner_full_name", "url", "caption", "hashtags", "posted_at",
             "duration", "video_play_count", "video_view_count", "views", "likes", "comments",
             "latest_comments", "display_url", "video_url", "video_url_fetched_at", "music",
             "paid_partnership", "sponsors", "brand_deal", "er"]


def ingest_items(ctx, items, download_thumbs=True):
    """Upsert mapped items + snapshots. Returns {handle: count}."""
    stamp = now_iso()
    counts = {}
    mapped = []
    for it in items:
        m = map_item(it, stamp)
        if m and m["handle"]:
            mapped.append(m)
    with ctx.tx() as con:
        for m in mapped:
            row = con.execute("SELECT id, handle FROM reels WHERE shortcode=?", (m["shortcode"],)).fetchone()
            if row is None:
                cols = REEL_COLS + ["first_seen", "last_scraped"]
                vals = [m[c] for c in REEL_COLS] + [stamp, stamp]
                cur = con.execute(
                    f"INSERT INTO reels({','.join(cols)}) VALUES({','.join('?' * len(cols))})", vals)
                rid = cur.lastrowid
            else:
                rid = row["id"]
                if row["handle"] == m["owner"] and con.execute(
                        "SELECT 1 FROM accounts WHERE handle=?", (m["owner"],)).fetchone():
                    m["handle"] = m["owner"]  # same reel on two tracked grids: the owner's grid wins
                sets = [c for c in REEL_COLS if c not in ("shortcode", "video_url", "video_url_fetched_at")]
                vals = [m[c] for c in sets]
                sql = f"UPDATE reels SET {','.join(c + '=?' for c in sets)}, last_scraped=?"
                vals.append(stamp)
                if m["video_url"]:
                    sql += ", video_url=?, video_url_fetched_at=?"
                    vals += [m["video_url"], m["video_url_fetched_at"]]
                con.execute(sql + " WHERE id=?", vals + [rid])
            con.execute("INSERT INTO snapshots(reel_id, scraped_at, views, likes, comments) VALUES(?,?,?,?,?)",
                        (rid, stamp, m["views"], m["likes"], m["comments"]))
            counts[m["handle"]] = counts.get(m["handle"], 0) + 1
    if download_thumbs:
        for m in mapped:
            download_thumb(ctx, m["shortcode"], m["display_url"])
    return counts


def recompute_outliers(ctx):
    handles = [r["handle"] for r in ctx.q("SELECT DISTINCT handle FROM reels")]
    with ctx.tx() as con:
        for h in handles:
            rows = [dict(r) for r in con.execute(
                "SELECT id, posted_at, views, last_scraped FROM reels WHERE handle=?", (h,))]
            res = metrics.compute_outliers(rows)
            for rid, (score, approx) in res.items():
                con.execute("UPDATE reels SET outlier=?, outlier_approx=? WHERE id=?",
                            (score, 1 if approx else 0, rid))


# ---------- refresh ----------

def refresh(ctx, confirm=False, progress=None, client=None, poll_secs=5, timeout_secs=1800):
    """Run all groups sequentially. Raises NeedsConfirm / ApifyError."""
    progress = progress or (lambda msg: None)
    cfg = ctx.cfg()
    plan = build_plan(ctx)
    if not plan["groups"]:
        raise ApifyError("No active accounts. Add accounts first.")
    client = client or Apify()
    usage = client.limits()
    est = plan["estimate"]["usd"]
    if est > usage["remaining"] and not confirm:
        raise NeedsConfirm(plan["estimate"], usage["remaining"])
    total_cost = 0.0
    total_items = 0
    for gi, g in enumerate(plan["groups"], 1):
        g_est = metrics.estimate_cost([g], cfg["prices"])["usd"]
        progress(f"Starting run {gi}/{len(plan['groups'])} ({g['kind']}, {len(g['handles'])} accounts)")
        started = now_iso()
        run = client.start_run(g["handles"], g["limit"], max_charge_usd=g_est + 0.01)
        run_row = ctx.run(
            "INSERT INTO runs(apify_run_id, kind, started_at, status, handles, estimated_usd) VALUES(?,?,?,?,?,?)",
            (run["id"], g["kind"], started, run.get("status", "READY"), json.dumps(g["handles"]), g_est)).lastrowid
        deadline = time.time() + timeout_secs
        while run.get("status") in ("READY", "RUNNING", None) and time.time() < deadline:
            time.sleep(poll_secs)
            run = client.get_run(run["id"])
            progress(f"Run {gi}/{len(plan['groups'])}: {run.get('status')}")
        status = run.get("status")
        cost = run.get("usageTotalUsd")
        if status != "SUCCEEDED":
            if status in ("READY", "RUNNING"):
                status = "TIMED-OUT-LOCAL"
            ctx.run("UPDATE runs SET finished_at=?, status=?, cost_usd=?, error=? WHERE id=?",
                    (now_iso(), status, cost, "Run did not succeed", run_row))
            raise ApifyError(f"Apify run ended with status {status}")
        items = client.dataset_items(run["defaultDatasetId"])
        progress(f"Run {gi}: saving {len(items)} reels")
        counts = ingest_items(ctx, items)
        stamp = now_iso()
        if cost is None:
            cost = len(items) * cfg["prices"]["reel"] + cfg["prices"]["run_start"]
        with ctx.tx() as con:
            for h in g["handles"]:
                n = counts.get(h, 0)
                con.execute("UPDATE accounts SET last_refreshed=?, backfilled=CASE WHEN ?>0 THEN 1 ELSE backfilled END WHERE handle=?",
                            (stamp, n, h))
                nm = [i.get("ownerFullName") for i in items
                      if (i.get("ownerUsername") or "").lower() == h and i.get("ownerFullName")]
                if nm:
                    con.execute("UPDATE accounts SET full_name=? WHERE handle=?", (nm[0], h))
            con.execute("UPDATE runs SET finished_at=?, status=?, items=?, cost_usd=? WHERE id=?",
                        (stamp, "SUCCEEDED", len(items), cost, run_row))
        total_cost += cost
        total_items += len(items)
    recompute_outliers(ctx)
    progress("Outlier scores recomputed")
    return {"items": total_items, "cost_usd": round(total_cost, 4)}
