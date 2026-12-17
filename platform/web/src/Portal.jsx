import React, { useEffect, useState } from "react";
import {
  Sun,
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
import { api, Pager, Pill, rupees, when, tx, Select } from "./base";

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
  const seq = React.useRef(0);
  async function refresh(quiet = false) {
    const id = ++seq.current;
    if (!quiet) B(true);
    try {
      const [events, items] = await Promise.all([
        api("events"),
        api("notifications"),
      ]);
      if (id !== seq.current) return;
      set(events);
      setNotices(items);
      E("");
      if (!quiet) P(0);
    } catch (e) {
      if (id === seq.current) E(e.message);
    } finally {
      if (id === seq.current) B(false);
    }
  }
  useEffect(() => {
    refresh();
    const tick = () => {
      if (!document.hidden) refresh(true);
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
  const rows = data.filter(
    (e) =>
      (!filter || e.status === filter) &&
      (tx(e.id) + " " + e.recipient)
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  return (
    <div className="personal">
      <div className="personalTop">
        <div>
          <Brand />
          <div className="row">
            <InboxButton {...{ notices, select }} />
            <Theme />
            <button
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
            </button>
          </div>
        </div>
      </div>
      <main>
        <div className="heading">
          <div>
            <h1>My transactions</h1>
            <p>
              {user.name} · Account {user.account} · Synthetic payments
            </p>
          </div>
          <button
            aria-label="Refresh transactions"
            className="outline"
            onClick={() => refresh()}
            disabled={busy}
          >
            <RefreshCw size={16} />
            Refresh
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
        <Inbox {...{ data, notices, refresh, selected, select }} />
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
          </div>
          <div className="payLine payHead">
            <span>Transaction</span>
            <span>Time (IST)</span>
            <span>Amount</span>
            <span>Approval status</span>
          </div>
          {rows.slice(10 * page, 10 * page + 10).map((e) => {
            const Icon = states[e.status];
            return (
              <article key={e.id} className="payLine">
                <div>
                  <span className="paymentIcon">
                    <ArrowUpRight size={18} />
                  </span>
                  <div>
                    <b>To {e.recipient}</b>
                    <small>{tx(e.id)}</small>
                  </div>
                </div>
                <span>{when(e.ts)}</span>
                <strong>{rupees(e.amount)}</strong>
                <span className={"status approval " + e.status.split(" ")[0]}>
                  <Icon size={14} />
                  {e.status}
                </span>
                <AppealLink event={e} select={select} />
              </article>
            );
          })}
          {!rows.length && (
            <div className="empty">
              {busy
                ? "Loading transactions…"
                : "No transactions match this view."}
            </div>
          )}
          <Pager n={rows.length} page={page} setPage={P} />
        </section>
      </main>
    </div>
  );
}

export function ImportFile({ refresh, open }) {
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
      if (!["csv", "json"].includes(format) || file.size > 131072 || !file.size)
        throw new Error("Select a nonempty CSV or JSON file up to 128 KB.");
      const content = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      const result = await api("imports", {
        format,
        content,
        confirmation: commit ? preview.confirmation : null,
      });
      if (commit) {
        S(result);
        await refresh();
      } else V(result);
    } catch (e) {
      E(e.message);
      V(null);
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
          <small>UTF-8 · 1–100 payments · 128 KB maximum</small>
          <input
            aria-label="Transaction file"
            type="file"
            accept=".csv,.json"
            disabled={pending}
            onChange={(e) => {
              F(e.target.files[0]);
              E("");
              V(null);
              S(null);
            }}
          />
        </label>
        <details>
          <summary>File format</summary>
          <p>
            Include account (A000–A023), amount in rupees with up to two
            decimals and recipient (R000–R999). Optional fields are device,
            country, ip, channel (Mobile, Web, Branch or ATM) and hour (0–23).
            Omitted details use the account’s reference profile and 13:00. The
            hour only affects time-of-day risk. JSON files must contain an array
            of objects.
          </p>
        </details>
        {error && <div role="alert">{error}</div>}
        {!preview && (
          <button
            className="primary"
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
            {saved ? "Import complete" : "Preview"} · {preview.rows.length}{" "}
            payments
          </h2>
          <p role="status">
            {saved
              ? saved.flagged +
                " flagged for review. Select a transaction to inspect its evidence."
              : preview.rows.filter((e) => e.score >= 70).length +
                " would be flagged for review. No rows saved yet."}
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Record",
                    "Account",
                    "Recipient",
                    "Amount",
                    "Risk",
                    "Reason",
                  ].map((l) => (
                    <th key={l}>{l}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.rows.map((r, i) => (
                  <tr key={i}>
                    <td>
                      {saved ? (
                        <button
                          className="txlink"
                          onClick={() => open({ id: saved.ids[i] })}
                        >
                          {tx(saved.ids[i])}
                        </button>
                      ) : (
                        i + 1
                      )}
                    </td>
                    <td>{r.account}</td>
                    <td>{r.recipient}</td>
                    <td>{rupees(r.amount)}</td>
                    <td>
                      <Pill band={r.band} /> {r.score}
                    </td>
                    <td>{r.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!saved && (
            <div className="row">
              <button
                className="outline"
                disabled={pending}
                onClick={() => V(null)}
              >
                Cancel preview
              </button>
              <button
                className="primary"
                disabled={pending}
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
