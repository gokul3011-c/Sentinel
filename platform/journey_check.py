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

from storage import DEMO_PW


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
    widths = [320, 375, 425, 740, 741, 768, 1024, 1440]

    def responsive(p, name):
        for w in widths:
            p.set_viewport_size({"width": w, "height": 880})
            p.wait_for_timeout(90)
            assert p.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            ), (name, w, p.evaluate("document.documentElement.scrollWidth"))
            if p.locator(".careNav").count():
                assert p.locator(".careNav button").evaluate_all(
                    "xs=>xs.length===4&&xs.every(x=>x.offsetWidth>=x.scrollWidth-1 && x.getBoundingClientRect().right<=window.innerWidth+1)"
                ), (name, w)
                nav = p.locator(".careNav button").evaluate_all(
                    "buttons => buttons.map(b=>b.getBoundingClientRect().toJSON())"
                )
                if w > 740:
                    assert len({r["x"] for r in nav}) == 1
                    assert len({r["y"] for r in nav}) == 4
                    assert nav[0]["right"] <= p.locator("main").bounding_box()["x"]
                else:
                    assert len({r["y"] for r in nav}) == 1 and nav[0]["bottom"] == 880
                if name == "transactions":
                    assert p.locator("article").evaluate_all("""rows=>rows.every(row=>{
                       const cells = Array.from(row.children).slice(0,6).map(c=>c.getBoundingClientRect());
                       const score=cells[3];
                       return score.width>0 && score.left>=0 && score.right<=innerWidth &&
                         cells.every((b,i)=>i===3||b.right<=score.left||b.left>=score.right||
                             b.bottom<=score.top||b.top>=score.bottom)
                    })"""), (w, "score overlap")
            if w in (375, 768, 1440):
                shot(p, name + str(w))
        print("PASS responsive", name, widths, flush=True)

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
            t.set_default_timeout(6500)
            t.goto(base + "/login/" + portal)
            click(t, "Fill " + user)
            click(t, "Sign in")
            expect(t.locator(".hello")).to_contain_text("Good")
            expect(t.locator(".skeleton")).to_have_count(0)
            return t

        def verify_scores(page, customer=False):
            records = page.request.get(base + "/api/events").json()
            scores = {f"TX-{48000 + r['id']}": r["score"] for r in records}
            if customer:
                assert (
                    page.locator(".payHead span").all_inner_texts()[3] == "Risk score"
                )
                assert (
                    page.locator(".payHead span").all_inner_texts()[4]
                    == "Payment channel"
                )
                channels = {
                    f"TX-{48000 + r['id']}": r["channel"] or "Unknown" for r in records
                }
                rows = page.locator("article.payLine")
                assert (
                    rows.first.evaluate("e=>getComputedStyle(e).padding") == "16px 24px"
                )
                assert (
                    rows.first.evaluate("e=>parseFloat(getComputedStyle(e).fontSize)")
                    > 14
                )
            else:
                rows = page.locator(".listing tbody tr")
                expect(rows.first).to_be_visible()
                columns = page.locator(".listing th").all_inner_texts()
                assert columns[3:5] == ["Risk level", "Risk score"]
                assert rows.first.locator("td").nth(3).inner_text() in (
                    "Low",
                    "Medium",
                    "High",
                    "Critical",
                )
            for row in rows.all():
                ref = (
                    row.locator("small").first.inner_text().split()[0]
                    if customer
                    else row.locator(".txlink").inner_text()
                )
                assert float(row.locator(".riskValue b").inner_text()) == scores[ref]
                if customer:
                    assert row.locator(".payChannel").inner_text() == channels[ref]

        u = login("user", "customer")
        expect(u.locator(".careNav button[aria-current]")).to_have_text("Transactions")
        expect(u.locator("article").first).to_be_visible()
        verify_scores(u, customer=True)
        responsive(u, "transactions")
        click(u, "Switch to dark mode")
        expect(u.locator("button[aria-busy=true]")).to_have_count(0)
        shot(u, "customer-dark-wide")
        click(u, "Switch to light mode")
        click(u, "Next page")
        page_ref = u.locator("article small").first.inner_text()
        with u.expect_response("**/api/hub"):
            click(u, "Refresh transactions")
        expect(button(u, "Refresh transactions")).to_be_enabled()
        expect(u.locator("article small").first).to_have_text(page_ref)
        click(u, "Previous page")
        assert u.locator(".personal .panel").first.evaluate(
            "e=>getComputedStyle(e).animationName==='none'"
        )
        u.get_by_label("Search transactions").fill("no record")
        near(u, "No transactions match")
        u.get_by_label("Search transactions").fill("")
        u.locator(".advanced summary").click()
        u.get_by_label("Minimum INR").fill("11000000")
        near(u, "No transactions match")
        u.get_by_label("Maximum INR").fill("10")
        near(u, "Check the minimum")
        click(u, "Reset filters")
        u.get_by_label("From date").fill("2000-01-01")
        u.get_by_label("To date").fill("2000-01-02")
        near(u, "No transactions match")
        click(u, "Reset filters")
        u.get_by_label("Payment type").select_option("Mobile")
        assert all("Mobile" in row for row in u.locator("article").all_inner_texts())
        click(u, "Reset filters")
        click(u, "Statement")
        for v in ["1", "previous", "3", "6", "custom"]:
            u.get_by_label("Statement period").select_option(v)
        u.get_by_label("Statement period").select_option("3")
        with u.expect_download() as dl:
            click(u, "Download PDF")
        assert dl.value.path().read_bytes().startswith(b"%PDF")
        u.keyboard.press("Escape")
        u.get_by_label("Approval status").select_option("Approved")
        u.locator("article button.link").first.click()
        click(u, "Report payment")
        u.get_by_label("What happened?").fill(
            "Synthetic customer did not recognise this transfer"
        )
        click(u, "Confirm report")
        near(u, "We received your submission")
        code = u.locator("dialog").get_attribute("aria-label")
        assert code.startswith("SR-")
        u.keyboard.press("Escape")
        print("PASS filters statement report keyboard reduced-motion", flush=True)
        responsive(u, "tickets")
        u.get_by_label("Search tickets").fill("none here")
        near(u, "No results match")
        u.get_by_label("Search tickets").fill(code)
        u.get_by_label("Ticket status").select_option("Submitted")
        u.get_by_label("Sort tickets").select_option("Oldest first")
        expect(u.locator(".deskRow")).to_have_count(1)
        assert 0 <= float(u.locator(".deskRow .riskValue b").inner_text()) <= 100
        u.get_by_label("Ticket status").select_option("")
        a = login("employee", "analyst")
        verify_scores(a)
        responsive(a, "employee")
        click(a, "Cases")
        verify_scores(a)
        click(a, "Customers")
        verify_scores(a)
        click(a, "Customer tickets")
        a.locator(".deskRow").filter(has_text=code).click()
        expect(a.locator("dialog .riskValue b")).to_have_text(
            a.locator(".deskRow")
            .filter(has_text=code)
            .locator(".riskValue b")
            .inner_text()
        )
        click(a, "Open investigation")
        click(a, "Start review")
        expect(a.get_by_text("Send to manager")).to_have_count(0)
        expect(a.get_by_label("Decision reason")).to_be_visible()
        click(a, "Evidence")
        expect(a.locator(".staffReport")).to_be_visible()
        a.get_by_label("Search report").fill("nonexistentphrase")
        near(a, "No matching evidence")
        a.get_by_label("Search report").fill("")
        assert a.locator("select[aria-label='Report version'] option").count() >= 2
        a.get_by_label("Report version").select_option(index=1)
        a.get_by_label("Report version").select_option(index=0)
        a.locator(".plan summary").first.click()
        expect(a.locator(".plan dd").first).to_be_visible()
        a.locator(".staffReport").scroll_into_view_if_needed()
        shot(a, "report")
        with a.expect_download() as dl:
            click(a, "Export report PDF")
        assert dl.value.path().read_bytes().startswith(b"%PDF")
        a.keyboard.press("Escape")
        a.locator(".deskRow").filter(has_text=code).click()
        a.get_by_label("Update status").select_option("Awaiting Information")
        a.get_by_label("Customer-visible update").fill("Describe this payment")
        click(a, "Post update")
        near(a, "Describe this payment")
        a.keyboard.press("Escape")
        u.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(u.locator(".deskRow")).to_contain_text("Awaiting Information")
        u.locator(".deskRow").click()
        u.get_by_label("Your reply").fill("I do not recognise it")
        u.locator("input[type=file]").set_input_files(
            {
                "name": "review.txt",
                "mimeType": "text/plain",
                "buffer": b"Sample receipt for review",
            }
        )
        click(u, "Send reply")
        near(u, "Text evidence")
        shot(u, "reply")
        u.keyboard.press("Escape")
        a.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(a.locator(".deskRow").filter(has_text=code)).to_contain_text(
            "Investigating"
        )
        a.locator(".deskRow").filter(has_text=code).click()
        a.get_by_text("Text evidence").click()
        near(a, "Sample receipt for review")
        click(a, "Open investigation")
        a.get_by_label("Decision reason").fill("Private analyst decision")
        click(a, "Mark as fraud")
        click(a, "Confirm fraud")
        expect(a.locator("dialog .status.Fraud")).to_have_text("Confirmed fraud")
        a.keyboard.press("Escape")
        click(a, "Notifications")
        click(a, "Team activity")
        near(a, "Report ready")
        a.keyboard.press("Escape")
        u.evaluate("window.dispatchEvent(new Event('focus'))")
        expect(u.locator(".deskRow")).to_contain_text("Resolved")
        u.locator(".deskRow").click()
        near(u, "Outcome · Declined")
        assert "Private analyst" not in u.locator("body").inner_text()
        u.keyboard.press("Escape")
        print(
            "PASS versions export team alerts information evidence resolution isolation",
            flush=True,
        )
        click(u, "Profile")
        u.get_by_label("Preferred name").fill("Ari")
        u.get_by_label("Compact payment list").check()
        saving = []
        u.route("**/api/preferences", lambda route: saving.append(route), times=1)
        u.emulate_media(reduced_motion="no-preference")
        save = button(u, "Save preferences")
        save.click()
        expect(save).to_be_disabled()
        expect(save).to_have_attribute("aria-busy", "true")
        assert save.evaluate("""e=>{
            const style=getComputedStyle(e, '::after');
            return style.animationName==='pendingLine' && style.animationDelay==='0.18s'
        }""")
        saving.pop().continue_()
        expect(save).to_be_enabled()
        u.emulate_media(reduced_motion="reduce")
        expect(u.locator(".hello")).to_contain_text("Ari")
        responsive(u, "profile")
        other = login("user", "customer")
        expect(other.locator(".hello")).to_contain_text("Ari")
        click(u, "Security Centre")
        click(u, "Refresh transactions")
        expect(u.locator(".deviceEntry")).to_have_count(2)
        click(u, "Recognise")
        u.get_by_label("Confirm your password").fill("wrong value")
        click(u, "Confirm recognise")
        near(u, "Verification failed")
        u.get_by_label("Confirm your password").fill(DEMO_PW["customer"])
        click(u, "Confirm recognise")
        near(u, "Recognised ·")
        responsive(u, "security")
        u.locator(".deviceEntry").nth(1).get_by_text("Report", exact=True).click()
        u.get_by_label("Confirm your password").fill(DEMO_PW["customer"])
        click(u, "Confirm report")
        near(u, "Reported ·")
        near(u, "Device reported.")
        assert other.request.get(base + "/api/events").status == 401
        click(u, "Mark updates as read")
        expect(button(u, "Mark updates as read")).to_have_count(0)
        click(u, "My Tickets")
        expect(
            u.locator(".deskRow").filter(has_text="Unfamiliar device")
        ).to_be_visible()
        print(
            "PASS preferences recognition verification report revocation alerts",
            flush=True,
        )

        def failure(route):
            route.fulfill(status=503, body="private stack trace")

        # Keep the outage active through any background polling until Retry.
        u.route("**/api/hub", failure)
        click(u, "Refresh transactions")
        expect(u.get_by_role("alert")).to_contain_text("Please try again")
        assert "stack trace" not in u.locator("body").inner_text()
        u.unroute("**/api/hub", failure)
        click(u, "Retry")
        expect(u.get_by_role("alert")).to_have_count(0)

        held = []

        def hold(route):
            held.append(route)

        def release_hub():
            # Wait for Chromium to dispatch the intercepted request, even on a busy host.
            for _ in range(100):
                if held:
                    held.pop().continue_()
                    return
                u.wait_for_timeout(30)
            raise AssertionError("Missing held hub request")

        refresh = button(u, "Refresh transactions")
        for motion in ["reduce", "no-preference"]:
            u.emulate_media(reduced_motion=motion)
            # Changing the OS motion setting can re-enable the panel entrance.
            u.locator(".deskRow").first.evaluate("""row=> Promise.all(
                row.closest(".panel").getAnimations().map(a=>a.finished))""")
            top = u.locator(".deskRow").first.bounding_box()["y"]
            u.route("**/api/hub", hold, times=1)
            refresh.click()
            expect(refresh).to_have_attribute("aria-busy", "true")
            expect(refresh).to_be_disabled()
            expect(u.locator(".skeleton")).to_have_count(0)
            assert u.locator(".deskRow").first.bounding_box()["y"] == top
            icon = refresh.locator("svg")
            if motion == "reduce":
                assert icon.evaluate("e=>getComputedStyle(e).animationName") == "none"
            else:
                assert icon.evaluate("e=>getComputedStyle(e).animationDelay") == "0.18s"
                assert icon.evaluate("e=>getComputedStyle(e).animationName") == "spin"
            release_hub()
            expect(refresh).to_be_enabled()
            expect(refresh).to_have_attribute("aria-busy", "false")
        u.route("**/api/hub", hold, times=1)
        u.reload()
        expect(u.locator(".skeleton")).to_be_visible()
        release_hub()
        expect(u.locator(".skeleton")).to_have_count(0)
        print("PASS loading sanitized failure retry", flush=True)
        m = login("manager", "manager")
        verify_scores(m)
        responsive(m, "manager")
        click(m, "Model evaluation")
        near(m, "Offline model comparison")
        result = m.request.get(base + "/api/research").json()["current"]
        near(m, result["selected"])
        expect(m.locator(".research svg")).to_have_count(2)
        m.get_by_label("Validation cut").fill("99")
        near(m, "Preview cut · 0.99")
        if result["thresholds"][-1]["precision"] is None:
            near(m, "Precision Unavailable")
        m.locator(".research summary").first.click()
        expect(m.locator(".research table").nth(1).locator("tbody tr")).to_have_count(
            len(result["models"])
        )
        m.locator(".research").evaluate("e=>e.scrollIntoView()")
        responsive(m, "experiment")
        m.locator(".curves").evaluate("e=>e.scrollIntoView({block:'center'})")
        shot(m, "curves")
        print("PASS manager curves slider comparison", flush=True)
        ad = login("admin", "admin")
        responsive(ad, "admin")
        click(ad, "Transactions")
        verify_scores(ad)
        click(ad, "Customer tickets")
        ad.locator(".deskRow").filter(has_text=code).click()
        near(ad, "Original submission")
        expect(ad.get_by_label("Update status")).to_have_count(0)
        assert not errors, errors
        print("PASS read-only admin and no page exceptions", flush=True)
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
