"""One-app-at-a-time lock (also protects a data folder synced between two computers).

data/app.lock holds {host, pid, heartbeat}. The heartbeat is refreshed every 60 s.
"""
import ctypes
import json
import os
import socket
import sys
import threading
import time
from datetime import datetime, timezone

from .core import APP_DIR

STALE_SECS = 300
BEAT_SECS = 60


class LockError(Exception):
    pass


def lock_path():
    return APP_DIR / "data" / "app.lock"


def pid_alive(pid):
    if sys.platform != "win32":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        code = ctypes.c_ulong()
        if k32.GetExitCodeProcess(h, ctypes.byref(code)):
            return code.value == 259  # STILL_ACTIVE
        return False
    finally:
        k32.CloseHandle(h)


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _age(info):
    try:
        hb = datetime.fromisoformat(info["heartbeat"])
        return (datetime.now(timezone.utc) - hb).total_seconds()
    except (KeyError, ValueError, TypeError):
        return 10 ** 9


def check_other(path=None, host=None):
    """Return a message if another live process holds the lock, else None."""
    path = path or lock_path()
    host = host or socket.gethostname()
    info = _read(path)
    if not info:
        return None
    age = _age(info)
    if info.get("host") != host:
        if age < STALE_SECS:
            return (f"IG Research is already running on {info.get('host')} "
                    f"(heartbeat {int(age)}s ago). Close it there first, or wait 5 minutes.")
        return None
    pid = info.get("pid")
    if pid and pid != os.getpid() and pid_alive(pid) and age < STALE_SECS:
        return f"IG Research is already running on this machine (pid {pid})."
    return None


class AppLock:
    def __init__(self, path=None):
        self.path = path or lock_path()
        self.host = socket.gethostname()
        self._stop = threading.Event()
        self._t = None

    def _write(self):
        data = {"host": self.host, "pid": os.getpid(),
                "heartbeat": datetime.now(timezone.utc).replace(microsecond=0).isoformat()}
        tmp = str(self.path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, self.path)

    def acquire(self):
        msg = check_other(self.path, self.host)
        if msg:
            raise LockError(msg)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._write()
        self._t = threading.Thread(target=self._beat, daemon=True, name="lock-heartbeat")
        self._t.start()

    def _beat(self):
        while not self._stop.wait(BEAT_SECS):
            try:
                self._write()
            except OSError:
                pass

    def release(self):
        self._stop.set()
        info = _read(self.path)
        if info and info.get("pid") == os.getpid() and info.get("host") == self.host:
            try:
                os.remove(self.path)
            except OSError:
                pass
