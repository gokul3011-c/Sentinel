import json
import tempfile
from pathlib import Path
from unittest import TestCase

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from engine import assessment
from research import KEYS, SPLITS, dataset, experiment, rank, rates


class Offline(TestCase):
    def test_baseline_replay(self):
        self.assertEqual(
            assessment(), json.loads(Path("docs/evaluation.json").read_text())
        )

    def test_split_features(self):
        seen = set()
        seeds = set()
        for groups, draws in SPLITS.values():
            self.assertTrue(seen.isdisjoint(groups) and seeds.isdisjoint(draws))
            seen.update(groups)
            seeds.update(draws)
        x, y, s, _ = dataset("validation")
        self.assertTrue(np.isfinite(x).all())
        for t in [0.15, 0.5, 0.7, 0.95]:
            prediction = s >= t
            r = rates(y, s, t)
            tn, fp, fn, tp = confusion_matrix(y, prediction).ravel()
            self.assertEqual([tn, fp, fn, tp], [r[k] for k in ["tn", "fp", "fn", "tp"]])
            for key, expected in zip(
                KEYS,
                [
                    accuracy_score(y, prediction),
                    precision_score(y, prediction, zero_division=np.nan),
                    recall_score(y, prediction),
                    f1_score(y, prediction),
                    fp / (fp + tn),
                ],
                strict=True,
            ):
                if np.isnan(expected):
                    self.assertIsNone(r[key])
                else:
                    self.assertAlmostEqual(r[key], expected)

    def test_rebuild_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            run = experiment(folder)
            self.assertTrue(Path(folder, "candidate.joblib").is_file())
        self.assertTrue(run["roundtrip"])
        self.assertEqual(run["feature_overlap"], 0)
        chosen = max(run["models"], key=rank)
        self.assertEqual(chosen["model"], run["selected"])
        self.assertEqual(run["candidate"]["threshold"], chosen["threshold"])
        self.assertEqual(
            chosen["threshold"], max(run["thresholds"], key=rank)["threshold"]
        )
        recorded = json.loads(Path("docs/candidate.json").read_text())
        for key in ["candidate", "policy", "training"]:
            self.assertEqual(recorded[key], run[key])

    def test_policy_configuration(self):
        from engine import WEIGHTS, validated_weights

        supplied = json.loads(Path("docs/policy.json").read_text())
        self.assertEqual(validated_weights(supplied), WEIGHTS)
        self.assertEqual(validated_weights(supplied | {"F": 24, "A": 21})["F"], 0.24)
        for values in [
            {},
            supplied | {"F": 24},
            supplied | {"A": -1, "S": 36},
            supplied | {"C": "20"},
            supplied | {"Q": 0},
        ]:
            with self.assertRaises(ValueError):
                validated_weights(values)
