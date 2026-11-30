import json
import os
import socket
import unittest
from datetime import datetime, timezone
from pathlib import Path

import helpers
from igr_app import breakdown, demo, lock, notes

EM = "\u2014"


def demo_ctx():
    ctx = helpers.temp_ctx()
    demo.build_demo(ctx)
    return ctx


class Markdown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = demo_ctx()
        cls.base = cls.ctx.notes_dir
        cls.files = sorted(p for p in cls.base.rglob("*.md"))

    def rel(self, p):
        return p.relative_to(self.base).as_posix()

    def test_expected_files_exist(self):
        rels = {self.rel(p) for p in self.files}
        for must in ("_INDEX.md", "Hook Library.md", "Rehook Library.md", "persona.md"):
            self.assertIn(must, rels)
        self.assertEqual(len([r for r in rels if r.startswith("Accounts/@")]), 3)
        self.assertEqual(len([r for r in rels if r.startswith("Breakdowns/")]), 3)

    def test_no_em_dashes_anywhere(self):
        for p in self.files:
            self.assertNotIn(EM, p.read_text(encoding="utf-8"), p.name)

    def test_generated_header_on_every_generated_file(self):
        for p in self.files:
            if p.name == "persona.md":
                continue
            self.assertTrue(p.read_text(encoding="utf-8").startswith(notes.HEADER), p.name)

    def test_index_lists_every_file(self):
        idx = (self.base / "_INDEX.md").read_text(encoding="utf-8")
        from urllib.parse import unquote
        linked = {unquote(x.split("](")[1].split(")")[0]) for x in idx.splitlines() if "](" in x}
        for p in self.files:
            if p.name != "_INDEX.md":
                self.assertIn(self.rel(p), linked)
        for sec in ("## Libraries", "## Accounts", "## Breakdowns by month"):
            self.assertIn(sec, idx)

    def test_breakdown_note_has_all_parts(self):
        p = next(x for x in self.files if x.parent.parent.name == "Breakdowns")
        t = p.read_text(encoding="utf-8")
        for part in ("## Spoken hook", "- Template:", "## Rehooks", "## Structure", "## CTA", "## Takeaways for you",
                     "## My visual notes", "## Transcript", "https://www.instagram.com/reel/", "Engagement rate:"):
            self.assertIn(part, t)
        self.assertRegex(t, r"\[\d\d:\d\d\] ")

    def test_breakdown_filename_pattern(self):
        for p in self.files:
            if p.parent.parent.name == "Breakdowns":
                self.assertRegex(p.name, r"^\d{4}-\d{2}-\d{2} @demo_\w+ DEMO\w+\.md$")
                self.assertRegex(p.parent.name, r"^\d{4}-\d{2}$")

    def test_hook_library_grouped_with_links(self):
        t = (self.base / "Hook Library.md").read_text(encoding="utf-8")
        self.assertIn("## ", t)
        self.assertIn("Breakdown: [", t)
        self.assertIn("outlier", t)

    def test_rehook_library_has_percent(self):
        t = (self.base / "Rehook Library.md").read_text(encoding="utf-8")
        self.assertRegex(t, r"\d+% into the video")

    def test_account_note_stats(self):
        t = (self.base / "Accounts" / "@demo_growthlab.md").read_text(encoding="utf-8")
        self.assertIn("Reels tracked: 30", t)
        self.assertIn("90-day median views:", t)
        self.assertIn("## Top outliers", t)

    def test_regenerate_is_idempotent_and_prunes(self):
        ctx = demo_ctx()
        self.assertEqual(notes.regenerate(ctx), 0)  # nothing changed, nothing rewritten
        ctx.run("DELETE FROM breakdowns")
        notes.regenerate(ctx)
        self.assertFalse(list((ctx.notes_dir / "Breakdowns").rglob("*.md")))

    def test_persona_is_written_once_and_never_overwritten(self):
        ctx = demo_ctx()
        p = ctx.notes_dir / "persona.md"
        p.write_text("my edit", encoding="utf-8")
        notes.regenerate(ctx)
        self.assertEqual(p.read_text(encoding="utf-8"), "my edit")


class DemoIsolation(unittest.TestCase):
    def test_demo_defaults_never_point_at_real_paths(self):
        from igr_app.core import Ctx
        c = Ctx(demo=True)
        self.assertEqual(c.db_path.name, "demo.db")
        self.assertIn("igr-demo-notes", str(c.notes_dir))


GOOD = {
    "summary": "s", "topic": "t", "angle": "a", "seed": "x", "common_belief": "", "contrarian_reality": "",
    "supporting_evidence": [],
    "spoken_hook": {"text": "Hook " + EM + " here", "start": 0, "end": "3", "category": "List", "template": "[N] things", "why_it_works": "w"},
    "rehooks": [{"time": "12.5", "line": "wait", "technique": "Open loop", "purpose": "p"}, {"line": ""}],
    "structure": {"format_category": "Talking head", "format_type": "x", "sections": [{"name": "Hook", "start": 0, "end": 3, "summary": "s"}]},
    "cta": {"text": "Follow", "time": 30, "type": "Follow"}, "hook_alignment": "ok",
    "takeaways": ["a", "b", "c", "d"],
}


class BreakdownParsing(unittest.TestCase):
    def test_extract_json_from_fenced_text(self):
        d = breakdown.extract_json("Here you go:\n```json\n" + json.dumps(GOOD) + "\n```")
        self.assertEqual(d["topic"], "t")

    def test_extract_rejects_garbage(self):
        with self.assertRaises(breakdown.BreakdownError):
            breakdown.extract_json("no json here")
        with self.assertRaises(breakdown.BreakdownError):
            breakdown.extract_json("{broken")

    def test_validate_coerces_and_cleans(self):
        d = breakdown.validate(json.loads(json.dumps(GOOD)))
        self.assertEqual(d["spoken_hook"]["end"], 3.0)
        self.assertEqual(d["rehooks"], [{"time": 12.5, "line": "wait", "technique": "Open loop", "purpose": "p"}])
        self.assertEqual(len(d["takeaways"]), 3)
        self.assertNotIn(EM, json.dumps(d, ensure_ascii=False))

    def test_validate_missing_key(self):
        bad = dict(GOOD); bad.pop("spoken_hook")
        with self.assertRaises(breakdown.BreakdownError):
            breakdown.validate(bad)

    def test_retry_once_on_parse_failure_then_store(self):
        ctx = demo_ctx()
        rid = ctx.one("SELECT r.id FROM reels r JOIN transcripts t ON t.reel_id=r.id LEFT JOIN breakdowns b ON b.reel_id=r.id WHERE b.reel_id IS NULL LIMIT 1")["id"]
        calls = []

        def caller(user, persona):
            calls.append(user)
            return "sorry, not json" if len(calls) == 1 else json.dumps(GOOD)

        data = breakdown.breakdown_reel(ctx, rid, caller=caller)
        self.assertEqual(len(calls), 2)
        self.assertIn("rejected", calls[1])
        row = ctx.one("SELECT hook_category, data FROM breakdowns WHERE reel_id=?", (rid,))
        self.assertEqual(row["hook_category"], "List")
        self.assertEqual(json.loads(row["data"])["topic"], "t")
        self.assertEqual(data["topic"], "t")

    def test_gives_up_after_two_failures(self):
        ctx = demo_ctx()
        rid = ctx.one("SELECT r.id FROM reels r JOIN transcripts t ON t.reel_id=r.id LEFT JOIN breakdowns b ON b.reel_id=r.id WHERE b.reel_id IS NULL LIMIT 1")["id"]
        n = []
        with self.assertRaises(breakdown.BreakdownError):
            breakdown.breakdown_reel(ctx, rid, caller=lambda u, p: n.append(1) or "nope")
        self.assertEqual(len(n), 2)
        self.assertIsNone(ctx.one("SELECT 1 FROM breakdowns WHERE reel_id=?", (rid,)))

    def test_prompt_input_has_timestamps_and_comments(self):
        ctx = demo_ctx()
        rid = ctx.one("SELECT reel_id FROM transcripts LIMIT 1")["reel_id"]
        reel, segs, editing = breakdown.load_reel_bundle(ctx, rid)
        text = breakdown.build_input(reel, segs, json.loads(reel["latest_comments"]), editing)
        self.assertIn("EDITING", text)
        self.assertIn("[00:00]", text)
        self.assertIn("TOP COMMENTS", text)
        self.assertIn("STATS:", text)

    def test_untouched_outliers_order(self):
        ctx = demo_ctx()
        ids = breakdown.untouched_outliers(ctx, 5)
        scores = [ctx.one("SELECT outlier FROM reels WHERE id=?", (i,))["outlier"] for i in ids]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(len(ids), 5)

    def test_system_prompt_forbids_em_dashes_and_lists_categories(self):
        self.assertIn("em dash", breakdown.SYSTEM_PROMPT)
        self.assertEqual(len(breakdown.HOOK_CATEGORIES), 14)
        self.assertIn("Receipts", breakdown.HOOK_CATEGORIES)


class LockTests(unittest.TestCase):
    def write(self, path, host, pid, age_secs):
        hb = datetime.fromtimestamp(datetime.now(timezone.utc).timestamp() - age_secs, timezone.utc)
        path.write_text(json.dumps({"host": host, "pid": pid, "heartbeat": hb.replace(microsecond=0).isoformat()}))

    def test_other_host_fresh_heartbeat_refuses(self):
        p = Path(helpers.temp_ctx()._base) / "app.lock"
        self.write(p, "LAPTOP-OTHER", 123, 30)
        msg = lock.check_other(p, host="DESKTOP-ME")
        self.assertIn("LAPTOP-OTHER", msg)
        with self.assertRaises(lock.LockError):
            l = lock.AppLock(p); l.host = "DESKTOP-ME"; l.acquire()

    def test_other_host_stale_heartbeat_allows(self):
        p = Path(helpers.temp_ctx()._base) / "app.lock"
        self.write(p, "LAPTOP-OTHER", 123, 400)
        self.assertIsNone(lock.check_other(p, host="DESKTOP-ME"))

    def test_same_host_dead_pid_allows(self):
        p = Path(helpers.temp_ctx()._base) / "app.lock"
        self.write(p, socket.gethostname(), 4000000, 10)
        self.assertIsNone(lock.check_other(p))

    def test_acquire_writes_and_release_removes(self):
        p = Path(helpers.temp_ctx()._base) / "app.lock"
        l = lock.AppLock(p)
        l.acquire()
        info = json.loads(p.read_text())
        self.assertEqual(info["pid"], os.getpid())
        self.assertEqual(info["host"], socket.gethostname())
        l.release()
        self.assertFalse(p.exists())


if __name__ == "__main__":
    unittest.main()
