"""Paths, config, SQLite schema and the per-thread connection helper."""
import json
import os
import shutil
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = APP_DIR / ".env"
CONFIG_PATH = APP_DIR / "config.json"

DEFAULTS = {
    "port": 8765,
    "whisper_model": "small",
    "breakdown_model": "sonnet",
    "auto_transcribe": True,
    "backfill_limit": 40,
    "refresh_limit": 15,
    "free_credit_usd": 5.0,
    "prices": {"reel": 0.0026, "run_start": 0.001},
    "claude_path": "",
    "notes_dir": "",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  handle TEXT UNIQUE NOT NULL,
  full_name TEXT,
  added_at TEXT NOT NULL,
  backfilled INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  notes TEXT DEFAULT '',
  last_refreshed TEXT
);
CREATE TABLE IF NOT EXISTS reels(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  shortcode TEXT UNIQUE NOT NULL,
  handle TEXT NOT NULL,
  owner_full_name TEXT,
  url TEXT,
  caption TEXT,
  hashtags TEXT,
  posted_at TEXT,
  duration REAL,
  video_play_count INTEGER,
  video_view_count INTEGER,
  views INTEGER,
  likes INTEGER,
  comments INTEGER,
  latest_comments TEXT,
  display_url TEXT,
  video_url TEXT,
  video_url_fetched_at TEXT,
  music TEXT,
  paid_partnership INTEGER DEFAULT 0,
  sponsors TEXT,
  brand_deal INTEGER DEFAULT 0,
  er REAL,
  outlier REAL,
  outlier_approx INTEGER DEFAULT 0,
  first_seen TEXT,
  last_scraped TEXT
);
CREATE INDEX IF NOT EXISTS idx_reels_handle ON reels(handle);
CREATE INDEX IF NOT EXISTS idx_reels_posted ON reels(posted_at);
CREATE TABLE IF NOT EXISTS snapshots(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  reel_id INTEGER NOT NULL,
  scraped_at TEXT NOT NULL,
  views INTEGER, likes INTEGER, comments INTEGER
);
CREATE INDEX IF NOT EXISTS idx_snap_reel ON snapshots(reel_id);
CREATE TABLE IF NOT EXISTS transcripts(
  reel_id INTEGER PRIMARY KEY,
  status TEXT NOT NULL,
  language TEXT,
  duration REAL,
  segments TEXT,
  words TEXT,
  text TEXT,
  model TEXT,
  error TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS breakdowns(
  reel_id INTEGER PRIMARY KEY,
  data TEXT NOT NULL,
  model TEXT,
  hook_text TEXT,
  hook_category TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS editing(
  reel_id INTEGER PRIMARY KEY,
  cuts TEXT,
  cut_count INTEGER,
  avg_shot REAL,
  cuts_per_min REAL,
  first_cut REAL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_notes(
  reel_id INTEGER PRIMARY KEY,
  visual_hook TEXT DEFAULT '',
  onscreen_text TEXT DEFAULT '',
  editing TEXT DEFAULT '',
  other TEXT DEFAULT '',
  shortlist INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  apify_run_id TEXT,
  kind TEXT,
  started_at TEXT,
  finished_at TEXT,
  status TEXT,
  handles TEXT,
  items INTEGER DEFAULT 0,
  estimated_usd REAL,
  cost_usd REAL,
  error TEXT
);
"""


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def parse_dt(s):
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def load_config():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    tmp = str(CONFIG_PATH) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    os.replace(tmp, CONFIG_PATH)


def read_env(name):
    """A secret from the environment first, then from the .env file next to igr.py."""
    v = os.environ.get(name, "").strip()
    if v:
        return v
    try:
        with open(ENV_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith(name + "="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def write_env(name, value):
    """Set or clear one KEY=value line in .env, keeping the other lines."""
    lines = []
    try:
        with open(ENV_PATH, encoding="utf-8") as f:
            lines = [ln.rstrip("\r\n") for ln in f]
    except OSError:
        pass
    lines = [ln for ln in lines if not ln.strip().startswith(name + "=")]
    value = (value or "").strip()
    if value:
        lines.append(f"{name}={value}")
    tmp = str(ENV_PATH) + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    os.replace(tmp, ENV_PATH)


def find_claude(cfg):
    """Path to the Claude Code CLI, or "" when it is not installed."""
    p = cfg.get("claude_path") or ""
    if p and os.path.exists(p):
        return p
    found = shutil.which("claude")
    if found:
        return found
    for name in ("claude.exe", "claude"):
        default = Path.home() / ".local" / "bin" / name
        if default.exists():
            return str(default)
    return ""


def ffmpeg_path():
    """System ffmpeg if there is one, else the copy bundled with the imageio-ffmpeg package."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return "ffmpeg"


def temp_root():
    p = Path(tempfile.gettempdir()) / "igr"
    p.mkdir(parents=True, exist_ok=True)
    return p


class Ctx:
    """Everything that differs between real and demo mode."""

    def __init__(self, demo=False, db_path=None, notes_dir=None, thumbs_dir=None):
        self.demo = demo
        self.data_dir = APP_DIR / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path) if db_path else self.data_dir / ("demo.db" if demo else "igr.db")
        self.thumbs_dir = Path(thumbs_dir) if thumbs_dir else self.data_dir / "thumbs"
        cfg = load_config()
        if notes_dir:
            self.notes_dir = Path(notes_dir)
        elif demo:
            self.notes_dir = Path(tempfile.gettempdir()) / "igr-demo-notes"
        elif cfg.get("notes_dir"):
            self.notes_dir = Path(cfg["notes_dir"])
        else:
            self.notes_dir = APP_DIR / "notes"
        self._local = threading.local()
        self.init_db()

    def cfg(self):
        return load_config()

    def db(self):
        con = getattr(self._local, "con", None)
        if con is None:
            con = sqlite3.connect(str(self.db_path), timeout=30, isolation_level=None,
                                  check_same_thread=False)
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA journal_mode=DELETE")
            con.execute("PRAGMA busy_timeout=30000")
            self._local.con = con
        return con

    def init_db(self):
        self.db().executescript(SCHEMA)

    @contextmanager
    def tx(self):
        con = self.db()
        con.execute("BEGIN IMMEDIATE")
        try:
            yield con
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise

    def q(self, sql, params=()):
        return self.db().execute(sql, params).fetchall()

    def one(self, sql, params=()):
        return self.db().execute(sql, params).fetchone()

    def run(self, sql, params=()):
        return self.db().execute(sql, params)
