"""Local transcription: stream video to %TEMP%\\igr, ffmpeg to 16 kHz mono wav, faster-whisper."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

from .core import ffmpeg_path, now_iso, temp_root

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


class LinkExpired(Exception):
    pass


def have_whisper():
    return importlib.util.find_spec("faster_whisper") is not None


def _run_whisper(audio_path, model_path, language=None):
    """faster-whisper with word timestamps. Falls back to CPU when GPU libraries are missing."""
    from faster_whisper import WhisperModel

    def go(device):
        model = WhisperModel(model_path, device=device, compute_type="int8")
        return model.transcribe(str(audio_path), word_timestamps=True, language=language, vad_filter=True)

    try:
        segments, info = go("auto")
        segments = list(segments)
    except RuntimeError as e:
        if "cublas" not in str(e).lower() and "cuda" not in str(e).lower():
            raise
        segments, info = go("cpu")
        segments = list(segments)
    segs, words = [], []
    for sg in segments:
        segs.append({"start": round(sg.start, 3), "end": round(sg.end, 3), "text": sg.text.strip()})
        for w in (sg.words or []):
            token = w.word.strip()
            if token:
                words.append({"w": token, "start": round(w.start, 3), "end": round(w.end, 3)})
    return {"language": info.language, "duration": round(info.duration, 2), "segments": segs, "words": words}


_av_patched = False


def _patch_av():
    """faster-whisper 1.2.x passes metadata_errors to av.open; PyAV 19 dropped that argument.

    Retry without it so a fresh `pip install faster-whisper` keeps working.
    """
    global _av_patched
    if _av_patched:
        return
    _av_patched = True
    try:
        import av
    except ImportError:
        return
    orig = av.open

    def patched(*args, **kwargs):
        try:
            return orig(*args, **kwargs)
        except TypeError as e:
            if "metadata_errors" in str(e):
                kwargs.pop("metadata_errors", None)
                return orig(*args, **kwargs)
            raise

    av.open = patched


def models_dir():
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "igr" / "models"


def resolve_model(size):
    """Download the model once into the LOCALAPPDATA igr/models folder (no symlinks needed).

    The default Hugging Face cache needs symlink rights that Windows often withholds.
    """
    if os.path.isdir(size):
        return size
    dest = models_dir() / size
    if not (dest / "model.bin").exists():
        from faster_whisper.utils import download_model
        dest.mkdir(parents=True, exist_ok=True)
        download_model(size, output_dir=str(dest))
    return str(dest)


def whisper_file(audio_path, model_size, out_dir):
    """Returns {language, duration, segments, words, text}."""
    if not have_whisper():
        raise RuntimeError("The transcriber is not installed. Close the app and run the start file again.")
    _patch_av()
    data = _run_whisper(audio_path, resolve_model(model_size))
    words = [{"word": w["w"], "start": float(w["start"]), "end": float(w["end"])} for w in data["words"]]
    segs = data["segments"]
    return {"language": data["language"], "duration": data["duration"], "segments": segs,
            "words": words, "text": " ".join(s["text"] for s in segs).strip()}


def download_video(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f, 1024 * 256)
    except urllib.error.HTTPError as e:
        if e.code in (403, 410):
            raise LinkExpired(f"HTTP {e.code}") from None
        raise


def extract_audio(video, wav):
    cmd = [ffmpeg_path(), "-y", "-loglevel", "error", "-i", str(video), "-vn", "-ac", "1",
           "-ar", "16000", "-f", "wav", str(wav)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + (r.stderr or "").strip()[-300:])


_PTS = re.compile(r"pts_time:([0-9.]+)")


def detect_cuts(video, threshold=0.3):
    """Hard-cut timestamps (seconds) from ffmpeg's scene-change score. Downscaled first for speed."""
    cmd = [ffmpeg_path(), "-hide_banner", "-nostats", "-i", str(video), "-an",
           "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg cut detection failed: " + (r.stderr or "").strip()[-300:])
    times = sorted({round(float(m), 2) for m in _PTS.findall(r.stderr or "")})
    # Drop flickers: two "cuts" closer than 0.25 s are one cut.
    out = []
    for t in times:
        if t > 0.1 and (not out or t - out[-1] >= 0.25):
            out.append(t)
    return out


def pace_label(avg_shot):
    if avg_shot is None:
        return ""
    if avg_shot < 1.5:
        return "Very fast"
    if avg_shot < 3:
        return "Fast"
    if avg_shot < 6:
        return "Medium"
    return "Slow / long takes"


def editing_stats(cuts, duration):
    duration = float(duration or 0)
    shots = len(cuts) + 1
    avg = round(duration / shots, 2) if duration else None
    return {"cuts": cuts, "cut_count": len(cuts), "avg_shot": avg,
            "cuts_per_min": round(len(cuts) / duration * 60, 1) if duration else None,
            "first_cut": cuts[0] if cuts else None, "pace": pace_label(avg)}


def save_editing(ctx, reel_id, cuts, duration):
    e = editing_stats(cuts, duration)
    ctx.run(
        """INSERT INTO editing(reel_id,cuts,cut_count,avg_shot,cuts_per_min,first_cut,created_at)
           VALUES(?,?,?,?,?,?,?)
           ON CONFLICT(reel_id) DO UPDATE SET cuts=excluded.cuts, cut_count=excluded.cut_count,
             avg_shot=excluded.avg_shot, cuts_per_min=excluded.cuts_per_min,
             first_cut=excluded.first_cut, created_at=excluded.created_at""",
        (reel_id, json.dumps(cuts), e["cut_count"], e["avg_shot"], e["cuts_per_min"], e["first_cut"], now_iso()))
    return e


def _save(ctx, reel_id, status, data=None, error=None, model=None):
    d = data or {}
    ctx.run(
        """INSERT INTO transcripts(reel_id,status,language,duration,segments,words,text,model,error,created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(reel_id) DO UPDATE SET status=excluded.status, language=excluded.language,
             duration=excluded.duration, segments=excluded.segments, words=excluded.words,
             text=excluded.text, model=excluded.model, error=excluded.error, created_at=excluded.created_at""",
        (reel_id, status, d.get("language"),
         d.get("duration"),
         json.dumps(d["segments"], ensure_ascii=False) if d else None,
         json.dumps(d["words"], ensure_ascii=False) if d else None,
         d.get("text"), model, error, now_iso()))


def transcribe_media_file(ctx, reel_id, media_path, model=None):
    """Transcribe a local audio/video file for a reel (used by tests and by transcribe_reel)."""
    model = model or ctx.cfg()["whisper_model"]
    work = Path(tempfile.mkdtemp(prefix="job-", dir=str(temp_root())))
    try:
        wav = work / "audio.wav"
        extract_audio(media_path, wav)
        data = whisper_file(wav, model, work)
        _save(ctx, reel_id, "done", data, model=model)
        return data
    finally:
        shutil.rmtree(work, ignore_errors=True)


def transcribe_reel(ctx, reel_id):
    """Full pipeline for one reel. Returns status string."""
    row = ctx.one("SELECT id, video_url, duration FROM reels WHERE id=?", (reel_id,))
    if row is None:
        return "missing"
    model = ctx.cfg()["whisper_model"]
    if not row["video_url"]:
        _save(ctx, reel_id, "failed", error="No video URL stored for this reel", model=model)
        return "failed"
    work = Path(tempfile.mkdtemp(prefix="job-", dir=str(temp_root())))
    try:
        video = work / "video.mp4"
        try:
            download_video(row["video_url"], video)
        except LinkExpired as e:
            _save(ctx, reel_id, "link_expired", error=str(e), model=model)
            return "link_expired"
        try:
            save_editing(ctx, reel_id, detect_cuts(video), row["duration"])
        except Exception:  # noqa: BLE001  (cut stats are a bonus, never block the transcript)
            pass
        wav = work / "audio.wav"
        extract_audio(video, wav)
        video.unlink(missing_ok=True)
        data = whisper_file(wav, model, work)
        _save(ctx, reel_id, "done", data, model=model)
        return "done"
    except Exception as e:  # noqa: BLE001
        _save(ctx, reel_id, "failed", error=str(e)[:500], model=model)
        return "failed"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def queue_ids(ctx):
    """Reels needing a transcript, highest outlier first. link_expired retries after fresh URLs."""
    rows = ctx.q(
        """SELECT r.id FROM reels r
           JOIN accounts a ON a.handle = r.handle AND a.active = 1
           LEFT JOIN transcripts t ON t.reel_id = r.id
           WHERE r.video_url IS NOT NULL
             AND (t.reel_id IS NULL
                  OR (t.status = 'link_expired' AND r.video_url_fetched_at > t.created_at))
           ORDER BY (r.outlier IS NULL), r.outlier DESC, r.views DESC""")
    return [r["id"] for r in rows]


class Worker:
    """Background transcription thread with progress."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.lock = threading.Lock()
        self.thread = None
        self.stop_flag = False
        self.forced = []
        self.state = {"running": False, "current": None, "done": 0, "total": 0, "errors": 0,
                      "last_error": None, "expired": 0}

    def status(self):
        s = dict(self.state)
        s["pending"] = len(queue_ids(self.ctx)) + len(self.forced)
        s["whisper"] = have_whisper()
        return s

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return False
            self.stop_flag = False
            self.state.update(running=True, done=0, errors=0, expired=0, last_error=None,
                              total=len(queue_ids(self.ctx)) + len(self.forced))
            self.thread = threading.Thread(target=self._loop, daemon=True, name="transcribe")
            self.thread.start()
            return True

    def pause(self):
        self.stop_flag = True

    def force(self, reel_id):
        """Re-transcribe one reel now (queued first)."""
        self.ctx.run("DELETE FROM transcripts WHERE reel_id=?", (reel_id,))
        if reel_id not in self.forced:
            self.forced.append(reel_id)
        self.start()
        with self.lock:
            self.state["total"] = max(self.state["total"], self.state["done"] + len(self.forced))

    def _loop(self):
        try:
            while not self.stop_flag:
                if self.forced:
                    rid = self.forced.pop(0)
                else:
                    ids = queue_ids(self.ctx)
                    if not ids:
                        break
                    rid = ids[0]
                self.state["current"] = rid
                status = transcribe_reel(self.ctx, rid)
                self.state["done"] += 1
                if status == "failed":
                    self.state["errors"] += 1
                    e = self.ctx.one("SELECT error FROM transcripts WHERE reel_id=?", (rid,))
                    self.state["last_error"] = e["error"] if e else None
                    if e and e["error"] and "not installed" in e["error"]:
                        break
                elif status == "link_expired":
                    self.state["expired"] += 1
                    # Expired reels leave the queue until a refresh brings fresh URLs, so no loop.
        finally:
            self.state.update(running=False, current=None)
            if self.state["done"]:
                try:
                    from . import notes
                    notes.regenerate(self.ctx)
                except Exception:
                    pass
