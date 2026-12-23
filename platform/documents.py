"""Fixed-layout statements and staff case records. Money stays in integer paise."""

import io
import textwrap
from datetime import datetime, time, timedelta, timezone

from fastapi import HTTPException, Response
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from storage import payment_channel

IST = timezone(timedelta(hours=5, minutes=30))


def money(value):
    return f"{value // 100:,}.{value % 100:02d}"


class Document:
    def __init__(self, title, ref):
        self.stream = io.BytesIO()
        self.pdf = Canvas(self.stream, pagesize=A4)
        self.pdf.setTitle(title)
        self.title, self.ref = title, ref
        self.page()

    def text(self, x, y, label, size=10, bold=False, color="#142443", right=False):
        p = self.pdf
        p.setFillColor(HexColor(color))
        p.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        (p.drawRightString if right else p.drawString)(
            x, y, str(label).replace("₹", "INR ").replace("≥", ">=").replace("≤", "<=")
        )

    def page(self):
        p = self.pdf
        if hasattr(self, "y"):
            p.showPage()
        p.setFillColor(HexColor("#112449"))
        p.rect(0, 750, 596, 94, fill=1, stroke=0)
        self.text(35, 811, "SENTINEL     /     SYNTHETIC BANKING", 10, True, "#98C6FF")
        self.text(35, 777, self.title, 20, True, "#ffffff")
        self.text(559, 779, self.ref, 10, True, "#ffffff", True)
        self.text(
            35,
            28,
            "Confidential   /   Synthetic data only   /   Times in IST",
            9,
            color="#405674",
        )
        self.text(559, 28, f"Page {p.getPageNumber()}", 9, True, right=True)
        self.y = 720

    def line(self, value, bold=False):
        for line in textwrap.wrap(str(value), width=76 if bold else 86):
            if self.y < 60:
                self.page()
            self.text(35, self.y, line, 10, bold, "#2454AE" if bold else "#172F51")
            self.y -= 16

    def deliver(self):
        self.pdf.save()
        return Response(
            self.stream.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{self.ref}.pdf"'},
        )


def statement(c, u, start, end, now, ref):
    if (
        start > end
        or end > datetime.fromtimestamp(now, IST).date()
        or (end - start).days > 365
    ):
        raise HTTPException(422, "Select up to 366 days ending today or earlier.")

    def epoch(day):
        return int(datetime.combine(day, time.min, IST).timestamp())

    rows = c.execute(
        """SELECT e.id,e.ts,e.amount,e.recipient,cs.status,e.account,d.account AS target,
        json_extract(e.payload,'$.channel') AS channel FROM events e
        LEFT JOIN transfers t ON t.event_id=e.id LEFT JOIN users d ON d.username=t.payee
     LEFT JOIN cases cs ON cs.event_id=e.id WHERE (e.account=? OR t.payee=?) AND e.ts>=? AND e.ts<? ORDER BY e.ts,e.id""",
        (u["account"], u["username"], epoch(start), epoch(end + timedelta(days=1))),
    ).fetchall()
    if not rows:
        raise HTTPException(404, "No transactions in that period.")
    doc = Document("Transaction statement", ref)
    doc.line(
        f"{u['name']}    /    Account **{u['account'][-2:]}    /    INR    /    Generated {datetime.fromtimestamp(now, IST):%d %b %Y %H:%M}",
        True,
    )
    doc.line(f"Period {start} to {end}    /    {len(rows)} transfers")
    posted = [r for r in rows if r["status"] in (None, "Cleared")]
    debit = sum(r["amount"] for r in posted if r["account"] == u["account"])
    credit = sum(r["amount"] for r in posted if r["account"] != u["account"])
    doc.line(
        f"Approved debits INR {money(debit)}    /    Approved credits INR {money(credit)}",
        True,
    )
    doc.line(
        "Only approved transfers count toward totals. Pending and declined amounts are for reference. No real funds move."
    )

    def header():
        doc.y -= 9
        for x, title in zip(
            [35, 139, 207, 287, 382, 559],
            [
                "Date and time",
                "Reference",
                "Direction",
                "Status",
                "Channel",
                "Amount (INR)",
            ],
            strict=True,
        ):
            doc.text(x, doc.y, title, 9, True, "#2556AC", x == 559)
        doc.y -= 19

    header()
    for j, row in enumerate(rows):
        if doc.y < 58:
            doc.page()
            header()
        if j % 2 == 0:
            doc.pdf.setFillColor(HexColor("#F0F5FF"))
            doc.pdf.rect(30, doc.y - 5, 535, 18, stroke=0, fill=1)
        status = {None: "Approved", "Cleared": "Approved", "Fraud": "Declined"}.get(
            row["status"], "Pending review"
        )
        values = [
            datetime.fromtimestamp(row["ts"], IST).strftime("%d %b %Y %H:%M"),
            f"TX-{48000 + row['id']}",
            (
                "From " + row["account"]
                if row["account"] != u["account"]
                else "To " + (row["target"] or row["recipient"])
            ),
            status,
            payment_channel(row["channel"], row["id"]),
            money(row["amount"]),
        ]
        for x, v in zip([35, 139, 207, 287, 382, 559], values, strict=True):
            doc.text(x, doc.y, v, 9, right=x == 559)
        doc.y -= 19
    return doc.deliver()
