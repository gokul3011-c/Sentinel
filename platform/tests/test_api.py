import os
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from api import app
from storage import DEMO_PW, db


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.prev = os.environ.copy()
        os.environ.update(BFI_DB=str(Path(cls.tmp.name) / "test.db"), BFI_DEMO="1")
        cls.client = TestClient(app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        os.environ.clear()
        os.environ.update(cls.prev)
        cls.tmp.cleanup()

    def login(self, role="analyst"):
        self.client.cookies.clear()
        r = self.client.post(
            "/api/login",
            json={
                "portal": {
                    "manager": "manager",
                    "admin": "admin",
                    "analyst": "employee",
                    "customer": "user",
                }[role.rstrip("0123456789")],
                "username": role,
                "password": DEMO_PW[role],
            },
            headers={"X-BFI": "1"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def post(self, path, data):
        return self.client.post("/api/" + path, json=data, headers={"X-BFI": "1"})

    def test_auth(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/api/events").status_code, 401)
        self.assertEqual(
            self.post(
                "login", {"portal": "employee", "username": "analyst", "password": "no"}
            ).status_code,
            401,
        )
        self.login()
        self.assertEqual(self.client.post("/api/logout").status_code, 403)
        self.assertEqual(self.post("logout", {}).status_code, 200)
        self.assertEqual(self.client.get("/api/events").status_code, 401)

    def test_customer_scope(self):
        self.login("customer")
        events = self.client.get("/api/events").json()
        self.assertTrue(events)
        with db() as conn:
            recorded = dict(
                conn.execute("SELECT id,score FROM events WHERE account='A000'")
            )
        self.assertEqual({x["id"]: x["score"] for x in events}, recorded)
        for event in events:
            self.assertEqual(event["account"], "A000")
            self.assertFalse(
                {
                    "band",
                    "reason",
                    "evidence",
                    "payload",
                    "trigger",
                    "weights",
                    "owner",
                    "trace",
                }
                & event.keys()
            )
        for path in ["audit", "users", "evaluation", "events/1"]:
            self.assertEqual(self.client.get("/api/" + path).status_code, 403)
        self.assertEqual(self.post("events", {}).status_code, 403)
        self.assertEqual(
            self.post("cases/1", {"action": "Review", "note": ""}).status_code, 403
        )
        with db() as conn:
            other = conn.execute(
                "SELECT id FROM events WHERE account!='A000' LIMIT 1"
            ).fetchone()[0]
        for path in [f"report/{other}", "report/" + str(events[0]["id"]), "payments"]:
            self.assertIn(self.post(path, {}).status_code, [403, 404, 405])
        self.assertTrue(
            all(
                x["status"] in ["Approved", "Pending review", "Declined"]
                for x in events
            )
        )
        self.assertNotIn("review_reason", events[0])

    def test_lifecycle(self):
        self.login()
        key = str(uuid4())
        event = {"recipient": "R777"}

        def send():
            return self.client.post(
                "/api/events",
                json=event,
                headers={"X-BFI": "1", "Idempotency-Key": key},
            )

        created = send().json()
        i = created["id"]
        self.assertEqual(send().json()["id"], i)
        event["amount"] = 5
        self.assertEqual(send().status_code, 409)
        self.assertEqual(
            self.post(
                f"cases/{i}", {"action": "Fraud", "note": "verified"}
            ).status_code,
            409,
        )
        self.assertEqual(
            self.post(f"cases/{i}", {"action": "Review", "note": ""}).status_code, 200
        )
        self.assertEqual(
            self.post(f"cases/{i}", {"action": "Fraud", "note": ""}).status_code, 422
        )
        self.assertEqual(
            self.post(
                f"cases/{i}", {"action": "Fraud", "note": "Verified by analyst"}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.post(
                f"cases/{i}", {"action": "Cleared", "note": "duplicate"}
            ).status_code,
            409,
        )
        detail = self.client.get(f"/api/events/{i}").json()
        self.assertEqual(detail["status"], "Fraud")
        self.assertEqual(len(detail["history"]), 3)
        self.assertEqual(self.client.get("/api/audit").status_code, 403)
        self.login("admin")
        self.assertEqual(self.client.get("/api/audit").status_code, 200)
        self.assertEqual(
            self.post(f"cases/{i}", {"action": "Review", "note": ""}).status_code, 403
        )
        self.assertEqual(self.post("users/admin", {"active": False}).status_code, 403)

    def test_validation(self):
        self.login()
        for event in (
            {"amount": -1},
            {"amount": 1.1},
            {"account": "A099"},
            {"ip": "8.8.8.8"},
            {"score": 0},
        ):
            r = self.client.post(
                "/api/events",
                json=event,
                headers={"X-BFI": "1", "Idempotency-Key": str(uuid4())},
            )
            self.assertEqual(r.status_code, 422, r.text)
        self.assertEqual(
            self.post("burst", {"account": "A000", "amounts": []}).status_code, 422
        )

    def test_admin_revokes_sessions(self):
        self.login("customer")
        token = self.client.cookies.get("sentinel_v2")
        self.login("admin")
        self.assertEqual(
            self.post("users/customer", {"active": False}).status_code, 200
        )
        self.assertEqual(self.post("users/customer", {"active": True}).status_code, 200)
        self.client.cookies.clear()
        self.client.cookies.set("sentinel_v2", token)
        self.assertEqual(self.client.get("/api/events").status_code, 401)

    def test_expired_session(self):
        self.login("analyst")
        with db(True) as c:
            c.execute("UPDATE sessions SET expires=0 WHERE username='analyst'")
        self.assertEqual(self.client.get("/api/profiles").status_code, 401)

    def test_case_reconciliation(self):
        self.login()
        rows = self.client.get("/api/events").json()
        self.assertTrue(all(x["status"] for x in rows if x["score"] >= 70))
        with db() as c:
            self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchall())
            self.assertEqual(
                sum(x["amount"] for x in rows),
                c.execute("SELECT SUM(amount) FROM events").fetchone()[0],
            )

    def test_concurrent_retry(self):
        from concurrent.futures import ThreadPoolExecutor

        self.login()
        key = str(uuid4())

        def run(_):
            return self.client.post(
                "/api/events",
                headers={"X-BFI": "1", "Idempotency-Key": key},
                json={"amount": 170000},
            ).json()["id"]

        with ThreadPoolExecutor(max_workers=3) as pool:
            self.assertEqual(len(set(pool.map(run, range(3)))), 1)

    def test_rate_limit(self):
        import time
        from unittest.mock import patch

        with patch("api.attempts", {"testclient": [int(time.time())] * 12}):
            self.assertEqual(
                self.post(
                    "login",
                    {"portal": "user", "username": "customer", "password": "wrong"},
                ).status_code,
                429,
            )

    def test_separate_portals(self):
        for path in ("admin", "employee", "user"):
            self.assertEqual(self.client.get("/login/" + path).status_code, 200)
        for name, wrong in [
            ("admin", "employee"),
            ("analyst", "user"),
            ("customer", "admin"),
        ]:
            self.client.cookies.clear()
            r = self.post(
                "login", {"portal": wrong, "username": name, "password": DEMO_PW[name]}
            )
            self.assertEqual(r.status_code, 401)
            self.assertIsNone(self.client.get("/api/session").json()["user"])
        self.assertEqual(
            self.post(
                "login", {"username": "admin", "password": DEMO_PW["admin"]}
            ).status_code,
            422,
        )

    def test_persisted_counts(self):
        self.login()

        def send(body):
            return self.client.post(
                "/api/events",
                headers={"X-BFI": "1", "Idempotency-Key": str(uuid4())},
                json=body,
            )

        self.assertEqual(send({"frequency": 12}).status_code, 422)

        def detail(i):
            return self.client.get("/api/events/" + str(i)).json()

        first = detail(send({}).json()["id"])
        second = detail(send({}).json()["id"])
        self.assertEqual(first["activity"]["hour"] + 1, second["activity"]["hour"])
        self.assertEqual(detail(first["id"])["activity"], first["activity"])
        self.assertTrue(second["explanation"])

    def test_manager_access(self):
        for name in ["analyst", "admin", "customer", "manager"]:
            self.login(name)
            self.assertEqual(
                self.client.get("/api/evaluation").status_code,
                200 if name == "manager" else 403,
            )
        self.assertEqual(self.post("cases/1", {"action": "Review"}).status_code, 403)
        self.assertEqual(self.client.get("/api/users").status_code, 403)
        self.assertEqual(self.client.get("/api/profiles").status_code, 200)

    def test_extra_accounts(self):
        for i, user in enumerate(["customer", "customer2", "customer3"]):
            self.login(user)
            rows = self.client.get("/api/events").json()
            self.assertEqual({x["account"] for x in rows}, {f"A00{i}"})
        self.login("analyst2")
        case = next(
            e["id"]
            for e in self.client.get("/api/events").json()
            if e["status"] == "Open"
        )
        path = f"cases/{case}"
        self.assertEqual(self.post(path, {"action": "Review"}).status_code, 200)
        self.login("analyst3")
        self.assertEqual(
            self.post(
                path, {"action": "Fraud", "note": "Different reviewer"}
            ).status_code,
            409,
        )
        self.login("analyst2")
        self.assertEqual(
            self.post(path, {"action": "Cleared", "note": "Verified"}).status_code, 200
        )

    def test_imports(self):
        batch = {
            "format": "csv",
            "content": "account,amount,recipient\n"
            + "".join(f"A001,{151 + i}.13,R001\n" for i in range(11)),
        }
        for name in ["customer", "admin", "manager"]:
            self.login(name)
            self.assertEqual(self.post("imports", batch).status_code, 403)
        self.login("analyst")
        before = len(self.client.get("/api/events").json())
        preview = self.post("imports", batch).json()
        self.assertEqual(len(self.client.get("/api/events").json()), before)
        self.assertEqual(preview["rows"][-1]["reason"], "Transaction burst")
        self.assertEqual(
            self.post("imports", batch | {"confirmation": "0" * 64}).status_code, 409
        )
        b = batch | {"confirmation": preview["confirmation"]}
        res = self.post("imports", b).json()
        self.assertEqual(len(res["ids"]), 11)
        self.assertGreaterEqual(res["flagged"], 2)
        self.assertEqual(self.post("imports", b).status_code, 409)
        self.assertEqual(len(self.client.get("/api/events").json()), before + 11)
        self.login("customer2")
        last = self.client.get("/api/events").json()[0]
        self.assertEqual(last["amount"], 16113)
        self.assertEqual(last["status"], "Pending review")
        self.assertNotIn("reason", last)

    def test_invalid_files(self):
        self.login("analyst")
        before = len(self.client.get("/api/events").json())
        header = "account,amount,recipient\n"
        row = "A000,14.90,R000\n"
        for text in [
            header + row + "A089,45,R100",
            header + row * 101,
            header + "A000,=3+4,R000",
            header + "A000,0.001,R000",
            "account,account,amount,recipient\nA000,A000,2,R000",
            "account,amount,recipient,frequency\nA000,4,R000,25",
        ]:
            self.assertEqual(
                self.post("imports", {"format": "csv", "content": text}).status_code,
                422,
            )
        self.assertEqual(len(self.client.get("/api/events").json()), before)
        file = {
            "format": "json",
            "content": '[{"account":"A002","amount":784.32,"recipient":"R002"}]',
        }
        self.assertEqual(self.post("imports", file).json()["rows"][0]["amount"], 78432)

    def test_atomic_json_import(self):
        from unittest.mock import patch

        from storage import save

        self.login("analyst3")
        file = {
            "format": "json",
            "content": '[{"account":"A003","amount":9.50,"recipient":"R003"},{"account":"A003","amount":10.25,"recipient":"R003"}]',
        }
        file["confirmation"] = self.post("imports", file).json()["confirmation"]
        first = True

        def interrupt(*args):
            nonlocal first
            if not first:
                raise RuntimeError("Interrupted import")
            first = False
            return save(*args)

        with db() as c:
            before = c.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        with patch("ingestion.save", interrupt), self.assertRaises(RuntimeError):
            self.post("imports", file)
        with db() as c:
            self.assertEqual(
                c.execute("SELECT COUNT(*) FROM events").fetchone()[0], before
            )
        self.assertEqual(len(self.post("imports", file).json()["ids"]), 2)

    def test_recheck_and_baseline(self):
        self.login()
        result = self.client.post(
            "/api/events",
            headers={"X-BFI": "1", "Idempotency-Key": str(uuid4())},
            json={"channel": "Mobile", "amount": 1500000},
        )
        path = "/api/events/" + str(result.json()["id"])
        initial = self.client.get(path).json()
        self.assertEqual(initial["channel"], "Mobile")
        self.assertGreaterEqual(
            initial["activity"]["p95"], initial["activity"]["median"]
        )
        self.login("manager")
        checked = self.client.post(
            path + "/recheck", json={}, headers={"X-BFI": "1"}
        ).json()
        for field in ("score", "band", "reason"):
            self.assertEqual(initial[field], checked[field])
        self.assertEqual(initial, self.client.get(path).json())
        self.login("customer")
        self.assertEqual(
            self.client.post(
                path + "/recheck", json={}, headers={"X-BFI": "1"}
            ).status_code,
            403,
        )

    def under_review(self, account="A000"):
        self.login()
        res = self.client.post(
            "/api/events",
            headers={"X-BFI": "1", "Idempotency-Key": str(uuid4())},
            json={"account": account, "recipient": "R777"},
        )
        i = res.json()["id"]
        self.assertEqual(self.post(f"cases/{i}", {"action": "Review"}).status_code, 200)
        return i

    def test_escalation_manager_authority(self):
        i = self.under_review()
        case = f"cases/{i}"
        send = {"action": "Escalate", "note": "Device and payee need further checks."}
        self.assertEqual(self.post(case, {"action": "Escalate"}).status_code, 422)
        self.login("analyst2")
        self.assertEqual(self.post(case, send).status_code, 409)
        self.login()
        ticket = self.post(case, send).json()["ticket_id"]
        self.assertEqual(self.post(case, send).status_code, 409)
        self.assertEqual(
            self.post(case, {"action": "Cleared", "note": "bypass"}).status_code, 409
        )
        route = f"tickets/{ticket}/resolve"
        decision = {"outcome": "Cleared", "reason": "Verified independently"}
        for role in ("analyst", "admin", "customer"):
            self.login(role)
            self.assertEqual(self.post(route, decision).status_code, 403)
        self.login("manager")
        d = self.client.get(f"/api/events/{i}").json()
        self.assertEqual(d["status"], "Escalated")
        self.assertEqual(d["tickets"][0]["message"], send["note"])
        self.assertEqual(
            self.post(route, {"outcome": "Fraud", "reason": " "}).status_code, 422
        )
        self.assertEqual(self.post(route, decision).status_code, 200)
        self.assertEqual(self.post(route, decision).status_code, 409)
        resolved = self.client.get(f"/api/events/{i}").json()
        self.assertEqual(resolved["status"], "Cleared")
        self.assertEqual(resolved["owner"], "manager")
        self.assertEqual(d["score"], resolved["score"])
        reviews = self.client.get("/api/reviews/completed").raise_for_status().json()
        self.assertTrue(
            any(
                x["id"] == i
                and x["reviewer"] == "manager"
                and x["status"] == "Cleared"
                and x["ticket_id"] == ticket
                for x in reviews
            )
        )
        self.assertEqual(resolved["workflow"]["notices"][0]["kind"], "Approved")
        self.login("customer")
        self.assertEqual(
            self.post(f"events/{i}/appeal", {"authorized": True}).status_code, 409
        )

    def test_fraud_notification_and_appeal(self):
        i = self.under_review("A023")
        self.post(
            f"cases/{i}", {"action": "Fraud", "note": "Private internal findings"}
        )
        route = f"events/{i}/appeal"
        request = {"authorized": True}
        self.assertEqual(self.post(route, request).status_code, 403)
        self.login("customer24")

        def notices():
            return [
                n
                for n in self.client.get("/api/notifications").json()
                if n["event_id"] == i
            ]

        notice = notices()[0]
        self.assertEqual(notice["kind"], "Fraud")
        self.assertIsNone(notice["read_at"])
        self.assertNotIn("Private", str(notice))
        read = f"notifications/{notice['id']}/read"
        self.login("customer2")
        self.assertFalse(notices())
        self.assertEqual(self.post(read, {}).status_code, 404)
        self.assertEqual(self.post(route, request).status_code, 404)
        self.login("customer24")
        self.assertEqual(self.post(read, {}).status_code, 200)
        self.assertIsNotNone(notices()[0]["read_at"])
        self.assertEqual(self.post(route, {"authorized": False}).status_code, 422)
        self.assertEqual(
            self.post(route, request | {"message": "My regular payment"}).status_code,
            422,
        )
        ticket = self.post(route, request).json()["ticket_id"]
        self.assertEqual(self.post(route, request).status_code, 409)

        def own():
            return next(
                r for r in self.client.get("/api/events").json() if r["id"] == i
            )

        self.assertEqual(own()["status"], "Declined")
        self.assertEqual(own()["ticket_id"], ticket)
        self.login("analyst")
        self.assertNotIn("My regular payment", self.client.get(f"/api/events/{i}").text)
        self.assertEqual(self.client.get("/api/reviews/completed").status_code, 403)
        ref = f"TKT-{ticket:05}"
        self.assertIn(ref, self.client.get("/api/concerns").text)
        info = self.client.get("/api/concerns/" + ref).raise_for_status().json()
        self.assertFalse(info["editable"])
        self.assertEqual(
            self.post(
                "concerns/" + ref,
                {
                    "revision": info["revision"],
                    "state": "Investigating",
                    "message": "Bypass decision",
                },
            ).status_code,
            403,
        )
        self.assertEqual(
            self.post(
                f"tickets/{ticket}/resolve", {"outcome": "Cleared", "reason": "bypass"}
            ).status_code,
            403,
        )
        self.login("manager")
        d = self.client.get(f"/api/events/{i}").json()
        self.assertEqual(d["tickets"][0]["message"], "")
        self.assertEqual(d["status"], "Appealed")
        self.assertEqual(
            self.post(
                f"tickets/{ticket}/resolve",
                {"outcome": "Cleared", "reason": "Customer identity verified"},
            ).status_code,
            200,
        )
        self.login("customer24")
        self.assertEqual(own()["status"], "Approved")
        self.assertEqual([n["kind"] for n in notices()], ["Approved", "Fraud"])
        self.assertNotIn("reason", own())

    def test_manager_fraud_can_be_appealed_once(self):
        from concurrent.futures import ThreadPoolExecutor

        i = self.under_review("A002")
        tid = self.post(
            f"cases/{i}", {"action": "Escalate", "note": "Check context"}
        ).json()["ticket_id"]
        self.login("manager")
        decision = {"outcome": "Fraud", "reason": "Verified fraud"}
        self.assertEqual(self.post(f"tickets/{tid}/resolve", decision).status_code, 200)
        self.login("customer3")

        def send(_):
            return self.post(f"events/{i}/appeal", {"authorized": True})

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(send, range(2)))
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        appeal_id = next(
            r.json()["ticket_id"] for r in responses if r.status_code == 200
        )
        self.login("manager")
        self.assertEqual(self.post(f"tickets/{tid}/resolve", decision).status_code, 409)
        self.assertEqual(
            self.post(f"tickets/{appeal_id}/resolve", decision).status_code, 200
        )
        self.login("customer3")
        self.assertEqual(send(0).status_code, 409)
        self.assertEqual(
            [
                n["kind"]
                for n in self.client.get("/api/notifications").json()
                if n["event_id"] == i
            ],
            ["Upheld", "Fraud"],
        )

    def test_routing_boundaries(self):
        from time import time

        from engine import analyze, band, familiar
        from storage import save

        self.login()
        for score in (0, 34.99, 35, 69.99, 70, 89.99, 90, 100):
            e = familiar("A009")
            with db(True) as c:
                i = save(
                    c,
                    e,
                    analyze(e) | {"score": score, "band": band(score)},
                    "analyst",
                    None,
                    int(time()),
                )
                if score < 70:
                    c.execute(
                        "INSERT INTO cases VALUES(?,'Open','Customer report',NULL)",
                        (i,),
                    )
            path = f"cases/{i}"
            self.post(path, {"action": "Review"}).raise_for_status()
            handoff = self.post(
                path, {"action": "Escalate", "note": "Cannot verify account"}
            )
            self.assertEqual(handoff.status_code, 200 if score >= 90 else 403)
            decide = self.post(path, {"action": "Cleared", "note": "Customer verified"})
            self.assertEqual(decide.status_code, 409 if score >= 90 else 200)
        self.login("admin")
        self.assertNotIn("workflow", self.client.get(f"/api/events/{i}").json())
        self.assertEqual(self.client.get("/api/reviews/completed").status_code, 403)

    def test_example_read_only(self):
        self.login("customer")
        self.assertEqual(self.client.get("/api/burst/example").status_code, 403)
        self.login()
        before = self.client.get("/api/events").json()
        result = self.client.get("/api/burst/example").json()
        self.assertEqual(result["score"], 98)
        self.assertEqual(result["weights"]["F"], 0.25)
        self.assertEqual(self.client.get("/api/events").json(), before)

    def test_archived_score(self):
        import json

        from engine import LEGACY_WEIGHTS

        self.login()
        with db() as c:
            row = c.execute("select id,evidence from events where id=1").fetchone()
        old = json.loads(row["evidence"])
        old.pop("weights")
        old["activity"].pop("typical_gap")
        old.update(version="stage2.2", components=dict.fromkeys(LEGACY_WEIGHTS, 0))
        try:
            with db(True) as c:
                c.execute("update events set evidence=? where id=1", (json.dumps(old),))
            path = "events/1"
            saved = self.client.get("/api/" + path).json()
            self.assertEqual(saved["weights"], LEGACY_WEIGHTS)
            new = self.post(path + "/recheck", {}).json()
            self.assertEqual(new["activity"]["prior"], 0)
            self.assertEqual(len(new["factors"]), 6)
            self.assertEqual(saved, self.client.get("/api/" + path).json())
        finally:
            with db(True) as c:
                c.execute("update events set evidence=? where id=1", (row["evidence"],))
