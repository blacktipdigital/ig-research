"""Demo data: 3 fake accounts x 30 Reels, fake transcripts and 3 fake breakdowns.

Writes only to data/demo.db and %TEMP%\\igr-demo-notes. Never touches igr.db or the real notes folder.
"""
import json
import random
import shutil
import string
from datetime import datetime, timedelta, timezone

from . import transcribe, apify, metrics, notes
from .core import Ctx, now_iso

ACCOUNTS = [
    ("demo_growthlab", "Growth Lab (demo)", 24000),
    ("demo_agencyowner", "Agency Owner Daily (demo)", 61000),
    ("demo_aiautomations", "AI Automations Now (demo)", 9000),
]

# category, hook (with {n}), template, topic, body lines, rehook (idx into body, technique, purpose), cta
SPECS = [
    dict(category="List", hook="{n} AI tools that replaced my entire front desk.",
         template="[Number] [tools/things] that replaced my [role or job].",
         topic="AI tools for a service business front desk",
         body=["Number one is a missed call text back. Every call you miss now gets a reply in seconds.",
               "Number two books the appointment straight onto your calendar. No back and forth.",
               "But here is the one nobody talks about. It follows up with cold leads for you.",
               "That last one paid for the whole setup in nine days.",
               "Number three is the review request that goes out after every job."],
         rehooks=[(2, "Open loop", "Teases the best item to keep people watching"),
                  (3, "Stakes raise", "Adds a concrete payoff to the tease")],
         cta="Comment AUTOMATE and I will send you the setup."),
    dict(category="Secret Reveal / Breakdown", hook="Here is exactly how I booked {n} jobs in one weekend.",
         template="Here is exactly how I [result] in [timeframe].",
         topic="A booking workflow breakdown",
         body=["Step one, I connected the business phone line to a text system.",
               "Step two, every missed call triggers one short message. Not a pitch. A question.",
               "Now watch what happens when they reply. This is where most people mess up.",
               "The reply routes to a calendar link, not a person. That is the whole trick.",
               "Saturday morning I woke up to a full schedule."],
         rehooks=[(2, "Pattern interrupt", "Direct address resets attention"),
                  (3, "Pivot line", "Names the single insight")],
         cta="Follow for the full build, one system per week."),
    dict(category="Trap / Mistake", hook="Stop doing this if you want your agency to survive past year one.",
         template="Stop doing [common action] if you want [desired outcome].",
         topic="Agency mistakes that kill retention",
         body=["You are selling features. Clients do not care about features.",
               "They care about the three calls they missed last week.",
               "So I changed one sentence in every pitch. Same offer, different opening.",
               "Close rate went from one in ten to one in four.",
               "Here is the sentence."],
         rehooks=[(2, "Open loop", "Promises a specific sentence"),
                  (4, "Callback", "Returns to the promise before the payoff")],
         cta="Save this and use it on your next call."),
    dict(category="Case Study", hook="This plumber was losing {n} thousand dollars a month and did not know it.",
         template="This [business type] was losing [amount] a [period] and did not know it.",
         topic="Missed-call revenue case study",
         body=["We pulled his call log. Forty-one missed calls in thirty days.",
               "Average job is four hundred dollars. Do the math.",
               "We set up one text back and one follow-up sequence.",
               "Week two, he booked eleven of those back.",
               "That is not AI magic. That is just answering the phone."],
         rehooks=[(1, "Stakes raise", "Invites the viewer to do the math"),
                  (4, "Pivot line", "Reframes the win as simple")],
         cta="DM me AUDIT and I will check your missed calls for free."),
    dict(category="Question", hook="What if your website could answer every customer question at 2 a.m.?",
         template="What if your [asset] could [impressive thing] at [odd time]?",
         topic="AI chat for local businesses",
         body=["Most local sites are brochures. Nobody reads a brochure at night.",
               "A chat widget trained on your own pricing and hours changes that.",
               "Wait, it gets better. It collects the phone number before it says goodbye.",
               "Then it texts the lead and puts them in your pipeline.",
               "You wake up to warm leads instead of unread emails."],
         rehooks=[(2, "Pattern interrupt", "Mid-video energy spike"),
                  (3, "List counter", "Chains the next step")],
         cta="Link in bio if you want it built for your business."),
    dict(category="Personal Experience", hook="I spent {n} months building the wrong thing. Here is what I learned.",
         template="I spent [time] building [wrong thing]. Here is what I learned.",
         topic="Build-in-public lessons",
         body=["I built a full dashboard nobody asked for.",
               "Three clients said the same thing. Just text me the number.",
               "So I deleted the dashboard and kept one workflow.",
               "That workflow is now my best selling offer.",
               "Ship the small thing before you build the big thing."],
         rehooks=[(1, "Open loop", "Hints at a reversal"),
                  (3, "Stakes raise", "Shows the payoff of the reversal")],
         cta="Follow along, I post every build."),
    dict(category="Comparison", hook="Zapier versus a real CRM workflow, and it is not close.",
         template="[Tool A] versus [Tool B], and it is not close.",
         topic="Automation tool comparison",
         body=["Zapier is great for gluing two apps together.",
               "But your leads, your messages and your calendar already live in one place.",
               "So the workflow should live there too.",
               "Fewer moving parts means fewer 3 a.m. failures.",
               "I moved six clients off glue code last quarter."],
         rehooks=[(1, "Pivot line", "Turns the comparison into the argument"),
                  (4, "Receipts", "Concrete number backs the claim")],
         cta="Comment WORKFLOW for the checklist."),
    dict(category="Curiosity Gap", hook="Nobody tells you this about cold outreach in your first {n} days.",
         template="Nobody tells you this about [topic] in your first [period].",
         topic="Cold outreach early lessons",
         body=["Your first fifty emails will get ignored. That is normal.",
               "The real signal is who replies with a question.",
               "Those people are not buying yet. They are testing you.",
               "So reply fast and keep it short.",
               "That one habit doubled my booked calls."],
         rehooks=[(2, "Open loop", "Reveals a counterintuitive idea"),
                  (4, "Stakes raise", "Quantifies the habit")],
         cta="Save this for your first campaign."),
]

COMMENTS = ["This is gold, saving it", "Does this work for dentists too?", "Been doing this for a year, can confirm",
            "What tool is that?", "Comment AUTOMATE", "Needed this today", "How long did setup take?"]


def build_timeline(spec, n):
    """Return (lines [{text,start,end}], hook_idx, rehook_times, cta_time)."""
    texts = [spec["hook"].format(n=n)] + spec["body"] + [spec["cta"]]
    lines, t = [], 0.4
    for tx in texts:
        words = tx.split()
        dur = max(1.6, len(words) * 0.36)
        lines.append({"text": tx, "start": round(t, 2), "end": round(t + dur, 2)})
        t += dur + 0.35
    return lines


def words_for(lines):
    out = []
    for ln in lines:
        ws = ln["text"].split()
        step = (ln["end"] - ln["start"]) / max(1, len(ws))
        for i, w in enumerate(ws):
            out.append({"word": w, "start": round(ln["start"] + i * step, 2),
                        "end": round(ln["start"] + (i + 1) * step, 2)})
    return out


def fake_breakdown(spec, lines, n, handle):
    rehooks = []
    for idx, tech, purpose in spec["rehooks"]:
        ln = lines[idx + 1]
        rehooks.append({"time": ln["start"], "line": ln["text"], "technique": tech, "purpose": purpose})
    hook = lines[0]
    body_end = lines[-2]["end"]
    return {
        "summary": f"{spec['topic']}. Opens with a {spec['category'].lower()} hook and pays it off in {len(spec['body'])} beats.",
        "topic": spec["topic"],
        "angle": "Concrete numbers and a real small-business result instead of tool talk.",
        "seed": spec["topic"],
        "common_belief": "You need a big budget and a tech team to automate a local business.",
        "contrarian_reality": "One small workflow does most of the work, and it pays back in days.",
        "supporting_evidence": ["Specific counts and dollar amounts", "A named business type"],
        "spoken_hook": {"text": hook["text"], "start": hook["start"], "end": hook["end"],
                        "category": spec["category"], "template": spec["template"],
                        "why_it_works": "It names a clear result and makes the viewer want the method."},
        "rehooks": rehooks,
        "structure": {
            "format_category": "Talking head", "format_type": "Hook, steps, payoff",
            "sections": [
                {"name": "Hook", "start": hook["start"], "end": hook["end"], "summary": "States the promise"},
                {"name": "Body", "start": lines[1]["start"], "end": body_end, "summary": "Walks through the steps"},
                {"name": "CTA", "start": lines[-1]["start"], "end": lines[-1]["end"], "summary": "Asks for a keyword comment"}]},
        "cta": {"text": lines[-1]["text"], "time": lines[-1]["start"], "type": "Comment keyword"},
        "hook_alignment": "Strong. Every beat delivers on the opening promise.",
        "editing_read": "Fast talking-head edit. Jump cuts every 2 to 3 seconds keep the energy up, with a cut right after the hook.",
        "takeaways": [
            "Open with a real number from a client build, then tease the step most people miss.",
            "Use one rehook around the 40 percent mark that raises the stakes.",
            "End with a single keyword CTA tied to a free audit."],
    }


def build_demo(ctx, seed=7):
    """(Re)build the demo DB contents."""
    rnd = random.Random(seed)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    with ctx.tx() as con:
        for t in ("accounts", "reels", "snapshots", "transcripts", "breakdowns", "user_notes", "runs", "editing"):
            con.execute(f"DELETE FROM {t}")
        con.execute("DELETE FROM sqlite_sequence")
        for handle, name, base in ACCOUNTS:
            con.execute("INSERT INTO accounts(handle, full_name, added_at, backfilled, active, last_refreshed) VALUES(?,?,?,?,?,?)",
                        (handle, name, now_iso(), 1, 1, now_iso()))
            for i in range(30):
                sc = "DEMO" + "".join(rnd.choice(string.ascii_letters + string.digits) for _ in range(7))
                posted = now - timedelta(days=2 + i * 3.7 + rnd.random() * 1.5, hours=rnd.randint(0, 12))
                spike = rnd.choice([1, 1, 1, 1, 1, 1, 2.2, 3.4, 6.5]) if i not in (0,) else 1
                views = int(base * rnd.lognormvariate(0, 0.35) * spike)
                hidden = (i == 11 and handle == "demo_growthlab")
                likes = None if hidden else int(views * rnd.uniform(0.018, 0.07))
                comments = int(views * rnd.uniform(0.001, 0.008))
                brand = i in (5, 19) and handle != "demo_aiautomations"
                spec = SPECS[(i + len(handle)) % len(SPECS)]
                cm = [{"text": rnd.choice(COMMENTS), "user": f"viewer{rnd.randint(10, 99)}",
                       "likes": rnd.randint(0, 120), "at": now_iso()} for _ in range(5)]
                cap = f"{spec['topic']}. {spec['hook'].format(n=rnd.randint(3, 9))} #ai #smallbusiness"
                con.execute(
                    """INSERT INTO reels(shortcode,handle,owner_full_name,url,caption,hashtags,posted_at,duration,
                       video_play_count,video_view_count,views,likes,comments,latest_comments,display_url,video_url,
                       video_url_fetched_at,music,paid_partnership,sponsors,brand_deal,er,first_seen,last_scraped)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (sc, handle, name, f"https://www.instagram.com/reel/{sc}/", cap, json.dumps(["ai", "smallbusiness"]),
                     posted.isoformat(), round(rnd.uniform(18, 58), 1), views, int(views * 0.4), views, likes, comments,
                     json.dumps(cm), None, None, None, json.dumps({"song": "Original audio"}),
                     1 if brand else 0, json.dumps([{"username": "demo_brand"}] if brand else []), 1 if brand else 0,
                     metrics.engagement_rate(likes, comments, views), now_iso(), now_iso()))
    apify.recompute_outliers(ctx)
    # transcripts for ~80% of reels (skip the 18 lowest-ranked by id order for variety)
    reels = ctx.q("SELECT id, handle, duration FROM reels ORDER BY id")
    with ctx.tx() as con:
        for k, r in enumerate(reels):
            if k % 5 == 4:
                continue
            spec = SPECS[(r["id"] + len(r["handle"])) % len(SPECS)]
            n = rnd.randint(3, 9)
            lines = build_timeline(spec, n)
            words = words_for(lines)
            con.execute(
                "INSERT INTO transcripts(reel_id,status,language,duration,segments,words,text,model,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (r["id"], "done", "en", lines[-1]["end"] + 0.5, json.dumps(lines), json.dumps(words),
                 " ".join(x["text"] for x in lines), "demo", now_iso()))
            con.execute("UPDATE reels SET duration=?, caption=? WHERE id=?",
                        (round(lines[-1]["end"] + 0.5, 1), f"{lines[0]['text']} {spec['topic']}. #ai #smallbusiness", r["id"]))
            dur = lines[-1]["end"] + 0.5
            step = rnd.choice([1.2, 1.8, 2.5, 4.0, 7.0])
            cuts, t = [], step * rnd.uniform(0.5, 1.0)
            while t < dur - 0.5:
                cuts.append(round(t, 2))
                t += step * rnd.uniform(0.6, 1.4)
            e = transcribe.editing_stats(cuts, dur)
            con.execute("INSERT INTO editing(reel_id,cuts,cut_count,avg_shot,cuts_per_min,first_cut,created_at) VALUES(?,?,?,?,?,?,?)",
                        (r["id"], json.dumps(cuts), e["cut_count"], e["avg_shot"], e["cuts_per_min"], e["first_cut"], now_iso()))
    # 3 breakdowns on the top transcribed outliers, from different specs
    top = ctx.q("""SELECT r.id, r.handle FROM reels r JOIN transcripts t ON t.reel_id=r.id
                   WHERE r.outlier IS NOT NULL ORDER BY r.outlier DESC LIMIT 3""")
    with ctx.tx() as con:
        for r in top:
            spec = SPECS[(r["id"] + len(r["handle"])) % len(SPECS)]
            tr = json.loads(con.execute("SELECT segments FROM transcripts WHERE reel_id=?", (r["id"],)).fetchone()[0])
            # rebuild the spec timeline from stored lines
            n = 5
            lines = tr
            data = fake_breakdown(spec, lines, n, r["handle"])
            con.execute("INSERT INTO breakdowns(reel_id,data,model,hook_text,hook_category,created_at) VALUES(?,?,?,?,?,?)",
                        (r["id"], json.dumps(data), "demo", data["spoken_hook"]["text"],
                         data["spoken_hook"]["category"], now_iso()))
        # a couple of shortlisted reels with visual notes
        for r in ctx.q("SELECT id FROM reels ORDER BY outlier DESC LIMIT 2"):
            con.execute("INSERT INTO user_notes(reel_id, visual_hook, onscreen_text, editing, other, shortlist, updated_at) VALUES(?,?,?,?,?,?,?)",
                        (r["id"], "Fast zoom-in on the phone screen", "Big yellow number in the first frame",
                         "Jump cuts every 2 seconds, b-roll of the dashboard", "", 1, now_iso()))
    ctx.run("INSERT INTO runs(apify_run_id, kind, started_at, finished_at, status, handles, items, estimated_usd, cost_usd) VALUES(?,?,?,?,?,?,?,?,?)",
            ("demo-run", "backfill", now_iso(), now_iso(), "SUCCEEDED", json.dumps([a[0] for a in ACCOUNTS]), 90, 0.24, 0.236))
    notes.regenerate(ctx)


def clear_demo():
    ctx = Ctx(demo=True)
    try:
        ctx.db().close()
    except Exception:
        pass
    for p in (ctx.db_path,):
        p.unlink(missing_ok=True)
    shutil.rmtree(ctx.notes_dir, ignore_errors=True)
    return str(ctx.db_path)
