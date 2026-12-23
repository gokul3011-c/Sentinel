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
    content: str = Field(min_length=1, max_length=512 * 1024)
    adaptive: bool = False
    mapping: dict[str, int | None] = Field(default_factory=dict, max_length=8)
    alias_ids: bool = False
    headerless: bool = False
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


ALIASES = {
    "account": "sender senderid senderaccountnumber senderaccount senderaccountid from fromaccount source sourceaccount payer payerid accountid accountnumber accountno customer customerid userid user nameorig origacct",
    "recipient": "beneficiary beneficiaryid beneficiaryaccount beneficiaryaccountid beneficiaryaccountnumber receiver receiverid receiveraccount receiveraccountid recipientid recipientaccount to toaccount destination destinationaccount payee merchant merchantid namedest",
    "amount": "value amountinr transferamount txnamount transactionamountinr paymentamountinr transactionvalue transactionamount transactionamt amountpaid amountinrupees paymentamount amt debit inr",
    "channel": "paymentchannel paymentmethod method transactionchannel transactiontype paymenttype mode paymentmode type",
    "hour": "localhour transactionhour txnhour",
    "country": "countrycode",
    "device": "deviceid",
    "ip": "ipaddress",
}
CHANNELS = {
    "mobile": "Mobile",
    "mobilebanking": "Mobile",
    "app": "Mobile",
    "web": "Web",
    "online": "Web",
    "internetbanking": "Web",
    "netbanking": "Web",
    "atm": "ATM",
    "branch": "Branch",
    "upi": "UPI",
    "card": "Card",
    "debitcard": "Card",
    "creditcard": "Card",
    "pos": "Card",
    "neft": "NEFT",
    "imps": "IMPS",
    "rtgs": "RTGS",
}


def norm(v):
    return re.sub("[^a-z0-9]", "", v.lower())


def cell(v):
    if v is None:
        return None
    if isinstance(v, (list, dict)):
        return json.dumps(v, default=str, ensure_ascii=False)
    v = str(v).strip()
    return None if v.lower() in ("", "n/a", "null", "nan", "none", "unknown") else v


def read_table(batch):
    text = batch.content.lstrip("\ufeff").strip("\r\n")
    if len(text.encode()) > 524288:
        raise HTTPException(413, "File exceeds 512 KB.")
    try:
        if batch.format == "csv":
            delimiter = max(
                ",;\t|",
                key=lambda d: len(
                    next(csv.reader([text.splitlines()[0]], delimiter=d))
                ),
            )
            reader = csv.reader(
                io.StringIO(text, newline=""), delimiter=delimiter, strict=True
            )
            table = [row for row in reader if row]
            headers = [] if batch.headerless else table.pop(0)
            width = max([len(headers)] + [len(row) for row in table])
            labels = [
                (headers[i].strip() if i < len(headers) else "") or f"Column {i + 1}"
                for i in range(width)
            ]
        else:
            rows = json.loads(text, object_pairs_hook=unique, parse_float=Decimal)
            if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
                raise ValueError
            labels = list(dict.fromkeys(k for row in rows for k in row))
            if len(labels) > 80:
                raise ValueError
            table = [[r.get(k) for k in labels] for r in rows]
        if not 1 <= len(table) <= 500 or not 1 <= len(labels) <= 80:
            raise ValueError
        return labels, [
            [cell(v) for v in row] + [None] * (len(labels) - len(row)) for row in table
        ]
    except (IndexError, ValueError, csv.Error, RecursionError, StopIteration) as exc:
        raise HTTPException(
            422,
            "Check file structure. Use 1–500 rows and up to 80 columns, or a JSON array of objects.",
        ) from exc


def adapt(batch):
    labels, table = read_table(batch)
    mapping = {}
    for field, names in ALIASES.items():
        matches = [
            j
            for j, label in enumerate(labels)
            if norm(label) in [field, *names.split()]
        ]
        mapping[field] = matches[0] if len(matches) == 1 else None
    mapping.update(batch.mapping)
    selected = [j for j in mapping.values() if j is not None]
    if (
        mapping.keys() - ALIASES.keys()
        or len(set(selected)) != len(selected)
        or any(j < 0 or j >= len(labels) for j in selected)
    ):
        raise HTTPException(422, "Choose a different source column for each field.")
    rows = []
    events = []
    codes = {"account": {}, "recipient": {}}
    reserved = {}
    for field in codes:
        j = mapping[field]
        reserved[field] = {row[j].upper() for row in table if j is not None and row[j]}

    def identifier(field, value):
        if not value:
            return None
        value = value.upper()
        if field == "account" and value in profiles:
            return value
        if field == "recipient" and re.fullmatch("R[0-9]{3}", value):
            return value
        if not batch.alias_ids:
            return value
        lookup = codes[field]
        if value not in lookup:
            pool = (
                profiles
                if field == "account"
                else (f"R{i:03}" for i in range(100, 777) if not 500 <= i < 524)
            )
            code = next((k for k in pool if k not in reserved[field]), None)
            if code is None:
                return value
            reserved[field].add(code)
            lookup[value] = code
        return lookup[value]

    for source in table:
        data = {k: source[j] if j is not None else None for k, j in mapping.items()}
        a = identifier("account", data["account"])
        r = identifier("recipient", data["recipient"])
        errors = []
        if a not in profiles:
            errors.append("Check sender")
        if not r or not re.fullmatch("R[0-9]{3}", r):
            errors.append("Check recipient")
        raw = re.sub(r"^(?:₹|INR)\s*", "", data["amount"] or "", flags=re.IGNORECASE)
        amount = None
        if re.fullmatch(
            r"(?:[0-9]{1,8}|[0-9]{1,3}(?:,[0-9]{3}){1,2}|[0-9]{1,2}(?:,[0-9]{2}){1,2},[0-9]{3})(?:\.[0-9]{1,2})?",
            raw,
        ):
            amount = int(Decimal(raw.replace(",", "")) * 100)
        if not amount or amount > 1000000000:
            errors.append("Check INR amount")
        channel = CHANNELS.get(norm(data["channel"] or ""))
        optional = {k: data[k] for k in ("ip", "hour", "device", "country") if data[k]}
        if "hour" in optional and re.fullmatch("[0-9]{1,2}", optional["hour"]):
            optional["hour"] = int(optional["hour"])
        for k in ("device", "country"):
            if k in optional:
                optional[k] = optional[k].upper()
        if not errors:
            try:
                event = familiar(
                    a,
                    recipient=r,
                    amount=amount,
                    channel=channel or "Mobile",
                    **optional,
                )
            except ValidationError as exc:
                errors.extend("Check " + str(e["loc"][0]) for e in exc.errors())
        index = None
        if not errors:
            index = len(events)
            events.append(event)
        rows.append(
            {
                "account": a,
                "recipient": r,
                "amount": amount,
                "channel": channel,
                "source": source,
                "index": index,
                "reason": " · ".join(errors),
            }
        )
    return events, {
        "rows": rows,
        "columns": labels,
        "mapping": mapping,
        "ready": len(events),
        "total": sum(e.amount for e in events),
        "aliases": sum(len(x) for x in codes.values()),
    }


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def ingest(batch, actor):
    if batch.adaptive:
        events, preview = adapt(batch)
        if not events:
            if batch.confirmation:
                raise HTTPException(422, "No scorable payments.")
            return preview
    else:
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
        seen = set()
        for event, ctx in zip(events, contexts, strict=True):
            inputs = ctx.copy()
            gap = inputs.pop("gap_seconds")
            # An earlier row in this preview is simultaneous with the current one.
            # Bind the real previous timestamp on each account's first row only.
            inputs["previous_ts"] = (
                "in batch"
                if event.account in seen
                else None
                if gap is None
                else now - gap
            )
            seen.add(event.account)
            stable.append(inputs)
        source = batch.model_dump(exclude={"confirmation"}) if batch.adaptive else None
        confirmation = digest([actor, fingerprint, stable, rows, source])
        if batch.adaptive and not batch.confirmation:
            for row in preview["rows"]:
                if row["index"] is not None:
                    row.update(rows[row["index"]])
            return preview | {"confirmation": confirmation}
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
