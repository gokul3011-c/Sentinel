import { CustomerNotifications } from "./Notifications";
import React, { useState } from "react";
import {
  ArrowUpRight,
  Bell,
  ChevronRight,
  ShieldAlert,
  CheckCircle2,
  Landmark,
  Clock3,
} from "lucide-react";
import {
  RiskScore,
  api,
  Dialog,
  rupees,
  tx,
  when,
  Person,
  Pager,
} from "./base";

const ticketName = (id) => "TKT-" + String(id).padStart(5, "0");
const kindLabel = {
  Appeal: "Customer appeal",
  Escalation: "Employee escalation",
};

export function Queue({ queue, completed, open }) {
  const [filter, F] = useState("All"),
    [page, P] = useState(0);
  const groups = {
    All: [...queue, ...completed],
    Pending: queue,
    Completed: completed,
    Appealed: [...queue, ...completed].filter(
      (e) => e.status === "Appealed" || e.kind === "Appeal",
    ),
    Escalated: [...queue, ...completed].filter(
      (e) => e.status === "Escalated" || e.kind === "Escalation",
    ),
  };
  const rows = groups[filter];
  const p = Math.min(page, Math.max(0, Math.ceil(rows.length / 10) - 1));
  return (
    <section className="panel managerQueue">
      <div className="queueHead">
        <h2>Review history</h2>
        <div className="queueFilters">
          {[
            ["All", "All"],
            ["Pending", "Pending"],
            ["Completed", "Completed"],
            ["Escalated", "Escalations"],
            ["Appealed", "Appeals"],
          ].map(([value, label]) => (
            <button
              key={value}
              aria-pressed={filter === value}
              onClick={() => {
                F(value);
                P(0);
              }}
            >
              {label} · {groups[value].length}
            </button>
          ))}
        </div>
      </div>
      {rows.slice(10 * p, 10 * p + 10).map((e) => (
        <button
          key={
            e.decision_id ? "review" + e.decision_id : "ticket" + e.ticket_id
          }
          className="queueItem"
          onClick={() => open(e)}
        >
          <span className="queueRef">
            <b>{e.ticket_id ? ticketName(e.ticket_id) : "Case review"}</b>
            <small>
              {tx(e.id)}
              {e.kind && " · " + e.kind}
            </small>
          </span>
          <Person e={e} />
          <span className="requestType">
            <b className={"status " + e.status}>
              {e.decision_id
                ? e.status === "Cleared"
                  ? "Approved"
                  : "Declined"
                : e.status === "Appealed"
                  ? "Customer appeal"
                  : "Employee escalation"}
            </b>
            <small>
              {e.reviewer && e.reviewer + " · "}
              {when(e.sent_at)} IST
            </small>
          </span>
          <RiskScore score={e.score} labeled />
          <strong>{rupees(e.amount)}</strong>
          <ChevronRight size={17} />
        </button>
      ))}
      {!rows.length && <p className="empty">No reviews match this filter.</p>}
      {rows.length > 10 && <Pager n={rows.length} page={p} setPage={P} />}
    </section>
  );
}

export function TicketContext({ d, role }) {
  if (!d.tickets?.length) return null;
  return (
    <div className="caseTickets">
      {[...d.tickets].reverse().map((t) => (
        <section key={t.id} className="requestNote">
          <div className="row">
            <Landmark size={16} />
            <b>
              {kindLabel[t.kind]} · {ticketName(t.id)}
            </b>
            <small>{when(t.created)} IST</small>
          </div>
          {t.kind === "Appeal" ? (
            <p>
              The customer confirms they authorized this payment and requests
              approval.
            </p>
          ) : (
            <p>Sent by {t.requester} for a manager decision.</p>
          )}
          {t.message && <blockquote>{t.message}</blockquote>}
          {t.outcome ? (
            <p>
              <b>
                {t.outcome === "Cleared"
                  ? "Approved"
                  : t.kind === "Appeal"
                    ? "Decline upheld"
                    : "Marked as fraud"}
              </b>{" "}
              · {t.reviewer} · {when(t.decided)} IST
            </p>
          ) : (
            <b>
              {role === d.workflow?.reviewer
                ? "Review the evidence before deciding."
                : d.workflow?.reviewer === "analyst"
                  ? "Awaiting employee review"
                  : "Awaiting bank manager review"}
            </b>
          )}
        </section>
      ))}
    </div>
  );
}

export function DecisionPanel({ d, role, username, done }) {
  const [note, N] = useState(""),
    [action, A] = useState(""),
    [busy, B] = useState(false),
    [err, E] = useState(""),
    [message, S] = useState("");
  const ticket = d.tickets?.find((t) => !t.outcome);
  const decidingTicket = !!ticket && role === d.workflow?.reviewer;
  const manager = role === "manager";
  const claimant =
    role === "analyst" && d.owner === username && d.status === "Review";
  const available = role === "analyst" && !ticket && d.workflow?.claimable;
  const appeal = ticket?.kind === "Appeal";
  async function commit(choice) {
    B(true);
    E("");
    S("");
    try {
      const response = decidingTicket
        ? await api("tickets/" + ticket.id + "/resolve", {
            outcome: choice,
            reason: note,
          })
        : await api("cases/" + d.id, { action: choice, note });
      await done(d.id);
      S(
        choice === "Review"
          ? "Review started."
          : choice === "Escalate"
            ? "Sent to the bank manager · " + ticketName(response.ticket_id)
            : choice === "Fraud"
              ? "Payment declined. The customer has been notified."
              : decidingTicket
                ? "Payment approved. The customer has been notified."
                : "Case cleared.",
      );
      A("");
      N("");
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <>
      {available && (
        <button
          className="primary full"
          aria-busy={busy}
          disabled={busy}
          onClick={() => commit("Review")}
        >
          Start review <ArrowUpRight size={16} />
        </button>
      )}
      {d.status === "Review" && <p>Assigned to {d.owner}</p>}
      {(decidingTicket || claimant) && (
        <section className="stack decision caseDecision">
          <h3>{manager ? "Bank manager decision" : "Employee decision"}</h3>
          <p>
            {decidingTicket
              ? appeal
                ? "Approving reverses the decline. Upholding it closes the appeal."
                : "Your decision closes this escalation and notifies the customer."
              : d.score >= 90
                ? "Decide this Critical case or send it to the bank manager if you cannot verify it."
                : "Record your findings before deciding this payment."}
          </p>
          <textarea
            aria-label="Decision reason"
            placeholder="Reason for your decision"
            maxLength={400}
            value={note}
            disabled={busy || !!action}
            onChange={(e) => N(e.target.value)}
          />
          {!action ? (
            <div className="row">
              {claimant && d.score >= 90 && (
                <button
                  className="primary"
                  disabled={
                    d.workflow?.run?.state === "Running" ||
                    note.trim().length < 4
                  }
                  onClick={() => A("Escalate")}
                >
                  <Landmark size={16} />
                  Send to manager
                </button>
              )}
              <button
                className="outline"
                disabled={
                  d.workflow?.run?.state === "Running" || note.trim().length < 4
                }
                onClick={() => A("Cleared")}
              >
                {decidingTicket ? "Approve payment" : "Clear case"}
              </button>
              <button
                className="danger"
                disabled={
                  d.workflow?.run?.state === "Running" || note.trim().length < 4
                }
                onClick={() => A("Fraud")}
              >
                {appeal ? "Uphold decline" : "Mark as fraud"}
              </button>
            </div>
          ) : (
            <div className="stack">
              <p>
                {action === "Escalate"
                  ? "Only a bank manager can decide this payment after you send it."
                  : action === "Fraud"
                    ? "The payment will be declined and the customer will receive an in-app notice."
                    : "This payment will show as approved to the customer."}
              </p>
              <div className="row">
                <button
                  className="outline"
                  disabled={busy}
                  onClick={() => A("")}
                >
                  Cancel
                </button>
                <button
                  className="primary"
                  aria-busy={busy}
                  disabled={
                    busy ||
                    d.workflow?.run?.state === "Running" ||
                    note.trim().length < 4
                  }
                  onClick={() => commit(action)}
                >
                  {busy
                    ? "Saving…"
                    : action === "Escalate"
                      ? "Confirm escalation"
                      : action === "Fraud"
                        ? appeal
                          ? "Confirm decline"
                          : "Confirm fraud"
                        : decidingTicket
                          ? "Confirm approval"
                          : "Confirm clearance"}
                </button>
              </div>
            </div>
          )}
        </section>
      )}
      {message && (
        <p role="status" className="decisionReceipt">
          {message}
        </p>
      )}
      {err && <p role="alert">{err}</p>}
    </>
  );
}

const noticeText = {
  Fraud: "Payment marked as fraud",
  Approved: "Payment approved",
  Upheld: "Decline upheld",
};
export function Inbox({
  data,
  notices,
  refresh,
  selected,
  select,
  updates,
  go,
}) {
  const [busy, B] = useState(false),
    [error, E] = useState(""),
    [authorized, C] = useState(false);
  const unread = notices.filter((n) => !n.read_at);
  const latest = unread[0];
  const payment = (id) => data.find((e) => e.id === id);
  const item = payment(selected);
  async function read(n) {
    if (!n || n.read_at) return;
    try {
      await api("notifications/" + n.id + "/read", {});
      await refresh(true);
    } catch (e) {
      E(e.message);
    }
  }
  function show(n) {
    select(n.event_id);
    read(n);
  }
  function close() {
    select(null);
    E("");
    C(false);
  }
  async function submit(e) {
    e.preventDefault();
    B(true);
    E("");
    try {
      await api("events/" + item.id + "/appeal", { authorized });
      await refresh(true);
      C(false);
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  const recent = latest && payment(latest.event_id);
  return (
    <>
      {recent && (
        <section className="alertBanner" role="status">
          {latest.kind === "Approved" ? (
            <CheckCircle2 size={23} />
          ) : (
            <ShieldAlert size={23} />
          )}
          <div>
            <b>{noticeText[latest.kind]}</b>
            <p>
              {tx(recent.id)} · {rupees(recent.amount)} to {recent.counterparty}{" "}
              · {recent.channel}
            </p>
          </div>
          <RiskScore score={recent.score} labeled />
          <button className="outline" onClick={() => show(latest)}>
            View payment <ChevronRight size={15} />
          </button>
        </section>
      )}
      {selected === "inbox" && (
        <CustomerNotifications
          {...{ close, notices, payment, show, noticeText, updates, go }}
        />
      )}
      {item && (
        <Dialog title={"Payment " + tx(item.id)} close={close}>
          <form className="form stack appealForm" onSubmit={submit}>
            <div className="requestNote">
              <b>
                {rupees(item.amount)} to {item.counterparty} · {item.channel}
              </b>
              <p>
                {when(item.ts)} IST · {item.status}
              </p>
            </div>
            <RiskScore score={item.score} labeled />
            {item.ticket_id ? (
              <div className="stack" role="status">
                <h3>
                  {ticketName(item.ticket_id)} ·{" "}
                  {item.ticket_outcome
                    ? item.ticket_outcome === "Cleared"
                      ? "Approved"
                      : "Decline upheld"
                    : item.score >= 90
                      ? "Sent to bank manager"
                      : "Sent to employee review"}
                </h3>
                <p>
                  {item.ticket_outcome
                    ? item.ticket_outcome === "Cleared"
                      ? "The bank approved your payment."
                      : "The bank reviewed your ticket and kept the payment declined."
                    : "Your payment remains declined during review. We’ll notify you here when the bank decides."}
                </p>
              </div>
            ) : item.status === "Declined" ? (
              <>
                <h3>Did you make this payment?</h3>
                <p>
                  The bank marked this payment as fraud. If you made it, send a
                  ticket to request approval. If you don’t recognize it, leave
                  it declined.
                </p>
                <label className="consent">
                  <input
                    type="checkbox"
                    checked={authorized}
                    required
                    onChange={(e) => C(e.target.checked)}
                  />
                  I made and authorized this payment
                </label>
                <button
                  className="primary"
                  aria-busy={busy}
                  disabled={busy || !authorized}
                >
                  {busy ? "Sending…" : "Send approval ticket"}
                </button>
              </>
            ) : (
              <p>The bank approved this payment.</p>
            )}
            {error && <p role="alert">{error}</p>}
          </form>
        </Dialog>
      )}
    </>
  );
}

export function InboxButton({ notices, select }) {
  const n = notices.filter((x) => !x.read_at).length;
  return (
    <button
      className="icon inboxButton"
      aria-label="Payment notifications"
      title={n + " unread notifications"}
      onClick={() => select("inbox")}
    >
      <Bell size={19} />
      {n > 0 && <span>{n}</span>}
    </button>
  );
}
export function AppealLink({ event: e, select }) {
  if (!e.ticket_id && e.status !== "Declined") return null;
  return (
    <button className="link appealLink" onClick={() => select(e.id)}>
      {e.ticket_id ? (
        <>
          <Clock3 size={14} />
          {ticketName(e.ticket_id)} ·{" "}
          {e.ticket_outcome ? "View decision" : "In review"}
        </>
      ) : (
        <>
          I made this payment <ArrowUpRight size={14} />
        </>
      )}
    </button>
  );
}
