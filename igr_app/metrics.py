"""Pure math: views choice, engagement rate, outlier scores, cost estimates, account medians."""
import statistics
from datetime import timedelta

from .core import parse_dt, now_iso

MIN_PRIOR = 5
WINDOW_DAYS = 90
MATURE_DAYS = 3  # views still climbing before this, so a reel this young never sets a baseline


def resolve_views(play, view):
    """videoPlayCount when present, else videoViewCount."""
    if play is not None and play >= 0:
        return play
    if view is not None and view >= 0:
        return view
    return None


def engagement_rate(likes, comments, views):
    """(likes + comments) / views. None if likes are hidden/missing or views are unusable."""
    if likes is None or likes < 0:
        return None
    if not views or views <= 0:
        return None
    c = comments if (comments is not None and comments >= 0) else 0
    return (likes + c) / views


def compute_outliers(reels):
    """reels: list of dicts with id, posted_at, views (and optional last_scraped) for ONE account.

    Returns {id: (score or None, approx bool)}.
    Only mature reels (>= 3 days old when scraped) count toward a baseline. Every reel gets scored.
    Primary: views / median(views of this account's mature reels posted in the 90 days before it,
    excluding itself), needs >= 5 prior reels. Fallback: median of all other mature reels, flagged
    approx, only when the account has >= 5 mature reels. Otherwise None.
    """
    items = []
    for r in reels:
        if r.get("views") is None:
            continue
        posted = parse_dt(r.get("posted_at"))
        scraped = parse_dt(r.get("last_scraped"))
        mature = not (posted and scraped and scraped - posted < timedelta(days=MATURE_DAYS))
        items.append((r["id"], posted, r["views"], mature))
    base = [(oid, op, ov) for oid, op, ov, mature in items if mature]
    total = len(base)
    out = {r["id"]: (None, False) for r in reels}
    for rid, posted, views, _ in items:
        prior = []
        if posted is not None:
            lo = posted - timedelta(days=WINDOW_DAYS)
            for oid, op, ov in base:
                if oid != rid and op is not None and lo <= op < posted:
                    prior.append(ov)
        if len(prior) >= MIN_PRIOR:
            med = statistics.median(prior)
            out[rid] = ((views / med) if med > 0 else None, False)
        elif total >= MIN_PRIOR:
            others = [ov for oid, _, ov in base if oid != rid]
            med = statistics.median(others)
            out[rid] = ((views / med) if med > 0 else None, True)
    return out


def median_views_recent(reels, days=90, now=None):
    """Median views of reels posted within the last N days (None if none)."""
    now = now or parse_dt(now_iso())
    lo = now - timedelta(days=days)
    vals = []
    for r in reels:
        p = parse_dt(r.get("posted_at"))
        if p is not None and p >= lo and r.get("views") is not None:
            vals.append(r["views"])
    return statistics.median(vals) if vals else None


def estimate_cost(groups, prices):
    """groups: [{'handles': [...], 'limit': int}]. Upper bound: every account returns `limit` reels."""
    reels = sum(len(g["handles"]) * g["limit"] for g in groups)
    runs = len(groups)
    usd = reels * prices["reel"] + runs * prices["run_start"]
    return {"reels": reels, "runs": runs, "usd": round(usd, 4)}
