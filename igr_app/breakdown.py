"""AI breakdowns through Claude.

Two ways to reach Claude, tried in this order:
1. An Anthropic API key (ANTHROPIC_API_KEY in the environment or .env). Pay per use.
2. The Claude Code CLI (`claude`), if it is installed and signed in. Uses that subscription.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading

from .core import find_claude, now_iso, read_env, temp_root

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

HOOK_CATEGORIES = [
    "List", "Secret Reveal / Breakdown", "Authority", "Tutorial", "Case Study",
    "Scenario / Hypothetical", "Comparison", "Ranking / Rating", "Problem", "Question",
    "Personal Experience", "Trap / Mistake", "Curiosity Gap", "Receipts",
]

SYSTEM_PROMPT = """You analyze short-form Instagram Reels for a creator who studies what works.
You get one Reel: stats, caption, top comments and a timestamped transcript.
Return ONE strict JSON object and nothing else. No markdown fences, no commentary.
Never use em dashes anywhere. Use commas, periods or hyphens instead.
Keep every string short and concrete. Times are seconds as numbers.

Schema:
{
  "summary": "2 sentences max",
  "topic": "what the Reel is about",
  "angle": "the unique angle",
  "seed": "the core idea in one line",
  "common_belief": "what most people believe (empty string if none)",
  "contrarian_reality": "the flip the Reel creates (empty string if none)",
  "supporting_evidence": ["proof points used"],
  "spoken_hook": {
    "text": "exact spoken hook, first 1-2 sentences",
    "start": 0.0, "end": 3.0,
    "category": "one hook category",
    "template": "the hook rewritten with [bracketed] variables so it can be reused",
    "why_it_works": "one or two sentences"
  },
  "rehooks": [
    {"time": 12.5, "line": "exact spoken line", "technique": "short technique name", "purpose": "what it does for retention"}
  ],
  "structure": {
    "format_category": "e.g. Talking head, Voiceover, Listicle, Story",
    "format_type": "more specific type",
    "sections": [{"name": "Hook", "start": 0.0, "end": 3.0, "summary": "one line"}]
  },
  "cta": {"text": "exact CTA line or empty", "time": 0.0, "type": "e.g. Comment keyword, Follow, Link in bio, None"},
  "hook_alignment": "how well the hook matches the rest of the video",
  "editing_read": "1-2 sentences on the edit style the cut data and transcript suggest (pacing, where cuts land, talking head vs b-roll). Empty string if there is no cut data",
  "takeaways": ["exactly 3 concrete ways the creator could adapt this"]
}

Hook categories (use one of these; invent a new short category only if none fits):
__CATEGORIES__

Rehooks are spoken lines AFTER the hook that pull the viewer back in mid-video. Name the technique
yourself (open loop, pattern interrupt, stakes raise, pivot line, list counter, callback, tease, etc.).
Use only lines that really appear in the transcript, with their real timestamps.
Mid-video means not the opening hook and not the final CTA. Return an empty list if there are none.

The creator's profile, for takeaways:
__PERSONA__
"""

REQUIRED = ["summary", "spoken_hook", "rehooks", "structure", "takeaways"]


class BreakdownError(Exception):
    pass


def clean_text(s):
    return s.replace(" — ", ", ").replace("—", "-")


def _clean(o):
    if isinstance(o, str):
        return clean_text(o)
    if isinstance(o, list):
        return [_clean(x) for x in o]
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    return o


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def extract_json(text):
    """Find the first JSON object in the model output."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    start = t.find("{")
    end = t.rfind("}")
    if start < 0 or end <= start:
        raise BreakdownError("No JSON object in model output")
    try:
        return json.loads(t[start:end + 1])
    except ValueError as e:
        raise BreakdownError(f"Invalid JSON: {e}") from None


def validate(d):
    """Check shape, fill defaults, coerce numbers. Raises BreakdownError."""
    if not isinstance(d, dict):
        raise BreakdownError("Top level is not an object")
    for k in REQUIRED:
        if k not in d:
            raise BreakdownError(f"Missing key: {k}")
    h = d["spoken_hook"]
    if not isinstance(h, dict) or not str(h.get("text", "")).strip():
        raise BreakdownError("spoken_hook.text is missing")
    h["start"] = _num(h.get("start"))
    h["end"] = _num(h.get("end"), h["start"])
    h.setdefault("category", "Curiosity Gap")
    h.setdefault("template", h["text"])
    h.setdefault("why_it_works", "")
    if not isinstance(d["rehooks"], list):
        raise BreakdownError("rehooks must be a list")
    rh = []
    for r in d["rehooks"]:
        if not isinstance(r, dict) or not r.get("line"):
            continue
        rh.append({"time": _num(r.get("time")), "line": str(r["line"]),
                   "technique": str(r.get("technique") or "unnamed").strip(),
                   "purpose": str(r.get("purpose") or "")})
    d["rehooks"] = rh
    s = d["structure"]
    if not isinstance(s, dict):
        raise BreakdownError("structure must be an object")
    s.setdefault("format_category", "")
    s.setdefault("format_type", "")
    secs = []
    for x in s.get("sections") or []:
        if isinstance(x, dict):
            secs.append({"name": str(x.get("name", "")), "start": _num(x.get("start")),
                         "end": _num(x.get("end")), "summary": str(x.get("summary", ""))})
    s["sections"] = secs
    cta = d.get("cta")
    if not isinstance(cta, dict):
        cta = {}
    d["cta"] = {"text": str(cta.get("text", "")), "time": _num(cta.get("time")),
                "type": str(cta.get("type", ""))}
    for k in ("topic", "angle", "seed", "common_belief", "contrarian_reality", "hook_alignment", "editing_read"):
        d[k] = str(d.get(k) or "")
    ev = d.get("supporting_evidence")
    d["supporting_evidence"] = [str(x) for x in ev] if isinstance(ev, list) else []
    tk = d["takeaways"]
    if not isinstance(tk, list) or not tk:
        raise BreakdownError("takeaways must be a non-empty list")
    d["takeaways"] = [str(x) for x in tk][:3]
    return _clean(d)


def fmt_time(t):
    t = int(round(t or 0))
    return f"{t // 60:02d}:{t % 60:02d}"


def build_input(reel, transcript_segments, comments, editing=None):
    lines = [f"[{fmt_time(s['start'])}] {s['text']}" for s in transcript_segments]
    top = sorted(comments, key=lambda c: c.get("likes") or 0, reverse=True)[:8]
    stats = (f"views {reel['views']}, likes {reel['likes']}, comments {reel['comments']}, "
             f"duration {reel['duration']}s, outlier {reel['outlier']}")
    cm = "\n".join(f"- {c.get('user')}: {c.get('text')}" for c in top) or "(none)"
    ed = "(not measured)"
    if editing:
        cuts = ", ".join(f"{t:.1f}s" for t in editing["cuts"][:80])
        ed = (f"{editing['cut_count']} hard cuts, average shot {editing['avg_shot']}s, "
              f"{editing['cuts_per_min']} cuts per minute, first cut at {editing['first_cut']}s\n"
              f"Cut times: {cuts or 'none (one continuous shot)'}")
    return (f"REEL by @{reel['handle']}\nSTATS: {stats}\n\nCAPTION:\n{reel['caption'] or '(none)'}\n\n"
            f"EDITING (auto-detected scene cuts):\n{ed}\n\n"
            f"TOP COMMENTS:\n{cm}\n\nTIMESTAMPED TRANSCRIPT:\n" + "\n".join(lines))


MODEL_ALIASES = {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5", "haiku": "claude-haiku-5-5"}
# Models that accept the server-side refusal fallback ("fallbacks": "default").
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2"}


def system_prompt(persona):
    return (SYSTEM_PROMPT.replace("__CATEGORIES__", ", ".join(HOOK_CATEGORIES))
            .replace("__PERSONA__", persona or "(no persona set)"))


def ai_backend(cfg):
    """Which way breakdowns reach Claude: "api", "cli" or None."""
    if read_env("ANTHROPIC_API_KEY"):
        return "api"
    if find_claude(cfg):
        return "cli"
    return None


def call_api(ctx, user_text, persona, model=None):
    """One Messages API call with the official anthropic SDK. Returns the model's text."""
    try:
        import anthropic
    except ImportError:
        raise BreakdownError("The anthropic package is not installed. Run the start script again.") from None
    alias = model or ctx.cfg()["breakdown_model"]
    model_id = MODEL_ALIASES.get(alias, alias)
    client = anthropic.Anthropic(api_key=read_env("ANTHROPIC_API_KEY"))
    kwargs = dict(model=model_id, max_tokens=16000, system=system_prompt(persona),
                  messages=[{"role": "user", "content": user_text}])
    try:
        if model_id in FALLBACK_MODELS:
            resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                               fallbacks="default", **kwargs)
        else:
            resp = client.messages.create(**kwargs)
    except anthropic.AuthenticationError:
        raise BreakdownError("Anthropic API key was rejected. Check it in Settings.") from None
    except anthropic.PermissionDeniedError:
        raise BreakdownError("Anthropic API key lacks permission (is billing set up?)") from None
    except anthropic.NotFoundError:
        raise BreakdownError(f"Unknown model '{model_id}'. Fix the breakdown model in Settings.") from None
    except anthropic.RateLimitError:
        raise BreakdownError("Anthropic rate limit hit. Wait a minute and try again.") from None
    except anthropic.APIStatusError as e:
        raise BreakdownError(f"Anthropic API error {e.status_code}: {e.message}"[:300]) from None
    except anthropic.APIConnectionError:
        raise BreakdownError("Could not reach the Anthropic API. Check the internet connection.") from None
    if resp.stop_reason == "refusal":
        raise BreakdownError("Claude declined to analyze this Reel")
    if resp.stop_reason == "max_tokens":
        raise BreakdownError("Claude's answer was cut off (max_tokens)")
    return "".join(b.text for b in resp.content if b.type == "text")


def call_cli(ctx, user_text, persona, model=None):
    """One `claude -p` call through the Claude Code CLI. Returns the model's text."""
    cfg = ctx.cfg()
    model = model or cfg["breakdown_model"]
    claude = find_claude(cfg)
    if not claude:
        raise BreakdownError("Claude Code CLI not found")
    cwd = tempfile.mkdtemp(prefix="claude-", dir=str(temp_root()))
    try:
        cmd = [claude, "-p", "--output-format", "json", "--model", model,
               "--tools", "", "--no-session-persistence", "--disable-slash-commands",
               "--strict-mcp-config", "--setting-sources", "project",
               "--system-prompt", system_prompt(persona)]
        try:
            r = subprocess.run(cmd, input=user_text, capture_output=True, text=True, encoding="utf-8",
                               cwd=cwd, timeout=600, creationflags=NO_WINDOW)
        except FileNotFoundError:
            raise BreakdownError("claude CLI not found. Set claude_path in config.json") from None
        except subprocess.TimeoutExpired:
            raise BreakdownError("claude timed out") from None
        if r.returncode != 0:
            raise BreakdownError("claude failed: " + (r.stderr or r.stdout or "").strip()[-300:])
        try:
            env = json.loads(r.stdout)
        except ValueError:
            return r.stdout
        if env.get("is_error"):
            raise BreakdownError("claude error: " + str(env.get("result"))[:300])
        return env.get("result") or ""
    finally:
        shutil.rmtree(cwd, ignore_errors=True)


def call_claude(ctx, user_text, persona, model=None):
    backend = ai_backend(ctx.cfg())
    if backend == "api":
        return call_api(ctx, user_text, persona, model)
    if backend == "cli":
        return call_cli(ctx, user_text, persona, model)
    raise BreakdownError("No AI set up. Add an Anthropic API key in Settings (or install Claude Code).")


def read_persona(ctx):
    p = ctx.notes_dir / "persona.md"
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def load_reel_bundle(ctx, reel_id):
    reel = ctx.one("SELECT * FROM reels WHERE id=?", (reel_id,))
    if reel is None:
        raise BreakdownError("Reel not found")
    tr = ctx.one("SELECT segments FROM transcripts WHERE reel_id=? AND status='done'", (reel_id,))
    if tr is None:
        raise BreakdownError("Transcribe this Reel first")
    ed = ctx.one("SELECT cuts, cut_count, avg_shot, cuts_per_min, first_cut FROM editing WHERE reel_id=?",
                 (reel_id,))
    editing = None
    if ed is not None:
        editing = dict(ed)
        editing["cuts"] = json.loads(ed["cuts"] or "[]")
    return dict(reel), json.loads(tr["segments"]), editing


def breakdown_reel(ctx, reel_id, caller=None):
    """Produce and store a breakdown. `caller(user_text, persona)` is injectable for tests."""
    reel, segs, editing = load_reel_bundle(ctx, reel_id)
    comments = json.loads(reel.get("latest_comments") or "[]")
    user_text = build_input(reel, segs, comments, editing)
    persona = read_persona(ctx)
    caller = caller or (lambda u, p: call_claude(ctx, u, p))
    last_err = None
    data = None
    for attempt in range(2):
        text = caller(user_text if attempt == 0 else
                      user_text + f"\n\nYour previous answer was rejected ({last_err}). Return ONLY the JSON object.",
                      persona)
        try:
            data = validate(extract_json(text))
            break
        except BreakdownError as e:
            last_err = str(e)
    if data is None:
        raise BreakdownError(f"Model returned unusable JSON twice: {last_err}")
    hook = data["spoken_hook"]
    ctx.run(
        """INSERT INTO breakdowns(reel_id,data,model,hook_text,hook_category,created_at) VALUES(?,?,?,?,?,?)
           ON CONFLICT(reel_id) DO UPDATE SET data=excluded.data, model=excluded.model,
             hook_text=excluded.hook_text, hook_category=excluded.hook_category, created_at=excluded.created_at""",
        (reel_id, json.dumps(data, ensure_ascii=False), ctx.cfg()["breakdown_model"],
         hook["text"], hook["category"], now_iso()))
    return data


def untouched_outliers(ctx, n):
    rows = ctx.q(
        """SELECT r.id FROM reels r
           JOIN transcripts t ON t.reel_id=r.id AND t.status='done'
           LEFT JOIN breakdowns b ON b.reel_id=r.id
           WHERE b.reel_id IS NULL AND r.outlier IS NOT NULL
           ORDER BY r.outlier DESC LIMIT ?""", (int(n),))
    return [r["id"] for r in rows]


class BatchRunner:
    """Runs breakdowns one at a time in a background thread."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.thread = None
        self.lock = threading.Lock()
        self.queue = []
        self.state = {"running": False, "done": 0, "total": 0, "errors": 0, "last_error": None,
                      "current": None}

    def status(self):
        return dict(self.state)

    def enqueue(self, ids):
        with self.lock:
            for i in ids:
                if i not in self.queue and i != self.state["current"]:
                    self.queue.append(i)
            if self.thread and self.thread.is_alive():
                self.state["total"] += len(ids)
                return
            self.state.update(running=True, done=0, errors=0, last_error=None, total=len(self.queue))
            self.thread = threading.Thread(target=self._loop, daemon=True, name="breakdown")
            self.thread.start()

    def _loop(self):
        try:
            while True:
                with self.lock:
                    if not self.queue:
                        break
                    rid = self.queue.pop(0)
                self.state["current"] = rid
                try:
                    breakdown_reel(self.ctx, rid)
                except Exception as e:  # noqa: BLE001
                    self.state["errors"] += 1
                    self.state["last_error"] = str(e)[:300]
                self.state["done"] += 1
        finally:
            self.state.update(running=False, current=None)
            try:
                from . import notes
                notes.regenerate(self.ctx)
            except Exception:
                pass
