import io
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pypdf import PdfReader

from api import app
from documents import IST
from storage import DEMO_PW, db


class Payments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.env = patch.dict(
            os.environ, BFI_DB=str(Path(cls.tmp.name) / "qa.db"), BFI_DEMO="1"
        )
        cls.env.start()
        cls.client = TestClient(app).__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.env.stop()
        cls.tmp.cleanup()

    def user(self, name="customer"):
        c = TestClient(app, headers={"X-BFI": "1"})
        self.addCleanup(c.close)
        role = {"analyst": "employee", "manager": "manager", "admin": "admin"}.get(
            name, "user"
        )
        c.post(
            "/api/login",
            json={"username": name, "password": DEMO_PW[name], "portal": role},
        ).raise_for_status()
        return c

    def test_transfer(self):
        a, b, other, emp, mgr = map(
            self.user, ["customer", "customer2", "customer3", "analyst", "manager"]
        )
        self.assertEqual(len(a.get("/api/payees").json()), 23)
        body = {"payee": "customer2", "amount": 10000000, "channel": "UPI"}
        key = {"Idempotency-Key": str(uuid4())}

        def send(**change):
            return a.post("/api/transfers", json=body | change, headers=key)

        i = send().raise_for_status().json()["id"]
        self.assertEqual(send().json()["id"], i)
        self.assertEqual(send(amount=500).status_code, 409)

        def row(user):
            return [x for x in user.get("/api/events").json() if x["id"] == i]

        self.assertFalse(row(other))
        self.assertFalse(row(a)[0]["incoming"])
        self.assertTrue(row(b)[0]["incoming"])
        self.assertEqual(row(a)[0]["status"], "Pending review")
        self.assertEqual(row(b)[0]["status"], "Pending review")
        self.assertEqual(b.get(f"/api/events/{i}").status_code, 403)
        for staff in emp, mgr:
            self.assertEqual(row(staff)[0]["status"], "Open")
            self.assertEqual(row(staff)[0]["channel"], "UPI")
        for act in ["Review", "Cleared"]:
            emp.post(
                f"/api/cases/{i}", json={"action": act, "note": "Verified demo payment"}
            ).raise_for_status()
        self.assertEqual(row(b)[0]["status"], "Approved")
        self.assertEqual(row(a)[0]["status"], "Approved")
        self.assertEqual(row(a)[0]["score"], row(b)[0]["score"])
        today = datetime.now(IST).date()
        pdf = b.get(
            f"/api/statements?start={today - timedelta(days=1)}&end={today}"
        ).raise_for_status()
        text = " ".join(
            x.extract_text() for x in PdfReader(io.BytesIO(pdf.content)).pages
        )
        for label in [
            "Approved credits INR 100,000.00",
            "From A000",
            "UPI",
            f"TX-{48000 + i}",
        ]:
            self.assertIn(label, text)
        with db() as c:
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM events WHERE request_key=?",
                    (key["Idempotency-Key"],),
                ).fetchone()[0],
                1,
            )

    def test_reject(self):
        a = self.user("customer4")
        data = {"payee": "customer2", "amount": 500, "channel": "Mobile"}

        def send(user, **x):
            return user.post(
                "/api/transfers",
                json=data | x,
                headers={"Idempotency-Key": str(uuid4())},
            )

        for edit in [
            {"payee": "customer4"},
            {"payee": "customer99"},
            {"account": "A001"},
            {"amount": 99},
            {"amount": 10000001},
            {"amount": 1.5},
            {"score": 0},
            {"channel": "Branch"},
        ]:
            self.assertEqual(send(a, **edit).status_code, 422)
        self.assertEqual(send(self.user("analyst")).status_code, 403)

    def test_archive_channel(self):
        a = self.user("analyst")
        with db(True) as c:
            c.execute(
                "UPDATE events SET payload=json_remove(payload,'$.channel') WHERE id=1"
            )
        old = next(x for x in a.get("/api/events").json() if x["id"] == 1)
        self.assertEqual(old["channel"], "Mobile")
        self.assertEqual(a.get("/api/events/1").json()["channel"], old["channel"])

    def test_mixed_import(self):
        c = self.user("analyst")

        def request(**changes):
            return c.post(
                "/api/imports",
                json={
                    "format": "csv",
                    "adaptive": True,
                    "content": "Customer ID;Transaction Amount;Beneficiary;Payment Method;fraud_score;extra\nA003;₹1,500.25;R003;upi;100;note\nA002;;R004;Web;23\nA006;200;R006;;;\n;420;;;7;",
                }
                | changes,
            )

        before = len(c.get("/api/events").json())
        p = request().raise_for_status().json()
        self.assertEqual((p["ready"], p["total"], len(p["rows"])), (2, 170025, 4))
        self.assertIsNone(p["rows"][1]["amount"])
        self.assertIsNone(p["rows"][1]["source"][-1])
        self.assertNotIn("score", p["rows"][1])
        self.assertEqual(p["rows"][0]["channel"], "UPI")
        self.assertEqual(
            request(confirmation=p["confirmation"], alias_ids=True).status_code, 409
        )
        self.assertEqual(len(c.get("/api/events").json()), before)
        ids = request(confirmation=p["confirmation"]).raise_for_status().json()["ids"]
        self.assertEqual(len(ids), 2)
        self.assertEqual(c.get(f"/api/events/{ids[1]}").json()["channel"], "Mobile")
        self.assertEqual(request(confirmation=p["confirmation"]).status_code, 409)

    def test_mapping(self):
        c = self.user("analyst")

        def preview(**options):
            return c.post(
                "/api/imports",
                json={
                    "format": "csv",
                    "adaptive": True,
                    "content": "who,x,z,note\nTom,42,Alice,123\nTom,10,Bob,456",
                }
                | options,
            )

        initial = preview().json()
        self.assertEqual(initial["ready"], 0)
        self.assertNotIn("confirmation", initial)
        self.assertEqual(len(initial["columns"]), 4)
        mapped = preview(
            alias_ids=True, mapping={"account": 0, "amount": 1, "recipient": 2}
        ).json()
        self.assertEqual(mapped["ready"], 2)
        self.assertEqual(mapped["rows"][0]["account"], mapped["rows"][1]["account"])
        self.assertNotEqual(
            mapped["rows"][0]["recipient"], mapped["rows"][1]["recipient"]
        )
        self.assertEqual(preview(mapping={"account": 1, "amount": 1}).status_code, 422)
        self.assertEqual(
            preview(
                headerless=True,
                content="A003|245|R001",
                mapping={"account": 0, "amount": 1, "recipient": 2},
            ).json()["ready"],
            1,
        )
        self.assertEqual(
            preview(
                format="json",
                content='[{"from":"A000","to":"R111","amount":31},{"other":"value"}]',
            ).json()["ready"],
            1,
        )

    def test_decline_and_privacy(self):
        a, b, emp = map(self.user, ["customer5", "customer6", "analyst"])
        event = (
            a.post(
                "/api/transfers",
                headers={"Idempotency-Key": str(uuid4())},
                json={"payee": "customer6", "amount": 50000, "channel": "Web"},
            )
            .raise_for_status()
            .json()["id"]
        )
        # A customer report must open a review even when scoring alone would allow it.
        a.post(
            f"/api/events/{event}/report",
            json={
                "category": "Suspicious payment",
                "message": "Please verify this synthetic payment",
            },
        ).raise_for_status()
        self.assertEqual(emp.get(f"/api/events/{event}").json()["status"], "Open")
        for action in ["Review", "Fraud"]:
            emp.post(
                f"/api/cases/{event}",
                json={"action": action, "note": "Confirmed synthetic fraud"},
            ).raise_for_status()
        for user in a, b:
            row = next(
                item for item in user.get("/api/events").json() if item["id"] == event
            )
            self.assertEqual(row["status"], "Declined")
            self.assertNotIn("reason", row)
        self.assertEqual(
            b.post(
                f"/api/events/{event}/appeal", json={"authorized": True}
            ).status_code,
            404,
        )
        self.assertEqual(
            b.post(
                f"/api/events/{event}/report",
                json={"category": "Suspicious payment", "message": "No sender rights"},
            ).status_code,
            404,
        )
        self.assertTrue(
            a.post(f"/api/events/{event}/appeal", json={"authorized": True}).is_success
        )
        incoming = next(
            item for item in b.get("/api/events").json() if item["id"] == event
        )
        self.assertIsNone(incoming["ticket_id"])
        self.assertIsNone(incoming["ticket_outcome"])
        today = datetime.now(IST).date()
        pdf = b.get(
            f"/api/statements?start={today - timedelta(days=1)}&end={today}"
        ).raise_for_status()
        text = " ".join(
            x.extract_text() for x in PdfReader(io.BytesIO(pdf.content)).pages
        )
        self.assertIn("Approved credits INR 0.00", text)

    def test_concurrent_existing_payment(self):
        from concurrent.futures import ThreadPoolExecutor

        a = self.user("customer10")
        key = str(uuid4())

        def send(_):
            return (
                a.post(
                    "/api/transfers",
                    headers={"Idempotency-Key": key},
                    json={"payee": "customer11", "amount": 15000, "channel": "Mobile"},
                )
                .raise_for_status()
                .json()["id"]
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            ids = list(pool.map(send, range(2)))
        self.assertEqual(ids[0], ids[1])
        with db() as c:
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM transfers WHERE event_id=?", (ids[0],)
                ).fetchone()[0],
                1,
            )
            self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchall())

    def test_import_boundaries(self):
        a = self.user("analyst")

        def load(content):
            return a.post(
                "/api/imports",
                json={"adaptive": True, "format": "csv", "content": content},
            )

        raw = "person,thing\n" + "person,thing\n" * 500
        self.assertEqual(len(load(raw).json()["rows"]), 500)
        self.assertEqual(load(raw + "person,thing").status_code, 422)
        self.assertEqual(load("word\n" + "₹" * 175000).status_code, 413)
        p = load(
            "sender,amount,payee\nA001,=12+2,R001\nA001,-1,R001\nA002,0.001,R002"
        ).json()
        self.assertEqual(p["ready"], 0)
        self.assertEqual(len(p["rows"]), 3)
