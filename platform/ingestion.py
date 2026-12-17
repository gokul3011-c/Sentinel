"""Validate synthetic payment files and apply them atomically in file order."""

import csv
import hashlib
import io
import json
import re
import time
from decimal import Decimal
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from engine import activity, analyze_many, familiar, profiles
from storage import db, history, log, save


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["csv", "json"]
    content: str = Field(min_length=1, max_length=128 * 1024)
    confirmation: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")


def unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError
    return obj


def parse(batch):
    text = batch.content.lstrip("\ufeff")
    if len(text.encode()) > 128 * 1024:
        raise HTTPException(413, "File exceeds 128 KB")
    try:
        if batch.format == "csv":
            reader = csv.reader(io.StringIO(text, newline=""), strict=True)
            header = [col.strip() for col in next(reader)]
            if len(set(header)) != len(header):
                raise ValueError
            rows = [dict(zip(header, row, strict=True)) for row in reader if row]
        else:
            rows = json.loads(text, object_pairs_hook=unique, parse_float=Decimal)
    except (ValueError, csv.Error, RecursionError, StopIteration) as exc:
        raise HTTPException(
            422, "Invalid format. Check field names, duplicate keys and row lengths."
        ) from exc
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise HTTPException(422, "Provide 1 to 100 payment records.")
    events = []
    for i, row in enumerate(rows, 1):

        def fail(reason, index=i):
            raise HTTPException(422, f"Record {index} · {reason}")

        if (
            not isinstance(row, dict)
            or not {"account", "amount", "recipient"} <= row.keys()
        ):
            fail("Include account, amount and recipient.")
        if row.keys() - {
            "account",
            "amount",
            "recipient",
            "device",
            "country",
            "ip",
            "hour",
            "channel",
        }:
            fail("Unknown column. Use the sample format.")
        data = {
            k: str(v).strip()
            for k, v in row.items()
            if v is not None and str(v).strip()
        }
        account = data.pop("account", "")
        if account not in profiles:
            fail("Use a synthetic account A000–A023.")
        if not data.get("recipient"):
            fail("A recipient is required.")
        amount = data.pop("amount", "")
        if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", amount):
            fail("Enter rupees with at most two decimals.")
        if "hour" in data:
            if not re.fullmatch(r"[0-9]{1,2}", data["hour"]):
                fail("Hour must be 0–23.")
            data["hour"] = int(data["hour"])
        try:
            events.append(familiar(account, amount=int(Decimal(amount) * 100), **data))
        except ValidationError as exc:
            fail(
                "Invalid "
                + str(exc.errors()[0]["loc"][0])
                + ". Check the sample format."
            )
    return events


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def ingest(batch, actor):
    events = parse(batch)
    fingerprint = digest([e.model_dump(exclude_none=True) for e in events])
    with db(True) as c:
        if c.execute(
            "SELECT 1 FROM imports WHERE fingerprint=?", (fingerprint,)
        ).fetchone():
            raise HTTPException(
                409, "This batch has already been imported. No rows added."
            )
        now = int(time.time())
        prior = {a: list(history(c, a, now)) for a in {e.account for e in events}}
        contexts = []
        for e in events:
            contexts.append(activity(e.account, prior[e.account], now))
            prior[e.account].append(
                {
                    "account": e.account,
                    "ts": now,
                    "amount": e.amount,
                    "band": None,
                    "status": None,
                }
            )
        scores = analyze_many(events, contexts)
        rows = [
            {
                "account": e.account,
                "amount": e.amount,
                "recipient": e.recipient,
                "score": r["score"],
                "reason": r["reason"],
                "band": r["band"],
            }
            for e, r in zip(events, scores, strict=True)
        ]
        # The clock can advance between preview and commit. Bind the preceding
        # event time and scored results, not the continuously increasing gap.
        stable = []
        for ctx in contexts:
            inputs = ctx.copy()
            gap = inputs.pop("gap_seconds")
            inputs["previous_ts"] = None if gap is None else now - gap
            stable.append(inputs)
        confirmation = digest([actor, fingerprint, stable, rows])
        if not batch.confirmation:
            return {"rows": rows, "confirmation": confirmation}
        if confirmation != batch.confirmation:
            raise HTTPException(
                409, "Activity changed. Preview the file again before importing."
            )
        ids = []
        for e, r, stats in zip(events, scores, contexts, strict=True):
            event = e.model_copy(update={"frequency": stats["hour"]})
            ids.append(save(c, event, r, actor, None, now))
        c.execute(
            "INSERT INTO imports VALUES(?,?,?,?)",
            (fingerprint, actor, now, json.dumps(ids)),
        )
        log(
            c,
            actor,
            "Imported transactions",
            note=f"{len(ids)} payments · {fingerprint[:12]}",
        )
        return {"ids": ids, "flagged": sum(r["score"] >= 70 for r in scores)}
