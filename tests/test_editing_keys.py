"""Cut detection (with the bundled ffmpeg, as on a fresh Mac), .env key storage, AI backend choice."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts the app on sys.path)
from igr_app import breakdown, core, transcribe

try:
    import imageio_ffmpeg
    BUNDLED = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:  # noqa: BLE001
    BUNDLED = None


@unittest.skipUnless(BUNDLED, "imageio-ffmpeg not installed")
class CutDetection(unittest.TestCase):
    def test_four_hard_cuts_with_bundled_ffmpeg(self):
        d = Path(tempfile.mkdtemp(prefix="igr-cuts-"))
        try:
            parts = []
            for i, c in enumerate(["red", "blue", "green", "white", "black"]):
                p = d / f"{i}.mp4"
                subprocess.run([BUNDLED, "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                                f"color=c={c}:s=360x640:d=1.5:r=30", "-pix_fmt", "yuv420p", str(p)], check=True)
                parts.append(p)
            lst = d / "list.txt"
            lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
            out = d / "video.mp4"
            subprocess.run([BUNDLED, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                            "-c", "copy", str(out)], check=True)
            with mock.patch("shutil.which", return_value=None):  # no system ffmpeg, like a fresh Mac
                self.assertEqual(core.ffmpeg_path(), BUNDLED)
                cuts = transcribe.detect_cuts(out)
            self.assertEqual(cuts, [1.5, 3.0, 4.5, 6.0])
            e = transcribe.editing_stats(cuts, 7.5)
            self.assertEqual((e["cut_count"], e["avg_shot"], e["cuts_per_min"], e["pace"]), (4, 1.5, 32.0, "Fast"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_no_cuts_is_one_shot(self):
        e = transcribe.editing_stats([], 20)
        self.assertEqual((e["cut_count"], e["avg_shot"], e["first_cut"], e["pace"]), (0, 20.0, None, "Slow / long takes"))


class EnvKeys(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="igr-env-"))
        self.p = mock.patch.object(core, "ENV_PATH", self.d / ".env")
        self.p.start()
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("APIFY_TOKEN", None)
        os.environ.pop("ANTHROPIC_API_KEY", None)

    def tearDown(self):
        self.p.stop()
        self.env.stop()
        shutil.rmtree(self.d, ignore_errors=True)

    def test_write_replace_clear(self):
        core.write_env("APIFY_TOKEN", "apify_api_one")
        core.write_env("ANTHROPIC_API_KEY", "sk-ant-two")
        core.write_env("APIFY_TOKEN", "apify_api_three")
        self.assertEqual(core.read_env("APIFY_TOKEN"), "apify_api_three")
        self.assertEqual(core.read_env("ANTHROPIC_API_KEY"), "sk-ant-two")
        self.assertEqual((self.d / ".env").read_text().count("APIFY_TOKEN="), 1)
        core.write_env("APIFY_TOKEN", "")
        self.assertEqual(core.read_env("APIFY_TOKEN"), "")

    def test_backend_prefers_api_key(self):
        with mock.patch.object(breakdown, "find_claude", return_value="/bin/claude"):
            self.assertEqual(breakdown.ai_backend({}), "cli")
            core.write_env("ANTHROPIC_API_KEY", "sk-ant-key")
            self.assertEqual(breakdown.ai_backend({}), "api")
        with mock.patch.object(breakdown, "find_claude", return_value=""):
            core.write_env("ANTHROPIC_API_KEY", "")
            self.assertIsNone(breakdown.ai_backend({}))


if __name__ == "__main__":
    unittest.main()
