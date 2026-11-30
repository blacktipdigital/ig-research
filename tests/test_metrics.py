import unittest
from datetime import datetime, timedelta, timezone

import helpers  # noqa: F401
from igr_app import metrics

NOW = datetime(2026, 10, 14, tzinfo=timezone.utc)


def reel(i, days_ago, views):
    return {"id": i, "posted_at": (NOW - timedelta(days=days_ago)).isoformat(), "views": views}


class ViewsAndER(unittest.TestCase):
    def test_play_count_wins_when_present(self):
        self.assertEqual(metrics.resolve_views(10977, 4073), 10977)

    def test_falls_back_to_view_count(self):
        self.assertEqual(metrics.resolve_views(None, 2000), 2000)

    def test_zero_play_count_is_still_present(self):
        self.assertEqual(metrics.resolve_views(0, 50), 0)

    def test_no_views(self):
        self.assertIsNone(metrics.resolve_views(None, None))

    def test_er_basic(self):
        self.assertAlmostEqual(metrics.engagement_rate(90, 10, 1000), 0.10)

    def test_er_hidden_likes_is_none(self):
        self.assertIsNone(metrics.engagement_rate(-1, 10, 1000))
        self.assertIsNone(metrics.engagement_rate(None, 10, 1000))

    def test_er_zero_views_is_none(self):
        self.assertIsNone(metrics.engagement_rate(5, 1, 0))
        self.assertIsNone(metrics.engagement_rate(5, 1, None))

    def test_er_missing_comments_count_as_zero(self):
        self.assertAlmostEqual(metrics.engagement_rate(50, None, 1000), 0.05)

    def test_er_zero_likes_is_valid(self):
        self.assertEqual(metrics.engagement_rate(0, 0, 100), 0.0)


class Outliers(unittest.TestCase):
    def test_primary_median_of_prior_90_days(self):
        reels = [reel(i, 10 - i, 100) for i in range(1, 7)]  # ids 1..6, oldest first
        reels.append(reel(7, 0, 300))
        out = metrics.compute_outliers(reels)
        score, approx = out[7]
        self.assertAlmostEqual(score, 3.0)
        self.assertFalse(approx)

    def test_exactly_five_prior_is_primary(self):
        reels = [reel(i, 20 - i, 100) for i in range(1, 6)] + [reel(6, 0, 250)]
        score, approx = metrics.compute_outliers(reels)[6]
        self.assertAlmostEqual(score, 2.5)
        self.assertFalse(approx)

    def test_four_prior_falls_back_to_approx(self):
        reels = [reel(i, 20 - i, 100) for i in range(1, 5)] + [reel(5, 0, 200)]  # total 5
        score, approx = metrics.compute_outliers(reels)[5]
        self.assertAlmostEqual(score, 2.0)
        self.assertTrue(approx)

    def test_fewer_than_five_total_is_null(self):
        reels = [reel(i, 20 - i, 100) for i in range(1, 5)]
        out = metrics.compute_outliers(reels)
        self.assertTrue(all(v == (None, False) for v in out.values()))

    def test_oldest_reel_with_no_prior_uses_approx(self):
        reels = [reel(i, 30 - i, 100) for i in range(1, 8)]
        score, approx = metrics.compute_outliers(reels)[1]
        self.assertTrue(approx)
        self.assertAlmostEqual(score, 1.0)

    def test_reel_excluded_from_its_own_median(self):
        base = [reel(i, 30 - i, 100) for i in range(1, 7)]
        base.append(reel(7, 0, 1_000_000))
        score, _ = metrics.compute_outliers(base)[7]
        self.assertAlmostEqual(score, 10000.0)

    def test_window_is_90_days_only(self):
        old = [reel(i, 200 + i, 1000) for i in range(1, 6)]  # five reels older than 90 days before the target
        new = [reel(10, 0, 500)]
        score, approx = metrics.compute_outliers(old + new)[10]
        self.assertTrue(approx)  # no prior in window, falls back to all others
        self.assertAlmostEqual(score, 0.5)

    def test_reels_posted_after_are_not_prior(self):
        reels = [reel(i, 10 - i, 100) for i in range(1, 7)]
        # reel 1 is the oldest, so all five others are newer: primary path unavailable
        _, approx = metrics.compute_outliers(reels)[1]
        self.assertTrue(approx)

    def test_zero_median_gives_none(self):
        reels = [reel(i, 20 - i, 0) for i in range(1, 7)] + [reel(7, 0, 500)]
        score, _ = metrics.compute_outliers(reels)[7]
        self.assertIsNone(score)

    def test_missing_views_ignored(self):
        reels = [reel(i, 20 - i, 100) for i in range(1, 7)] + [{"id": 9, "posted_at": NOW.isoformat(), "views": None}]
        out = metrics.compute_outliers(reels)
        self.assertEqual(out[9], (None, False))
        self.assertEqual(len(out), 7)

    def test_median_even_count(self):
        reels = [reel(1, 9, 100), reel(2, 8, 200), reel(3, 7, 300), reel(4, 6, 400), reel(5, 5, 500), reel(6, 4, 600), reel(7, 0, 900)]
        score, approx = metrics.compute_outliers(reels)[7]
        self.assertAlmostEqual(score, 900 / 350)  # median of six values
        self.assertFalse(approx)

    def test_fresh_reels_do_not_set_the_baseline(self):
        scraped = NOW.isoformat()
        reels = [dict(reel(i, 20 - i, 1000), last_scraped=scraped) for i in range(1, 6)]
        reels += [dict(reel(i, 2, 10), last_scraped=scraped) for i in range(6, 9)]  # 2 days old, views still climbing
        reels.append(dict(reel(9, 1, 3000), last_scraped=scraped))
        out = metrics.compute_outliers(reels)
        self.assertAlmostEqual(out[9][0], 3.0)  # 3000 / median of the five mature reels, not dragged down by the 10s
        self.assertFalse(out[9][1])
        self.assertAlmostEqual(out[6][0], 0.01)  # fresh reels are still scored

    def test_three_days_old_counts_as_mature(self):
        scraped = NOW.isoformat()
        reels = [dict(reel(i, 10 - i, 100), last_scraped=scraped) for i in range(1, 5)]
        reels.append(dict(reel(5, 3, 100), last_scraped=scraped))
        reels.append(dict(reel(6, 0, 400), last_scraped=scraped))
        score, approx = metrics.compute_outliers(reels)[6]
        self.assertAlmostEqual(score, 4.0)
        self.assertFalse(approx)  # five mature priors, so primary


class RecentMedian(unittest.TestCase):
    def test_90_day_median(self):
        reels = [reel(1, 5, 100), reel(2, 10, 300), reel(3, 200, 99999)]
        self.assertEqual(metrics.median_views_recent(reels, 90, NOW), 200)

    def test_none_when_empty(self):
        self.assertIsNone(metrics.median_views_recent([reel(1, 200, 5)], 90, NOW))


class CostEstimate(unittest.TestCase):
    PRICES = {"reel": 0.0026, "run_start": 0.001}

    def test_new_accounts_only(self):
        e = metrics.estimate_cost([{"handles": ["a"] * 20, "limit": 40}], self.PRICES)
        self.assertEqual(e["reels"], 800)
        self.assertEqual(e["runs"], 1)
        self.assertAlmostEqual(e["usd"], 800 * 0.0026 + 0.001, places=4)

    def test_two_groups_two_runs(self):
        e = metrics.estimate_cost([{"handles": ["a"] * 2, "limit": 40}, {"handles": ["b"] * 18, "limit": 15}], self.PRICES)
        self.assertEqual(e["reels"], 80 + 270)
        self.assertEqual(e["runs"], 2)
        self.assertAlmostEqual(e["usd"], 350 * 0.0026 + 0.002, places=4)

    def test_no_groups_is_free(self):
        self.assertEqual(metrics.estimate_cost([], self.PRICES)["usd"], 0)


if __name__ == "__main__":
    unittest.main()
