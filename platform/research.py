"""Offline experiment. No candidate is ever loaded by the payment service."""

import json
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import (
    GradientBoostingClassifier,
    IsolationForest,
    RandomForestClassifier,
)
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    auc,
    average_precision_score,
    brier_score_loss,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from engine import VERSION, generate, profiles

SEED = 2137
accounts = list(profiles)
SPLITS = {
    "train": (accounts[:14], range(20100, 21700, 100)),
    "validation": (accounts[14:19], range(22100, 22700, 100)),
    "test": (accounts[19:], range(23100, 24100, 100)),
}
NAMES = [
    "Amount vs median",
    "Hourly count",
    "Hourly velocity",
    "Daily velocity",
    "Gap vs typical",
    "No previous transfer",
    "5-minute count",
    "Spend vs typical",
    "Recipient change",
    "Time anomaly",
    "Device change",
    "Country change",
    "IP change",
    "Anomaly index",
    "Network index",
]
KEYS = ["accuracy", "precision", "recall", "f1", "false_positive_rate"]


def features(e, r):
    h = r["activity"]
    gap = h["gap_seconds"]
    return [
        e.amount / h["median"],
        h["hour"],
        h["hour"] / h["rate"],
        h["day"] / h["daily"],
        gap / h["typical_gap"] if gap is not None else 0,
        int(gap is None),
        h["five"],
        (e.amount + h["previous_hour_value"]) / h["hourly_spend"],
        r["components"]["B"],
        r["components"]["T"],
        *[int(s in r["novel"]) for s in ("device", "country", "ip")],
        r["diagnostics"]["anomaly"],
        r["diagnostics"]["network"],
    ]


def dataset(split):
    ids, seeds = SPLITS[split]
    rows = []
    for seed in seeds:
        records, results = generate(seed, accounts=ids)
        for (e, category, y), r in zip(records, results, strict=True):
            rows.append((features(e, r), int(y), r["score"] / 100, category))
    x, y, base, categories = map(np.asarray, zip(*rows, strict=True))
    if x.shape != (len(y), len(NAMES)) or not np.isfinite(x).all():
        raise ValueError("Invalid feature matrix")
    return x, y, base, categories


def rates(y, s, t):
    pred = s >= t
    tn, fp, fn, tp = map(int, np.bincount(2 * y + pred, minlength=4))
    return {
        "threshold": float(t),
        "count": len(y),
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": (tp + tn) / len(y),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fn + fp),
        "false_positive_rate": fp / (tn + fp),
        "false_negative_rate": fn / (tp + fn),
    }


def rank(row):
    deficit = sum(max(0, 0.95 - (row[k] or 0)) for k in KEYS[:-1]) + max(
        0, row[KEYS[-1]] - 0.03
    )
    return (
        -round(deficit, 10),
        row["recall"],
        row["f1"],
        -row["false_positive_rate"],
        -abs(row["threshold"] - 0.5),
    )


def grid(y, s):
    return sorted([rates(y, s, t / 100) for t in range(1, 100)], key=rank, reverse=True)


def interval(k, n):
    z = 1.96
    p = k / n
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    margin = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / (1 + z * z / n)
    return [max(0, center - margin), min(1, center + margin)]


def evaluate(y, s, t, categories):
    r = rates(y, s, t)
    fpr, tpr, _ = roc_curve(y, s)
    p, rec, _ = precision_recall_curve(y, s)

    def points(a, b):
        return [
            [round(float(a[i]), 5), round(float(b[i]), 5)]
            for i in np.linspace(0, len(a) - 1, min(180, len(a)), dtype=int)
        ]

    r.update(
        roc_auc=float(roc_auc_score(y, s)),
        pr_auc=float(auc(rec, p)),
        ap=float(average_precision_score(y, s)),
        roc=points(fpr, tpr),
        pr=points(rec, p),
        recall_ci=interval(r["tp"], r["tp"] + r["fn"]),
        fpr_ci=interval(r["fp"], r["tn"] + r["fp"]),
        errors=dict(Counter(categories[(s >= t) != y].tolist())),
    )
    return r


def estimate(model, x, base):
    if model is None:
        return base
    if isinstance(model, IsolationForest):
        return -model.score_samples(x)
    return model.predict_proba(x)[:, 1]


def experiment(folder):
    train, y, train_base, _ = dataset("train")
    valid, v, vbase, _ = dataset("validation")
    candidates = {
        "Policy threshold": None,
        "Isolation Forest": IsolationForest(
            n_estimators=100, random_state=SEED, n_jobs=1
        ),
    }
    for param in [0.1, 1, 10]:
        candidates[f"Logistic C={param}"] = make_pipeline(
            StandardScaler(),
            LogisticRegression(
                C=param, class_weight="balanced", random_state=SEED, max_iter=1500
            ),
        )
    for depth in (3, 6, 10):
        candidates[f"Random forest depth {depth}"] = RandomForestClassifier(
            n_estimators=120,
            max_depth=depth,
            class_weight="balanced",
            random_state=SEED,
            n_jobs=1,
        )
    for depth in (1, 2, 3):
        candidates[f"Gradient boosting depth {depth}"] = GradientBoostingClassifier(
            n_estimators=100, max_depth=depth, random_state=SEED
        )
    results = []
    tables = {}
    for name, model in candidates.items():
        start = time.perf_counter()
        if isinstance(model, IsolationForest):
            model.fit(train[y == 0])
        elif model is not None:
            model.fit(train, y)
        fit = time.perf_counter() - start
        start = time.perf_counter()
        scores = estimate(model, valid, vbase)
        elapsed = time.perf_counter() - start
        table = grid(v, scores)
        tables[name] = table
        results.append(
            dict(
                model=name,
                fit_ms=round(fit * 1000, 2),
                batch_ms=round(elapsed * 1000, 2),
                **table[0],
            )
        )
    best = max(results, key=rank)
    model = candidates[best["model"]]
    cut = best["threshold"]
    path = Path(folder)
    path.mkdir(parents=True, exist_ok=True)
    # Only reload the file produced locally by this process.
    file = path / "candidate.joblib"
    joblib.dump({"model": model, "threshold": cut, "features": NAMES}, file)
    revived = joblib.load(file)
    if revived["threshold"] != cut or not np.array_equal(
        estimate(model, valid, vbase), estimate(revived["model"], valid, vbase)
    ):
        raise ValueError("Round trip failed")
    importance = {}
    if model is not None and not isinstance(model, IsolationForest):
        change = permutation_importance(
            model,
            valid,
            v,
            scoring="average_precision",
            random_state=SEED,
            n_repeats=3,
            n_jobs=1,
        )
        importance = dict(
            sorted(
                zip(NAMES, change.importances_mean.tolist(), strict=True),
                key=lambda x: -x[1],
            )
        )
    # No access to test records before the operating point and estimator are fixed.
    x, test, base, categories = dataset("test")
    scores = estimate(revived["model"], x, base)
    hold = evaluate(test, scores, cut, categories)
    if hasattr(model, "predict_proba"):
        hold["brier"] = float(brier_score_loss(test, scores))
    train_rates = rates(y, estimate(model, train, train_base), cut)
    collision = len(
        set(map(tuple, x)) & (set(map(tuple, valid)) | set(map(tuple, train)))
    )
    return {
        "version": "offline-2.7",
        "policy_version": VERSION,
        "created": int(time.time()),
        "seed": SEED,
        "dataset": "personal-v2/disjoint-24",
        "splits": {
            k: {"accounts": ids, "seeds": list(seeds), "count": 180 * len(seeds)}
            for k, (ids, seeds) in SPLITS.items()
        },
        "models": results,
        "selected": best["model"],
        "training": train_rates,
        "thresholds": sorted(tables[best["model"]], key=lambda x: x["threshold"]),
        "policy": evaluate(test, base, 0.70, categories),
        "candidate": hold,
        "importance": importance,
        "roundtrip": True,
        "feature_overlap": collision,
    }


if __name__ == "__main__":
    data = experiment("data/research")
    Path("docs/candidate.json").write_text(
        json.dumps(data, allow_nan=False, indent=2) + "\n"
    )
    print(data["selected"])
    for k in ["training", "policy", "candidate"]:
        print(k, {key: val for key, val in data[k].items() if key not in ("roc", "pr")})
