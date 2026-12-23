"""End-to-end smoke and regression suite against a temporary demo server."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def check(base):
    directory = os.getenv("BFI_SCREENSHOTS")

    def shot(p, name):
        if directory:
            Path(directory).mkdir(exist_ok=True, parents=True)
            p.screenshot(
                path=str(Path(directory) / (name + ".png")), animations="disabled"
            )

    def button(p, name):
        return p.get_by_role("button", name=name, exact=True)

    def click(p, name):
        button(p, name).click()

    def near(p, text):
        expect(p.get_by_text(text, exact=False).first).to_be_visible()

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("BFI_CHROME")
            or shutil.which("chromium")
            or shutil.which("google-chrome")
        )
        print("Chromium", browser.version, flush=True)

        def login(portal, user):
            t = browser.new_page(
                viewport={"width": 1440, "height": 880}, reduced_motion="reduce"
            )
            t.on("pageerror", lambda e: errors.append(str(e)))
            t.set_default_timeout(12000)
            t.goto(base + "/login/" + portal)
            click(t, "Fill " + user)
            click(t, "Sign in")
            expect(t.locator(".hello")).to_contain_text("Good")
            expect(t.locator(".skeleton")).to_have_count(0)
            return t

        def sweep(p, name):
            for w in (320, 375, 740, 741, 768, 1024, 1440):
                p.set_viewport_size({"width": w, "height": 900})
                p.wait_for_timeout(90)
                assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                    name,
                    w,
                )
                assert p.locator(
                    "dialog,.paymentField,.hintHead,.personal .payLine,.importTotals"
                ).evaluate_all("es=>es.every(e=>e.scrollWidth<=e.clientWidth+1)"), (
                    name,
                    w,
                    "overflow",
                )
                if w in [320, 375, 768, 1440]:
                    shot(p, name + str(w))
            print("PASS layouts", name)

        u = login("user", "customer")
        click(u, "Send money")
        u.get_by_label("Recipient", exact=True).select_option("customer2")
        u.get_by_label("Amount (₹)", exact=True).fill("100000")
        help_button = button(u, "Help for Amount (₹)")
        help_button.focus()
        expect(u.get_by_role("tooltip")).to_contain_text("realistic")
        u.keyboard.press("Escape")
        expect(u.get_by_role("tooltip")).to_have_count(0)
        expect(u.locator("dialog")).to_be_visible()
        help_button.click()
        expect(u.get_by_role("tooltip")).to_be_visible()
        sweep(u, "send")
        help_button.hover()
        expect(u.get_by_role("tooltip")).to_be_visible()
        shot(u, "customerHint")
        click(u, "Review transfer")
        near(u, "₹1,00,000")
        click(u, "Edit details")
        click(u, "Review transfer")
        shot(u, "confirmation")
        click(u, "Confirm transfer")
        near(u, "Transfer submitted")
        ref = u.locator(".receipt small").first.inner_text()
        click(u, "Back to transactions")
        row = u.locator("article").filter(has_text=ref)
        expect(row).to_contain_text("Pending review")
        expect(row).to_contain_text("UPI")
        b = login("user", "customer2")
        incoming = b.locator("article").filter(has_text=ref)
        expect(incoming).to_contain_text("From Aarav")
        expect(incoming).to_contain_text("Pending review")
        sweep(b, "incoming")
        click(b, "View " + ref)
        near(b, "No credit has been posted")
        expect(b.get_by_text("Report payment", exact=True)).to_have_count(0)
        b.keyboard.press("Escape")
        print("PASS sender, recipient, channel, held status", ref)
        a = login("employee", "analyst")
        m = login("manager", "manager")
        click(m, "Transactions")
        for p in a, m:
            scope = p.get_by_label("Flag status")
            expect(scope).to_have_value("flagged")
            expect(button(p, ref)).to_be_visible()
            expect(p.locator("tbody")).not_to_contain_text("Unflagged")
            expect(p.locator("tbody tr").first).to_contain_text("UPI")
            scope.select_option("clear")
            expect(button(p, ref)).to_have_count(0)
            p.get_by_label("Risk level", exact=True).select_option("Low")
            expect(p.locator("tbody")).to_contain_text("Unflagged")
            p.locator(".txlink").first.click()
            expect(p.locator(".flowSteps")).to_contain_text("risk score is low")
            if p == a:
                p.locator(".progressCard").screenshot(
                    path=str(Path(directory) / "low.png")
                ) if directory else None
            p.keyboard.press("Escape")
            scope.select_option("")
            click(p, "Reset")
            expect(scope).to_have_value("flagged")
            expect(button(p, ref)).to_be_visible()
        sweep(a, "flags")
        click(a, "Simulate transaction")
        tip = button(a, "Help for Amount (₹)")
        tip.hover()
        expect(a.get_by_role("tooltip")).to_contain_text("realistic")
        sweep(a, "simulator")
        tip.hover()
        expect(a.get_by_role("tooltip")).to_be_visible()
        shot(a, "employeeHint")
        a.keyboard.press("Escape")
        if a.locator("dialog").count():
            click(a, "Close")
        print("PASS employee and manager filters, low review, hover")
        click(a, "Import data")
        f = a.get_by_label("Transaction file")
        f.set_input_files(
            {
                "name": "demo.csv",
                "mimeType": "text/csv",
                "buffer": b"payer,amount,payee,method,note\nA004,825,R004,upi,food\nA002,,R002,Web\nA005,125,R005,,",
            }
        )
        click(a, "Preview file")
        near(a, "Check INR amount")
        near(a, "Mobile (demo)")
        near(a, "₹950")
        a.locator(".sourceData summary").click()
        expect(a.locator(".sourceData tbody tr")).to_have_count(3)
        expect(a.locator(".sourceData tbody")).to_contain_text("Unknown")
        a.locator(".sourceData summary").click()
        a.locator(".importTotals").scroll_into_view_if_needed()
        sweep(a, "mixed")
        a.locator(".importResults").evaluate("e=>e.scrollIntoView({block:'center'})")
        shot(a, "importRows")
        a.set_viewport_size({"width": 375, "height": 850})
        a.locator(".importResults").evaluate("e=>e.scrollIntoView({block:'center'})")
        shot(a, "importMobile")
        assert a.locator(".importResults").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
        a.set_viewport_size({"width": 1440, "height": 900})
        click(a, "Confirm import")
        near(a, "2 payments saved")
        expect(a.locator(".importResults .txlink")).to_have_count(2)
        f.set_input_files(
            {
                "name": "alternate.csv",
                "mimeType": "text/csv",
                "buffer": b"first,second,third\nTom,30,Alice",
            }
        )
        click(a, "Preview file")
        expect(button(a, "Confirm import")).to_be_disabled()
        fields = a.locator(".mapGrid select")
        for n, k in enumerate(["0", "2", "1"]):
            fields.nth(n).select_option(k)
        a.get_by_label("Assign unfamiliar IDs", exact=False).check()
        click(a, "Update preview")
        near(a, "2 demo IDs assigned")
        expect(button(a, "Confirm import")).to_be_enabled()
        print("PASS mixed batch, original fields, partial import and manual mapping")
        admin = login("admin", "admin")
        click(admin, "Transactions")
        expect(
            admin.locator(".listing th").filter(has_text="Payment channel")
        ).to_be_visible()
        expect(admin.locator(".listing tbody")).not_to_contain_text("Unknown")
        assert not errors, errors
        print("PASS admin, no JS exceptions")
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
            for _ in range(400):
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
