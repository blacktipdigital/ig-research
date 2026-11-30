"""IG Research command line.

  python igr.py serve          start the app and open Chrome (default)
  python igr.py refresh        pull Reels from Apify (shows cost first)
  python igr.py transcribe     transcribe every Reel without a transcript
  python igr.py breakdown --top N
  python igr.py notes          regenerate the markdown notes
  python igr.py demo [--clear] demo data in a separate DB
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import webbrowser

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Python from python.org on a Mac ships without trusted certificates, which breaks every
# HTTPS call (Apify, thumbnails, videos). Use certifi's bundle when nothing else is set.
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except ImportError:
    pass

from igr_app import apify, breakdown, demo, notes, transcribe  # noqa: E402
from igr_app.core import Ctx, load_config  # noqa: E402
from igr_app.lock import AppLock, LockError  # noqa: E402
from igr_app.server import App, make_server  # noqa: E402


def open_chrome(url):
    candidates = [
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        shutil.which("chrome") or "",
    ]
    for c in candidates:
        if c and os.path.exists(c):
            subprocess.Popen([c, url])
            return
    webbrowser.open(url)


def acquire_lock():
    lock = AppLock()
    try:
        lock.acquire()
    except LockError as e:
        print(f"Cannot start: {e}")
        sys.exit(2)
    return lock


def cmd_serve(args, demo_mode=False):
    ctx = Ctx(demo=demo_mode)
    lock = None if demo_mode else acquire_lock()
    notes.ensure_persona(ctx)
    app = App(ctx)
    port = args.port or load_config()["port"]
    try:
        srv = make_server(app, port)
    except OSError as e:
        print(f"Cannot bind port {port}: {e}")
        if lock:
            lock.release()
        sys.exit(3)
    url = f"http://127.0.0.1:{port}/"
    print(f"IG Research{' (DEMO)' if demo_mode else ''} running at {url}  (Ctrl+C to stop)", flush=True)
    if not args.no_open:
        open_chrome(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if lock:
            lock.release()


def cmd_refresh(args):
    ctx = Ctx()
    lock = acquire_lock()
    try:
        plan = apify.build_plan(ctx)
        if not plan["groups"]:
            print("No active accounts. Add some in the app first.")
            return 1
        est = plan["estimate"]
        print(f"Plan: {est['runs']} run(s), up to {est['reels']} Reels, estimated ${est['usd']:.4f}")
        u = apify.usage_info(ctx)
        if u.get("error"):
            print("Usage check failed: " + u["error"])
            return 1
        print(f"Apify month-to-date: ${u['used']:.2f} of ${u['limit']:.2f} (remaining ${u['remaining']:.2f})")
        try:
            res = apify.refresh(ctx, confirm=args.yes, progress=print)
        except apify.NeedsConfirm as e:
            print(f"Estimate ${e.estimate['usd']:.4f} exceeds the remaining ${e.remaining:.2f}. Re-run with --yes to go anyway.")
            return 1
        except apify.ApifyError as e:
            print(f"Refresh failed: {e}")
            return 1
        notes.regenerate(ctx)
        print(f"Done. {res['items']} Reels, cost ${res['cost_usd']:.4f}")
        return 0
    finally:
        lock.release()


def cmd_transcribe(args):
    ctx = Ctx()
    lock = acquire_lock()
    try:
        if not transcribe.have_whisper():
            print("The transcriber is not installed. Close the app and run the start file again.")
            return 1
        ids = transcribe.queue_ids(ctx)
        if args.limit:
            ids = ids[:args.limit]
        print(f"{len(ids)} Reel(s) to transcribe")
        for i, rid in enumerate(ids, 1):
            status = transcribe.transcribe_reel(ctx, rid)
            print(f"[{i}/{len(ids)}] reel {rid}: {status}")
        notes.regenerate(ctx)
        return 0
    finally:
        lock.release()


def cmd_breakdown(args):
    ctx = Ctx()
    lock = acquire_lock()
    try:
        ids = breakdown.untouched_outliers(ctx, args.top)
        print(f"{len(ids)} Reel(s) to break down")
        for i, rid in enumerate(ids, 1):
            try:
                breakdown.breakdown_reel(ctx, rid)
                print(f"[{i}/{len(ids)}] reel {rid}: ok")
            except Exception as e:  # noqa: BLE001
                print(f"[{i}/{len(ids)}] reel {rid}: failed ({e})")
        notes.regenerate(ctx)
        return 0
    finally:
        lock.release()


def cmd_notes(args):
    ctx = Ctx()
    lock = acquire_lock()
    try:
        n = notes.regenerate(ctx)
        print(f"Wrote {n} changed file(s) to {ctx.notes_dir}")
        return 0
    finally:
        lock.release()


def cmd_demo(args):
    if args.clear:
        print("Removed " + demo.clear_demo())
        return 0
    ctx = Ctx(demo=True)
    demo.build_demo(ctx)
    print(f"Demo data built in {ctx.db_path}; notes in {ctx.notes_dir}")
    if args.build_only:
        return 0
    cmd_serve(args, demo_mode=True)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="igr.py", description="IG Research")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int)
    s.add_argument("--no-open", action="store_true")
    r = sub.add_parser("refresh")
    r.add_argument("--yes", action="store_true", help="go ahead even if the estimate exceeds remaining credit")
    t = sub.add_parser("transcribe")
    t.add_argument("--limit", type=int)
    b = sub.add_parser("breakdown")
    b.add_argument("--top", type=int, default=5)
    sub.add_parser("notes")
    d = sub.add_parser("demo")
    d.add_argument("--clear", action="store_true")
    d.add_argument("--port", type=int)
    d.add_argument("--no-open", action="store_true")
    d.add_argument("--build-only", action="store_true")
    args = p.parse_args(argv)
    cmd = args.cmd or "serve"
    if cmd == "serve" and not args.cmd:
        args = s.parse_args([])
    fn = {"serve": cmd_serve, "refresh": cmd_refresh, "transcribe": cmd_transcribe,
          "breakdown": cmd_breakdown, "notes": cmd_notes, "demo": cmd_demo}[cmd]
    return fn(args) or 0


if __name__ == "__main__":
    sys.exit(main())
