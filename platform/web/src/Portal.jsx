import { Transfer } from "./Transfer";
import { Send, ArrowDownLeft } from "lucide-react";
import React, { useEffect, useState } from "react";
import {
  Sun,
  ChevronRight,
  FlaskConical,
  PanelLeft,
  Moon,
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  XCircle,
  Search,
  LogOut,
  RefreshCw,
  FileUp,
  Download,
} from "lucide-react";
import {
  ActionButton,
  RiskScore,
  api,
  Pager,
  Pill,
  rupees,
  when,
  tx,
  Select,
} from "./base";

export function Theme() {
  const [dark, change] = useState(
    document.documentElement.dataset.theme === "dark",
  );
  const label = dark ? "Switch to light mode" : "Switch to dark mode";
  return (
    <button
      type="button"
      className="icon theme"
      title={label}
      aria-label={label}
      onClick={() => {
        const theme = dark ? "light" : "dark";
        document.documentElement.dataset.theme = theme;
        try {
          localStorage.setItem("sentinel-theme", theme);
        } catch {}
        change(!dark);
      }}
    >
      {dark ? <Sun size={19} /> : <Moon size={19} />}
    </button>
  );
}

import {
  Nav,
  Dates,
  day,
  Statement,
  Profile,
  Security,
  Desk,
  Greeting,
  Payment,
  Skeleton,
} from "./Care";
import { Inbox, InboxButton, AppealLink } from "./Tickets";
export function History({ user, onLogin, Brand }) {
  const [data, set] = useState([]),
    [query, Q] = useState(""),
    [filter, F] = useState(""),
    [page, P] = useState(0),
    [error, E] = useState(""),
    [busy, B] = useState(true);
  const [notices, setNotices] = useState([]),
    [selected, select] = useState(null);
  const [hub, H] = useState(null),
    [tickets, U] = useState([]),
    [section, S] = useState("Transactions"),
    [modal, V] = useState(null),
    [focus, L] = useState(""),
    [filters, W] = useState({ start: "", end: "", min: "", max: "", type: "" });
  function go(v, ref = "") {
    V(null);
    select(null);
    S(v);
    L(ref);
    window.scrollTo(0, 0);
  }
  function goTicket(ref) {
    go("My Tickets", ref);
  }
  function change(v) {
    W({ ...filters, ...v });
    P(0);
  }
  const seq = React.useRef(0);
  const refreshing = React.useRef(false);
  async function refresh(quiet = false) {
    refreshing.current = true;
    const id = ++seq.current;
    if (!quiet) B(true);
    try {
      const [events, items, security, concerns] = await Promise.all([
        api("events"),
        api("notifications"),
        api("hub"),
        api("concerns"),
      ]);
      if (id !== seq.current) return;
      set(events);
      H(security);
      U(concerns);
      setNotices(items);
      E("");
    } catch (e) {
      if (id === seq.current) E(e.message);
    } finally {
      if (id === seq.current) {
        refreshing.current = false;
        B(false);
      }
    }
  }
  useEffect(() => {
    refresh();
    const tick = () => {
      if (!document.hidden && !refreshing.current) refresh(true);
    };
    const timer = setInterval(tick, 12000);
    window.addEventListener("focus", tick);
    return () => {
      seq.current++;
      clearInterval(timer);
      window.removeEventListener("focus", tick);
    };
  }, []);
  const states = {
    Approved: CheckCircle2,
    "Pending review": Clock3,
    Declined: XCircle,
  };
  const invalidRange =
    filters.start && filters.end && filters.start > filters.end
      ? "Choose an end date on or after the start date."
      : Number(filters.min) < 0 ||
          Number(filters.max) < 0 ||
          (filters.max !== "" && Number(filters.min) > Number(filters.max))
        ? "Check the minimum and maximum amounts."
        : "";
  const rows = data.filter(
    (e) =>
      (!filter || e.status === filter) &&
      (!filters.start || day(e.ts) >= filters.start) &&
      (!filters.end || day(e.ts) <= filters.end) &&
      (!filters.min || e.amount >= Math.round(Number(filters.min) * 100)) &&
      (!filters.max || e.amount <= Math.round(Number(filters.max) * 100)) &&
      (!filters.type || e.channel === filters.type) &&
      (tx(e.id) + " " + e.recipient + " " + e.counterparty)
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  const currentPage = Math.min(
    page,
    Math.max(0, Math.ceil(rows.length / 10) - 1),
  );
  return (
    <div className="personal">
      <aside className="customerRail">
        <Brand />
        <Nav
          page={section}
          go={go}
          count={tickets.filter((t) => !t.outcome).length}
        />
        <div className="lab">
          <FlaskConical size={18} />
          <div>
            <b>Synthetic data</b>
            <small>Demonstration only</small>
          </div>
        </div>
      </aside>
      <div className="personalTop">
        <div>
          <Brand />
          <div className="crumb">
            <PanelLeft size={18} />
            <span />
            Customer portal <ChevronRight size={15} />
            <b>{section}</b>
          </div>
          <div className="row">
            <InboxButton {...{ notices, select }} />
            <Theme />
            <ActionButton
              className="outline"
              onClick={async () => {
                try {
                  await api("logout", {});
                  onLogin(null);
                } catch (e) {
                  E(e.message);
                }
              }}
            >
              <LogOut size={16} />
              Sign out
            </ActionButton>
          </div>
        </div>
      </div>
      <main className={hub?.preferences.compact ? "compact" : ""}>
        <Greeting name={hub?.preferences.preferred || user.name} />
        <div className="heading">
          <div>
            <h1>{section === "Transactions" ? "My transactions" : section}</h1>
            <p>
              Account {user.account} ·{" "}
              {
                {
                  Transactions:
                    "The risk score shows review priority. Check approval status for the bank’s decision.",
                  "My Tickets": "Track requests and reply to the bank.",
                  "Security Centre":
                    "Manage browser access and check sign-ins.",
                  Profile: "Manage your account and preferences.",
                }[section]
              }
            </p>
          </div>
          <div className="transferActions">
            <button
              aria-label="Refresh transactions"
              className={"outline refresh " + (busy ? "spin" : "")}
              onClick={() => refresh()}
              aria-busy={busy}
              disabled={busy}
            >
              <RefreshCw size={16} />
              Refresh
            </button>
            {section === "Transactions" && (
              <button className="primary" onClick={() => V("transfer")}>
                <Send size={16} />
                Send money
              </button>
            )}
          </div>
        </div>
        {error && (
          <p role="alert">
            {error}{" "}
            <button
              className="link"
              disabled={busy}
              aria-busy={busy}
              onClick={() => refresh()}
            >
              Retry
            </button>
          </p>
        )}
        {busy && !hub && !error && <Skeleton label={section} />}
        {hub && (
          <>
            {section === "Profile" && <Profile {...{ user, hub, refresh }} />}
            {section === "Security Centre" && (
              <Security
                {...{ hub, goTicket, onLogin, refresh }}
                profile={() => go("Profile")}
              />
            )}
            {section === "My Tickets" && (
              <Desk
                items={tickets}
                role="customer"
                focus={focus}
                clear={() => L("")}
                refresh={refresh}
              />
            )}
            {hub.alerts.some((a) => !a.opened) &&
              section !== "Security Centre" && (
                <button
                  className="link careAlert"
                  onClick={() => go("Security Centre")}
                >
                  <Clock3 size={15} />
                  {hub.alerts.filter((a) => !a.opened).length} unread security
                  or ticket{" "}
                  {hub.alerts.filter((a) => !a.opened).length === 1
                    ? "update"
                    : "updates"}
                </button>
              )}
            <Inbox
              {...{ data, notices, refresh, selected, select, go }}
              updates={hub.alerts}
            />
            {section === "Transactions" && (
              <>
                <section className="panel">
                  <div className="filters">
                    <label className="search">
                      <Search size={17} />
                      <input
                        aria-label="Search transactions"
                        type="search"
                        placeholder="Search ID or recipient"
                        value={query}
                        onChange={(e) => {
                          Q(e.target.value);
                          P(0);
                        }}
                      />
                    </label>
                    <Select
                      label="Approval status"
                      options={[
                        ["", "All statuses"],
                        ...Object.keys(states).map((s) => [s, s]),
                      ]}
                      value={filter}
                      set={(v) => {
                        F(v);
                        P(0);
                      }}
                    />
                    <button className="outline" onClick={() => V("statement")}>
                      <Download size={16} />
                      Statement
                    </button>
                  </div>
                  <details className="advanced">
                    <summary>Dates, amount and payment type</summary>
                    <Dates {...filters} update={change} />
                    <div className="careFilters">
                      <label>
                        Minimum INR
                        <input
                          min="0"
                          step="0.01"
                          type="number"
                          value={filters.min}
                          onChange={(e) => change({ min: e.target.value })}
                        />
                      </label>
                      <label>
                        Maximum INR
                        <input
                          min="0"
                          step="0.01"
                          type="number"
                          value={filters.max}
                          onChange={(e) => change({ max: e.target.value })}
                        />
                      </label>
                      <label>
                        Payment type
                        <select
                          value={filters.type}
                          onChange={(e) => change({ type: e.target.value })}
                        >
                          <option value="">All transfers</option>
                          {[
                            "Mobile",
                            "Web",
                            "Branch",
                            "ATM",
                            "UPI",
                            "Card",
                            "NEFT",
                            "IMPS",
                            "RTGS",
                          ].map((x) => (
                            <option key={x}>{x}</option>
                          ))}
                        </select>
                      </label>
                      <button
                        className="outline"
                        onClick={() => {
                          Q("");
                          F("");
                          change({
                            start: "",
                            end: "",
                            max: "",
                            min: "",
                            type: "",
                          });
                        }}
                      >
                        Reset filters
                      </button>
                    </div>
                  </details>
                  {invalidRange && (
                    <p className="pad" role="alert">
                      {invalidRange}
                    </p>
                  )}
                  <div className="payLine payHead">
                    <span>Transaction</span>
                    <span>Time (IST)</span>
                    <span>Amount</span>
                    <span>Risk score</span>
                    <span>Payment channel</span>
                    <span>Approval status</span>
                  </div>
                  {rows
                    .slice(10 * currentPage, 10 * currentPage + 10)
                    .map((e) => {
                      const Icon = states[e.status];
                      return (
                        <article key={e.id} className="payLine">
                          <div data-label="Transaction">
                            <span className="paymentIcon">
                              {e.incoming ? (
                                <ArrowDownLeft size={18} />
                              ) : (
                                <ArrowUpRight size={18} />
                              )}
                            </span>
                            <div>
                              <button
                                className="link"
                                aria-label={"View " + tx(e.id)}
                                onClick={() => V(e.id)}
                              >
                                {e.incoming ? "From " : "To "}
                                {e.counterparty}
                              </button>
                              <small>{tx(e.id)}</small>
                            </div>
                          </div>
                          <span data-label="Time (IST)">{when(e.ts)}</span>
                          <strong
                            data-label="Amount"
                            className={
                              e.incoming && e.status === "Approved"
                                ? "credit"
                                : ""
                            }
                          >
                            {e.incoming && e.status === "Approved" ? "+" : ""}
                            {rupees(e.amount)}
                          </strong>
                          <RiskScore score={e.score} />
                          <span
                            data-label="Payment channel"
                            className="payChannel"
                          >
                            <span>Channel · </span>
                            {e.channel}
                          </span>
                          <span data-label="Approval status">
                            <span
                              className={
                                "status approval " + e.status.split(" ")[0]
                              }
                            >
                              <Icon size={14} />
                              {e.status}
                            </span>
                          </span>
                          {!e.incoming && (
                            <AppealLink event={e} select={select} />
                          )}
                        </article>
                      );
                    })}
                  {!invalidRange && !rows.length && (
                    <div className="empty">
                      {busy
                        ? "Loading transactions…"
                        : data.length
                          ? "No transactions match this view."
                          : "You have no transactions to display."}
                    </div>
                  )}
                  <Pager n={rows.length} page={currentPage} setPage={P} />
                </section>
                {modal === "transfer" && (
                  <Transfer
                    sender={user.name}
                    close={() => V(null)}
                    posted={async () => {
                      Q("");
                      F("");
                      P(0);
                      W({ start: "", end: "", min: "", max: "", type: "" });
                      await refresh(true);
                    }}
                  />
                )}
                {modal === "statement" && <Statement close={() => V(null)} />}
                {typeof modal === "number" &&
                  data.some((x) => x.id === modal) && (
                    <Payment
                      e={data.find((x) => x.id === modal)}
                      close={() => V(null)}
                      refresh={refresh}
                      goTicket={goTicket}
                      items={tickets}
                      appeal={(id) => {
                        V(null);
                        select(id);
                      }}
                    />
                  )}
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}

export function ImportFile({ refresh, open }) {
  const [mapping, map] = useState({}),
    [alias_ids, alias] = useState(false),
    [headerless, head] = useState(false),
    [dirty, stale] = useState(false);
  const [file, F] = useState(null),
    [preview, V] = useState(null),
    [error, E] = useState(""),
    [pending, B] = useState(false),
    [saved, S] = useState(null);
  async function submit(commit) {
    E("");
    B(true);
    try {
      const format = file.name.split(".").pop().toLowerCase();
      if (!["csv", "json"].includes(format) || file.size > 524288 || !file.size)
        throw new Error("Select a nonempty CSV or JSON file up to 512 KB.");
      const content = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      const result = await api("imports", {
        format,
        content,
        adaptive: true,
        mapping,
        alias_ids,
        headerless,
        confirmation: commit ? preview.confirmation : null,
      });
      if (commit) {
        S(result);
        await refresh();
      } else {
        V(result);
        stale(false);
      }
    } catch (e) {
      E(e.message);
      stale(true);
    } finally {
      B(false);
    }
  }
  return (
    <>
      <section className="panel pad stack">
        <div className="row">
          <h2>Upload transactions</h2>
          <a className="link sampleLink" download href="/example.csv">
            <Download size={15} />
            Sample CSV
          </a>
          <a className="link sampleLink" download href="/example.json">
            <Download size={15} />
            Sample JSON
          </a>
        </div>
        <p>
          Use synthetic accounts only. Each row records a payment at import
          time, in file order. Multiple rows for one account can trigger a burst
          alert.
        </p>
        <label className="drop">
          <FileUp size={28} />
          <b>Select a CSV or JSON file</b>
          <small>UTF-8 · 1–500 rows · 512 KB maximum</small>
          <input
            aria-label="Transaction file"
            type="file"
            accept=".csv,.json"
            disabled={pending}
            onChange={(e) => {
              F(e.target.files[0]);
              map({});
              alias(false);
              head(false);
              stale(false);
              E("");
              V(null);
              S(null);
            }}
          />
        </label>
        {file?.name.toLowerCase().endsWith(".csv") && !preview && (
          <label className="checkInline">
            <input
              type="checkbox"
              checked={headerless}
              onChange={(e) => head(e.target.checked)}
            />
            First row contains data instead of headings
          </label>
        )}
        <details>
          <summary>File format</summary>
          <p>
            Use CSV with commas, tabs, semicolons or pipes, or a JSON array. Map
            the sender, recipient and INR amount to score a payment. Use
            A000–A023 and R000–R999 or opt into demo aliases. Missing values
            appear as Unknown. Only ready payments are saved.
          </p>
          <p>
            Missing device, IP and country use the sender’s demo profile.
            Missing hour uses 13:00. Missing or unsupported channels use Mobile
            for simulation. Unmapped fields and supplied scores never change the
            model.
          </p>
        </details>
        {error && <div role="alert">{error}</div>}
        {!preview && (
          <button
            className="primary"
            aria-busy={pending}
            disabled={!file || pending}
            onClick={() => submit(false)}
          >
            {pending ? "Checking…" : "Preview file"}
          </button>
        )}
      </section>
      {preview && (
        <section className="panel pad stack">
          <h2>
            {saved ? "Import complete" : "Preview"} · {preview.rows.length} rows
          </h2>
          {!saved && (
            <details
              className="mapping"
              open={preview.ready === 0 || undefined}
            >
              <summary>Map columns &amp; demo IDs</summary>
              <p>
                Match each payment field to a column. Choose Ignore to omit
                optional information. Columns with the same meaning need manual
                selection.
              </p>
              <div className="mapGrid">
                {Object.entries(preview.mapping).map(([field, index]) => (
                  <label key={field}>
                    {
                      {
                        account: "Sender",
                        recipient: "Recipient",
                        amount: "Amount (INR)",
                        channel: "Channel",
                        ip: "IP address",
                        hour: "Local hour",
                        country: "Country",
                        device: "Device",
                      }[field]
                    }
                    <select
                      disabled={pending}
                      value={
                        (Object.hasOwn(mapping, field)
                          ? mapping[field]
                          : index) ?? ""
                      }
                      onChange={(e) => {
                        map({
                          ...mapping,
                          [field]:
                            e.target.value === ""
                              ? null
                              : Number(e.target.value),
                        });
                        stale(true);
                      }}
                    >
                      <option value="">Ignore</option>
                      {preview.columns.map((x, n) => (
                        <option key={n} value={n}>
                          {n + 1} · {x}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
              <label className="checkInline">
                <input
                  type="checkbox"
                  disabled={pending}
                  checked={alias_ids}
                  onChange={(e) => {
                    alias(e.target.checked);
                    stale(true);
                  }}
                />
                Assign unfamiliar IDs to demo profiles in file order
              </label>
              <small>
                Aliases apply to this file only. Check the assigned accounts
                before saving. Changes affect those demo accounts’ histories.
              </small>
            </details>
          )}
          {dirty ? (
            <button
              className="primary"
              disabled={pending}
              onClick={() => submit(false)}
            >
              Update preview
            </button>
          ) : (
            <>
              <div className="importTotals">
                {[
                  ["Ready", preview.ready],
                  ["Skipped", preview.rows.length - preview.ready],
                  ["Ready amount", rupees(preview.total)],
                  ["Flagged", preview.rows.filter((e) => e.score >= 70).length],
                ].map(([k, v]) => (
                  <div key={k}>
                    <small>{k}</small>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
              <p role="status">
                {saved
                  ? saved.ids.length +
                    " payments saved. Select a transaction to inspect its evidence."
                  : "Only ready rows will be imported. Missing or unsupported channels use Mobile for simulation."}{" "}
                {preview.aliases > 0 && preview.aliases + " demo IDs assigned."}
              </p>
            </>
          )}
          <details className="sourceData">
            <summary>Original data · {preview.columns.length} columns</summary>
            <div className="scroll transactionData" tabIndex={0}>
              <table>
                <thead>
                  <tr>
                    <th>Row</th>
                    {preview.columns.map((k, j) => (
                      <th key={j}>{k}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.map((r, i) => (
                    <tr key={i}>
                      <td>{i + 1}</td>
                      {r.source.map((v, j) => (
                        <td key={j}>{v ?? "Unknown"}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
          {!dirty && (
            <>
              <div
                className="scroll transactionData importResults"
                tabIndex={0}
              >
                <table>
                  <thead>
                    <tr>
                      {[
                        "Record",
                        "Account",
                        "Recipient",
                        "Amount",
                        "Risk level",
                        "Risk score",
                        "Payment channel",
                        "Reason",
                      ].map((l) => (
                        <th key={l}>{l}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {preview.rows.map((r, i) => (
                      <tr key={i}>
                        <td data-label="Record">
                          {saved && r.index != null ? (
                            <button
                              className="txlink"
                              onClick={() => open({ id: saved.ids[r.index] })}
                            >
                              {tx(saved.ids[r.index])}
                            </button>
                          ) : (
                            i + 1
                          )}
                        </td>
                        <td data-label="Account">{r.account ?? "Unknown"}</td>
                        <td data-label="Recipient">
                          {r.recipient ?? "Unknown"}
                        </td>
                        <td data-label="Amount">
                          {r.amount == null ? "Unknown" : rupees(r.amount)}
                        </td>
                        <td data-label="Risk level">
                          {r.band ? <Pill band={r.band} /> : <b>Skipped</b>}
                        </td>
                        <td data-label="Risk score" className="scoreCell">
                          {r.score == null ? (
                            "Unknown"
                          ) : (
                            <RiskScore score={r.score} />
                          )}
                        </td>
                        <td data-label="Payment channel">
                          {r.channel ??
                            (r.index == null ? "Unknown" : "Mobile (demo)")}
                        </td>
                        <td data-label="Reason">{r.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
          {!saved && (
            <div className="row">
              <button
                className="outline"
                disabled={pending}
                onClick={() => {
                  V(null);
                  map({});
                  alias(false);
                  stale(false);
                  E("");
                }}
              >
                Cancel preview
              </button>
              <button
                className="primary"
                aria-busy={pending}
                disabled={pending || dirty || !preview.ready}
                onClick={() => submit(true)}
              >
                {pending ? "Importing…" : "Confirm import"}
              </button>
            </div>
          )}
        </section>
      )}
    </>
  );
}
