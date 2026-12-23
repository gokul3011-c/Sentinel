import hashlib
import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from threading import Lock
from typing import Literal
from uuid import UUID

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

import care
import investigation
import workflow
from engine import (
    DAY,
    LEGACY_WEIGHTS,
    VERSION,
    Event,
    Money,
    TransactionInput,
    activity,
    analyze,
    assessment,
    burst,
    example_assessment,
    familiar,
    profiles,
)
from ingestion import Batch, ingest
from storage import (
    DEMO_PW,
    ROOT,
    accounts,
    db,
    demo,
    init,
    log,
    password_hash,
    payment_channel,
    save,
)
from storage import history as past


@asynccontextmanager
async def lifespan(app):
    init()
    with db(True) as c:
        care.bootstrap(c)
        investigation.bootstrap(c)
        path = ROOT / "docs" / "candidate.json"
        if path.exists():
            result = json.loads(path.read_text())
            c.execute(
                "INSERT OR IGNORE INTO evaluations VALUES(?,?,?)",
                (
                    result["version"] + "-" + str(result["created"]),
                    result["created"],
                    json.dumps(result),
                ),
            )
    yield


app = FastAPI(
    title="Sentinel · Behavioral Fraud Intelligence",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)
attempts = {}
limits = {}
lock = Lock()


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method not in ("HEAD", "GET") and req.headers.get("X-BFI") != "1":
        return JSONResponse({"detail": "Invalid request origin"}, 403)
    if (
        (req.method == "GET" and req.url.path.startswith("/api/statements"))
        or req.method == "POST"
        and req.url.path.startswith(
            (
                "/api/device",
                "/api/password",
                "/api/security-report",
                "/api/statements",
                "/api/concerns",
                "/api/transfers",
            )
        )
    ):
        length = req.headers.get("content-length", "0")
        if (
            not length.isdecimal()
            or len(length) > 8
            or int(length) > 55000
            or len(await req.body()) > 55000
        ):
            return JSONResponse({"detail": "Request too large."}, 413)
        stamp = time.monotonic()
        bucket = ("sensitive", digest(req))
        with lock:
            calls = [ts for ts in limits.get(bucket, []) if ts > stamp - 60]
            if len(calls) >= 10:
                return JSONResponse({"detail": "Try again in a minute."}, 429)
            limits[bucket] = calls + [stamp]
            if len(limits) > 1024:
                for k, v in list(limits.items()):
                    if v[-1] <= stamp - 60:
                        limits.pop(k)
    res = await call_next(req)
    res.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        }
    )
    return res


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return JSONResponse(
        {"detail": "Invalid value for " + str(exc.errors()[0]["loc"][-1])}, 422
    )


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


PORTALS = {
    "manager": "manager",
    "employee": "analyst",
    "admin": "admin",
    "user": "customer",
}


class Login(Input):
    portal: Literal["manager", "employee", "admin", "user"]
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class Change(Input):
    active: bool


class Decision(Input):
    action: Literal["Review", "Fraud", "Cleared", "Escalate"]
    note: str = Field(default="", max_length=400)


class Appeal(Input):
    authorized: bool


class Resolution(Input):
    outcome: Literal["Cleared", "Fraud"]
    reason: str = Field(max_length=400)


class Sequence(Input):
    account: str
    amounts: list[Money] = Field(min_length=1, max_length=100)


def digest(req):
    return hashlib.sha256(req.cookies.get("sentinel_v2", "").encode()).hexdigest()


def current(req: Request):
    with db() as c:
        row = c.execute(
            """SELECT u.username,u.role,u.name,u.account FROM sessions s JOIN users u USING(username)
                     WHERE s.digest=? AND s.expires>? AND active=1""",
            (digest(req), time.time()),
        ).fetchone()
        return dict(row) if row else None


session_dependency = Depends(current)
request_key = Header(alias="Idempotency-Key")


def roles(*allowed):
    def check(u=session_dependency):
        if not u:
            raise HTTPException(401, "Sign in to continue")
        if u["role"] not in allowed:
            raise HTTPException(403, "Insufficient privileges")
        return u

    return Depends(check)


staff = roles("analyst", "admin", "manager")
analyst = roles("analyst")
reviewers = roles("analyst", "manager")
admin = roles("admin")
manager = roles("manager")
customer = roles("customer")
everyone = roles("manager", "analyst", "admin", "customer")


@app.get("/api/health")
def health():
    with db() as c:
        c.execute("SELECT 1 FROM users LIMIT 1").fetchone()
    return {"status": "ok"}


@app.get("/api/session")
def session(u=session_dependency):
    return {
        "user": u,
        "demo": demo(),
        "bundle": demo() and bool(os.getenv("BFI_DOWNLOAD")),
    }


@app.get("/api/demo/{portal}", include_in_schema=False)
def demo_credentials(portal: str):
    if not demo() or portal not in PORTALS:
        raise HTTPException(404, "Unavailable")
    return [
        {"username": user, "password": DEMO_PW[user], "name": name, "account": account}
        for user, (role, name, account) in accounts().items()
        if role == PORTALS[portal]
    ]


@app.get("/api/project.zip", include_in_schema=False)
def download(u=session_dependency):
    path = os.getenv("BFI_DOWNLOAD")
    if not demo() or not path or not path.endswith(".zip") or not os.path.isfile(path):
        raise HTTPException(404, "Bundle unavailable")
    if not (u and u["role"] == "admin"):
        raise HTTPException(403, "Administrator access required")
    return FileResponse(
        path, filename="Sentinel-Stage2.zip", media_type="application/zip"
    )


@app.post("/api/login")
def login(body: Login, req: Request, res: Response):
    ip = req.client.host if req.client else "local"
    now = int(time.time())
    with lock:
        if len(attempts) > 1000:
            for addr in list(attempts):
                if attempts[addr][-1] <= now - 60:
                    del attempts[addr]
        attempts[ip] = [t for t in attempts.get(ip, []) if t > now - 60]
        if len(attempts[ip]) >= 12:
            raise HTTPException(429, "Try again in a minute")
        attempts[ip].append(now)
    with db() as c:
        row = c.execute(
            "SELECT * FROM users WHERE username=?", (body.username,)
        ).fetchone()
        stored = row["password"] if row else "0" * 32 + "." + "0" * 128
        ok = secrets.compare_digest(
            stored, password_hash(body.password, stored.split(".")[0])
        )
        if (
            not ok
            or not row
            or not row["active"]
            or row["role"] != PORTALS[body.portal]
        ):
            log(c, "Anonymous", "Sign-in rejected")
        else:
            # Reserve an attempt during authentication. Only failures consume the limit.
            with lock:
                if now in attempts.get(ip, []):
                    attempts[ip].remove(now)
                    if not attempts[ip]:
                        del attempts[ip]
            token = secrets.token_urlsafe(32)
            c.execute(
                "DELETE FROM sessions WHERE digest=? OR expires<=?", (digest(req), now)
            )
            c.execute(
                "INSERT INTO sessions VALUES(?,?,?)",
                (
                    hashlib.sha256(token.encode()).hexdigest(),
                    body.username,
                    now + 28800,
                ),
            )
            care.register(c, req, res, row, token, now)
            log(c, body.username, "Signed in")
            res.set_cookie(
                "sentinel_v2",
                token,
                max_age=28800,
                httponly=True,
                samesite="strict",
                secure=not demo(),
            )
            return {
                "username": row["username"],
                "name": row["name"],
                "role": row["role"],
                "account": row["account"],
            }
    raise HTTPException(401, "Sign-in failed. Check your portal and credentials.")


@app.post("/api/logout")
def logout(req: Request, res: Response):
    with db(True) as c:
        c.execute("DELETE FROM sessions WHERE digest=?", (digest(req),))
    res.delete_cookie("sentinel_v2")
    return {"ok": True}


class Transfer(Input):
    payee: str = Field(pattern=r"^customer[0-9]{0,2}$")
    amount: int = Field(ge=100, le=10000000)
    channel: Literal["Mobile", "Web", "UPI"]


@app.get("/api/payees")
def payees(u=customer):
    with db() as c:
        return [
            dict(row)
            for row in c.execute(
                """SELECT username AS handle,name FROM users
               WHERE active=1 AND role='customer' AND account<>? ORDER BY name""",
                (u["account"],),
            )
        ]


@app.post("/api/transfers")
def transfer(body: Transfer, key: UUID = request_key, u=customer):
    with db(True) as c:
        existing = c.execute(
            """SELECT e.id,e.amount,t.payee,json_extract(e.payload,'$.channel') AS channel
              FROM events e JOIN transfers t ON t.event_id=e.id WHERE actor=? AND request_key=?""",
            (u["username"], str(key)),
        ).fetchone()
        if existing:
            if any(existing[k] != v for k, v in body.model_dump().items()):
                raise HTTPException(409, "This request ID was already used")
            return {"id": existing["id"]}
        dest = c.execute(
            """SELECT account FROM users WHERE username=? AND role='customer' AND active=1
                        AND account<>?""",
            (body.payee, u["account"]),
        ).fetchone()
        if not dest:
            raise HTTPException(422, "Select another active demo customer.")
        now = int(time.time())
        account = u["account"]
        stats = activity(account, past(c, account, now), now)
        # Keep existing beneficiary features stable without using an account ID as an R code.
        event = familiar(
            account,
            amount=body.amount,
            channel=body.channel,
            recipient=f"R{500 + int(dest['account'][1:])}",
            hour=((now + 19800) // 3600) % 24,
            frequency=stats["hour"],
        )
        i = save(c, event, analyze(event, stats), u["username"], str(key), now)
        c.execute("INSERT INTO transfers(event_id,payee) VALUES(?,?)", (i, body.payee))
        log(c, u["username"], "Simulated transfer", i, note=body.channel, ts=now)
        return {"id": i}


@app.get("/api/events")
def events(u=everyone):
    personal = u["role"] == "customer"
    cols = """e.id,e.ts,e.account,e.amount,e.recipient,e.score, json_extract(e.payload,'$.channel') AS channel,
              dest.name AS payee_name"""
    if personal:
        cols += """,CASE WHEN c.status IS NULL OR c.status='Cleared' THEN 'Approved'
          WHEN c.status='Fraud' THEN 'Declined' ELSE 'Pending review' END AS status,
          t.id AS ticket_id,t.outcome AS ticket_outcome"""
    else:
        cols += """, CASE t.kind WHEN 'Escalation' THEN 'Escalated' WHEN 'Appeal' THEN 'Appealed'
            ELSE c.status END AS status,e.band,e.reason,c.source,c.owner,t.id AS ticket_id,t.created AS sent_at"""
    sql = (
        "SELECT "
        + cols
        + """ FROM events e LEFT JOIN cases c ON e.id=c.event_id
            LEFT JOIN transfers p ON e.id=p.event_id LEFT JOIN users dest ON p.payee=dest.username
            LEFT JOIN tickets t ON t.event_id=e.id"""
    )
    params = ()
    if personal:
        sql += " AND t.kind='Appeal' AND e.account=? WHERE e.account=? OR p.payee=?"
        params = (u["account"], u["account"], u["username"])
    else:
        sql += " AND t.outcome IS NULL"
    result = []
    with db() as c:
        for row in c.execute(sql + " ORDER BY e.ts DESC,e.id DESC", params):
            item = dict(row)
            item["channel"] = payment_channel(row["channel"], row["id"])
            item["name"] = profiles[row["account"]]["name"]
            if personal:
                incoming = row["account"] != u["account"]
                item["incoming"] = incoming
                item["counterparty"] = (
                    item["name"] if incoming else row["payee_name"] or row["recipient"]
                )
                if incoming:
                    item.update(
                        account=u["account"], name=u["name"], recipient=u["name"]
                    )
            result.append(item)
    return result


def record(body, key, u):
    # Read the history and persist the score in one serialized transaction.
    with db(True) as c:
        prior = c.execute(
            "SELECT id,payload FROM events WHERE actor=? AND request_key=?",
            (u["username"], str(key)),
        ).fetchone()
        if prior:
            original = json.loads(prior["payload"])
            fields = set(original) - {"frequency"}
            if any(original[k] != getattr(body, k) for k in fields):
                raise HTTPException(409, "This request ID was already used")
            return {"id": prior["id"]}
        now = int(time.time())
        stats = activity(body.account, past(c, body.account, now), now)
        event = body.model_copy(update={"frequency": stats["hour"]})
        return {
            "id": save(c, event, analyze(event, stats), u["username"], str(key), now)
        }


@app.post("/api/imports")
def import_events(body: Batch, u=analyst):
    return ingest(body, u["username"])


@app.post("/api/events")
def create(body: TransactionInput, key: UUID = request_key, u=analyst):
    return record(Event(**body.model_dump()), key, u)


def as_of_activity(c, record):
    """Use only earlier IDs and dispositions already recorded at scoring time."""
    ts = record["ts"]
    # Audit ordering prevents a later clearance from rewriting an earlier baseline.
    rows = c.execute(
        """
        SELECT e.account,e.ts,e.amount,e.band,e.recipient,json_extract(e.payload,'$.hour') AS local_hour,
        (SELECT a.action FROM audit a WHERE a.event_id=e.id
        AND a.id < (SELECT MIN(id) FROM audit WHERE event_id=?)
        AND a.action IN ('Case opened','Customer reported transaction','Review','Cleared','Fraud')
        ORDER BY a.id DESC LIMIT 1) AS status
        FROM events e WHERE e.account=? AND e.ts>? AND e.ts<=? AND e.id<?""",
        (record["id"], record["account"], ts - 30 * DAY, ts, record["id"]),
    ).fetchall()
    return activity(record["account"], rows, ts)


def evidence_at_scoring(c, record):
    """Supplement older evidence only when the eligible history reproduces the saved baseline."""
    evidence = json.loads(record["evidence"])
    stats = evidence.get("activity")
    if not stats or "p95" in stats:
        return evidence
    if stats["basis"] == "reference":
        ref = profiles[record["account"]]
        if ref["median"] == stats["median"]:
            stats.update(p95=ref["p95"], samples=ref["samples"])
        return evidence
    rebuilt = as_of_activity(c, record)
    if all(
        stats.get(k) == rebuilt[k]
        for k in ("median", "basis", "trusted", "rate", "daily")
    ):
        stats.update(p95=rebuilt["p95"], samples=rebuilt["samples"])
    return evidence


@app.post("/api/events/{i}/recheck")
def recheck(i: int, u=staff):
    """Replay the stored inputs without modifying scores, cases, or the ledger."""
    with db() as c:
        record = c.execute("SELECT * FROM events WHERE id=?", (i,)).fetchone()
        if not record:
            raise HTTPException(404, "Transaction not found")
        original = json.loads(record["evidence"])
        stats = original.get("activity")
        if not stats or "typical_gap" not in stats:
            stats = as_of_activity(c, record)
    return analyze(Event.model_validate_json(record["payload"]), stats)


@app.get("/api/events/{i}")
def detail(i: int, u=staff):
    with db() as c:
        c.execute("BEGIN")  # Read case, replay and delivery state from one snapshot.
        r = c.execute(
            """SELECT * FROM events e LEFT JOIN cases c ON e.id=c.event_id WHERE e.id=?""",
            (i,),
        ).fetchone()
        if not r:
            raise HTTPException(404, "Transaction not found")
        history = [
            dict(x)
            for x in c.execute(
                "SELECT ts,actor,action,note FROM audit WHERE event_id=? ORDER BY id",
                (i,),
            )
        ]
        tickets = [
            dict(t)
            for t in c.execute(
                "SELECT * FROM tickets WHERE event_id=? ORDER BY id", (i,)
            )
        ]
        pending = next((t for t in tickets if not t["outcome"]), None)
        if u["role"] != "manager":
            for ticket in tickets:
                if ticket["kind"] == "Appeal":
                    ticket.pop("message")
        evidence = evidence_at_scoring(c, r)
        evidence.setdefault("weights", LEGACY_WEIGHTS)
        return dict(
            **(
                {"workflow": workflow.snapshot(c, r, history, pending)}
                if u["role"] in ("analyst", "manager")
                else {}
            ),
            tickets=tickets,
            id=i,
            ts=r["ts"],
            name=profiles[r["account"]]["name"],
            history=history,
            status=("Escalated" if pending["kind"] == "Escalation" else "Appealed")
            if pending
            else r["status"],
            source=r["source"],
            owner=r["owner"],
            payee_name=(
                c.execute(
                    "SELECT name FROM users JOIN transfers ON payee=username WHERE event_id=?",
                    (i,),
                ).fetchone()
                or [None]
            )[0],
            **(
                json.loads(r["payload"])
                | {
                    "channel": payment_channel(
                        json.loads(r["payload"]).get("channel"), i
                    )
                }
            ),
            **evidence,
        )


@app.post("/api/cases/{i}")
def decide(i: int, body: Decision, u=analyst):
    if body.action != "Review" and len(body.note.strip()) < 4:
        raise HTTPException(422, "Give a reason of at least four characters")
    with db(True) as c:
        row = c.execute(
            "SELECT k.*, e.score FROM cases k JOIN events e ON e.id=k.event_id WHERE event_id=?",
            (i,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Case not found")
        if c.execute(
            "SELECT 1 FROM tickets WHERE event_id=? AND outcome IS NULL", (i,)
        ).fetchone():
            raise HTTPException(409, "Use the open ticket to decide this payment.")
        if not (
            (workflow.claimable(c, row) and body.action == "Review")
            or (
                row["status"] == "Review"
                and row["owner"] == u["username"]
                and body.action != "Review"
            )
        ):
            raise HTTPException(409, "This case has changed. Refresh the queue.")
        if body.action != "Review":
            workflow.ready(c, i)
        if body.action == "Escalate":
            if row["score"] < 90:
                raise HTTPException(
                    403,
                    "Only unresolved Critical cases can be sent to the bank manager.",
                )
            ticket = c.execute(
                """INSERT INTO tickets(event_id,kind,requester,created,message)
                VALUES(?,'Escalation',?,?,?)""",
                (i, u["username"], int(time.time()), body.note.strip()),
            ).lastrowid
            log(c, u["username"], "Escalated to bank manager", i, body.note.strip())
            care.sync(c, i, "Escalate", u["username"])
            return {"ticket_id": ticket}
        if body.action in ("Fraud", "Cleared"):
            notify(c, i, "Fraud" if body.action == "Fraud" else "Approved")
        c.execute(
            "UPDATE cases SET status=?,owner=? WHERE event_id=?",
            (body.action, u["username"], i),
        )
        log(c, u["username"], body.action, i, body.note.strip())
        care.sync(c, i, body.action, u["username"])
    return {"ok": True}


def notify(c, event_id, kind):
    c.execute(
        "INSERT INTO notices(event_id,kind,created) VALUES(?,?,?)",
        (event_id, kind, int(time.time())),
    )


@app.get("/api/notifications")
def notifications(u=customer):
    with db() as c:
        return [
            dict(row)
            for row in c.execute(
                """
            SELECT n.id,n.event_id,n.kind,n.created,n.read_at
            FROM notices n JOIN events e ON e.id=n.event_id
            WHERE e.account=? ORDER BY n.created DESC,n.id DESC""",
                (u["account"],),
            )
        ]


@app.post("/api/notifications/{i}/read")
def mark_read(i: int, u=customer):
    with db(True) as c:
        if not c.execute(
            """UPDATE notices SET read_at=coalesce(read_at,?)
            WHERE id=? AND event_id IN (SELECT id FROM events WHERE account=?)""",
            (int(time.time()), i, u["account"]),
        ).rowcount:
            raise HTTPException(404, "Notification not found")
    return {"ok": True}


@app.post("/api/events/{i}/appeal")
def appeal(i: int, body: Appeal, tasks: BackgroundTasks, u=customer):
    if not body.authorized:
        raise HTTPException(422, "Confirm that you authorized this payment.")
    with db(True) as c:
        row = c.execute(
            """SELECT c.status FROM events e LEFT JOIN cases c ON e.id=c.event_id
            WHERE e.id=? AND e.account=?""",
            (i, u["account"]),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Payment not found")
        if (
            row["status"] != "Fraud"
            or c.execute(
                """SELECT 1 FROM tickets
              WHERE event_id=? AND (kind='Appeal' OR outcome IS NULL)""",
                (i,),
            ).fetchone()
        ):
            raise HTTPException(409, "This payment is not eligible for another appeal.")
        ticket = c.execute(
            """INSERT INTO tickets(event_id,kind,requester,created,message)
            VALUES(?,'Appeal',?,?,?)""",
            (i, u["username"], int(time.time()), ""),
        ).lastrowid
        c.execute(
            "UPDATE notices SET read_at=coalesce(read_at,?) WHERE event_id=? AND kind='Fraud'",
            (int(time.time()), i),
        )
        log(
            c,
            u["username"],
            "Customer confirmed payment and requested review",
            i,
            f"Ticket {ticket}",
        )
        care.link_appeal(c, ticket)
        workflow.enqueue(c, tasks, i, f"TKT-{ticket:05}")
        return {"ticket_id": ticket}


@app.post("/api/tickets/{ticket_id}/resolve")
def resolve(ticket_id: int, body: Resolution, u=reviewers):
    reason = body.reason.strip()
    if len(reason) < 4:
        raise HTTPException(
            422, "Record a decision reason of at least four characters."
        )
    with db(True) as c:
        row = c.execute(
            """SELECT t.*,c.status,e.score FROM tickets t
            JOIN cases c ON c.event_id=t.event_id JOIN events e ON e.id=t.event_id WHERE t.id=?""",
            (ticket_id,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Ticket not found")
        workflow.enforce(row["score"], u, True)
        workflow.ready(c, row["event_id"])
        is_appeal = row["kind"] == "Appeal"
        if row["outcome"] or row["status"] != ("Fraud" if is_appeal else "Review"):
            raise HTTPException(409, "This ticket is closed. Refresh the queue.")
        event_id = row["event_id"]
        c.execute(
            "UPDATE tickets SET outcome=?,reviewer=?,decided=?,reason=? WHERE id=?",
            (body.outcome, u["username"], int(time.time()), reason, ticket_id),
        )
        c.execute(
            "UPDATE cases SET status=?,owner=? WHERE event_id=?",
            (body.outcome, u["username"], event_id),
        )
        # Keep historical status reconstruction compatible with the original audit vocabulary.
        log(c, u["username"], body.outcome, event_id, reason)
        care.sync(c, event_id, body.outcome, u["username"])
        if body.outcome == "Cleared":
            notify(c, event_id, "Approved")
        else:
            notify(c, event_id, "Upheld" if is_appeal else "Fraud")
    return {"ok": True}


@app.get("/api/reviews/completed")
def completed(u=manager):
    # Each decision is retained, including declines followed by an appeal.
    with db() as c:
        return [
            dict(x) | {"name": profiles[x["account"]]["name"]}
            for x in c.execute("""
        SELECT e.id,e.account,e.amount,e.score,t.id AS ticket_id,t.id AS decision_id,
               t.reviewer,t.decided AS sent_at,t.outcome AS status,t.kind
        FROM tickets t JOIN users u ON u.username=t.reviewer JOIN events e ON e.id=t.event_id
        WHERE u.role='manager' AND t.outcome IS NOT NULL ORDER BY t.decided DESC,t.id DESC""")
        ]


@app.post("/api/events/{i}/workflow/retry")
def retry_checks(i: int, tasks: BackgroundTasks, u=reviewers):
    with db(True) as c:
        run = workflow.latest(c, i)
        if not run or run["state"] != "Failed":
            raise HTTPException(409, "Only a failed ticket run can be retried.")
        row = c.execute(
            "SELECT score,EXISTS(SELECT 1 FROM tickets WHERE event_id=? AND outcome IS NULL) FROM events WHERE id=?",
            (i, i),
        ).fetchone()
        workflow.enforce(row[0], u, row[1])
        c.execute("UPDATE review_runs SET state='Failed' WHERE id=?", (run["id"],))
        workflow.enqueue(c, tasks, i, run["ref"])
        log(c, u["username"], "Ticket checks retried", i, run["ref"])
    return {"ok": True}


@app.get("/api/profiles")
def get_profiles(u=staff):
    now = int(time.time())
    with db() as c:
        result = {}
        for a, p in profiles.items():
            rows = past(c, a, now)
            stats = activity(a, rows, now)
            for field in ("hour", "day", "five"):
                stats[field] -= 1
            result[a] = {
                **p,
                **stats,
                "flagged": sum(x["band"] in ("High", "Critical") for x in rows),
            }
        return result


@app.get("/api/burst/example")
def worked_example(u=staff):
    return example_assessment()


@app.post("/api/burst")
def simulate(body: Sequence, u=staff):
    if body.account not in profiles:
        raise HTTPException(422, "Unknown account")
    return burst(body.account, body.amounts)


@app.get("/api/research")
def research(u=manager):
    with db() as c:
        rows = c.execute(
            "SELECT * FROM evaluations ORDER BY created DESC LIMIT 10"
        ).fetchall()
        rows = [
            r for r in rows if json.loads(r["result"]).get("policy_version") == VERSION
        ]
        return {
            "current": json.loads(rows[0]["result"]) if rows else None,
            "history": [
                {
                    "created": r["created"],
                    "recall": json.loads(r["result"])["candidate"]["recall"],
                }
                for r in rows
            ],
        }


@app.get("/api/evaluation")
def evaluation(u=manager):
    return assessment()


@app.get("/api/users")
def users(u=admin):
    with db() as c:
        return [
            dict(r) for r in c.execute("SELECT username,role,name,active FROM users")
        ]


@app.post("/api/users/{name}")
def access(name: str, change: Change, u=admin):
    if name == u["username"]:
        raise HTTPException(403, "Cannot change your own access")
    with db(True) as c:
        if not c.execute(
            "UPDATE users SET active=? WHERE username=?", (change.active, name)
        ).rowcount:
            raise HTTPException(404, "User not found")
        c.execute("DELETE FROM sessions WHERE username=?", (name,))
        log(
            c,
            u["username"],
            "Access enabled" if change.active else "Access disabled",
            note=name,
        )
    return {"ok": True}


@app.get("/api/audit")
def audit(u=admin):
    with db() as c:
        return [dict(x) for x in c.execute("SELECT * FROM audit ORDER BY id DESC")]


investigation.install(app, staff)
care.install(app, customer, staff, everyone, digest)


@app.get("/login/{portal}", include_in_schema=False)
def login_page(portal: str):
    if portal not in PORTALS:
        raise HTTPException(404, "Unknown portal")
    return FileResponse(ROOT / "web/dist/index.html")


if (ROOT / "web/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="web")
