import unittest

from engine import (
    DAY,
    WEIGHTS,
    Event,
    activity,
    analyze,
    band,
    burst,
    example_assessment,
    investigate,
    metrics,
)


class SixFactors(unittest.TestCase):
    now = 20000 * DAY + 12 * 3600

    def row(self, age, amount=50000, **kw):
        return {
            "ts": self.now - age,
            "amount": amount,
            "account": "A000",
            "band": "Low",
            "status": None,
            "local_hour": 13,
            "recipient": "R000",
        } | kw

    def score(self, rows, **kwargs):
        return analyze(Event(**kwargs), activity("A000", rows, self.now))

    def test_example(self):
        r = example_assessment()
        self.assertEqual(
            r["components"], {"F": 100, "A": 100, "C": 100, "S": 100, "B": 100, "T": 80}
        )
        self.assertEqual([f["points"] for f in r["factors"]], [25, 20, 20, 15, 10, 8])
        self.assertEqual((r["base"], r["score"], r["band"]), (98, 98, "Critical"))
        self.assertEqual(
            (r["activity"]["gap_seconds"], r["activity"]["typical_gap"]), (20, 1800)
        )
        self.assertIn("₹45,000.00", r["factors"][3]["detail"])
        self.assertIn("11.50×", r["factors"][2]["detail"])
        self.assertTrue(all(f["detail"] for f in r["factors"]))

    def test_weighted_boundaries(self):
        for x in [35, 70, 90]:
            for n in [x - 0.01, x, x + 0.01]:
                r = investigate(dict.fromkeys(WEIGHTS, n), [])
                self.assertEqual((r["base"], r["band"]), (n, band(n)))
        for n in [-1, 101]:
            with self.assertRaises(ValueError):
                investigate(dict.fromkeys(WEIGHTS, n), [])

    def test_gap_and_count_independent(self):
        a = self.score([self.row(20)])["components"]
        b = self.score([self.row(1800)])["components"]
        self.assertEqual((a["F"], b["F"]), (100, 0))
        self.assertEqual(a["C"], b["C"])
        self.assertEqual(self.score([])["components"]["F"], 0)
        self.assertEqual(self.score([self.row(0)])["components"]["F"], 100)
        many = self.score([self.row(20)] + [self.row(i * 4000) for i in range(1, 12)])[
            "components"
        ]
        self.assertEqual(many["F"], a["F"])
        self.assertGreater(many["C"], a["C"])

    def test_trusted_recipient_and_local_time(self):
        rows = [self.row(i * DAY, recipient="R234", local_hour=2) for i in range(2, 11)]
        rows.extend(
            [
                self.row(4 * DAY, recipient="R900", status="Fraud"),
                self.row(2, recipient="R900"),
            ]
        )
        familiar = self.score(rows, recipient="R234", hour=3)
        other = self.score(rows, recipient="R900", hour=13)
        for k in ["B", "T"]:
            self.assertEqual(familiar["components"][k], 0)
            self.assertGreater(other["components"][k], 0)
        self.assertNotIn("recipient", familiar["novel"])
        self.assertEqual(self.score([], hour=3)["components"]["T"], 80)

    def test_hourly_spend_and_new_payee(self):
        prev = [self.row(x, amount=340000) for x in (0, 20, 40, 60)]
        # 5 x reference hourly spend of ₹3,400
        for value, floor in [(339999, 0), (340000, 90), (340001, 90)]:
            r = self.score(prev, amount=value, recipient="R901")
            self.assertEqual(r["floor"], floor)
        self.assertEqual(self.score(prev, amount=340000)["floor"], 0)
        r = self.score(
            prev[1:] + [self.row(300, 340000)], amount=340000, recipient="R901"
        )
        self.assertEqual(r["floor"], 0)
        self.assertEqual(self.score([self.row(3600, 10000000)])["components"]["S"], 0)

    def test_diagnostics_do_not_add_weight(self):
        r = self.score([], device="D001", ip="192.0.2.2")
        self.assertGreater(r["diagnostics"]["network"], 0)
        self.assertEqual(r["base"], 0)
        self.assertEqual(r["weights"], WEIGHTS)
        self.assertEqual(len(r["components"]), 6)
        self.assertEqual(self.score([], recipient="R777")["score"], 95)

    def test_cutoff_matrix(self):
        rows = [
            ("a", True, 72, 0),
            ("b", False, 72, 0),
            ("c", True, 46, 0),
            ("d", False, 46, 0),
        ]
        for cutoff, expected in [
            (35, (2, 0, 2, 0)),
            (70, (1, 1, 1, 1)),
            (90, (0, 2, 0, 2)),
        ]:
            r = metrics(rows, cutoff)
            self.assertEqual(tuple(r[k] for k in ("tp", "tn", "fp", "fn")), expected)

    def test_burst_uses_cumulative_amount(self):
        light = burst("A000", [100] * 3 + [170000])
        heavy = burst("A000", [1000000] * 3 + [170000])
        self.assertGreater(heavy["points"][-1]["score"], light["points"][-1]["score"])

    def test_familiar_payee_does_not_disable_takeover(self):
        rows = [self.row(2 * DAY, recipient="R801")]
        r = self.score(rows, device="D999", country="SG", recipient="R801")
        self.assertEqual(r["components"]["B"], 0)
        self.assertEqual(r["floor"], 85)
        self.assertIn("primary reference", r["explanation"])

    def test_timing_ceiling(self):
        rows = [self.row(d * DAY + i * 1800) for d in range(2, 17) for i in range(2)]
        self.assertEqual(self.score(rows, hour=3)["components"]["T"], 100)
        self.assertEqual(self.score(rows[1:], hour=3)["components"]["T"], 80)
