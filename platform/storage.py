import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from random import Random

from engine import DAY, activity, analyze_many, familiar, profiles

ROOT = Path(__file__).resolve().parent
DEMO_PW = {
    "analyst": "Review!Demo73",
    "admin": "Audit!Demo48",
    "customer": "View!Demo52",
    "manager": "Manage!Demo64",
    "analyst2": "Review!Demo84",
    "analyst3": "Review!Demo95",
    "customer2": "View!Demo63",
    "customer3": "View!Demo74",
    **{f"customer{i}": f"View!Demo{100 + i}" for i in range(4, len(profiles) + 1)},
}
USERS = {
    "manager": "Meera Iyer",
    "analyst": "Anika Rao",
    "admin": "Vikram Joshi",
    "customer": profiles["A000"]["name"],
}


def demo():
    return os.getenv("BFI_DEMO", "0") == "1"


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    value = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=3, maxmem=67108864
    )
    return salt + "." + value.hex()


@contextmanager
def db(write=False):
    path = Path(os.getenv("BFI_DB", str(ROOT / "data" / "sentinel.db")))
    path.parent.mkdir(exist_ok=True, parents=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    finally:
        conn.close()


def log(c, actor, action, i=None, note="", ts=None):
    audit_id = c.execute(
        "INSERT INTO audit(ts,actor,action,event_id,note) VALUES(?,?,?,?,?)",
        (ts or int(time.time()), actor, action, i, note),
    ).lastrowid
    if i and action != "Transaction scored":
        from investigation import capture

        capture(c, i, audit_id)


def payment_channel(value, event_id):
    """Use the original demo seed cycle for archived records without metadata."""
    return value or ("Mobile", "Web", "ATM", "Branch", "Mobile")[(event_id - 1) % 5]


def save(c, e, r, actor, key, ts):
    i = c.execute(
        """INSERT INTO events(ts,account,amount,recipient,score,band,reason,payload,evidence,actor,request_key)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (
            ts,
            e.account,
            e.amount,
            e.recipient,
            r["score"],
            r["band"],
            r["reason"],
            e.model_dump_json(),
            json.dumps(r),
            actor,
            key,
        ),
    ).lastrowid
    if r["score"] >= 70:
        c.execute("INSERT INTO cases VALUES(?,'Open','Risk engine',NULL)", (i,))
    log(c, actor, "Case opened" if r["score"] >= 70 else "Transaction scored", i, ts=ts)
    return i


def history(c, account, now):
    return c.execute(
        """SELECT account,ts,amount,band,status,recipient,
        json_extract(payload,'$.hour') AS local_hour FROM events
        LEFT JOIN cases ON event_id=id WHERE account=? AND ts>? AND ts<=?
        ORDER BY ts,id""",
        (account, now - 30 * DAY, now),
    ).fetchall()


def seed_scores(timeline):
    """Batch scoring by 24h. A batch contributes counts but never trusted history within itself."""
    from itertools import groupby

    previous = {a: [] for a in profiles}
    for _, group in groupby(timeline, key=lambda item: item[0] // DAY):
        batch = []
        contexts = []
        for ts, e in group:
            rows = previous[e.account]
            stats = activity(e.account, rows, ts)
            contexts.append(stats)
            event = e.model_copy(update={"frequency": stats["hour"]})
            entry = {
                "ts": ts,
                "account": e.account,
                "amount": e.amount,
                "recipient": e.recipient,
                "local_hour": e.hour,
                "band": None,
                "status": None,
            }
            rows.append(entry)
            batch.append((ts, event, entry))
        for (ts, e, row), r in zip(
            batch, analyze_many([x[1] for x in batch], contexts), strict=True
        ):
            row["band"] = r["band"]
            if r["score"] >= 70:
                row["status"] = "Open"
            yield ts, e, r


def seed(c):
    rng = Random(146)
    now = int(time.time())
    timeline = []
    for day in range(30):
        count = [28, 43, 36, 62, 45, 55, 42][day] if day < 7 else rng.randint(19, 56)
        for j in range(count):
            a = rng.choice(list(profiles))
            base = profiles[a]["median"]
            risk = rng.random()
            kw = {
                "amount": rng.randint(12000, base * 3),
                "hour": rng.randint(8, 22),
            }
            if risk < 0.036:
                kw.update(
                    amount=rng.randint(52000, 99000) * 100,
                    device="D999",
                    country="US",
                    recipient="R999",
                    hour=3,
                )
            elif risk < 0.083:
                kw.update(
                    amount=base * 4, device="D044", country="SG", recipient="R800"
                )
            elif risk < 0.115:
                kw.update(amount=base * 22)
            elif risk < 0.15:
                kw.update(
                    recipient=f"R{800 + int(a[1:]) // 4}", amount=base, frequency=2
                )
            elif risk < 0.32:
                kw.update(device="D044", country="SG", amount=base * 5)
            timeline.append(
                (now - day * 86400 - rng.randint(1200, 85400), familiar(a, **kw))
            )
    for age, a, kw in [
        (1140, "A011", {"recipient": "R777", "amount": 3249900}),
        (780, "A005", {"amount": 9200000}),
        (540, "A002", {"amount": 170000}),
        (
            180,
            "A000",
            {
                "device": "D999",
                "country": "US",
                "recipient": "R999",
                "ip": "192.0.2.202",
                "hour": 3,
                "amount": 7500000,
            },
        ),
    ]:
        timeline.append((now - age, familiar(a, **kw)))
    # Each example burst is backed by distinct payments at real offsets.
    for day in [0, 3, 6, 11, 18, 25]:
        a = list(profiles)[(2 + day) % len(profiles)]
        for step in range(1, 12):
            timeline.append(
                (
                    now - day * DAY - 540 - 90 * step,
                    familiar(a, amount=profiles[a]["median"]),
                )
            )
    timeline.sort(key=lambda x: x[0])
    # Assign synthetic channel metadata without advancing the scoring RNG.
    for index, (ts, e, r) in enumerate(seed_scores(timeline)):
        e = e.model_copy(
            update={"channel": ("Mobile", "Web", "ATM", "Branch", "Mobile")[index % 5]}
        )
        save(c, e, r, "Simulator", None, ts)
    log(c, "System", "Synthetic dataset initialized")


def accounts():
    primary = {
        role: (role, name, "A000" if role == "customer" else None)
        for role, name in USERS.items()
    }
    if demo():
        for i, name in enumerate(("Dev Shah", "Sara Kapoor"), 2):
            primary[f"analyst{i}"] = ("analyst", name, None)
        for i in range(2, len(profiles) + 1):
            account = f"A{i - 1:03}"
            primary[f"customer{i}"] = ("customer", profiles[account]["name"], account)
    return primary


def init():
    schema = (ROOT / "schema.sql").read_text()
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(schema)
        # Upgrade the role constraint on a backed-up working copy. Keep child FKs pointing at users.
        c.execute("PRAGMA foreign_keys=OFF")
        c.execute("BEGIN IMMEDIATE")
        existing = {
            r["username"]: r
            for r in c.execute("SELECT username,demo,password FROM users")
        }
        if any(r["demo"] != demo() for r in existing.values()):
            raise RuntimeError("Use a separate BFI_DB for each mode")
        sql = c.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()[
            0
        ]
        if "'manager'" not in sql:
            c.execute(schema.split(";")[0].replace("EXISTS users", "EXISTS users_next"))
            c.execute("INSERT INTO users_next SELECT * FROM users")
            c.execute("DROP TABLE users")
            c.execute("ALTER TABLE users_next RENAME TO users")
            c.execute("DELETE FROM sessions")
        added = set()
        for user, (role, name, account) in accounts().items():
            if user in existing:
                continue
            pw = (
                DEMO_PW[user]
                if demo()
                else os.getenv("BFI_" + user.upper() + "_PASSWORD", "")
            )
            if not demo() and (
                len(pw) < 16
                or pw in DEMO_PW.values()
                or pw in added
                or any(
                    secrets.compare_digest(
                        password_hash(pw, row["password"].split(".")[0]),
                        row["password"],
                    )
                    for row in existing.values()
                )
            ):
                raise RuntimeError(
                    "Set distinct 16+ character BFI role passwords or explicitly set BFI_DEMO=1 locally"
                )
            added.add(pw)
            c.execute(
                "INSERT INTO users VALUES(?,?,?,?,?,1,?)",
                (user, name, role, account, password_hash(pw), demo()),
            )
        if not existing:
            seed(c)
        # Give pre-upgrade declines an inbox entry once, without changing their history.
        c.execute("""INSERT OR IGNORE INTO notices(event_id,kind,created)
          SELECT c.event_id,'Fraud',COALESCE((SELECT MAX(ts) FROM audit
          WHERE event_id=c.event_id AND action='Fraud'),e.ts)
          FROM cases c JOIN events e ON e.id=c.event_id WHERE c.status='Fraud'""")
        if c.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("Inconsistent database references")
