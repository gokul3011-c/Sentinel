import React, { useState } from "react";
import {
  ArrowRight,
  Bell,
  ChevronRight,
  Clock3,
  Inbox,
  ShieldCheck,
  Ticket,
  CheckCircle2,
  ShieldAlert,
} from "lucide-react";
import { Dialog, Pill, RiskScore, rupees, tx, when } from "./base";
import { Alerts } from "./Reports";

function NotificationPanel({ close, sections, footer }) {
  const [index, setIndex] = useState(0);
  return (
    <Dialog title="Notifications" close={close}>
      <div className="notificationPanel">
        <div
          className="notificationSwitch"
          role="group"
          aria-label="Notification category"
        >
          {sections.map(({ label, count }, i) => (
            <button
              key={label}
              aria-pressed={index === i}
              onClick={() => setIndex(i)}
            >
              {label}
              {count > 0 && <span>{count}</span>}
            </button>
          ))}
        </div>
        <div
          key={index}
          className="notificationFeed"
          role="region"
          aria-label={sections[index].label}
          tabIndex={0}
        >
          {sections[index].content}
        </div>
        {index === 0 && footer}
      </div>
    </Dialog>
  );
}

export function StaffNotifications({ cases, waiting, open, go, close, days }) {
  return (
    <NotificationPanel
      close={close}
      sections={[
        {
          label: "Active cases",
          count: cases.length,
          content: (
            <>
              {waiting > 0 && (
                <button
                  className="reviewShortcut"
                  onClick={() => go("Manager review")}
                >
                  <Inbox size={18} />
                  Manager review · {waiting} waiting <ChevronRight size={17} />
                </button>
              )}
              <div className="feedHeading">
                <b>{cases.length ? "Latest active cases" : "Active cases"}</b>
                <span>
                  Last {days} {+days === 1 ? "day" : "days"}
                </span>
              </div>
              {cases.slice(0, 5).map((e) => (
                <button
                  className="feedRow caseRow"
                  key={e.id}
                  onClick={() => open(e)}
                >
                  <span className="feedText">
                    <b>{tx(e.id)}</b>
                    <small>
                      {e.channel} · {when(e.ts)} IST
                    </small>
                  </span>
                  <strong className="feedAmount">{rupees(e.amount)}</strong>
                  <Pill band={e.band} />
                  <RiskScore score={e.score} labeled />
                  <ChevronRight className="feedArrow" size={17} />
                </button>
              ))}
              {!cases.length && (
                <p className="feedEmpty">
                  <CheckCircle2 size={24} />
                  No active cases in this period.
                </p>
              )}
            </>
          ),
        },
        { label: "Team activity", content: <Alerts open={open} go={go} /> },
      ]}
      footer={
        <button className="feedFooter" onClick={() => go("Cases", "active")}>
          View all active cases <ArrowRight size={16} />
        </button>
      }
    />
  );
}

export function CustomerNotifications({
  close,
  notices,
  payment,
  show,
  noticeText,
  updates,
  go,
}) {
  return (
    <NotificationPanel
      close={close}
      sections={[
        {
          label: "Payments",
          count: notices.filter((n) => !n.read_at).length,
          content: (
            <>
              <div className="feedHeading">
                <b>Payment notifications</b>
              </div>
              {notices.map((n) => {
                const e = payment(n.event_id);
                const Icon = n.kind === "Approved" ? CheckCircle2 : ShieldAlert;
                return (
                  e && (
                    <button
                      className="feedRow paymentRow noticeEntry"
                      key={n.id}
                      onClick={() => show(n)}
                    >
                      <span
                        className={
                          "feedSymbol " +
                          (n.kind === "Approved" ? "positive" : "negative")
                        }
                      >
                        <Icon size={18} />
                      </span>
                      <span className="feedText">
                        <b>{noticeText[n.kind]}</b>
                        {!n.read_at && <em>New</em>}
                        <small>
                          {tx(e.id)} · {rupees(e.amount)} · {e.channel} ·{" "}
                          {when(n.created)} IST
                        </small>
                      </span>
                      <RiskScore score={e.score} labeled />
                      <ChevronRight className="feedArrow" size={17} />
                    </button>
                  )
                );
              })}
              {!notices.length && (
                <p className="feedEmpty">
                  <Bell size={24} />
                  No payment notifications yet.
                </p>
              )}
            </>
          ),
        },
        {
          label: "Security & tickets",
          count: updates.filter((n) => !n.opened).length,
          content: (
            <>
              <div className="feedHeading">
                <b>Security &amp; ticket updates</b>
              </div>
              {updates.map((n) => (
                <button
                  className="feedRow"
                  key={n.id}
                  onClick={() =>
                    n.ref ? go("My Tickets", n.ref) : go("Security Centre")
                  }
                >
                  <span className="feedSymbol">
                    {n.ref ? <Ticket size={18} /> : <ShieldCheck size={18} />}
                  </span>
                  <span className="feedText">
                    <b>{n.message}</b>
                    {!n.opened && <em>New</em>}
                    <small>{when(n.ts)} IST</small>
                  </span>
                  <ChevronRight className="feedArrow" size={17} />
                </button>
              ))}
              {!updates.length && (
                <p className="feedEmpty">
                  <Clock3 size={24} />
                  No security or ticket updates yet.
                </p>
              )}
            </>
          ),
        },
      ]}
    />
  );
}
