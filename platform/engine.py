"""Synthetic analysis. All money is integer paise. Tools have no external side effects."""

import itertools
import json
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path
from random import Random
from statistics import median
from typing import Annotated, Literal

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score


def validated_weights(raw):
    order = "FACSBT"
    if (
        not isinstance(raw, dict)
        or set(raw) != set(order)
        or any(type(v) is not int or not 0 < v < 100 for v in raw.values())
        or sum(raw.values()) != 100
    ):
        raise ValueError("Configure six positive integer percentages totalling 100.")
    return {k: raw[k] / 100 for k in order}


WEIGHTS = validated_weights(
    json.loads((Path(__file__).parent / "docs" / "policy.json").read_text())
)
VERSION = "stage2.6"
if list(WEIGHTS.values()) != [0.25, 0.20, 0.20, 0.15, 0.10, 0.10]:
    VERSION += " / custom " + "-".join(str(round(w * 100)) for w in WEIGHTS.values())
LEGACY_WEIGHTS = {"A": 0.25, "M": 0.20, "F": 0.15, "C": 0.20, "N": 0.20}
NAMES = [
    "Aarav Shah",
    "Priya Nair",
    "Rohan Kapoor",
    "Kavya Rao",
    "Arjun Mehta",
    "Nisha Iyer",
    "Dev Malhotra",
    "Mira Sen",
    "Vihaan Patel",
    "Ishaan Das",
    "Ananya Roy",
    "Kabir Gupta",
    "Sara Khan",
    "Siddharth Jain",
    "Aditi Joshi",
    "Rahul Kumar",
    "Avni Singh",
    "Neha Bose",
    "Reyansh Verma",
    "Arya Reddy",
    "Diya Mishra",
    "Varun Gill",
    "Sneha Menon",
    "Manav Soni",
]
Money = Annotated[StrictInt, Field(ge=1, le=1000000000)]


class TransactionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    account: str = Field(default="A000", pattern=r"^A0(0[0-9]|1[0-9]|2[0-3])$")
    amount: Money = 170000
    device: str = Field(default="D000", pattern=r"^D[0-9]{3}$")
    country: str = Field(default="IN", pattern=r"^(IN|US|GB|SG|AE|DE|AU|CA)$")
    ip: str = Field(
        default="192.0.2.1",
        pattern=r"^192\.0\.2\.([1-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-4])$",
    )
    recipient: str = Field(default="R000", pattern=r"^R[0-9]{3}$")
    hour: int = Field(default=13, ge=0, le=23)
    channel: (
        Literal["Mobile", "Web", "Branch", "ATM", "UPI", "Card", "NEFT", "IMPS", "RTGS"]
        | None
    ) = None


class Event(TransactionInput):
    frequency: int = Field(default=2, ge=1)


def percentile95(values):
    """Nearest-rank 95th percentile, retaining integer paise."""
    ordered = sorted(values)
    return ordered[(95 * len(ordered) - 1) // 100] if ordered else None


def snapshot():
    """Fixed reference period precedes the simulated events. Only trusted history enters it."""
    data = {}
    graph = nx.Graph()
    for i, name in enumerate(NAMES):
        account = f"A{i:03}"
        center = (1700 + (i * 311) % 3200) * 100
        counts = [1, 2, 2, 2, 3] * 6
        amounts = [center + delta for delta in (-40000, -9000, 0, 9000, 40000)] * 12
        familiar = {
            "device": f"D{i:03}",
            "recipient": f"R{i:03}",
            "ip": f"192.0.2.{i + 1}",
            "country": "IN",
        }
        data[account] = dict(
            name=name,
            median=int(median(amounts)),
            p95=percentile95(amounts),
            samples=len(amounts),
            rate=int(median(counts)),
            **familiar,
        )
        for key in ["ip", "device", "recipient"]:
            graph.add_edge(account, familiar[key], kind=key)
        graph.add_edge(account, f"R{800 + i // 4}", kind="recipient")
    return data, nx.freeze(graph)


profiles, GRAPH = snapshot()
WATCH = {"R777", "D777", "192.0.2.250"}


def band(score):
    return (
        "Critical"
        if score >= 90
        else "High"
        if score >= 70
        else "Medium"
        if score >= 35
        else "Low"
    )


def train():
    rng = Random(731)
    samples = [
        [
            max(0.1, rng.gauss(1, 0.46)),
            rng.choice([0.5, 1, 1, 1.5, 2]),
            int(rng.random() < 0.08),
            rng.choices([0, 1, 2], [82, 16, 2])[0],
        ]
        for _ in range(720)
    ]
    return IsolationForest(
        n_estimators=80, contamination=0.05, random_state=731, n_jobs=1
    ).fit(samples)


MODEL = train()


DAY = 86400


def activity(account, rows, now):
    """Pre-event history, supplied in ingestion order under the same write lock.

    The current payment occupies one slot in every window. The caller has
    not persisted it yet. Earlier committed events in the same second count.
    """
    ref = profiles[account]
    prior = [
        r for r in rows if r["account"] == account and now - 30 * DAY < r["ts"] <= now
    ]
    trusted = [
        r
        for r in prior
        if r["ts"] <= now - DAY
        and (r["status"] == "Cleared" or (not r["status"] and r["band"] == "Low"))
    ]
    hours = Counter(r["ts"] // 3600 for r in trusted)
    days = Counter(r["ts"] // DAY for r in trusted)
    enough = len(trusted) >= 8 and len(days) >= 3

    totals = Counter()
    blocks = [0] * 6
    known = {ref["recipient"]}
    for row in trusted:
        totals[row["ts"] // 3600] += row["amount"]
        keys = row.keys()  # sqlite3.Row iterates over values
        if "recipient" in keys:
            known.add(row["recipient"])
        if "local_hour" in keys and row["local_hour"] is not None:
            blocks[row["local_hour"] // 4] += 1
    times = sorted(row["ts"] for row in trusted)
    gaps = [b - a for a, b in itertools.pairwise(times) if 0 < b - a <= 3600]
    rate = median(hours.values()) if enough else ref["rate"]
    use_gaps = enough and len(gaps) >= 3
    typical_gap = median(gaps) if use_gaps else 3600 / rate

    def window(seconds):
        return 1 + sum(r["ts"] > now - seconds for r in prior)

    return {
        "prior": len(prior),
        "trusted": len(trusted),
        "samples": len(trusted) if enough else ref["samples"],
        "p95": percentile95(r["amount"] for r in trusted) if enough else ref["p95"],
        "basis": "personal" if enough else "reference",
        "median": int(median(r["amount"] for r in trusted))
        if enough
        else ref["median"],
        "rate": rate,
        "gap_seconds": now - max(row["ts"] for row in prior) if prior else None,
        "typical_gap": typical_gap,
        "gap_source": "median" if use_gaps else "hourly rate",
        "hourly_spend": int(median(totals.values()))
        if enough
        else ref["median"] * rate,
        "known_recipients": sorted(known),
        "time_blocks": blocks if enough and sum(blocks) >= 8 else [],
        "daily": median(days.values()) if enough else 2 * ref["rate"],
        "five": window(300),
        "hour": window(3600),
        "day": window(DAY),
        "previous_hour_value": sum(r["amount"] for r in prior if r["ts"] > now - 3600),
    }


class Tools:
    """Each specialist receives a fixed capability set. No dynamic evaluation of text."""

    def __init__(self, event, stats=None):
        self.stats = stats
        self.event = event
        self.calls = []

    def call(self, agent, tool):
        allowed = {
            "Behavioral Analysis": {"history"},
            "Transaction Monitoring": {"window"},
            "Network Intelligence": {"neighbors", "watchlist"},
        }
        if tool not in allowed.get(agent, set()) or len(self.calls) >= 4:
            raise ValueError("Tool not allowed")
        self.calls.append(tool)
        e = self.event
        if tool == "history":
            return profiles[e.account] | (self.stats or {})
        if tool == "window":
            return self.stats["hour"] if self.stats else e.frequency
        entities = (e.device, e.ip, e.recipient)
        if tool == "neighbors":
            return {
                x: sorted(GRAPH.neighbors(x)) if x in GRAPH else [] for x in entities
            }
        return sorted(WATCH.intersection(entities))


def normalized(value):
    return round(max(0.0, min(100.0, value)), 2)


def behavior(tools):
    e = tools.event
    p = tools.call("Behavioral Analysis", "history")
    novel = [k for k in ("device", "country", "ip") if getattr(e, k) != p[k]]
    if e.recipient not in p.get("known_recipients", [p["recipient"]]):
        novel.append("recipient")
    blocks = p.get("time_blocks")
    start = (e.hour // 4) * 4
    if blocks:
        count = blocks[start // 4]
        share = count / sum(blocks)
        ceiling = 100 if sum(blocks) >= 30 else 80
        time_risk = ceiling * max(0, 1 - share / 0.10)
        detail = f"Local hour {e.hour:02}:00. {count} of {sum(blocks)} eligible payments were between {start:02}:00 and {start + 3:02}:59. The timing index is capped at {ceiling} for this sample size."
    else:
        time_risk = 80 if e.hour < 6 or e.hour >= 23 else 0
        detail = f"Local hour {e.hour:02}:00. Reference hours are 06:00–22:59 because personal timing history is limited."
    return {
        "median": p["median"],
        "rate": p["rate"],
        "novel": novel,
        "night": e.hour < 6,
        "B": 100 if "recipient" in novel else 0,
        "T": normalized(time_risk),
        "time_detail": detail,
    }


def monitoring(tools, b):
    e = tools.event
    n = tools.call("Transaction Monitoring", "window")
    stats = tools.stats or {}
    multiple = e.amount / b["median"]
    rate = n / b["rate"]
    daily = stats["day"] / stats["daily"] if stats else 0
    gap = stats.get("gap_seconds")
    typical = stats.get("typical_gap", 3600 / b["rate"])
    # Separate spacing from count. No previous payment means no spacing evidence.
    frequency = 0 if gap is None else normalized(100 * (1 - gap / typical) / 0.95)
    # Five-point steps keep a file preview stable as the clock advances.
    frequency = 5 * int(frequency / 5 + 0.5)
    spend = stats.get("previous_hour_value", 0) + e.amount
    usual = stats.get("hourly_spend", b["median"] * b["rate"])
    flags = []
    if multiple >= 20:
        flags.append(("Extreme amount", 75))
    if rate >= 5 and n >= 10:
        flags.append(("Transaction burst", 75))
    if stats.get("five", 0) >= 5 and spend >= 5 * usual and b["B"]:
        flags.append(("Rapid spending to a new beneficiary", 90))
    return {
        "multiple": multiple,
        "velocity": rate,
        "gap": gap,
        "typical": typical,
        "spend": spend,
        "usual": usual,
        "F": frequency,
        "A": normalized((multiple - 1) * 15),
        "C": normalized((max(rate, daily) - 1) * 25),
        "S": normalized((spend / usual - 1) * 20),
        "flags": flags,
    }


def network(tools):
    links = tools.call("Network Intelligence", "neighbors")
    hits = tools.call("Network Intelligence", "watchlist")
    related = sorted(set().union(*links.values()) - {tools.event.account})
    return {
        "links": links,
        "hits": hits,
        "related": related,
        "N": 100
        if hits
        else min(100, len(related) * 23 + sum(10 for v in links.values() if not v)),
    }


def investigate(components, floors):
    if components.keys() != WEIGHTS.keys() or any(
        not 0 <= v <= 100 for v in components.values()
    ):
        raise ValueError("Invalid risk components")
    total = sum(
        Decimal(str(components[k])) * Decimal(str(w)) for k, w in WEIGHTS.items()
    )
    base = float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    floors = sorted(floors, key=lambda f: -f[1])
    floor = floors[0][1] if floors else 0
    score = max(base, floor)
    return {
        "base": base,
        "floor": floor,
        "score": score,
        "band": band(score),
        "floors": floors,
        "components": components,
    }


def decision(result, novel, linked):
    actions = []
    if result["score"] >= 90:
        actions.append(
            "Hold for urgent investigation and verify authorization with the customer."
        )
    elif result["score"] >= 70:
        actions.append(
            "Hold for employee review and verify authorization with the customer."
        )
    elif result["score"] >= 35:
        actions.append("Monitor the next activity window.")
    else:
        actions.append("Allow the simulated payment and continue routine monitoring.")
    if "device" in novel:
        actions.append("Verify the device with the account holder.")
    if linked:
        actions.append("Check whether the shared entity has a legitimate explanation.")
    if any(f[0] == "Transaction burst" for f in result["floors"]):
        actions.append("Compare the hourly total with previous activity.")
    return " ".join(actions)


def monitoring_inputs(e, stats, checkpoint=None):
    if stats:
        e = e.model_copy(update={"frequency": stats["hour"]})
    tools = Tools(e, stats)
    b = behavior(tools)
    if checkpoint:
        checkpoint()
    m = monitoring(tools, b)
    features = [m["multiple"], m["velocity"], int(b["night"]), len(b["novel"])]
    return e, tools, b, m, features


def prepare(e, stats=None):
    e, tools, b, m, features = monitoring_inputs(e, stats)
    return e, b, m, network(tools), stats, features


def ticket_replay(e, stats, checkpoint):
    """Publish each successful check. Score the window before marking E2 complete."""
    e, tools, b, m, features = monitoring_inputs(e, stats, checkpoint)
    raw = MODEL.score_samples([features])[0]
    checkpoint()
    net = network(tools)
    checkpoint()
    result = complete((e, b, m, net, stats, features), raw, checkpoint)
    checkpoint()
    return result


def follow_up(e, b, m, net):
    """The investigation agent selects from a closed set of read-only checks."""
    checks = {}
    novel = set(b["novel"])
    if {"device", "country"} <= novel:
        # Preserve the original security rule independently of learned beneficiary trust.
        checks["identity"] = (
            "ip" in novel or e.recipient != profiles[e.account]["recipient"]
        )
    if e.frequency >= 10:
        checks["velocity"] = m["velocity"] >= 5
    if m["multiple"] >= 6:
        checks["value"] = m["multiple"] >= 20
    if net["related"]:
        checks["shared"] = {
            key: sorted(set(ids) - {e.account})
            for key, ids in net["links"].items()
            if set(ids) - {e.account}
        }
    if net["hits"]:
        checks["watchlist"] = net["hits"]
    return checks


def duration(seconds):
    if seconds and seconds % 60 == 0:
        return f"{seconds / 60:g} min"
    return f"{seconds:,.1f}".removesuffix(".0") + " sec"


def explain(e, r, b, m, net, stats):
    counts = f"{e.frequency} {'payment' if e.frequency == 1 else 'payments'} in 60 minutes versus {r['rate']:g} per typical active hour ({m['velocity']:.2f}×)."
    amount = f"₹{e.amount / 100:,.2f} is {m['multiple']:.2f}× the usual ₹{r['median'] / 100:,.2f}."
    if stats:
        counts += f" {stats['day']} in 24 hours versus {stats['daily']:g} per active day ({stats['day'] / stats['daily']:.2f}×)."
    gap = (
        "No earlier payment in the available history."
        if m["gap"] is None
        else f"{duration(m['gap'])} since the last payment versus {duration(m['typical'])} typical ({stats['gap_source']})."
    )
    spend = f"₹{m['spend'] / 100:,.2f} in 60 minutes versus ₹{m['usual'] / 100:,.2f} per typical active hour ({m['spend'] / m['usual']:.2f}×)."
    recipient = f"{e.recipient} is " + (
        "absent from the trusted history and reference profile."
        if b["B"]
        else "familiar from the trusted history or reference profile."
    )
    context = "Unfamiliar device and country with " + (
        "a changed IP address."
        if "ip" in r["novel"]
        else "a recipient different from the primary reference beneficiary."
    )
    reasons = {
        "Transaction burst": counts
        + " The hourly count reached at least 10 and at least 5× typical activity.",
        "Extreme amount": amount + " This meets the 20× amount rule.",
        "Potential account takeover": context,
        "High-value takeover": context
        + " "
        + amount
        + " This meets the 6× rule for a possible takeover.",
        "Watchlist match": "Synthetic watchlist match on "
        + ", ".join(net["hits"])
        + ".",
        "Rapid spending to a new beneficiary": f"{(stats or {}).get('five', 0)} payments in 5 minutes, at least 5× usual hourly spending and a new beneficiary. "
        + spend,
    }
    descriptions = {
        "F": ("Transaction frequency", gap),
        "A": ("Historical amount deviation", amount),
        "C": ("Transaction count deviation", counts),
        "S": ("Cumulative spending", spend),
        "B": ("Beneficiary behaviour", recipient),
        "T": ("Unusual transaction time", b["time_detail"]),
    }
    factors = [
        {
            "key": k,
            "label": descriptions[k][0],
            "points": round(r["components"][k] * w, 4),
            "detail": descriptions[k][1],
        }
        for k, w in WEIGHTS.items()
    ]
    top = sorted(factors, key=lambda x: -x["points"])
    why = " ".join(x["detail"] for x in top[:2] if x["points"] > 0)
    if not r["floors"]:
        r["reason"] = top[0]["label"] if r["base"] >= 5 else "Routine activity"
    if r["floor"] > r["base"]:
        why = (
            reasons[r["reason"]]
            + f" The {r['floor']}-point minimum raised the base score of {r['base']:.2f}. The review threshold is 70."
        )
    elif r["score"] >= 70:
        if r["floors"]:
            why = reasons[r["reason"]]
        why += f" Weighted risk reached {r['base']:.2f}, at or above the 70-point review threshold."
    elif not why:
        why = "No elevated signals or escalation rules. " + amount + " " + counts
    if r["score"] < 70:
        why += " Below the 70-point review threshold."
    r.update(
        explanation=why,
        factors=factors,
        activity=stats,
        weights=WEIGHTS.copy(),
        rules=[
            {"name": name, "minimum": v, "detail": reasons[name]}
            for name, v in r["floors"]
        ],
    )
    return r


def complete(state, raw, checkpoint=None):
    e, b, m, net, stats, _features = state
    anomaly = round(min(100, max(0, float(-raw - 0.42) * 330)), 2)
    novel = set(b["novel"])
    checks = follow_up(e, b, m, net)
    floors = m["flags"].copy()
    if checks.get("identity"):
        floors.append(("Potential account takeover", 85))
        if m["multiple"] >= 6:
            floors.append(("High-value takeover", 95))
    if checks.get("watchlist"):
        floors.append(("Watchlist match", 95))
    result = investigate(
        {"F": m["F"], "A": m["A"], "C": m["C"], "S": m["S"], "B": b["B"], "T": b["T"]},
        floors,
    )
    result["reason"] = result["floors"][0][0] if floors else ""
    if checkpoint:
        checkpoint()
    result["recommendation"] = decision(result, novel, net["related"])
    result.update(
        checks=list(checks),
        check_results=checks,
        version=VERSION,
        diagnostics={"anomaly": anomaly, "network": net["N"]},
        links=net["links"],
        median=b["median"],
        rate=b["rate"],
        raw=round(float(raw), 6),
        novel=b["novel"],
        trace=[
            {
                "id": "E1",
                "agent": "Behavioral Analysis",
                "tool": "history",
                "finding": f"Median ₹{b['median'] / 100:,.2f} · {b['rate']}/hour. New attributes: {', '.join(b['novel']) or 'none'}. Local hour {e.hour:02}:00.",
            },
            {
                "id": "E2",
                "agent": "Transaction Monitoring",
                "tool": "window + Isolation Forest",
                "finding": f"Amount {m['multiple']:.2f}× baseline. {e.frequency} in one hour ({m['velocity']:.2f}×). Anomaly index {anomaly:.2f}/100.",
            },
            {
                "id": "E3",
                "agent": "Network Intelligence",
                "tool": "neighbors + watchlist",
                "finding": f"Other accounts: {', '.join(net['related']) or 'none'}. Watchlist matches: {', '.join(net['hits']) or 'none'}. Shared links alone cannot prove intent.",
            },
            {
                "id": "E4",
                "agent": "Investigation",
                "tool": "E1–E3 · " + (", ".join(checks) or "baseline only"),
                "finding": f"Weighted base {result['base']:.2f}. "
                + (
                    " · ".join(f"{name} ≥ {v}" for name, v in result["floors"])
                    or "No escalation floor."
                ),
            },
            {
                "id": "E5",
                "agent": "Decision Support",
                "tool": "review policy · E1–E4",
                "finding": result["recommendation"],
            },
        ],
    )
    return explain(e, result, b, m, net, stats)


def analyze_many(events, contexts=None):
    states = [
        prepare(e, ctx)
        for e, ctx in zip(
            events,
            contexts if contexts is not None else [None] * len(events),
            strict=True,
        )
    ]
    if not states:
        return []
    return [
        complete(s, r)
        for s, r in zip(states, MODEL.score_samples([s[-1] for s in states]))
    ]


def analyze(event, stats=None):
    return analyze_many([event], [stats])[0]


def familiar(account, **overrides):
    p = profiles[account]
    data = {k: p[k] for k in ["device", "country", "recipient", "ip"]}
    return Event(account=account, **(data | overrides))


def burst(account, amounts):
    events = [
        familiar(account, amount=v, frequency=i + 1) for i, v in enumerate(amounts)
    ]
    total = 0
    points = []
    # A sandbox sequence uses equal spacing within one hour.
    rows = []
    contexts = []
    for i, event in enumerate(events):
        ts = 3600 * i // len(events)
        contexts.append(activity(account, rows, ts))
        rows.append(
            {
                "account": account,
                "amount": event.amount,
                "ts": ts,
                "band": None,
                "status": None,
            }
        )
    for e, r in zip(events, analyze_many(events, contexts), strict=True):
        total += e.amount
        points.append(
            {
                "index": e.frequency,
                "amount": e.amount,
                "total": total,
                "score": r["score"],
                "band": r["band"],
                "explanation": r["explanation"],
            }
        )
    p = profiles[account]
    return {
        "points": points,
        "total": total,
        "ratio": round(total / (p["median"] * p["rate"]), 3),
        "baseline": p["median"] * p["rate"],
        "count": len(points),
    }


def example_assessment():
    """Isolated illustrative history. The same activity and score functions run as for imports."""
    now = 20000 * DAY + 12 * 3600
    rows = []
    for day in range(2, 12):
        for offset in (0, 1800):
            rows.append(
                {
                    "account": "A000",
                    "amount": 50000,
                    "ts": now - day * DAY + offset,
                    "band": "Low",
                    "status": "Cleared",
                    "local_hour": 13,
                    "recipient": "R000",
                }
            )
    for i in range(1, 23):
        rows.append(
            {
                "account": "A000",
                "amount": 150000 if i <= 16 else 100000,
                "ts": now - i * 20,
                "band": "Low",
                "status": None,
            }
        )
    event = familiar("A000", amount=1500000, recipient="R999", hour=3)
    return analyze(event, activity(event.account, rows, now))


def evaluation_activity(e, rng):
    """Independent timeline per target, constructed without its label."""
    now = 20000 * DAY + 12 * 3600
    center = profiles[e.account]["median"]
    typical = rng.randint(1, 4)
    rows = []

    def add(age, cleared=False):
        rows.append(
            {
                "account": e.account,
                "ts": now - age,
                "band": "Low",
                "amount": rng.randint(center // 2, center * 3 // 2),
                "status": "Cleared" if cleared else None,
            }
        )

    for d in range(2, 16):
        for i in range(typical):
            add(d * DAY + 60 * (i + 1), True)
    for age in rng.sample(range(3600, DAY), rng.randint(0, 5)):
        add(age)
    for age in rng.sample(range(1, 3600), e.frequency - 1):
        add(age)
    return activity(e.account, rows, now)


def generate(seed, personal=True, accounts=None):
    """Labels represent the synthetic scenario generator, never the prediction."""
    rng = Random(seed)
    records = []
    for label, size in [
        ("Routine", 76),
        ("Travel", 12),
        ("Large purchase", 8),
        ("Compromised device", 32),
        ("Rapid transfers", 32),
        ("Value spike", 20),
    ]:
        for _ in range(size):
            a = rng.choice(accounts or list(profiles))
            center = profiles[a]["median"]
            args = {
                "amount": rng.randint(center // 4, center * 3),
                "frequency": rng.randint(1, 5),
            }
            if label == "Travel":
                args.update(device="D543", country="SG", hour=5)
            if label == "Large purchase":
                args.update(amount=center * rng.randint(12, 23))
            if label == "Compromised device":
                args.update(device="D931", country="GB", recipient="R950", hour=2)
            if label == "Rapid transfers":
                args.update(frequency=rng.randint(7, 28))
            if label == "Value spike":
                args.update(amount=center * rng.randint(17, 40))
            records.append(
                (
                    familiar(a, **args),
                    label,
                    label in ("Compromised device", "Rapid transfers", "Value spike"),
                )
            )
    history_rng = Random(seed + 1)
    targets = [x[0] for x in records]
    contexts = (
        [evaluation_activity(e, history_rng) for e in targets] if personal else None
    )
    return records, analyze_many(targets, contexts)


def cohort(seed, personal=True):
    records, results = generate(seed, personal)
    return [
        (scenario, truth, r["score"], -r["raw"])
        for (_, scenario, truth), r in zip(records, results, strict=True)
    ]


def metrics(rows, threshold=70):
    scores = [x[2] for x in rows]
    truth = [x[1] for x in rows]
    c = Counter(
        ("t" if (s >= threshold) == y else "f") + ("p" if s >= threshold else "n")
        for s, y in zip(scores, truth)
    )
    tp, tn, fp, fn = [c[k] for k in ("tp", "tn", "fp", "fn")]
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "count": len(scores),
        "accuracy": (tp + tn) / len(scores),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fn + fp),
        "average_precision": float(average_precision_score(truth, scores)),
        "scenarios": Counter(x[0] for x in rows),
        "false_positive_rate": fp / (tn + fp),
        "per_thousand": 1000 * (tp + fp) / len(rows),
    }


@lru_cache(maxsize=2)
def evaluate(personal=True):
    """Retain the original 180-case regression sample."""
    return metrics(cohort(8026, personal))


@lru_cache(maxsize=1)
def assessment():
    """Five fixed, independent synthetic draws. No selection or fitting on test labels."""
    seeds = [9100, 9200, 9300, 9400, 9500]
    groups = [cohort(seed) for seed in seeds]
    rows = [row for group in groups for row in group]
    report = metrics(rows)
    report["runs"] = [
        {"seed": seed, **metrics(group)}
        for seed, group in zip(seeds, groups, strict=True)
    ]
    report["model_ap"] = float(
        average_precision_score([x[1] for x in rows], [x[3] for x in rows])
    )
    report["thresholds"] = [
        {"threshold": t, **metrics(rows, t)} for t in [35, 50, 60, 70, 80, 90]
    ]
    report["breakdown"] = []
    for scenario in report["scenarios"]:
        current = [x for x in rows if x[0] == scenario]
        report["breakdown"].append(
            {
                "scenario": scenario,
                "positive": current[0][1],
                "total": len(current),
                "referred": sum(x[2] >= 70 for x in current),
            }
        )
    return report


if __name__ == "__main__":
    print(json.dumps(assessment(), indent=2))
