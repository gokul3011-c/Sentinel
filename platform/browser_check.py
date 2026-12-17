"""End-to-end smoke and regression suite against a temporary demo server."""

import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from storage import DEMO_PW


def check(base):
    screenshots = os.getenv("BFI_SCREENSHOTS")
    errors = []
    with sync_playwright() as p:
        binary = (
            os.getenv("BFI_CHROME")
            or shutil.which("chromium")
            or shutil.which("google-chrome")
        )
        browser = p.chromium.launch(executable_path=binary)

        def new_page(portal, width=1400):
            t = browser.new_page(viewport={"width": width, "height": 940})
            t.set_default_timeout(4500)
            t.on("pageerror", lambda e: errors.append(str(e)))
            t.on(
                "response",
                lambda r: (
                    errors.append(f"{r.status} {r.url}") if r.status >= 400 else None
                ),
            )
            t.goto(base + "/login/" + portal, wait_until="networkidle")
            expect(t.get_by_role("navigation").get_by_role("link")).to_have_count(4)
            assert t.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
            snap(t, "login-" + portal)
            if portal == "employee":
                for w in (320, 390, 768, 1024, 1400):
                    t.set_viewport_size({"width": w, "height": 820})
                    assert t.evaluate(
                        "document.documentElement.scrollWidth<=window.innerWidth"
                    ), w
                t.set_viewport_size({"width": width, "height": 940})
            name = {
                "manager": "manager",
                "employee": "analyst",
                "user": "customer",
                "admin": "admin",
            }[portal]
            click(t, "Fill " + name)
            expect(t.get_by_label("Username")).to_have_value(name)
            expect(t.get_by_label("Password", exact=True)).to_have_value(DEMO_PW[name])
            click(t, "Sign in")
            expect(
                t.get_by_role(
                    "heading",
                    name={
                        "user": "My transactions",
                        "admin": "User access",
                        "employee": "Transactions",
                        "manager": "Risk overview",
                    }[portal],
                    exact=True,
                )
            ).to_be_visible()
            return t

        def snap(t, label):
            if screenshots:
                t.screenshot(
                    path=str(Path(screenshots) / (label + ".png")),
                    animations="disabled",
                )

        def click(t, name):
            t.get_by_role("button", name=name, exact=True).click()

        def visible(t, txt):
            expect(t.get_by_text(txt, exact=True).first).to_be_visible()

        t = new_page("employee")
        click(t, "Customers")
        visible(t, "Recent payment counts")
        t.get_by_text("What triggers a review?").click()
        expect(t.get_by_text("Frequency uses", exact=False)).to_be_visible()
        t.get_by_text("What triggers a review?").click()
        snap(t, "customer-profile")
        t.get_by_role("combobox", name="Customer account").select_option("A001")
        expect(t.locator("tbody tr").first).to_contain_text("A001")
        expect(t.get_by_text("Model evaluation")).to_have_count(0)
        expect(t.get_by_text("Overview")).to_have_count(0)
        employee = t
        t = new_page("manager")
        expect(t.locator(".cell")).to_have_count(42)
        t.locator(".cell:enabled").first.click()
        expect(t.locator(".cell[aria-pressed=true]")).to_have_count(1)
        t.evaluate("window.scrollTo(0,0)")
        click(t, "Switch to dark mode")
        t.reload(wait_until="networkidle")
        expect(t.locator("html")).to_have_attribute("data-theme", "dark")
        snap(t, "manager-dark")
        t.locator(".riskLegend button").nth(2).click()
        t.locator("tbody .txlink").first.click()
        meter = t.get_by_role("meter", name="Transaction risk")
        expect(meter).to_be_visible()
        assert 70 <= float(meter.get_attribute("aria-valuenow")) < 90
        snap(t, "gauge-dark")
        click(t, "Re-run investigation")
        expect(t.get_by_text("The score matches", exact=False)).to_be_visible()
        click(t, "Close")
        t.locator("tbody .txlink").first.click()
        for width in (320, 390, 768):
            t.set_viewport_size({"width": width, "height": 844})
            assert t.locator("dialog").evaluate("e=>e.scrollWidth<=e.clientWidth"), (
                width
            )
            if width == 390:
                snap(t, "gauge-mobile")
        t.set_viewport_size({"width": 1400, "height": 940})
        click(t, "Close")
        click(t, "Overview")
        expect(t.locator(".cell")).to_have_count(42)
        for w in (320, 390, 768, 1024, 1400):
            t.set_viewport_size({"width": w, "height": 940})
            assert t.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            ), w
            if w in (390, 1400):
                snap(t, "dashboard" + str(w))
        t.get_by_label("Date range").select_option("1")
        t.get_by_label("Chart metric").select_option("value")
        t.get_by_label("Date range").select_option("7")
        t.locator(".riskLegend button").last.click()
        expect(t.get_by_label("Risk level", exact=True)).to_have_value("Critical")
        search = t.get_by_role("searchbox")
        search.fill("zzznoaccount")
        visible(t, "No transactions match this view.")
        click(t, "Reset")
        click(t, "Next page")
        click(t, "Previous page")
        expect(t.get_by_text("Simulate transaction")).to_have_count(0)
        click(t, "Model evaluation")
        visible(t, "Classification results")
        snap(t, "evaluation-dark")
        t.get_by_label("Test threshold").select_option("90")
        expect(t.locator(".picked")).to_contain_text("90")
        click(t, "Switch to light mode")
        snap(t, "evaluation")
        for width in (320, 390, 768, 1024):
            t.set_viewport_size({"width": width, "height": 900})
            assert t.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            ), width
        print("Manager passed")
        manager = t
        t = employee
        click(t, "Import data")
        file = t.get_by_label("Transaction file")
        file.set_input_files("web/public/example.csv")
        click(t, "Preview file")
        visible(t, "Confirm import")
        snap(t, "import-preview")
        click(t, "Confirm import")
        expect(t.get_by_text("Import complete", exact=False)).to_be_visible()
        t.locator("tbody tr .txlink").last.click()
        visible(t, "Why this was flagged")
        click(t, "Close")
        file.set_input_files("web/public/example.json")
        click(t, "Preview file")
        click(t, "Cancel preview")
        click(t, "Transactions")
        click(t, "Simulate transaction")
        t.get_by_role("combobox", name="Scenario").select_option(
            label="Account takeover"
        )
        snap(t, "simulation")
        click(t, "Run simulation")
        visible(t, "95 / 100")
        visible(t, "Why this was flagged")
        expect(t.get_by_role("meter")).to_have_attribute("aria-valuenow", "95")
        visible(t, "Mobile")
        visible(t, "95th percentile")
        snap(t, "gauge-light")
        click(t, "Evidence")
        snap(t, "evidence")
        case = t.locator("dialog h2").first.inner_text().split()[-1]
        click(t, "Risk score")
        expect(t.locator(".factor").first).to_contain_text(
            "Transaction frequency · 25%"
        )
        expect(t.locator(".factor").last).to_contain_text(
            "Unusual transaction time · 10%"
        )
        expect(t.locator(".factor")).to_have_count(6)
        t.locator(".breakdown").scroll_into_view_if_needed()
        snap(t, "scoring")
        click(t, "Network")
        visible(t, "D999")
        click(t, "Start review")
        n = t.get_by_label("Decision reason")
        expect(t.get_by_text("Mark as fraud")).to_be_disabled()
        n.fill("Confirmed in synthetic callback")
        click(t, "Mark as fraud")
        click(t, "Confirm fraud")
        expect(t.locator("dialog .status")).to_have_text("Confirmed fraud")
        click(t, "Close")
        t.reload(wait_until="networkidle")
        click(t, case)
        click(t, "History")
        visible(t, "Confirmed in synthetic callback")
        t.keyboard.press("Escape")
        click(t, "Network intelligence")
        expect(t.locator(".graph")).to_be_visible()
        t.locator(".graph button").nth(2).click()
        snap(t, "network")
        click(t, "Burst analysis")
        expect(t.get_by_text("₹39,100 · 23 transfers")).to_be_visible()
        click(t, "₹15,000 risk example")
        expect(t.get_by_role("meter")).to_have_attribute("aria-valuenow", "98")
        assert t.locator(".pointsTitle strong").all_inner_texts() == [
            "+25 pts",
            "+20 pts",
            "+20 pts",
            "+15 pts",
            "+10 pts",
            "+8 pts",
        ]
        snap(t, "example-six")
        for width in (320, 390, 768, 1440):
            t.set_viewport_size({"width": width, "height": 900})
            assert t.locator("dialog").evaluate("e=>e.scrollWidth<=e.clientWidth")
            if width == 390:
                t.locator(".factor").nth(3).scroll_into_view_if_needed()
                snap(t, "example-mobile")
        t.keyboard.press("Escape")
        click(t, "Varying amounts")
        click(t, "Analyze burst")
        expect(t.locator(".bars div")).to_have_count(12)
        click(t, "Cases")
        t.locator("tbody tr").filter(has_text="Open").first.locator(".txlink").click()
        referral = t.locator("dialog h2").first.inner_text().split()[-1]
        click(t, "Start review")
        t.get_by_label("Decision reason").fill("Escalation for independent review")
        snap(t, "employee-escalate")
        click(t, "Send to manager")
        click(t, "Confirm escalation")
        visible(t, "Awaiting bank manager review")
        expect(t.get_by_text("Clear case")).to_have_count(0)
        click(t, "Close")
        print("Employee passed")
        c = new_page("user", 390)
        expect(c.locator("article .approval").first).to_have_text("Declined")
        snap(c, "customer")
        c.get_by_label("Approval status").select_option("Declined")
        expect(c.locator("article").first).to_contain_text(case)
        assert "synthetic callback" not in c.locator("body").inner_text()
        assert "Model evaluation" not in c.locator("body").inner_text()
        click(c, "Switch to dark mode")
        c.get_by_label("Approval status").select_option("")
        snap(c, "customer-dark")
        click(c, "Payment notifications")
        c.locator(".noticeEntry").filter(has_text=case).click()
        expect(c.get_by_text("Send approval ticket")).to_be_disabled()
        c.get_by_role("checkbox").check()
        c.locator("textarea").fill("I confirm the synthetic transfer")
        snap(c, "customer-appeal")
        click(c, "Send approval ticket")
        expect(c.get_by_text("Sent to bank manager", exact=False)).to_be_visible()
        click(c, "Close")
        manager.set_viewport_size({"width": 1400, "height": 940})
        click(manager, "Cases")
        click(manager, "Review tickets")
        expect(manager.locator(".queueItem")).to_have_count(2)
        snap(manager, "manager-queue")
        manager.locator(".queueItem").filter(has_text=referral).click()
        visible(manager, "Escalation for independent review")
        manager.get_by_label("Decision reason").fill("Device verified by manager")
        click(manager, "Approve payment")
        click(manager, "Confirm approval")
        visible(manager, "Payment approved. The customer has been notified.")
        click(manager, "Close")
        manager.locator(".queueItem").filter(has_text=case).click()
        visible(manager, "I confirm the synthetic transfer")
        manager.get_by_label("Decision reason").fill(
            "Authorization independently confirmed"
        )
        snap(manager, "manager-appeal")
        click(manager, "Approve payment")
        click(manager, "Confirm approval")
        visible(manager, "Payment approved. The customer has been notified.")
        click(manager, "Close")
        visible(manager, "No tickets waiting in this queue.")
        click(c, "Refresh transactions")
        visible(c, "Payment approved by manager")
        expect(c.locator("article").filter(has_text=case)).to_contain_text("Approved")
        assert (
            "Authorization independently confirmed"
            not in c.locator("body").inner_text()
        )
        snap(c, "customer-approved")
        click(c, "Sign out")
        click(c, "Fill customer2")
        click(c, "Sign in")
        expect(c.get_by_text("Account A001", exact=False)).to_be_visible()
        for width in (320, 390, 768, 1400):
            c.set_viewport_size({"width": width, "height": 900})
            assert c.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            ), width
        snap(c, "customer-wide")
        print("Customer passed")
        a = new_page("admin")
        click(a, "Audit log")
        visible(a, "Authorization independently confirmed")
        click(a, "User access")
        visible(a, "User · Active")
        snap(a, "admin")
        a.locator(".userrow").filter(
            has=a.locator("b", has_text=re.compile(r"· customer2$"))
        ).get_by_text("Disable access").click()
        click(a, "Confirm")
        visible(a, "User · Disabled")
        click(a, "Enable access")
        click(a, "Confirm")
        visible(a, "User · Active")
        print("Administrator passed: audit, suspend, reactivate")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api:app",
                "--port",
                str(port),
                "--log-level",
                "error",
            ],
            env=dict(
                os.environ, BFI_DB=str(Path(tmp) / "browser.sqlite"), BFI_DEMO="1"
            ),
        )
        try:
            for _ in range(150):
                if server.poll() is not None:
                    raise RuntimeError("Test server failed")
                try:
                    with urlopen(base + "/api/health", timeout=1) as r:
                        if r.status == 200:
                            break
                except OSError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Timed out starting the test server")
            check(base)
        finally:
            server.terminate()
            server.wait(timeout=10)
