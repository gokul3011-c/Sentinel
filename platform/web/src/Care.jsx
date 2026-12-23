import React, { useState, useEffect } from "react";
import {
  ArrowLeftRight,
  Ticket,
  ShieldCheck,
  CircleUserRound,
  MonitorSmartphone,
  ChevronRight,
  Download,
  Clock3,
  CheckCircle2,
  Inbox,
} from "lucide-react";
import {
  ActionButton,
  RiskScore,
  api,
  Dialog,
  when,
  tx,
  Pager,
  rupees,
} from "./base";
export const sections = {
  Transactions: ArrowLeftRight,
  "My Tickets": Ticket,
  "Security Centre": ShieldCheck,
  Profile: CircleUserRound,
};
export function Greeting({ name }) {
  const hr = new Date().getHours();
  return (
    <div className="hello">
      Good {hr < 12 ? "morning" : hr < 18 ? "afternoon" : "evening"},{" "}
      {name.split(" ")[0]}
    </div>
  );
}
export function Skeleton({ label = "information" }) {
  return (
    <div
      role="status"
      aria-label={"Loading " + label}
      className={
        "skeleton panel pad " +
        (["Model evaluation", "Overview", "model comparison"].includes(label)
          ? "chartLoad"
          : ["report", "ticket", "investigation", "Profile"].includes(label)
            ? "storyLoad"
            : "rowLoad")
      }
    >
      <div />
      <div />
      <div />
      <div />
      <div />
    </div>
  );
}
export function Nav({ page, go, count }) {
  return (
    <nav className="careNav" aria-label="Customer navigation">
      <small>Workspace</small>
      {Object.entries(sections).map(([s, Icon]) => (
        <button
          key={s}
          aria-label={s}
          aria-current={s === page ? "page" : undefined}
          onClick={() => go(s)}
        >
          <Icon size={18} />
          {s}
          {s === "My Tickets" && count > 0 ? (
            <span className="ticketCount" aria-label={count + " open tickets"}>
              {count}
            </span>
          ) : null}
        </button>
      ))}
    </nav>
  );
}
export function day(ts) {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" }).format(
    new Date(ts * 1000),
  );
}
export function Dates({ start, end, update }) {
  return (
    <div className="careGrid">
      <label>
        From date
        <input
          type="date"
          max={end || day(Date.now() / 1000)}
          value={start}
          onChange={(e) => update({ start: e.target.value })}
        />
      </label>
      <label>
        To date
        <input
          type="date"
          min={start}
          max={day(Date.now() / 1000)}
          value={end}
          onChange={(e) => update({ end: e.target.value })}
        />
      </label>
    </div>
  );
}
export async function pdf(path, name) {
  const response = await fetch("/api/" + path, {
    signal: AbortSignal.timeout(30000),
  });
  if (!response.ok)
    throw Error(
      (await response.json().catch(() => ({}))).detail ||
        "Could not download. Try again.",
    );
  const url = URL.createObjectURL(await response.blob()),
    el = document.createElement("a");
  el.href = url;
  el.download = name + ".pdf";
  el.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
export function Statement({ close }) {
  const today = day(Date.now() / 1000);
  function range(p) {
    const [year, m] = today.split("-").map(Number);
    const date = (n, d) =>
      new Date(Date.UTC(year, m - 1 + n, d)).toISOString().slice(0, 10);
    return {
      start: date(p === "previous" ? -1 : 1 - Number(p), 1),
      end: p === "previous" ? date(0, 0) : today,
    };
  }
  const [period, P] = useState("1"),
    [dates, D] = useState(range("1")),
    [busy, B] = useState(false),
    [msg, M] = useState(""),
    [error, E] = useState("");
  return (
    <Dialog title="Download statement" close={close}>
      <form
        className="form stack"
        onSubmit={async (e) => {
          e.preventDefault();
          B(true);
          E("");
          M("");
          try {
            if (!dates.start || !dates.end) throw Error("Select both dates.");
            await pdf(
              "statements?" + new URLSearchParams(dates),
              "Sentinel-" + dates.start + "-" + dates.end,
            );
            M("Statement downloaded.");
          } catch (ex) {
            E(ex.message);
          } finally {
            B(false);
          }
        }}
      >
        <label>
          Statement period
          <select
            value={period}
            onChange={(e) => {
              P(e.target.value);
              if (e.target.value !== "custom") D(range(e.target.value));
              E("");
              M("");
            }}
          >
            <option value="1">Current month</option>
            <option value="previous">Previous month</option>
            <option value="3">Last three months</option>
            <option value="6">Last six months</option>
            <option value="custom">Custom range</option>
          </select>
        </label>
        {period === "custom" ? (
          <Dates {...dates} update={(v) => D({ ...dates, ...v })} />
        ) : (
          <b>
            {dates.start} – {dates.end}
          </b>
        )}
        <small>
          Dates use India Standard Time. Only approved incoming and outgoing
          payments count toward statement totals.
        </small>
        <button className="primary" aria-busy={busy} disabled={busy}>
          <Download size={16} />
          {busy ? "Preparing PDF…" : "Download PDF"}
        </button>
        {msg && <p role="status">{msg}</p>}
        {error && <p role="alert">{error}</p>}
      </form>
    </Dialog>
  );
}
const states = [
  "Submitted",
  "Under Review",
  "Investigating",
  "Awaiting Information",
  "Escalated",
  "Resolved",
  "Closed",
];
export function Desk({ items, role, open, refresh, focus, clear }) {
  const [query, Q] = useState(""),
    [state, S] = useState(""),
    [category, C] = useState(""),
    [order, O] = useState("Latest update"),
    [page, P] = useState(0),
    [ref, R] = useState(focus || "");
  const rows = items
    .filter(
      (t) =>
        (!state || t.state === state) &&
        (!category || t.category === category) &&
        [t.ref, t.category, t.event ? tx(t.event) : "", t.outcome]
          .join(" ")
          .toLowerCase()
          .includes(query.trim().toLowerCase()),
    )
    .sort((a, b) =>
      order === "Oldest first"
        ? a.submitted - b.submitted
        : order === "Newest first"
          ? b.submitted - a.submitted
          : b.updated - a.updated,
    );
  const p = Math.min(page, Math.max(0, Math.ceil(rows.length / 10) - 1));
  function close() {
    R("");
    clear?.();
  }
  return (
    <section className="panel pad stack">
      <div className="careFilters">
        <input
          type="search"
          placeholder="Search ticket or payment"
          aria-label="Search tickets"
          value={query}
          onChange={(e) => {
            Q(e.target.value);
            P(0);
          }}
        />
        <select
          aria-label="Ticket status"
          value={state}
          onChange={(e) => {
            S(e.target.value);
            P(0);
          }}
        >
          <option value="">All statuses</option>
          {states.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select
          aria-label="Category"
          value={category}
          onChange={(e) => {
            C(e.target.value);
            P(0);
          }}
        >
          <option value="">All categories</option>
          {[...new Set(items.map((i) => i.category))].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select
          aria-label="Sort tickets"
          value={order}
          onChange={(e) => {
            O(e.target.value);
            P(0);
          }}
        >
          <option>Latest update</option>
          <option>Oldest first</option>
          <option>Newest first</option>
        </select>
      </div>
      {rows.slice(10 * p, 10 * p + 10).map((t) => (
        <button className="deskRow" key={t.ref} onClick={() => R(t.ref)}>
          <span>
            <b>{t.category}</b>
            <small>
              {t.ref} {t.event ? " · " + tx(t.event) : ""}
            </small>
          </span>
          <span>
            <small>Submitted {when(t.submitted)}</small>
            <small>Updated {when(t.updated)} IST</small>
          </span>
          <RiskScore score={t.score} labeled />
          <span className={"status " + (t.outcome ? "Approved" : "Pending")}>
            {t.outcome ? <CheckCircle2 size={14} /> : <Clock3 size={14} />}
            {t.state} {t.outcome ? " · " + t.outcome : ""}
          </span>
          <ChevronRight size={16} />
        </button>
      ))}
      {!rows.length && (
        <div className="empty">
          <Inbox size={28} />
          <p>
            {items.length
              ? "No results match your search. Try adjusting your filters."
              : role === "customer"
                ? "You haven’t submitted any reports or appeals yet."
                : "No customer tickets yet."}
          </p>
        </div>
      )}
      <Pager page={p} n={rows.length} setPage={P} />
      {ref && (
        <TicketDialog
          {...{ role, open, refresh, close }}
          code={ref}
          summary={items.find((i) => i.ref === ref)}
        />
      )}
    </section>
  );
}
function TicketDialog({ role, open, refresh, close, code, summary }) {
  const [t, T] = useState(),
    [err, E] = useState(""),
    [busy, B] = useState(false),
    [reload, L] = useState(0);
  useEffect(() => {
    let ok = true;
    E("");
    api("concerns/" + code)
      .then((x) => {
        if (ok) T(x);
      })
      .catch((e) => {
        if (ok) E(e.message);
      });
    return () => {
      ok = false;
    };
  }, [code, summary?.revision, reload]);
  const customer = role === "customer",
    final = t?.state === "Resolved",
    closed = t?.state === "Closed";
  const can =
    t &&
    !closed &&
    (customer
      ? t.state === "Awaiting Information"
      : role !== "admin" &&
        (!t.event || t.editable) &&
        (t.event || !t.specialist || role === "manager"));
  async function submit(e) {
    e.preventDefault();
    const form = e.currentTarget,
      v = new FormData(form),
      file = v.get("file");
    B(true);
    E("");
    try {
      if (file?.size > 8192) throw Error("Use a plain text file up to 8 KB.");
      const payload = {
        revision: t.revision,
        state: customer ? "Reply" : v.get("state"),
        message: v.get("message"),
      };
      if (file?.name) {
        payload.filename = file.name;
        payload.evidence = new TextDecoder("utf-8", { fatal: true }).decode(
          await file.arrayBuffer(),
        );
      }
      await api("concerns/" + code, payload);
      form.reset();
      await refresh(true);
      L((x) => x + 1);
    } catch (ex) {
      E(ex.message);
    } finally {
      B(false);
    }
  }
  return (
    <Dialog title={code} close={close}>
      <div className="form stack">
        {!t && !err && <Skeleton label="ticket" />}
        {t && (
          <>
            <h3>
              {t.category} · {t.state}
            </h3>
            {t.event && (
              <div className="row">
                <b>Transaction {tx(t.event)}</b>
                <RiskScore score={summary?.score} labeled />
              </div>
            )}
            {!customer && t.reviewer && (
              <small>
                Assigned team ·{" "}
                {t.reviewer === "manager" ? "Bank manager" : "Bank employee"}
                {role !== t.reviewer && " · Read only"}
              </small>
            )}
            {t.registration && (
              <p>
                {t.registration.browser} · {t.registration.os} ·{" "}
                {t.registration.trust}
              </p>
            )}
            <div className="requestNote prose">
              <b>Original submission</b>
              <p>{t.detail}</p>
            </div>
            {t.outcome && <b>Outcome · {t.outcome}</b>}
            <ol className="timeline">
              {t.timeline.map((h, i) => (
                <li key={i}>
                  <b>{h.state}</b>
                  <small>{when(h.ts)} IST</small>
                  <p>{h.message}</p>
                  {h.evidence && (
                    <details>
                      <summary>Text evidence</summary>
                      <p className="prose">{h.evidence}</p>
                    </details>
                  )}
                </li>
              ))}
            </ol>
            {!customer && t.event && (
              <button
                className="outline"
                onClick={() => {
                  close();
                  open({ id: t.event });
                }}
              >
                Open investigation
              </button>
            )}
            {can && (
              <form className="stack" onSubmit={submit} key={t.revision}>
                {!customer && (
                  <label>
                    Update status
                    <select required name="state">
                      {(final
                        ? ["Closed"]
                        : [
                            "Under Review",
                            "Investigating",
                            "Awaiting Information",
                            ...(!t.event ? ["Escalated"] : []),
                            ...(t.canResolve ? ["Resolved"] : []),
                          ]
                      )
                        .filter((s) => s !== t.state)
                        .map((s) => (
                          <option key={s}>{s}</option>
                        ))}
                    </select>
                  </label>
                )}
                <label>
                  {customer ? "Your reply" : "Customer-visible update"}
                  <textarea
                    name="message"
                    required
                    minLength={4}
                    maxLength={400}
                    placeholder="Never include credentials or verification codes."
                  />
                </label>
                {customer && (
                  <label>
                    Evidence · optional TXT up to 8 KB
                    <input type="file" name="file" accept=".txt,text/plain" />
                  </label>
                )}
                <button className="primary" aria-busy={busy} disabled={busy}>
                  {customer ? "Send reply" : "Post update"}
                </button>
              </form>
            )}
          </>
        )}
        {err && (
          <p role="alert">
            {err}{" "}
            <button onClick={() => L((x) => x + 1)} className="link">
              Retry
            </button>
          </p>
        )}
      </div>
    </Dialog>
  );
}
export function Payment({ e, close, refresh, items, goTicket, appeal }) {
  const [report, R] = useState(false),
    [error, E] = useState(""),
    [busy, B] = useState(false);
  const linked = items.filter((t) => t.event === e.id);
  return (
    <Dialog title={tx(e.id)} close={close}>
      <div className="form stack">
        <h2>
          {rupees(e.amount)} INR · {e.status}
        </h2>
        <RiskScore score={e.score} labeled />
        <b>
          {e.incoming ? "Incoming transfer from " : "Outgoing transfer to "}
          {e.counterparty}
        </b>
        <p>
          {when(e.ts)} IST · {e.channel}
        </p>
        <p>
          {e.incoming
            ? e.status === "Approved"
              ? "This transfer appears as a simulated credit in your statement."
              : e.status === "Declined"
                ? "The bank declined the transfer. No credit was posted."
                : "This transfer is on hold. No credit has been posted."
            : e.status === "Approved"
              ? "This payment was approved. Report it if you do not recognise it."
              : e.status === "Declined"
                ? "The bank declined this transfer after review. If you authorised it, you can request another review."
                : "The bank is reviewing this payment. No further action is needed unless we contact you."}
        </p>
        {linked.map((t) => (
          <button
            className="outline"
            key={t.ref}
            onClick={() => goTicket(t.ref)}
          >
            {t.ref} · {t.state}
          </button>
        ))}
        {!e.incoming && e.status === "Declined" && !e.ticket_id && (
          <button className="primary" onClick={() => appeal(e.id)}>
            I made this payment
          </button>
        )}
        {!e.incoming &&
          e.status !== "Declined" &&
          !linked.some((t) => t.category !== "Appeal") &&
          !report && (
            <button className="outline" onClick={() => R(true)}>
              Report payment
            </button>
          )}
        {report && (
          <form
            className="stack"
            onSubmit={async (ev) => {
              ev.preventDefault();
              B(true);
              E("");
              try {
                const { ref } = await api(
                  "events/" + e.id + "/report",
                  Object.fromEntries(new FormData(ev.currentTarget)),
                );
                await refresh(true);
                goTicket(ref);
              } catch (ex) {
                E(ex.message);
              } finally {
                B(false);
              }
            }}
          >
            <label>
              Reason
              <select name="category">
                <option>Unauthorised transfer</option>
                <option>Suspicious payment</option>
              </select>
            </label>
            <label>
              What happened?
              <textarea
                name="message"
                required
                minLength={4}
                maxLength={400}
                placeholder="Use synthetic details only."
              />
            </label>
            <button className="primary" aria-busy={busy} disabled={busy}>
              Confirm report
            </button>
          </form>
        )}
        {error && <p role="alert">{error}</p>}
      </div>
    </Dialog>
  );
}

export function Security({ hub, refresh, goTicket, onLogin, profile }) {
  const [prompt, P] = useState(null),
    [err, E] = useState(""),
    [busy, B] = useState(false),
    [msg, M] = useState("");
  function show(d, action) {
    E("");
    M("");
    P({ d, action });
  }
  async function submit(e) {
    e.preventDefault();
    E("");
    B(true);
    const form = Object.fromEntries(new FormData(e.currentTarget));
    try {
      const info = prompt.d
        ? await api("device", {
            device: prompt.d.id,
            action: prompt.action,
            ...form,
          })
        : await api("security-report", form);
      if (info.signed_out) {
        onLogin(null);
        return;
      }
      P(null);
      M(
        info.ticket
          ? "Device reported. See " + info.ticket + " in My Tickets."
          : "Security update saved.",
      );
      await refresh(true);
      if (info.ref) goTicket(info.ref);
    } catch (ex) {
      E(ex.message);
    } finally {
      B(false);
    }
  }
  return (
    <div className="stack">
      <section className="panel pad stack">
        <div className="row">
          <h2>Registered browsers</h2>
          <button
            className="outline"
            onClick={() => show(null, "Report security concern")}
          >
            Report security concern
          </button>
        </div>
        <p>
          Sign out of browsers you no longer use. If a sign-in is unfamiliar,
          report it. Browser details are self-reported. Location is unavailable.
        </p>
        {hub.demo ? (
          <small>
            Shared demo passwords are fixed. Never enter real credentials.
          </small>
        ) : (
          <button className="link" onClick={profile}>
            Change password in Profile
          </button>
        )}
        {msg && <p role="status">{msg}</p>}
        {hub.devices.map((d) => (
          <div key={d.id} className="deviceEntry">
            <MonitorSmartphone size={23} />
            <div className="stack">
              <b>
                {d.browser} · {d.os} {d.current ? "· This device" : ""}
              </b>
              <small>
                {d.trust} · {d.active} active sessions · Registered{" "}
                {when(d.registered)} · Last active {when(d.seen)} IST
              </small>
              <div className="row">
                {(d.current
                  ? [
                      ...(d.trust === "Unverified" ? ["Recognise"] : []),
                      "Sign out others",
                      "Report",
                    ]
                  : [
                      ...(d.active ? ["Revoke"] : []),
                      ...(d.trust !== "Reported" ? ["Report"] : []),
                      "Remove",
                    ]
                ).map((action) => (
                  <button
                    key={action}
                    className="outline"
                    onClick={() => show(d, action)}
                  >
                    {action}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ))}
        {!hub.devices.length && <p>Sign in again to register this browser.</p>}
      </section>
      <section className="panel pad stack">
        <h2>Recent sign-ins</h2>
        {hub.logins.map((l, i) => (
          <div className="row" key={i}>
            <b>
              {l.browser} · {l.os}
            </b>
            <small>{when(l.created)} IST</small>
          </div>
        ))}
      </section>
      <section className="panel pad stack">
        <h2>Security & ticket notifications</h2>
        {hub.alerts.some((a) => !a.opened) && (
          <ActionButton
            className="outline"
            onClick={async () => {
              try {
                await api("alerts/read", {});
                await refresh(true);
              } catch (e) {
                M(e.message);
              }
            }}
          >
            Mark updates as read
          </ActionButton>
        )}
        {hub.alerts.map((a) => (
          <div key={a.id} className="row">
            {a.ref ? (
              <button className="link" onClick={() => goTicket(a.ref)}>
                {a.message}
              </button>
            ) : (
              <b>{a.message}</b>
            )}
            <small>
              {a.opened ? "" : "New · "}
              {when(a.ts)}
            </small>
          </div>
        ))}
        {!hub.alerts.length && <p>You’re all caught up.</p>}
      </section>
      {prompt && (
        <Dialog title={prompt.action} close={() => P(null)}>
          <form className="form" onSubmit={submit}>
            {prompt.d ? (
              <>
                <b>
                  {prompt.d.browser} · {prompt.d.os}
                </b>
                <p>
                  {
                    {
                      Report:
                        "Create a security ticket and end all sessions on this browser, including your own if selected.",
                      Recognise: "Mark this browser as recognised.",
                      Remove:
                        "Remove this registration and revoke its sessions.",
                      Revoke: "End all active sessions on this browser.",
                      "Sign out others": "End every session except this one.",
                    }[prompt.action]
                  }
                </p>
                {prompt.action === "Report" && (
                  <label>
                    Details (optional)
                    <textarea name="description" maxLength={300} />
                  </label>
                )}
                <label>
                  Confirm your password
                  <input
                    required
                    name="password"
                    type="password"
                    autoComplete="current-password"
                  />
                </label>
              </>
            ) : (
              <label>
                Describe your concern
                <textarea
                  name="message"
                  minLength={4}
                  maxLength={400}
                  required
                />
              </label>
            )}
            <button className="primary" aria-busy={busy} disabled={busy}>
              Confirm {prompt.action.toLowerCase()}
            </button>
            {err && <p role="alert">{err}</p>}
          </form>
        </Dialog>
      )}
    </div>
  );
}

export function Profile({ hub, user, refresh }) {
  const [msg, M] = useState(""),
    [err, E] = useState(""),
    [busy, B] = useState(false);
  async function submit(e) {
    e.preventDefault();
    E("");
    M("");
    const f = e.currentTarget;
    B(f.id === "pw" ? "password" : "preferences");
    try {
      const password = f.id === "pw",
        body = Object.fromEntries(new FormData(f));
      if (!password) body.compact = !!body.compact;
      await api(password ? "password" : "preferences", body);
      if (password) f.reset();
      await refresh(true);
      M("Changes saved.");
    } catch (ex) {
      E(ex.message);
    } finally {
      B(false);
    }
  }
  return (
    <div className="stack">
      <form className="panel pad stack" onSubmit={submit}>
        <h2>
          {user.name} · {user.account}
        </h2>
        <small>Customer · INR · India Standard Time</small>
        <label>
          Preferred name
          <input
            name="preferred"
            defaultValue={hub.preferences.preferred}
            maxLength={32}
            placeholder={user.name.split(" ")[0]}
          />
        </label>
        <label className="row">
          <input
            type="checkbox"
            defaultChecked={!!hub.preferences.compact}
            name="compact"
          />
          Compact payment list
        </label>
        <button
          className="primary"
          aria-busy={busy === "preferences"}
          disabled={!!busy}
        >
          Save preferences
        </button>
      </form>
      {hub.demo ? (
        <p>
          Passwords are fixed for shared demo accounts. Use only synthetic data.
        </p>
      ) : (
        <form className="panel pad stack" id="pw" onSubmit={submit}>
          <h2>Change password</h2>
          <label>
            Current password
            <input
              name="password"
              type="password"
              autoComplete="current-password"
              required
            />
          </label>
          <label>
            New password · 16 or more characters
            <input
              type="password"
              name="replacement"
              autoComplete="new-password"
              required
              minLength={16}
              maxLength={128}
            />
          </label>
          <button
            className="outline"
            aria-busy={busy === "password"}
            disabled={!!busy}
          >
            Change password and sign out others
          </button>
        </form>
      )}
      {msg && <p role="status">{msg}</p>}
      {err && <p role="alert">{err}</p>}
    </div>
  );
}
