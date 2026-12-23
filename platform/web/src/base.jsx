import React, { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ChevronDown,
  ChevronRight,
  Search,
  X,
} from "lucide-react";
export const levels = ["Low", "Medium", "High", "Critical"];
export const colors = ["#17b594", "#f5b341", "#fb8144", "#f14e66"];
export const rupees = (v) =>
  "₹" +
  (v / 100).toLocaleString("en-IN", {
    minimumFractionDigits: v % 100 ? 2 : 0,
    maximumFractionDigits: 2,
  });
export const compact = (v) =>
  v >= 1000000000
    ? "₹" + (v / 1000000000).toFixed(2) + " Cr"
    : v >= 10000000
      ? "₹" + (v / 10000000).toFixed(2) + " L"
      : rupees(v);
export const tx = (i) => "TX-" + String(48000 + i);
export const when = (t) =>
  new Date(t * 1000).toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  });
export const initials = (n) =>
  n
    .split(" ")
    .map((s) => s[0])
    .join("");
export const titleRole = {
  manager: "Bank manager",
  analyst: "Bank employee",
  customer: "User",
  admin: "Administrator",
};
export const active = (e) =>
  ["Open", "Review", "Escalated", "Appealed"].includes(e.status);
export const count = (arr, fn) => arr.filter(fn).length;
export const sum = (arr) => arr.reduce((v, e) => v + e.amount, 0);
export const stateName = (s) =>
  ({
    Open: "Open",
    Review: "In review",
    Escalated: "With manager",
    Appealed: "Customer appeal",
    Fraud: "Confirmed fraud",
    Cleared: "Cleared",
  })[s] || "Unflagged";
export async function api(path, body, key) {
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    credentials: "same-origin",
    signal: AbortSignal.timeout(30000),
    headers: {
      "Content-Type": "application/json",
      "X-BFI": "1",
      ...(key ? { "Idempotency-Key": key } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => {
    throw Error("Connection interrupted. Please try again.");
  });
  const data = await res.json().catch(() => null);
  if (!data || res.status >= 500)
    throw new Error("Could not load this information. Please try again.");
  if (!res.ok) {
    if (res.status === 401 && path !== "login")
      window.dispatchEvent(new Event("expired"));
    throw new Error(data.detail || "Request failed. Please retry.");
  }
  return data;
}
export function Select({ label, value, set, options, icon: Icon }) {
  return (
    <label className="select">
      {Icon && <Icon size={16} />}
      <span>
        {options.find((x) => String(x[0]) === String(value))?.[1] ?? value}
      </span>
      <ChevronDown size={15} />
      <select
        aria-label={label}
        value={value}
        onChange={(e) => set(e.target.value)}
      >
        {options.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Dialog({ title, children, close, wide = false }) {
  const ref = useRef();
  useEffect(() => {
    let d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
      className={wide ? "wide" : ""}
    >
      <div>
        <div className="dlgHead">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function Pill({ band }) {
  return (
    <span className={"pill " + band}>
      <i />
      {band}
    </span>
  );
}
export function Status({ s }) {
  return <span className={"status " + s}>{stateName(s)}</span>;
}
export function Person({ e }) {
  return (
    <div className="person">
      <span className={"avatar a" + (Number(e.account.slice(1)) % 5)}>
        {initials(e.name)}
      </span>
      <div>
        <strong>{e.name}</strong>
        <small>{e.account}</small>
      </div>
    </div>
  );
}
export function Pager({ page, setPage, n, limit = 10 }) {
  return (
    <div className="pager">
      <span aria-live="polite">
        {n ? 1 + page * limit : 0}–{Math.min(n, (page + 1) * limit)} of {n}
      </span>
      <button
        className="outline"
        disabled={!page}
        onClick={() => setPage(page - 1)}
        aria-label="Previous page"
      >
        <ArrowLeft size={16} />
      </button>
      <button
        className="outline"
        disabled={(page + 1) * limit >= n}
        onClick={() => setPage(page + 1)}
        aria-label="Next page"
      >
        <ArrowRight size={16} />
      </button>
    </div>
  );
}
export function ActionButton({ onClick, disabled, ...props }) {
  const [busy, setBusy] = useState(false);
  return (
    <button
      {...props}
      disabled={disabled || busy}
      aria-busy={busy}
      onClick={async (event) => {
        if (busy) return;
        setBusy(true);
        try {
          await onClick(event);
        } finally {
          setBusy(false);
        }
      }}
    />
  );
}
export function RiskScore({ score, labeled = false }) {
  return (
    <span className={"riskValue" + (labeled ? " labeled" : "")}>
      <span className="riskCaption">Risk score</span>
      <b>{score ?? "—"}</b>
      {score != null && <span className="riskScale"> / 100</span>}
    </span>
  );
}
export function Listing({
  events,
  open,
  recent = false,
  customer = false,
  cases = false,
  flaggedDefault = false,
  initial = "",
  onAll,
}) {
  const start =
    flaggedDefault && !["Low", "Medium"].includes(initial) ? "flagged" : "";
  const [scope, changeScope] = useState(start),
    [q, Q] = useState(""),
    [risk, R] = useState(levels.includes(initial) ? initial : ""),
    [state, S] = useState(initial === "active" ? "active" : ""),
    [page, P] = useState(0);
  const data = events.filter(
    (e) =>
      (!cases || e.status) &&
      (!scope ||
        (scope === "flagged"
          ? !!e.status || e.score >= 70
          : !e.status && e.score < 70)) &&
      (!recent || customer || e.score >= 70) &&
      (!risk || e.band === risk) &&
      (!state || (state === "active" ? active(e) : e.status === state)) &&
      [
        tx(e.id),
        e.name,
        e.account,
        e.reason,
        e.recipient,
        e.payee_name,
        e.channel,
      ]
        .join(" ")
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  );
  const p = Math.min(page, Math.max(0, Math.ceil(data.length / 10) - 1));
  const fields = customer
    ? [
        "Transaction",
        "Recipient",
        "Amount",
        "Risk score",
        "Payment channel",
        "Time (IST)",
        "Review status",
        "",
      ]
    : [
        "Transaction",
        "Customer",
        "Amount",
        "Risk level",
        "Risk score",
        "Payment channel",
        "Trigger",
        "Time (IST)",
        "Status",
        "",
      ];
  return (
    <section className="panel listing">
      {recent ? (
        <div className="panelTop">
          <h2>{customer ? "Recent payments" : "Recent alerts"}</h2>
          <button className="link" onClick={onAll}>
            View all <ArrowRight size={16} />
          </button>
        </div>
      ) : (
        <div className="filters">
          <label className="search">
            <Search size={17} />
            <input
              type="search"
              aria-label="Search transactions"
              placeholder={
                customer
                  ? "Search ID or recipient"
                  : "Search ID, customer or trigger"
              }
              value={q}
              onChange={(e) => {
                Q(e.target.value);
                P(0);
              }}
            />
          </label>
          {!customer && (
            <Select
              label="Risk level"
              options={["", ...levels].map((v) => [v, v || "All risk levels"])}
              value={risk}
              set={(v) => {
                R(v);
                P(0);
              }}
            />
          )}
          {!customer && !cases && (
            <Select
              label="Flag status"
              value={scope}
              set={(v) => {
                changeScope(v);
                P(0);
              }}
              options={[
                ["flagged", "Flagged only"],
                ["", "All transactions"],
                ["clear", "Unflagged only"],
              ]}
            />
          )}
          <Select
            label="Case status"
            value={state}
            options={[
              ["", "All statuses"],
              ["active", "Active cases"],
              ...[
                "Open",
                "Review",
                "Escalated",
                "Appealed",
                "Cleared",
                "Fraud",
              ].map((v) => [v, stateName(v)]),
            ]}
            set={(v) => {
              S(v);
              P(0);
            }}
          />
          {(q || state || risk || scope !== start) && (
            <button
              className="link"
              onClick={() => {
                changeScope(start);
                Q("");
                R("");
                S("");
                P(0);
              }}
            >
              Reset
            </button>
          )}
        </div>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {fields.map((f) => (
                <th scope="col" key={f}>
                  {f}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.slice(p * 10, p * 10 + (recent ? 5 : 10)).map((e) => (
              <tr key={e.id} onClick={() => open(e)}>
                <td data-label={fields[0]}>
                  <button className="txlink">{tx(e.id)}</button>
                </td>
                <td data-label={fields[1]}>
                  {customer ? e.recipient : <Person e={e} />}
                </td>
                <td data-label={fields[2]}>
                  <b>{rupees(e.amount)}</b>
                </td>
                {!customer && (
                  <td data-label={"Risk level"}>
                    <Pill band={e.band} />
                  </td>
                )}
                <td data-label={"Risk score"} className="scoreCell">
                  <RiskScore score={e.score} />
                </td>
                <td data-label="Payment channel">{e.channel}</td>
                {!customer && (
                  <td data-label={"Trigger"}>
                    {e.source === "Customer report"
                      ? "Customer report"
                      : e.reason}
                  </td>
                )}
                <td data-label={"Time (IST)"} className="muted">
                  {when(e.ts)}
                </td>
                <td data-label={fields[fields.length - 2]}>
                  <Status s={e.status} />
                </td>
                <td>
                  <ChevronRight size={16} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!data.length && (
        <div className="empty">No transactions match this view.</div>
      )}
      {!recent && <Pager page={p} setPage={P} n={data.length} />}
    </section>
  );
}
