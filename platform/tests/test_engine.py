import unittest

from engine import (
    WEIGHTS,
    Event,
    analyze,
    band,
    burst,
    evaluate,
    investigate,
    profiles,
)


class Contract(unittest.TestCase):
    def score(self, **kw):
        return analyze(Event(**kw))

    def test_bands(self):
        self.assertEqual(
            [band(x) for x in (0, 34.99, 35, 69.99, 70, 89.99, 90, 100)],
            ["Low", "Low", "Medium", "Medium", "High", "High", "Critical", "Critical"],
        )

    def test_formula(self):
        self.assertEqual(
            WEIGHTS, {"F": 0.25, "A": 0.20, "C": 0.20, "S": 0.15, "B": 0.10, "T": 0.10}
        )
        self.assertEqual(
            investigate({"F": 100, "A": 50, "C": 20, "S": 10, "B": 0, "T": 5}, [])[
                "base"
            ],
            41,
        )

    def test_normal(self):
        self.assertEqual(self.score()["band"], "Low")
        self.assertEqual(profiles["A000"]["median"], 170000)

    def test_extreme_amount(self):
        self.assertEqual(self.score(amount=3399999)["floor"], 0)
        self.assertEqual(self.score(amount=3400000)["floor"], 75)

    def test_frequency(self):
        self.assertEqual(self.score(frequency=9)["floor"], 0)
        self.assertEqual(self.score(frequency=10)["floor"], 75)
        self.assertEqual(self.score(frequency=23)["score"], 75)

    def test_takeover(self):
        other = {"device": "D999", "country": "US", "hour": 3, "frequency": 8}
        self.assertEqual(self.score(**other)["floor"], 0)
        self.assertEqual(
            self.score(**other, recipient="R999", amount=1019999)["floor"], 85
        )
        self.assertEqual(
            self.score(**other, ip="192.0.2.202", amount=1020000)["floor"], 95
        )
        r = self.score(**other, recipient="R999", ip="192.0.2.202", amount=7500000)
        self.assertEqual((r["score"], r["band"]), (95, "Critical"))
        self.assertEqual(len(r["trace"]), 5)
        self.assertTrue(len(r["floors"]) >= 3)

    def test_watchlist(self):
        self.assertEqual(self.score(recipient="R777")["floor"], 95)

    def test_bursts(self):
        b = burst("A000", [170000] * 23)
        self.assertEqual(
            (b["total"], b["ratio"], b["points"][-1]["score"]), (3910000, 11.5, 75)
        )
        self.assertEqual(burst("A000", [1200, 45000, 65000])["total"], 111200)

    def test_shared_device(self):
        item = self.score(device="D001")
        self.assertIn("A001", item["links"]["D001"])
        self.assertLess(item["score"], 70)

    def test_reproducible(self):
        self.assertEqual(self.score(), self.score())
        result = evaluate()
        self.assertEqual(sum(result[k] for k in ("tp", "tn", "fp", "fn")), 180)

    def test_investigation_selects_checks(self):
        self.assertEqual(self.score()["checks"], [])
        suspicious = self.score(
            device="D999", country="SG", ip="192.0.2.128", frequency=23
        )
        self.assertEqual(suspicious["checks"], ["identity", "velocity"])
        self.assertEqual(suspicious["floor"], 85)
        self.assertIn("shared", self.score(recipient="R800")["checks"])

    def test_capabilities(self):
        from engine import Tools

        tools = Tools(Event())
        with self.assertRaises(ValueError):
            tools.call("Decision Support", "history")
        with self.assertRaises(ValueError):
            tools.call("Behavioral Analysis", "payments")

    def test_missing_signal(self):
        with self.assertRaises(ValueError):
            investigate({"A": 0}, [])

    def test_network_reference(self):
        self.assertEqual(len(self.score(recipient="R800")["links"]["R800"]), 4)
        self.assertEqual(self.score(recipient="R800")["diagnostics"]["network"], 69)
