from unittest import TestCase

from engine import Event, activity, analyze


class PersonalRisk(TestCase):
    now = 1800000000

    def sample(self, offsets, amount=170000, status=None):
        return [
            {
                "ts": self.now - s,
                "amount": amount,
                "status": status,
                "account": "A000",
                "band": "Low",
            }
            for s in offsets
        ]

    def score(self, rows, **kwargs):
        event = Event(**kwargs)
        return analyze(event, activity(event.account, rows, self.now))

    def test_window_boundaries(self):
        rows = self.sample([-1, 0, 299, 300, 3599, 3600, 86399, 86400, 30 * 86400 + 1])
        rows.append(dict(self.sample([13])[0], account="A001"))
        stats = self.score(rows)["activity"]
        self.assertEqual(
            (stats["five"], stats["hour"], stats["day"], stats["prior"]), (3, 5, 7, 7)
        )

    def test_customer_median_and_exclusions(self):
        times = [i * 86400 + 100 for i in range(2, 12)]
        rows = (
            self.sample(times, 100000)
            + self.sample(times, 1600000, "Fraud")
            + self.sample(times, 1200000, "Open")
        )
        high = self.score(rows, amount=2000000)
        typical = self.score(self.sample(times, 2000000), amount=2000000)
        self.assertEqual(high["median"], 100000)
        self.assertEqual(high["floor"], 75)
        self.assertLess(typical["score"], high["score"])
        self.assertIn("20.00×", high["explanation"])
        self.assertEqual(high["activity"]["trusted"], 10)

    def test_personal_rate(self):
        busy = self.sample(
            [day * 86400 + 120 + idx * 10 for day in range(2, 12) for idx in range(4)]
        )
        # Four payments per usual active hour require 20, rather than 10, to trip the floor.
        self.assertEqual(self.score(busy + self.sample(range(1, 10)))["floor"], 0)
        self.assertEqual(self.score(busy + self.sample(range(1, 20)))["floor"], 75)

    def test_counts_and_recency(self):
        fast = self.score(self.sample([30, 60, 90, 120]))
        slow = self.score(self.sample([600, 1200, 1800, 2400]))
        self.assertGreater(fast["components"]["F"], slow["components"]["F"])
        self.assertGreater(
            self.score(self.sample([8000, 9000, 11000, 18000, 21000, 23000]))[
                "components"
            ]["C"],
            0,
        )
        burst = self.score(self.sample(range(1, 10), status="Open"))
        self.assertEqual(burst["floor"], 75)
        self.assertIn("10 payments", burst["explanation"])
        self.assertEqual(len(burst["factors"]), 6)
        self.assertAlmostEqual(
            sum(f["points"] for f in burst["factors"]), burst["base"], delta=0.01
        )

    def test_cold_start(self):
        result = self.score([])
        self.assertEqual(result["activity"]["basis"], "reference")
        self.assertEqual(result["activity"]["hour"], 1)
        self.assertEqual(result["band"], "Low")

    def test_evaluation_with_timed_history(self):
        from random import Random

        from engine import evaluate, evaluation_activity

        ctx = evaluation_activity(Event(frequency=17), Random(8027))
        self.assertEqual(ctx["basis"], "personal")
        self.assertEqual(ctx["hour"], 17)
        metrics = evaluate()
        self.assertEqual(metrics["tp"] + metrics["fn"], 84)
        self.assertEqual(metrics["tn"] + metrics["fp"], 96)
        self.assertEqual(evaluate(False)["tp"], 76)

    def test_review_reason_and_simultaneous_rules(self):
        result = self.score(self.sample(range(1, 10)), amount=3400000)
        self.assertEqual(len(result["rules"]), 2)
        self.assertIn("20×", result["explanation"])
        self.assertIn("5×", result["rules"][1]["detail"])
        self.assertIn("70", result["explanation"])

    def test_assessment(self):
        from engine import assessment

        result = assessment()
        self.assertEqual(result["count"], 900)
        self.assertEqual(
            sum(r["referred"] for r in result["breakdown"]), result["tp"] + result["fp"]
        )
        self.assertEqual(sum(r["fn"] for r in result["runs"]), result["fn"])
        self.assertEqual(sum(r["total"] for r in result["breakdown"]), 900)
        self.assertTrue(0 < result["model_ap"] <= 1)
        self.assertAlmostEqual(result["recall"], result["tp"] / 420)
        self.assertAlmostEqual(result["false_positive_rate"], result["fp"] / 480)
        volumes = [x["per_thousand"] for x in result["thresholds"]]
        self.assertEqual(volumes, sorted(volumes, reverse=True))

    def test_baseline_distribution(self):
        rows = []
        for i in range(1, 21):
            rows += self.sample([(i + 1) * 86400], 10000 * i)
        rows += self.sample([1, 2], 900000)
        rows += self.sample([5 * 86400], 500000, "Fraud")
        stats = activity("A000", rows, self.now)
        self.assertEqual(
            (stats["median"], stats["p95"], stats["samples"]), (105000, 190000, 20)
        )
        ref = activity("A000", [], self.now)
        self.assertEqual(
            (ref["basis"], ref["samples"], ref["p95"]), ("reference", 60, 210000)
        )
