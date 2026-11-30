"""Integration: Windows TTS speech -> ffmpeg -> faster-whisper. Skips when whisper or Windows TTS is missing.

Set IGR_TEST_MODEL to try another model (default tiny, to keep the download small).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import helpers
from igr_app import transcribe

SENTENCE = "Here is exactly how I booked ten jobs in one weekend. Step one, connect your phone line to a text system."


def make_speech_wav(path):
    ps = ("Add-Type -AssemblyName System.Speech; "
          "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          f"$s.SetOutputToWaveFile('{path}'); $s.Speak('{SENTENCE}'); $s.Dispose()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=120)
    return r.returncode == 0 and Path(path).exists() and Path(path).stat().st_size > 1000


@unittest.skipUnless(sys.platform == "win32" and transcribe.have_whisper(), "needs Windows TTS and faster-whisper")
class TranscribePipeline(unittest.TestCase):
    def test_tts_wav_gets_word_timestamps(self):
        work = Path(tempfile.mkdtemp(prefix="igr-tts-"))
        try:
            wav = work / "speech.wav"
            if not make_speech_wav(wav):
                self.skipTest("Windows TTS unavailable")
            ctx = helpers.temp_ctx()
            ctx.run("INSERT INTO reels(shortcode, handle, views) VALUES('TTS1','tts',1)")
            rid = ctx.one("SELECT id FROM reels")["id"]
            data = transcribe.transcribe_media_file(ctx, rid, wav, model=os.environ.get("IGR_TEST_MODEL", "tiny"))
            self.assertEqual(data["language"], "en")
            self.assertGreater(len(data["words"]), 12)
            words = data["words"]
            for w in words:
                self.assertLessEqual(w["start"], w["end"])
            self.assertEqual(sorted(words, key=lambda w: w["start"]), words)  # monotonic
            joined = " ".join(w["word"] for w in words).lower()
            for expected in ("exactly", "weekend", "phone"):
                self.assertIn(expected, joined)
            row = ctx.one("SELECT status, segments, words, language, duration FROM transcripts WHERE reel_id=?", (rid,))
            self.assertEqual(row["status"], "done")
            self.assertGreater(row["duration"], 3)
            self.assertTrue(json.loads(row["segments"])[0]["text"])
            self.assertIn("word", json.loads(row["words"])[0])
            print("\nTTS transcript:", data["text"])
            print("First words:", [(w["word"], w["start"], w["end"]) for w in words[:5]])
            # temp job folders are cleaned up
            leftovers = [p for p in transcribe.temp_root().glob("job-*")]
            self.assertEqual(leftovers, [])
        finally:
            shutil.rmtree(work, ignore_errors=True)


class LinkExpiry(unittest.TestCase):
    def test_403_marks_link_expired_and_requeues_after_refresh(self):
        ctx = helpers.temp_ctx()
        ctx.run("INSERT INTO accounts(handle, added_at) VALUES('a','x')")
        ctx.run("INSERT INTO reels(shortcode, handle, views, video_url, video_url_fetched_at, outlier) VALUES('X1','a',10,'http://x/v.mp4','2026-01-01T00:00:00+00:00',2.0)")
        rid = ctx.one("SELECT id FROM reels")["id"]
        orig = transcribe.download_video

        def boom(url, dest):
            raise transcribe.LinkExpired("HTTP 403")

        transcribe.download_video = boom
        try:
            self.assertEqual(transcribe.transcribe_reel(ctx, rid), "link_expired")
        finally:
            transcribe.download_video = orig
        self.assertEqual(ctx.one("SELECT status FROM transcripts")["status"], "link_expired")
        self.assertEqual(transcribe.queue_ids(ctx), [])  # not retried until fresh URLs arrive
        ctx.run("UPDATE reels SET video_url_fetched_at='2999-01-01T00:00:00+00:00'")  # a refresh happened
        self.assertEqual(transcribe.queue_ids(ctx), [rid])

    def test_queue_orders_by_outlier_desc(self):
        ctx = helpers.temp_ctx()
        ctx.run("INSERT INTO accounts(handle, added_at) VALUES('a','x')")
        for sc, o in (("L", 1.0), ("H", 9.0), ("N", None), ("M", 3.0)):
            ctx.run("INSERT INTO reels(shortcode, handle, views, video_url, outlier) VALUES(?,?,?,?,?)", (sc, "a", 5, "http://v", o))
        order = [ctx.one("SELECT shortcode FROM reels WHERE id=?", (i,))["shortcode"] for i in transcribe.queue_ids(ctx)]
        self.assertEqual(order, ["H", "M", "L", "N"])


if __name__ == "__main__":
    unittest.main()
