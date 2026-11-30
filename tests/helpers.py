import os
import sys
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True
import warnings  # noqa: E402
warnings.simplefilter('ignore', ResourceWarning)

from igr_app.core import Ctx  # noqa: E402


def temp_ctx(demo_like=False):
    """A Ctx backed by a throwaway DB, notes dir and thumbs dir."""
    base = Path(tempfile.mkdtemp(prefix="igr-test-"))
    ctx = Ctx(db_path=base / "t.db", notes_dir=base / "notes", thumbs_dir=base / "thumbs")
    ctx._base = base
    return ctx


FIXTURE = APP / "tests" / "fixtures" / "apify_items.json"
