import json
import unittest

import helpers
from igr_app import apify

ITEMS = json.loads(helpers.FIXTURE.read_text(encoding="utf-8"))


class FakeClient:
    """Stands in for the Apify REST client. No network."""

    def __init__(self, remaining=5.0, items=None):
        self.remaining = remaining
        self.items = items if items is not None else ITEMS
        self.started = []
        self.polls = 0

    def limits(self):
        return {"used": 5 - self.remaining, "limit": 5.0, "remaining": self.remaining, "cycle_end": None}

    def start_run(self, usernames, limit, max_charge_usd=None):
        self.started.append((list(usernames), limit, max_charge_usd))
        return {"id": f"run{len(self.started)}", "status": "READY", "defaultDatasetId": "ds1"}

    def get_run(self, run_id):
        self.polls += 1
        return {"id": run_id, "status": "SUCCEEDED", "defaultDatasetId": "ds1", "usageTotalUsd": 0.0123}

    def dataset_items(self, ds):
        return self.items


class MapItem(unittest.TestCase):
    def test_full_item(self):
        m = apify.map_item(ITEMS[0], "2026-10-14T00:00:00+00:00")
        self.assertEqual(m["shortcode"], "AbC123xyz_1")
        self.assertEqual(m["handle"], "alyssa_demo")  # lowercased
        self.assertEqual(m["video_play_count"], 10977)
        self.assertEqual(m["video_view_count"], 4073)
        self.assertEqual(m["views"], 10977)  # play count wins
        self.assertEqual(m["likes"], 286)
        self.assertEqual(m["comments"], 21)
        self.assertAlmostEqual(m["er"], (286 + 21) / 10977)
        self.assertEqual(m["url"], "https://www.instagram.com/reel/AbC123xyz_1/")
        self.assertEqual(m["brand_deal"], 1)
        self.assertEqual(m["paid_partnership"], 1)
        self.assertEqual(m["posted_at"], "2026-05-04T21:05:19+00:00")
        self.assertEqual(m["video_url_fetched_at"], "2026-10-14T00:00:00+00:00")
        self.assertEqual(json.loads(m["hashtags"]), ["SephoraPartner", "Sephora"])
        comments = json.loads(m["latest_comments"])
        self.assertEqual(comments[1]["likes"], 19)
        self.assertEqual(json.loads(m["music"])["song"], "Original audio")

    def test_view_count_fallback_and_hidden_likes(self):
        m = apify.map_item(ITEMS[1])
        self.assertEqual(m["views"], 2000)
        self.assertIsNone(m["likes"])
        self.assertIsNone(m["er"])
        self.assertEqual(m["brand_deal"], 0)

    def test_zero_views(self):
        m = apify.map_item(ITEMS[2])
        self.assertEqual(m["views"], 0)
        self.assertIsNone(m["er"])
        self.assertIsNone(m["video_url_fetched_at"])  # no video url, no fetch stamp

    def test_sponsors_alone_make_a_brand_deal(self):
        item = dict(ITEMS[1], paidPartnership=False, sponsors=[{"username": "x"}])
        self.assertEqual(apify.map_item(item)["brand_deal"], 1)

    def test_collab_credits_the_grid_it_was_scraped_from(self):
        item = dict(ITEMS[1], ownerUsername="Some_CoAuthor", inputUrl="https://www.instagram.com/sam.gaudet")
        m = apify.map_item(item)
        self.assertEqual(m["handle"], "sam.gaudet")
        self.assertEqual(m["owner"], "some_coauthor")

    def test_no_input_url_falls_back_to_owner(self):
        self.assertEqual(apify.map_item(dict(ITEMS[1], inputUrl=None))["handle"], "alyssa_demo")

    def test_bad_items_are_skipped(self):
        self.assertIsNone(apify.map_item(ITEMS[3]))
        self.assertIsNone(apify.map_item(ITEMS[4]))
        self.assertIsNone(apify.map_item("nope"))


class Handles(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(apify.parse_handle("@Natgeo"), "natgeo")
        self.assertEqual(apify.parse_handle("https://www.instagram.com/natgeo/?hl=en"), "natgeo")
        self.assertEqual(apify.parse_handle("instagram.com/some.user_1/reels/"), "some.user_1")
        self.assertIsNone(apify.parse_handle("https://www.instagram.com/reel/ABC/"))
        self.assertIsNone(apify.parse_handle("not a handle!"))
        self.assertIsNone(apify.parse_handle(""))


class Ingest(unittest.TestCase):
    def setUp(self):
        self.ctx = helpers.temp_ctx()
        self.ctx.run("INSERT INTO accounts(handle, added_at) VALUES('alyssa_demo','2026-10-14T00:00:00+00:00')")

    def test_ingest_and_snapshot(self):
        counts = apify.ingest_items(self.ctx, ITEMS, download_thumbs=False)
        self.assertEqual(counts, {"alyssa_demo": 3})
        self.assertEqual(self.ctx.one("SELECT COUNT(*) c FROM reels")["c"], 3)
        self.assertEqual(self.ctx.one("SELECT COUNT(*) c FROM snapshots")["c"], 3)
        apify.ingest_items(self.ctx, ITEMS, download_thumbs=False)  # second pass: upsert, new snapshots
        self.assertEqual(self.ctx.one("SELECT COUNT(*) c FROM reels")["c"], 3)
        self.assertEqual(self.ctx.one("SELECT COUNT(*) c FROM snapshots")["c"], 6)

    def test_upsert_keeps_old_video_url_when_new_one_missing(self):
        apify.ingest_items(self.ctx, ITEMS, download_thumbs=False)
        item = dict(ITEMS[0]); item.pop("videoUrl")
        apify.ingest_items(self.ctx, [item], download_thumbs=False)
        row = self.ctx.one("SELECT video_url FROM reels WHERE shortcode='AbC123xyz_1'")
        self.assertEqual(row["video_url"], "https://example.invalid/video1.mp4")

    def test_reel_on_two_tracked_grids_stays_with_its_owner(self):
        self.ctx.run("INSERT INTO accounts(handle, added_at) VALUES('danmartell','x'),('sam.gaudet','x')")
        own = dict(ITEMS[0], ownerUsername="danmartell", inputUrl="https://www.instagram.com/danmartell")
        collab = dict(own, inputUrl="https://www.instagram.com/sam.gaudet")
        apify.ingest_items(self.ctx, [own, collab], download_thumbs=False)
        self.assertEqual(self.ctx.one("SELECT handle FROM reels WHERE shortcode='AbC123xyz_1'")["handle"], "danmartell")
        apify.ingest_items(self.ctx, [collab], download_thumbs=False)  # later refresh of the co-author's grid only
        self.assertEqual(self.ctx.one("SELECT handle FROM reels WHERE shortcode='AbC123xyz_1'")["handle"], "danmartell")

    def test_untracked_owner_hands_the_reel_to_the_grid(self):
        stray = dict(ITEMS[0], ownerUsername="gettrakyo", inputUrl=None)  # stored under its owner by an older build
        apify.ingest_items(self.ctx, [stray], download_thumbs=False)
        apify.ingest_items(self.ctx, [dict(stray, inputUrl="https://www.instagram.com/alyssa_demo")], download_thumbs=False)
        self.assertEqual(self.ctx.one("SELECT handle FROM reels WHERE shortcode='AbC123xyz_1'")["handle"], "alyssa_demo")

    def test_plan_splits_new_and_existing(self):
        self.ctx.run("INSERT INTO accounts(handle, added_at, backfilled) VALUES('old_one','x',1)")
        plan = apify.build_plan(self.ctx)
        kinds = {g["kind"]: g for g in plan["groups"]}
        self.assertEqual(kinds["backfill"]["limit"], 40)
        self.assertEqual(kinds["refresh"]["limit"], 15)
        self.assertEqual(plan["estimate"]["runs"], 2)
        self.assertEqual(plan["estimate"]["reels"], 55)

    def test_paused_accounts_not_in_plan(self):
        self.ctx.run("UPDATE accounts SET active=0")
        self.assertEqual(apify.build_plan(self.ctx)["groups"], [])

    def test_refresh_end_to_end_with_fake_client(self):
        client = FakeClient()
        msgs = []
        res = apify.refresh(self.ctx, client=client, progress=msgs.append, poll_secs=0)
        self.assertEqual(res["items"], 5)  # the raw dataset length
        self.assertEqual(client.started[0][0], ["alyssa_demo"])
        self.assertEqual(client.started[0][1], 40)  # new account backfill limit
        acct = self.ctx.one("SELECT * FROM accounts WHERE handle='alyssa_demo'")
        self.assertEqual(acct["backfilled"], 1)
        self.assertIsNotNone(acct["last_refreshed"])
        run = self.ctx.one("SELECT * FROM runs")
        self.assertEqual(run["status"], "SUCCEEDED")
        self.assertAlmostEqual(run["cost_usd"], 0.0123)
        self.assertEqual(self.ctx.one("SELECT COUNT(*) c FROM reels")["c"], 3)

    def test_refresh_blocks_over_budget_unless_confirmed(self):
        client = FakeClient(remaining=0.01)
        with self.assertRaises(apify.NeedsConfirm) as cm:
            apify.refresh(self.ctx, client=client, poll_secs=0)
        self.assertEqual(client.started, [])  # nothing started
        self.assertGreater(cm.exception.estimate["usd"], 0.01)
        apify.refresh(self.ctx, client=client, confirm=True, poll_secs=0)
        self.assertEqual(len(client.started), 1)

    def test_run_never_enables_addons_and_uses_bearer(self):
        sent = {}

        class Resp:
            def __init__(self, payload): self.payload = payload
            def read(self): return json.dumps(self.payload).encode()
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def opener(req, timeout=None):
            sent["url"] = req.full_url
            sent["auth"] = req.get_header("Authorization")
            sent["body"] = json.loads(req.data.decode()) if req.data else None
            return Resp({"data": {"id": "r1", "status": "READY", "defaultDatasetId": "d"}})

        client = apify.Apify(token="secret-token-value", opener=opener)
        client.start_run(["a", "b"], 15, max_charge_usd=0.1)
        self.assertEqual(sent["auth"], "Bearer secret-token-value")
        self.assertNotIn("secret-token-value", sent["url"])
        self.assertNotIn("token=", sent["url"])
        self.assertEqual(sent["body"]["username"], ["a", "b"])
        self.assertEqual(sent["body"]["resultsLimit"], 15)
        for k in ("includeSharesCount", "includeTranscript", "includeDownloadedVideo"):
            self.assertIs(sent["body"][k], False)

    def test_missing_token_raises_without_network(self):
        with self.assertRaises(apify.ApifyError):
            apify.Apify(token="", opener=lambda *a, **k: self.fail("no network call expected")).limits()


class Outliers(unittest.TestCase):
    def test_recompute_writes_scores(self):
        ctx = helpers.temp_ctx()
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        items = []
        for i in range(8):
            items.append({"shortCode": f"S{i}", "ownerUsername": "acct", "videoPlayCount": 1000 if i < 7 else 4000,
                          "likesCount": 10, "commentsCount": 1,
                          "timestamp": (now - timedelta(days=20 - i)).isoformat()})
        apify.ingest_items(ctx, items, download_thumbs=False)
        apify.recompute_outliers(ctx)
        row = ctx.one("SELECT outlier, outlier_approx FROM reels WHERE shortcode='S7'")
        self.assertAlmostEqual(row["outlier"], 4.0)
        self.assertEqual(row["outlier_approx"], 0)


if __name__ == "__main__":
    unittest.main()
