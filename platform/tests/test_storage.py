import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import app
from storage import DEMO_PW, db, init


class Deployment(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(
            os.environ,
            BFI_DB=str(Path(folder.name) / "demo.db"),
            BFI_DEMO="0",
            BFI_MANAGER_PASSWORD="M" * 24,
            BFI_ADMIN_PASSWORD="A" * 24,
            BFI_CUSTOMER_PASSWORD="C" * 24,
            BFI_ANALYST_PASSWORD="F" * 24,
        )
        env.start()
        self.addCleanup(env.stop)

    def test_protected(self):
        with TestClient(app, base_url="https://testserver") as client:
            self.assertEqual(
                client.get("/api/session").json(),
                {"demo": False, "user": None, "bundle": False},
            )
            self.assertEqual(client.get("/api/demo/manager").status_code, 404)
            self.assertEqual(client.get("/api/project.zip").status_code, 404)

            def login(password):
                return client.post(
                    "/api/login",
                    json={
                        "portal": "user",
                        "username": "customer",
                        "password": password,
                    },
                    headers={"X-BFI": "1"},
                )

            self.assertEqual(login(DEMO_PW["customer"]).status_code, 401)
            r = login("C" * 24)
            self.assertEqual(r.status_code, 200)
            for attr in ("secure", "httponly", "samesite=strict"):
                self.assertIn(attr, r.headers["set-cookie"].lower())
            self.assertEqual(client.get("/api/events").status_code, 200)
            headers = {"X-BFI": "1"}
            data = {"password": "C" * 24, "replacement": "new secure synthetic example"}
            client.post("/api/password", json=data, headers=headers).raise_for_status()
            self.assertEqual(login(data["password"]).status_code, 401)
            login(data["replacement"]).raise_for_status()
            with db() as c:
                self.assertNotIn(
                    data["replacement"],
                    str([tuple(x) for x in c.execute("SELECT * FROM audit")]),
                )
        os.environ["BFI_DEMO"] = "1"
        with self.assertRaises(RuntimeError):
            init()

    def test_missing_secret(self):
        os.environ["BFI_ADMIN_PASSWORD"] = ""
        with self.assertRaises(RuntimeError):
            init()

    def test_reopen_and_rollback(self):
        os.environ["BFI_DEMO"] = "1"
        init()
        with db() as c:
            original = c.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        with self.assertRaises(RuntimeError), db(True) as c:
            c.execute("UPDATE users SET active=0 WHERE username='analyst'")
            raise RuntimeError("test rollback")
        init()
        with db() as c:
            self.assertEqual(
                c.execute("SELECT COUNT(*) FROM events").fetchone()[0], original
            )
            self.assertEqual(
                c.execute(
                    "SELECT active FROM users WHERE username='analyst'"
                ).fetchone()[0],
                1,
            )
