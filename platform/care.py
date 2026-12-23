"""Account-scoped service requests. Customer messages never become staff instructions."""

import hashlib
import re
import secrets
import time
from datetime import date
from typing import Literal

from fastapi import BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

import workflow
from documents import statement
from storage import DEMO_PW, db, demo, log, password_hash


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Report(Payload):
    category: Literal["Suspicious payment", "Unauthorised transfer"]
    message: str = Field(min_length=4, max_length=400)


class DeviceAction(Payload):
    action: Literal["Recognise", "Revoke", "Report", "Sign out others", "Remove"]
    password: str = Field(min_length=1, max_length=128)
    device: int
    description: str = Field(default="", max_length=300)


class Preferences(Payload):
    preferred: str = Field(max_length=32)
    compact: bool


class ChangePassword(Payload):
    password: str = Field(min_length=1, max_length=128)
    replacement: str = Field(min_length=16, max_length=128)


class Progress(Payload):
    state: Literal[
        "Under Review",
        "Investigating",
        "Awaiting Information",
        "Escalated",
        "Resolved",
        "Closed",
        "Reply",
    ]
    message: str = Field(min_length=4, max_length=400)
    revision: int
    evidence: str = Field(default="", max_length=8192)
    filename: str = Field(default="", max_length=64)


class Generic(Payload):
    message: str = Field(min_length=4, max_length=400)


def validate_message(msg):
    if len(msg.strip()) < 4 or any(ord(x) < 32 and x not in "\n\r\t" for x in msg):
        raise HTTPException(422, "Enter a description of at least four characters.")
    return msg.strip()


def tell(c, user, message, ref=None):
    c.execute(
        "INSERT INTO alerts(username,ts,message,ref) VALUES(?,?,?,?)",
        (user, int(time.time()), message, ref),
    )


def register(c, req, res, row, token, now):
    if row["role"] != "customer":
        return
    name = row["username"]
    cookie = req.cookies.get("sentinel_device", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie):
        cookie = secrets.token_urlsafe(32)
    fp = hashlib.sha256(cookie.encode()).hexdigest()
    ua = req.headers.get("user-agent", "")[:600]
    browser = next(
        (
            name
            for key, name in [
                ("Edg/", "Edge"),
                ("Firefox/", "Firefox"),
                ("Chrome/", "Chrome"),
                ("Safari/", "Safari"),
            ]
            if key in ua
        ),
        "Unknown browser",
    )
    system = next(
        (
            name
            for key, name in [
                ("Android", "Android"),
                ("iPhone", "iOS"),
                ("iPad", "iPadOS"),
                ("Windows", "Windows"),
                ("Mac OS", "macOS"),
                ("Linux", "Linux"),
            ]
            if key in ua
        ),
        "Unknown OS",
    )
    item = c.execute(
        "SELECT id,trust FROM devices WHERE username=? AND fingerprint=?", (name, fp)
    ).fetchone()
    if not item or item["trust"] in ("Reported", "Removed"):
        if item:
            cookie = secrets.token_urlsafe(32)
            fp = hashlib.sha256(cookie.encode()).hexdigest()
        device = c.execute(
            "INSERT INTO devices(username,fingerprint,browser,os,registered,seen) VALUES(?,?,?,?,?,?)",
            (name, fp, browser, system, now, now),
        ).lastrowid
        tell(c, name, "New browser sign-in. Review your devices.")
    else:
        device = item["id"]
        c.execute(
            "UPDATE devices SET seen=?,browser=?,os=? WHERE id=?",
            (now, browser, system, device),
        )
    res.set_cookie(
        "sentinel_device",
        cookie,
        max_age=90 * 86400,
        samesite="strict",
        httponly=True,
        secure=not demo(),
    )
    c.execute(
        "INSERT INTO logins(device,session,created) VALUES(?,?,?)",
        (device, hashlib.sha256(token.encode()).hexdigest(), now),
    )


def update(
    c, ref, state, actor, message, evidence=None, outcome=None, at=None, notify=True
):
    now = at or int(time.time())
    item = c.execute(
        """UPDATE concerns SET state=?,updated=?,revision=revision+1,outcome=coalesce(?,outcome)
        WHERE ref=? RETURNING *""",
        (state, now, outcome, ref),
    ).fetchone()
    c.execute(
        "INSERT INTO updates(ref,ts,actor,state,message,evidence) VALUES(?,?,?,?,?,?)",
        (ref, now, actor, state, message, evidence),
    )
    if notify:
        tell(c, item["username"], f"{ref} · {state}", ref)
        log(c, actor, "Customer ticket updated", item["event"], f"{ref} · {state}")
        # One correlated change per open case when device evidence appears or is resolved.
        if item["device"] and state in ("Submitted", "Resolved"):
            for case in c.execute(
                """SELECT e.id FROM events e JOIN cases k ON k.event_id=e.id JOIN users u ON e.account=u.account
                    WHERE u.username=? AND k.status IN ('Open','Review')""",
                (item["username"],),
            ).fetchall():
                log(c, actor, "Device evidence updated", case["id"])


def create(
    c,
    user,
    category,
    message,
    actor,
    event=None,
    device=None,
    ref=None,
    at=None,
    notify=True,
):
    ref = ref or "SR-" + secrets.token_hex(5).upper()
    ts = at or int(time.time())
    if not c.execute(
        """INSERT OR IGNORE INTO concerns(ref,username,category,event,device,submitted,updated,state,detail)
        VALUES(?,?,?,?,?,?,?,'Submitted',?)""",
        (ref, user, category, event, device, ts, ts, message),
    ).rowcount:
        raise HTTPException(409, "A ticket already exists. Check My Tickets.")
    update(
        c, ref, "Submitted", actor, "We received your submission.", at=ts, notify=notify
    )
    return ref


def link_appeal(c, ticket, backfill=False):
    row = c.execute("SELECT * FROM tickets WHERE id=?", (ticket,)).fetchone()
    critical = (
        c.execute("SELECT score FROM events WHERE id=?", (row["event_id"],)).fetchone()[
            0
        ]
        >= 90
    )
    ref = create(
        c,
        row["requester"],
        "Appeal",
        row["message"] or "I authorised this payment.",
        row["requester"],
        event=row["event_id"],
        ref=f"TKT-{ticket:05}",
        at=row["created"],
        notify=not backfill,
    )
    update(
        c,
        ref,
        "Escalated" if critical else "Under Review",
        "System",
        "Sent to the bank manager."
        if critical
        else "Sent to the employee review queue.",
        at=row["created"],
        notify=not backfill,
    )
    if row["outcome"]:
        sync(
            c,
            row["event_id"],
            row["outcome"],
            row["reviewer"],
            row["decided"],
            not backfill,
        )


def sync(c, i, state, actor, at=None, notify=True):
    messages = {
        "Review": ("Under Review", "An employee has started a review.", None),
        "Escalate": ("Escalated", "Sent to the bank manager.", None),
        "Cleared": (
            "Resolved",
            "The bank has reviewed the transfer and approved it.",
            "Approved",
        ),
        "Fraud": (
            "Resolved",
            "The bank confirmed the fraud concern. The payment remains declined.",
            "Declined",
        ),
    }
    label, desc, outcome = messages[state]
    for row in c.execute(
        "SELECT ref FROM concerns WHERE event=? AND state NOT IN ('Resolved','Closed')",
        (i,),
    ).fetchall():
        update(c, row["ref"], label, actor, desc, outcome=outcome, at=at, notify=notify)


def bootstrap(c):
    for t in c.execute(
        "SELECT id FROM tickets WHERE kind='Appeal' AND NOT EXISTS (SELECT 1 FROM concerns WHERE concerns.event=tickets.event_id AND category='Appeal')"
    ).fetchall():
        link_appeal(c, t["id"], True)


def check_password(c, name, pw):
    row = c.execute("SELECT password FROM users WHERE username=?", (name,)).fetchone()[
        0
    ]
    if not secrets.compare_digest(row, password_hash(pw, row.split(".")[0])):
        raise HTTPException(403, "Verification failed.")


def install(app, customer, staff, everyone, digest):
    @app.get("/api/hub")
    def hub(req: Request, u=customer):
        with db() as c:
            name = u["username"]
            now = int(time.time())
            devices = [
                dict(r)
                for r in c.execute(
                    """SELECT d.id,d.browser,d.os,d.registered,d.seen,d.trust,
            count(s.digest) AS active, max(CASE WHEN s.digest=? THEN 1 ELSE 0 END) AS current
            FROM devices d LEFT JOIN logins l ON l.device=d.id LEFT JOIN sessions s ON l.session=s.digest AND s.expires>?
            WHERE d.username=? AND d.trust!='Removed' GROUP BY d.id ORDER BY current DESC,d.seen DESC""",
                    (digest(req), now, name),
                )
            ]
            for d in devices:
                if d["current"] and d["seen"] < now - 60:
                    c.execute("UPDATE devices SET seen=? WHERE id=?", (now, d["id"]))
                    d["seen"] = now
            recent = [
                dict(r)
                for r in c.execute(
                    "SELECT l.created,d.id,d.browser,d.os FROM logins l JOIN devices d ON l.device=d.id WHERE d.username=? ORDER BY l.id DESC LIMIT 12",
                    (name,),
                )
            ]
            prefs = c.execute(
                "SELECT preferred,compact FROM preferences WHERE username=?", (name,)
            ).fetchone()
            alerts = [
                dict(r)
                for r in c.execute(
                    "SELECT id,ts,message,ref,opened FROM alerts WHERE username=? ORDER BY id DESC LIMIT 60",
                    (name,),
                )
            ]
            return {
                "devices": devices,
                "logins": recent,
                "alerts": alerts,
                "preferences": dict(prefs)
                if prefs
                else {"preferred": "", "compact": 0},
                "demo": demo(),
            }

    @app.post("/api/alerts/read")
    def read_alerts(u=customer):
        with db(True) as c:
            c.execute(
                "UPDATE alerts SET opened=? WHERE username=? AND opened IS NULL",
                (int(time.time()), u["username"]),
            )
        return {"ok": True}

    @app.post("/api/preferences")
    def save_preferences(body: Preferences, u=customer):
        if not re.fullmatch(r"[\w .'-]*", body.preferred):
            raise HTTPException(422, "Enter a valid preferred name.")
        with db(True) as c:
            c.execute(
                "INSERT OR REPLACE INTO preferences VALUES(?,?,?)",
                (u["username"], body.preferred.strip(), body.compact),
            )
            tell(c, u["username"], "Your profile preferences changed.")
            log(c, u["username"], "Preferences updated")
        return {"ok": True}

    @app.post("/api/password")
    def change_password(body: ChangePassword, req: Request, u=customer):
        if demo():
            raise HTTPException(
                403, "Password changes are disabled on shared demo accounts."
            )
        if (
            body.password == body.replacement
            or body.replacement in DEMO_PW.values()
            or len(body.replacement.strip()) < 16
        ):
            raise HTTPException(422, "Use a new password of at least 16 characters.")
        with db(True) as c:
            name = u["username"]
            check_password(c, name, body.password)
            c.execute(
                "UPDATE users SET password=? WHERE username=?",
                (password_hash(body.replacement), name),
            )
            c.execute(
                "DELETE FROM sessions WHERE username=? AND digest<>?",
                (name, digest(req)),
            )
            tell(c, name, "Password changed. Other sessions signed out.")
            log(c, name, "Changed password")
        return {"ok": True}

    @app.post("/api/device")
    def device(body: DeviceAction, req: Request, u=customer):
        name = u["username"]
        with db(True) as c:
            row = c.execute(
                "SELECT * FROM devices WHERE username=? AND id=? AND trust!='Removed'",
                (name, body.device),
            ).fetchone()
            if not row:
                raise HTTPException(404, "Device unavailable.")
            check_password(c, name, body.password)
            ref = None
            action = body.action
            current = c.execute(
                "SELECT 1 FROM logins WHERE device=? AND session=?",
                (body.device, digest(req)),
            ).fetchone()
            if action == "Sign out others":
                if not current:
                    raise HTTPException(409, "Use the current device.")
                c.execute(
                    "DELETE FROM sessions WHERE username=? AND digest<>?",
                    (name, digest(req)),
                )
            elif action == "Recognise":
                if not current or row["trust"] != "Unverified":
                    raise HTTPException(
                        409, "Recognise a new browser only from that browser."
                    )
                c.execute(
                    "UPDATE devices SET trust='Recognised' WHERE id=?", (row["id"],)
                )
            else:
                if current and action != "Report":
                    raise HTTPException(409, "Use Sign out on the current device.")
                if action == "Report":
                    ref = create(
                        c,
                        name,
                        "Unfamiliar device",
                        body.description.strip() or "I do not recognise this browser.",
                        name,
                        device=row["id"],
                    )
                    c.execute(
                        "UPDATE devices SET trust='Reported' WHERE id=?", (row["id"],)
                    )
                if action == "Remove":
                    c.execute(
                        "UPDATE devices SET trust='Removed' WHERE id=?", (row["id"],)
                    )
                c.execute(
                    "DELETE FROM sessions WHERE digest IN (SELECT session FROM logins WHERE device=?)",
                    (row["id"],),
                )
            tell(c, name, "Browser security updated · " + action)
            log(
                c, name, "Browser security", note=f"{action} · registration {row['id']}"
            )
        return {
            "ok": True,
            "signed_out": bool(current and action == "Report"),
            "ticket": ref,
        }

    @app.get("/api/concerns")
    def concerns(u=everyone):
        customer_view = u["role"] == "customer"
        with db() as c:
            items = [
                dict(row)
                for row in c.execute(
                    "SELECT ref,category,event,device,submitted,updated,state,outcome,revision,"
                    "(SELECT score FROM events WHERE id=concerns.event) AS score FROM concerns "
                    + (
                        "WHERE username=? "
                        if customer_view
                        else ""
                        if u["role"] in ("manager", "analyst")
                        else "WHERE category <> 'Appeal' "
                    )
                    + "ORDER BY updated DESC,ref",
                    (u["username"],) if customer_view else (),
                )
            ]
            return items

    def get(c, ref, u):
        item = c.execute("SELECT * FROM concerns WHERE ref=?", (ref,)).fetchone()
        if not item or (u["role"] == "customer" and item["username"] != u["username"]):
            raise HTTPException(404, "Ticket unavailable.")
        if item["category"] == "Appeal" and u["role"] not in (
            "customer",
            "manager",
            "analyst",
        ):
            raise HTTPException(403, "Manager review only.")
        return item

    @app.get("/api/concerns/{ref}")
    def detail(ref: str, u=everyone):
        with db() as c:
            item = dict(get(c, ref, u))
            item.pop("username")
            item["timeline"] = [
                dict(r)
                for r in c.execute(
                    "SELECT state,ts,message,evidence FROM updates WHERE ref=? ORDER BY id",
                    (ref,),
                )
            ]
            if item["category"] == "Appeal" and u["role"] == "analyst":
                item["detail"] = (
                    "Customer confirmed authorisation and requested a review."
                )
                if any(x["state"] == "Escalated" for x in item["timeline"]):
                    for x in item["timeline"]:
                        x["evidence"] = None
                        if x["state"] == "Investigating":
                            x["message"] = "Ticket updated."
            if item["device"]:
                item["registration"] = dict(
                    c.execute(
                        "SELECT browser,os,registered,trust FROM devices WHERE id=?",
                        (item["device"],),
                    ).fetchone()
                )
            if u["role"] != "customer":
                item["specialist"] = any(
                    x["state"] == "Escalated" for x in item["timeline"]
                )
                item["canResolve"] = not item["event"]
                if item["event"]:
                    cs = c.execute(
                        "SELECT k.*,e.score FROM cases k JOIN events e ON e.id=k.event_id WHERE event_id=?",
                        (item["event"],),
                    ).fetchone()
                    pending = c.execute(
                        "SELECT 1 FROM tickets WHERE event_id=? AND outcome IS NULL",
                        (item["event"],),
                    ).fetchone()
                    item["canResolve"] = not pending and cs["status"] in (
                        "Fraud",
                        "Cleared",
                    )
                    assigned = workflow.reviewer(
                        cs["score"],
                        pending
                        or (
                            cs["status"] in ("Cleared", "Fraud") and item["specialist"]
                        ),
                    )
                    item["editable"] = u["role"] == assigned and bool(
                        pending
                        or item["canResolve"]
                        or (cs["owner"] == u["username"] and cs["status"] == "Review")
                    )
                    if u["role"] != "admin":
                        item["reviewer"] = assigned
            return item

    @app.post("/api/security-report")
    def security(body: Generic, u=customer):
        with db(True) as c:
            if c.execute(
                "SELECT 1 FROM concerns WHERE username=? AND category='Account security' AND detail=? AND state NOT IN ('Resolved','Closed')",
                (u["username"], validate_message(body.message)),
            ).fetchone():
                raise HTTPException(409, "Already submitted. Check My Tickets.")
            return {
                "ref": create(
                    c,
                    u["username"],
                    "Account security",
                    validate_message(body.message),
                    u["username"],
                )
            }

    @app.post("/api/events/{i}/report")
    def report(i: int, body: Report, tasks: BackgroundTasks, u=customer):
        with db(True) as c:
            row = c.execute(
                "SELECT cs.status FROM events e LEFT JOIN cases cs ON e.id=cs.event_id WHERE e.id=? AND account=?",
                (i, u["account"]),
            ).fetchone()
            if not row:
                raise HTTPException(404, "Payment unavailable.")
            if row["status"] == "Fraud":
                raise HTTPException(409, "This payment has already been declined.")
            if c.execute(
                "SELECT 1 FROM concerns WHERE event=? AND category!='Appeal'", (i,)
            ).fetchone():
                raise HTTPException(409, "Check your existing ticket.")
            ref = create(
                c,
                u["username"],
                body.category,
                validate_message(body.message),
                u["username"],
                event=i,
            )
            if not row["status"]:
                c.execute(
                    "INSERT INTO cases VALUES(?,'Open','Customer report',NULL)", (i,)
                )
                log(c, u["username"], "Customer reported transaction", i)
            elif row["status"] == "Cleared":
                update(
                    c,
                    ref,
                    "Under Review",
                    "System",
                    "An employee will review your report on the previously cleared payment.",
                )
            elif row["status"] == "Review":
                pending = c.execute(
                    "SELECT 1 FROM tickets WHERE event_id=? AND outcome IS NULL", (i,)
                ).fetchone()
                sync(c, i, "Escalate" if pending else "Review", "System")
            workflow.enqueue(c, tasks, i, ref)
            return {"ref": ref}

    @app.post("/api/concerns/{ref}")
    def progress(ref: str, body: Progress, u=everyone):
        with db(True) as c:
            item = get(c, ref, u)
            if item["revision"] != body.revision:
                raise HTTPException(409, "This ticket changed. Reopen it to continue.")
            old = item["state"]
            name = u["username"]
            state = body.state
            reply = u["role"] == "customer"
            if reply:
                if old != "Awaiting Information" or state != "Reply":
                    raise HTTPException(403, "Information has not been requested.")
                state = "Investigating"
            else:
                if u["role"] == "admin":
                    raise HTTPException(403, "Read only.")
                if item["event"]:
                    case = c.execute(
                        "SELECT k.*,e.score FROM cases k JOIN events e ON e.id=k.event_id WHERE event_id=?",
                        (item["event"],),
                    ).fetchone()
                    pending = c.execute(
                        "SELECT 1 FROM tickets WHERE event_id=? AND outcome IS NULL",
                        (item["event"],),
                    ).fetchone()
                    if (
                        case["status"] not in ("Cleared", "Fraud")
                        and not pending
                        and (case["owner"] != name or case["status"] != "Review")
                    ):
                        raise HTTPException(409, "Start review from Cases first.")
                    specialist = c.execute(
                        "SELECT 1 FROM updates WHERE ref=? AND state='Escalated'",
                        (ref,),
                    ).fetchone()
                    workflow.enforce(
                        case["score"],
                        u,
                        pending
                        or (case["status"] in ("Cleared", "Fraud") and specialist),
                    )
                    if state == "Escalated":
                        raise HTTPException(
                            409,
                            "Use the case handoff for unresolved Critical payments.",
                        )
                    if state in ("Escalated", "Resolved") and (
                        pending or case["status"] in ("Open", "Review")
                    ):
                        raise HTTPException(409, "Use the case decision controls.")
                if (
                    not item["event"]
                    and u["role"] != "manager"
                    and c.execute(
                        "SELECT 1 FROM updates WHERE ref=? AND state='Escalated'",
                        (ref,),
                    ).fetchone()
                ):
                    raise HTTPException(403, "Manager only.")
                if (
                    old == "Closed"
                    or state == "Reply"
                    or (state == "Closed") != (old == "Resolved")
                ):
                    raise HTTPException(409, "Choose a valid transition.")
            if (body.evidence or body.filename) and (
                not reply
                or not re.fullmatch(r"[\w -]+\.txt", body.filename, re.IGNORECASE)
                or not body.evidence.strip()
                or len(body.evidence.encode()) > 8192
                or any(ord(x) < 32 and x not in "\t\n\r" for x in body.evidence)
            ):
                raise HTTPException(422, "Only plain text .txt up to 8 KB is accepted.")
            update(
                c,
                ref,
                state,
                name,
                validate_message(body.message),
                body.evidence or None,
                "Reviewed" if state == "Resolved" else None,
            )
        return {"ok": True}

    @app.get("/api/statements")
    def export(start: date, end: date, u=customer):
        with db() as c:
            now = int(time.time())
            ref = "ST-" + secrets.token_hex(6).upper()
            result = statement(c, u, start, end, now, ref)
            log(c, u["username"], "Statement generated", note=ref)
            return result
