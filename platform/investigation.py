"""Immutable review snapshots, written inside the case transaction. No external tools."""

import json
import time
from datetime import datetime

from fastapi import HTTPException

from documents import IST, Document, money
from storage import db, payment_channel

VERSION = "investigation-2.7 / decision-2.7"


def comparisons(c, e, signals):
    """At report time only. Never insert these results into prediction features."""
    rows = c.execute(
        """SELECT p.id,p.amount,p.band,p.recipient,p.reason,p.evidence,k.status
      FROM events p JOIN cases k ON k.event_id=p.id
      WHERE p.account=? AND p.id<? AND p.ts<=? AND k.status IN ('Fraud','Cleared')
      AND EXISTS(SELECT 1 FROM audit WHERE event_id=p.id AND action=k.status)
      ORDER BY p.ts DESC,p.id DESC LIMIT 40""",
        (e["account"], e["id"], e["ts"]),
    )
    matches = []
    for r in rows:
        checks = {
            "recipient": r["recipient"] == e["recipient"],
            "risk band": r["band"] == e["band"],
            "trigger": r["reason"] == e["reason"],
            "amount within 25%": abs(r["amount"] / e["amount"] - 1) <= 0.25,
            "changed attributes": set(json.loads(r["evidence"]).get("novel", []))
            == signals,
        }
        same = [k for k, v in checks.items() if v]
        if len(same) < 2:
            continue
        different = [k for k, v in checks.items() if not v]
        matches.append(
            {
                "source": f"CASE-{r['id']:05}",
                "outcome": r["status"],
                "matches": len(same),
                "same": same,
                "different": different,
            }
        )
    return sorted(matches, key=lambda x: -x["matches"])[:3]


def plans(
    urgent,
    signals,
    amount,
    reported,
    logins,
    conflict,
    pending,
    closed,
    limited,
    reason,
    manager_review=False,
):
    tasks = []
    confidence = "Limited" if limited or conflict else "Moderate"

    def add(action, ids, why, verify, impact, outcome, rule, priority="Standard"):
        tasks.append(
            {
                "action": action,
                "priority": priority,
                "evidence": ids,
                "rationale": why,
                "verification": verify,
                "impact": impact,
                "expected": outcome,
                "policy": rule,
                "confidence": confidence,
                "limitations": "Evidence supports triage only. Confirm identity via the bank's secure channel. Never ask for passwords, PINs or codes in messages.",
                "approval": "Bank manager" if manager_review else "Assigned employee",
            }
        )

    if closed:
        add(
            "Check closure and customer communication",
            ["E6", "E9"],
            "A human disposition is recorded.",
            "Review the decision log and any open reports.",
            "No new payment action",
            "Document the outcome or refer a dispute.",
            "Case closure",
        )
        return tasks
    if urgent or pending:
        add(
            "Prioritise specialist review",
            ["E4", "E6", "E9"],
            reason,
            "Enhanced identity verification with an authorised investigator.",
            "Possible review delay",
            "Confirm whether the existing hold is justified.",
            "Human escalation",
            "Urgent" if urgent else "High",
        )
    if "device" in signals or logins:
        add(
            "Review device and sessions",
            ["E1", "E7"],
            "Device changed or a device concern was reported.",
            "Confirm the browser in a verified session and require step-up authentication.",
            "Additional sign-in check",
            "Establish whether access was recognised.",
            "Session protection",
            "High",
        )
    if amount or "country" in signals or reported:
        add(
            "Confirm the transfer",
            ["E1", "E2", "E6"],
            "Verify "
            + ", ".join(
                [
                    x
                    for x, v in [
                        ("amount", amount),
                        ("country change", "country" in signals),
                        ("customer submission", reported),
                    ]
                    if v
                ]
            )
            + ".",
            "Confirm the recipient and amount through a secure bank channel.",
            "Customer confirmation",
            "Distinguish authorised travel or spending from misuse.",
            "Payment verification",
            "High",
        )
    if conflict or limited or not tasks:
        add(
            "Collect independent evidence",
            ["E2", "E8", "E9"],
            "Conflicting evidence"
            if conflict
            else "Incomplete verification"
            if limited
            else "Check activity against trusted records.",
            "Compare confirmed earlier payments and transfer intent.",
            "Manual review only",
            "Document a reason before approving or declining.",
            "Human review",
        )
    return tasks


def build(c, i, audit_id, now):
    e = c.execute(
        "SELECT e.*,k.status FROM events e JOIN cases k ON k.event_id=e.id WHERE e.id=?",
        (i,),
    ).fetchone()
    data = json.loads(e["evidence"])
    payload = json.loads(e["payload"])
    novel = set(data.get("novel", []))
    historical = comparisons(c, e, novel)
    audit = [
        r[0]
        for r in c.execute(
            "SELECT id FROM audit WHERE event_id=? AND id<=? ORDER BY id", (i, audit_id)
        )
    ]
    pending = c.execute(
        "SELECT kind FROM tickets WHERE event_id=? AND outcome IS NULL", (i,)
    ).fetchone()
    state = pending[0] if pending else e["status"]
    tickets = c.execute(
        "SELECT ref,category,state,revision FROM concerns WHERE event=? ORDER BY submitted",
        (i,),
    ).fetchall()
    requests = [
        f"{r['ref']} {r['category']} ({r['state']}, revision {r['revision']})"
        for r in tickets
    ]
    security = c.execute(
        """SELECT count(DISTINCT d.id) FROM devices d JOIN users u ON u.username=d.username
    JOIN concerns t ON t.device=d.id WHERE u.account=? AND t.state NOT IN ('Closed','Resolved')""",
        (e["account"],),
    ).fetchone()[0]
    signins = c.execute(
        """SELECT count(*) FROM logins l JOIN devices d ON d.id=l.device
            JOIN users u ON u.username=d.username WHERE u.account=? AND l.created BETWEEN ? AND ?""",
        (e["account"], e["ts"] - 1800, e["ts"]),
    ).fetchone()[0]
    related = c.execute(
        "SELECT count(*) FROM events WHERE account=? AND recipient=? AND ts BETWEEN ? AND ? AND id<? AND score>=70",
        (e["account"], e["recipient"], e["ts"] - 86400, e["ts"], i),
    ).fetchone()[0]
    evidence = {x["id"]: x["finding"] for x in data["trace"]}
    if not {"E1", "E2", "E3", "E4", "E5"}.issubset(evidence):
        raise ValueError("Missing trace")
    evidence.update(
        E6=" / ".join(requests) or "No customer submission linked.",
        E7=f"{signins} successful portal sign-ins in the preceding 30 minutes. {security} open device concerns at report time. Portal browsers cannot be attributed to payment devices.",
        E8=f"{len(historical)} comparable prior cases. {related} other high-risk transfers to this recipient in the preceding day.",
        E9=f"Case state {state}. Audit #{audit_id}.",
    )
    limited = (data.get("activity") or {}).get("basis") != "personal" or (
        data.get("activity") or {}
    ).get("samples", 0) < 5
    counter = []
    if "recipient" not in novel:
        counter.append("Recipient appears familiar (E1).")
    if "device" not in novel:
        counter.append("Payment device matches reference (E1).")
    if any(h["outcome"] == "Cleared" for h in historical):
        counter.append(
            "Comparable alert previously cleared, possible false positive (E8)."
        )
    if any(t["category"] == "Appeal" for t in tickets):
        counter.append("Customer asserts authorisation (E6). Verify independently.")
    if tickets and e["score"] < 70:
        counter.append("Customer concern despite below-threshold score (E4, E6).")
    high_value = e["amount"] >= 6 * data["median"]
    urgent = (
        e["score"] >= 90
        or (security and "device" in novel)
        or ("device" in novel and high_value and "country" in novel)
    )
    closed = (
        not pending
        and e["status"] in ("Cleared", "Fraud")
        and all(t["state"] in ("Closed", "Resolved") for t in tickets)
    )
    reason = (
        "Recorded human decision. Reopen issues through authorised review."
        if closed
        else " / ".join(
            x
            for x in [
                f"{e['band']} priority, {e['reason']} (E4)",
                "Payment ticket pending (E9)" if pending else "",
                "Open device report and changed device require independent checks (E7)"
                if security and "device" in novel
                else "",
                "Conflicting indicators (E8, E1 or E6)" if counter else "",
                "Limited history" if limited else "",
                "Related high-risk transfers (E8)" if related else "",
            ]
            if x
        )
    )
    tasks = plans(
        urgent,
        novel,
        high_value,
        bool(tickets),
        security,
        bool(counter),
        pending,
        closed,
        limited,
        reason,
        manager_review=bool(pending and e["score"] >= 90),
    )
    if not all(set(t["evidence"]) <= evidence.keys() for t in tasks):
        raise ValueError("Unverified plan")
    history = [
        f"{h['source']} {h['outcome']} · {h['matches']}/5 shared ({', '.join(h['same'])}). Differences: {', '.join(h['different']) or 'none on these dimensions'}."
        for h in historical
    ]
    summary = f"{state} · Initial score in the {e['band'].lower()} band. {e['reason']}. {tasks[0]['action']}. {len(counter)} counter-indicators and {len(history)} historical matches. {tasks[0]['confidence']} recommendation confidence."
    fields = {
        "Investigation": f"INV-{i:05}",
        "Case": f"CASE-{i:05}",
        "Payment": f"TX-{48000 + i} / INR {money(e['amount'])} / {e['recipient']} / {payment_channel(payload.get('channel'), i)} / {datetime.fromtimestamp(e['ts'], IST):%Y-%m-%d %H:%M} IST",
        "Generated": datetime.fromtimestamp(now, IST).strftime("%Y-%m-%d %H:%M:%S IST"),
        "Summary": summary,
        "Initial detection": f"{e['score']}/100 · {e['band']} · {e['reason']}",
        "Risk assessment": data.get("explanation", e["reason"])
        + " Score measures investigation priority. Fraud probability unavailable.",
        "Correlation": f"{'Large transfer and changed device coincide. ' if high_value and 'device' in novel else ''}{evidence['E8']} Sign-ins and reports are context only. Repeated observations do not add points.",
        "Anomalies": ", ".join(sorted(novel)) or "No changed attributes recorded.",
        "Historical comparisons": " ".join(history)
        or "No qualifying resolved comparison available.",
        "Supporting evidence": " ".join(
            x["detail"] for x in data.get("factors", []) if x["points"] > 0
        )
        or evidence["E2"],
        "Counter-evidence": " ".join(counter)
        or "No independent counter-indicator identified.",
        "Missing information": "Verified transfer intent and a browser-to-payment link unavailable in the ledger.",
        "Confidence and limitations": tasks[0]["confidence"]
        + " confidence in the next step. "
        + ("Limited baseline." if limited else "Personal history available.")
        + " Similarity cannot determine the decision.",
        "Escalation rationale": reason,
        "Status": state,
        "Versions": VERSION + " / " + data["version"],
        "Audit records": ", ".join(f"#{n}" for n in audit),
    }
    return {
        "available": True,
        "fields": fields,
        "evidence": evidence,
        "plans": tasks,
        "comparisons": historical,
    }


def capture(c, i, audit_id):
    if not c.execute("SELECT 1 FROM cases WHERE event_id=?", (i,)).fetchone():
        return
    now = int(time.time())
    try:
        report = build(c, i, audit_id, now)
    except Exception:  # noqa: BLE001 - preserve case, expose no exception text
        report = {
            "available": False,
            "fields": {
                "Status": "Analysis unavailable. Review the underlying case manually.",
                "Audit": f"#{audit_id}",
            },
            "plans": [],
            "evidence": {},
        }
    c.execute(
        "INSERT OR IGNORE INTO investigations(event,audit_id,created,report) VALUES(?,?,?,?)",
        (i, audit_id, now, json.dumps(report)),
    )


def bootstrap(c):
    for (
        i,
        a,
    ) in c.execute("""SELECT k.event_id,max(a.id) FROM cases k JOIN audit a ON a.event_id=k.event_id
        WHERE NOT EXISTS(SELECT 1 FROM investigations WHERE event=k.event_id) GROUP BY k.event_id""").fetchall():
        capture(c, i, a)


def install(app, staff):
    @app.get("/api/events/{i}/reports")
    def reports(i: int, u=staff):
        with db() as c:
            return [
                dict(id=r["id"], created=r["created"], **json.loads(r["report"]))
                for r in c.execute(
                    "SELECT * FROM investigations WHERE event=? ORDER BY id DESC", (i,)
                )
            ]

    @app.post("/api/events/{i}/reports/retry")
    def retry(i: int, u=staff):
        from storage import log

        with db(True) as c:
            last = c.execute(
                "SELECT report FROM investigations WHERE event=? ORDER BY id DESC LIMIT 1",
                (i,),
            ).fetchone()
            if not last:
                raise HTTPException(404, "Report unavailable.")
            if not json.loads(last[0])["available"]:
                log(c, u["username"], "Analysis retry", i)
        return {"ok": True}

    @app.get("/api/reports/{report_id}/pdf")
    def export(report_id: int, u=staff):
        from storage import log

        with db() as c:
            r = c.execute(
                "SELECT event,report FROM investigations WHERE id=?", (report_id,)
            ).fetchone()
        if not r:
            raise HTTPException(404, "Report unavailable.")
        data = json.loads(r["report"])
        doc = Document("Investigation report", f"INV-{r['event']:05}-V{report_id}")
        for section in [data["fields"], data["evidence"], *data["plans"]]:
            for k, v in section.items():
                doc.line(k.capitalize() if k.islower() else k, True)
                doc.line(", ".join(v) if isinstance(v, list) else v)
        out = doc.deliver()
        with db(True) as c:
            log(c, u["username"], "Investigation exported", note=doc.ref)
        return out

    @app.get("/api/staff-alerts")
    def alerts(u=staff):
        with db() as c:
            return [
                dict(r)
                for r in c.execute("""SELECT a.id,a.ts,a.action,a.event_id,i.id AS report,
                 json_extract(i.report,'$.available') AS available FROM audit a
                 LEFT JOIN investigations i ON i.audit_id=a.id
                 WHERE a.action IN ('Review','Case opened','Escalated to bank manager','Customer ticket updated',
                 'Customer reported transaction','Cleared','Fraud','Analysis retry','Device evidence updated','Ticket checks done','Ticket checks failed') ORDER BY a.id DESC LIMIT 15""")
            ]
