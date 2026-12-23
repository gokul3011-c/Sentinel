"""Role routing and recorded ticket replays. No run can change the original payment."""

import json
import time

from fastapi import HTTPException

import engine
from storage import db, log


def reviewer(score, pending=False):
    return "manager" if pending and score >= 90 else "analyst"


def enforce(score, user, pending=False):
    if reviewer(score, pending) != user["role"]:
        raise HTTPException(403, "Only the assigned risk tier can decide this payment.")


def claimable(c, row):
    if row["status"] == "Open":
        return True
    # Recover pre-upgrade assignments and disabled staff without stealing a live claim.
    return (
        row["status"] == "Review"
        and not c.execute(
            "SELECT 1 FROM users WHERE username=? AND active=1 AND role=?",
            (row["owner"], reviewer(row["score"])),
        ).fetchone()
    )


def enqueue(c, tasks, event, ref):
    now = time.time()
    run = c.execute(
        "INSERT INTO review_runs(event,ref,started,updated,state) VALUES(?,?,?,?,'Running')",
        (event, ref, now, now),
    ).lastrowid
    tasks.add_task(replay, run, event)


def replay(run, event):
    timings = []
    start = time.perf_counter()

    def checkpoint():
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        timings.append(elapsed)
        if len(timings) < 5:
            with db(True) as c:
                c.execute(
                    "UPDATE review_runs SET stage=?,timings=?,updated=? WHERE id=? AND state='Running'",
                    (len(timings), json.dumps(timings), time.time(), run),
                )

    try:
        with db() as c:
            row = c.execute(
                "SELECT payload,evidence FROM events WHERE id=?", (event,)
            ).fetchone()
        inputs = engine.Event.model_validate_json(row["payload"])
        stats = json.loads(row["evidence"]).get("activity")
        result = engine.ticket_replay(inputs, stats, checkpoint)
        data = json.dumps({"score": result["score"], "trace": result["trace"]})
        status = "Done"
    except Exception:  # noqa: BLE001 - preserve the failed stage for safe retry
        # Never forward exception text or customer payloads to the client.
        data = None
        status = "Failed"
    with db(True) as c:
        changed = c.execute(
            """UPDATE review_runs SET stage=?,timings=?,state=?,result=?,updated=?
                      WHERE id=? AND state='Running'""",
            (
                min(len(timings), 5 if data else 4),
                json.dumps(timings),
                status,
                data,
                time.time(),
                run,
            ),
        )
        if changed.rowcount:
            log(c, "System", "Ticket checks " + status.lower(), event, f"Run {run}")


def latest(c, i):
    r = c.execute(
        "SELECT * FROM review_runs WHERE event=? ORDER BY id DESC LIMIT 1", (i,)
    ).fetchone()
    if not r:
        return None
    run = dict(r)
    if run["state"] == "Running" and run["updated"] < time.time() - 90:
        run["state"] = "Failed"
    run["timings"] = json.loads(run["timings"])
    run["result"] = json.loads(run["result"]) if run["result"] else None
    return run


def ready(c, i):
    run = latest(c, i)
    if run and run["state"] == "Running":
        raise HTTPException(
            409, "Ticket checks are still running. Wait for the results."
        )


def snapshot(c, row, history, pending):
    i = row["id"]
    report = c.execute(
        "SELECT id, json_extract(report,'$.available') AS ok FROM investigations WHERE event=? ORDER BY id DESC LIMIT 1",
        (i,),
    ).fetchone()
    issues = [
        dict(x)
        for x in c.execute(
            "SELECT ref,state,submitted,updated,category FROM concerns WHERE event=? ORDER BY rowid DESC",
            (i,),
        )
    ]
    notices = [
        dict(x)
        for x in c.execute(
            "SELECT kind,created,read_at FROM notices WHERE event_id=? ORDER BY id DESC",
            (i,),
        )
    ]
    alert = next(
        (
            a
            for a in reversed(history)
            if a["action"]
            in (
                "Case opened",
                "Customer reported transaction",
                "Customer ticket updated",
                "Ticket checks done",
                "Ticket checks failed",
            )
        ),
        None,
    )
    return {
        "reviewer": reviewer(row["score"], pending),
        "claimable": claimable(c, row),
        "issues": issues,
        "report": dict(report) if report else None,
        "notices": notices,
        "run": latest(c, i),
        "alert": alert,
    }
