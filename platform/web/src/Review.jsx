import { Field } from "./Transfer";
const hints = {
  amount:
    "Enter a realistic rupee amount. Try ₹1,700 for a normal payment or ₹75,000 for a large transfer. Use up to two decimal places.",
  hour: "Use a local hour from 0 to 23. Enter 13 for 1 pm or 3 for 3 am.",
  device:
    "Use a demo ID such as D001. Keep the usual device for a routine payment.",
  ip: "Use the documentation range 192.0.2.1 to 192.0.2.254. Do not enter a real address.",
  recipient:
    "Use R000 to R999. Try the prefilled recipient for a familiar payee.",
  country: "Select the country where the payment starts. IN represents India.",
  channel:
    "Choose the payment method. For example, use UPI for an everyday transfer.",
};
import { Progress, usePayment } from "./Progress";
import { Reports } from "./Reports";
import React, { useState, useEffect } from "react";
import { TicketContext, DecisionPanel } from "./Tickets";
import { ChevronRight, Play } from "lucide-react";
import {
  RiskScore,
  ActionButton,
  api,
  rupees,
  when,
  tx,
  Pill,
  Status,
  Dialog,
  Person,
  levels,
  colors,
} from "./base";
import { Contributions } from "./Contributions";
import { Assessment, Gauge } from "./Assessment";
import { Activity } from "./Customers";
const presets = [
  "Normal purchase",
  "Extreme amount",
  "Account takeover",
  "Watchlist match",
];
function example(p, i) {
  const info = {
    amount: p.median / 100,
    channel: "Mobile",
    hour: 13,
    device: p.device,
    country: p.country,
    ip: p.ip,
    recipient: p.recipient,
  };
  return {
    ...info,
    ...[
      {},
      { amount: p.median / 5 },
      {
        amount: Math.max(75000, p.median * 0.06),
        hour: 3,
        device: "D999",
        country: "US",
        ip: "192.0.2.202",
        recipient: "R999",
      },
      { recipient: "R777" },
    ][i],
  };
}
export function Simulator({ profiles, close, done }) {
  const [account, A] = useState("A000"),
    [type, T] = useState(0),
    [data, D] = useState(example(profiles.A000, 0)),
    [busy, B] = useState(false),
    [error, E] = useState("");
  const [key, K] = useState(() => crypto.randomUUID());
  function reset(a, i) {
    A(a);
    T(i);
    D(example(profiles[a], i));
    K(crypto.randomUUID());
    E("");
  }
  async function submit(e) {
    e.preventDefault();
    B(true);
    try {
      const { id } = await api(
        "events",
        {
          account,
          ...data,
          hour: +data.hour,
          amount: Math.round(+data.amount * 100),
        },
        key,
      );
      await done(id);
    } catch (err) {
      E(err.message);
    } finally {
      B(false);
    }
  }
  return (
    <Dialog title="Simulate transaction" close={close}>
      <form onSubmit={submit} className="form">
        <p>
          Choose a scenario or edit its inputs. Each run saves a synthetic event
          and opens a case for scores of 70 or higher.
        </p>
        <label>
          Scenario
          <select
            value={type}
            onChange={(e) => reset(account, +e.target.value)}
          >
            {presets.map((x, i) => (
              <option key={x} value={i}>
                {x}
              </option>
            ))}
          </select>
        </label>
        <label>
          Customer
          <select value={account} onChange={(e) => reset(e.target.value, type)}>
            {Object.entries(profiles).map(([a, p]) => (
              <option key={a} value={a}>
                {a} · {p.name}
              </option>
            ))}
          </select>
        </label>
        <small>
          Last hour · {profiles[account].hour} payments. Typical hour ·{" "}
          {profiles[account].rate}. Frequency updates automatically when you
          save.
        </small>
        <div className="formgrid">
          {[
            ["amount", "Amount (₹)", 0.01, 10000000],
            ["hour", "Local hour (0–23)", 0, 23],
            ["country", "Country"],
            ["channel", "Channel"],
            ["device", "Device ID"],
            ["recipient", "Recipient ID"],
            ["ip", "IP address"],
          ].map(([k, label, min, max]) => {
            const props = {
              value: data[k],
              onChange: (e) => {
                D({ ...data, [k]: e.target.value });
                K(crypto.randomUUID());
              },
            };
            return (
              <Field key={k} label={label} hint={hints[k]}>
                {k === "channel" ? (
                  <select {...props}>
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
                ) : k === "country" ? (
                  <select {...props}>
                    {["IN", "US", "GB", "SG", "AE", "DE", "AU", "CA"].map(
                      (x) => (
                        <option key={x}>{x}</option>
                      ),
                    )}
                  </select>
                ) : (
                  <input
                    {...props}
                    type={min !== undefined ? "number" : "text"}
                    pattern={
                      k === "device"
                        ? "D[0-9]{3}"
                        : k === "recipient"
                          ? "R[0-9]{3}"
                          : k === "ip"
                            ? String.raw`192\.0\.2\.([1-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-4])`
                            : undefined
                    }
                    min={min}
                    max={max}
                    step={min === 0.01 ? 0.01 : 1}
                    required
                  />
                )}
              </Field>
            );
          })}
        </div>
        <small>
          Use D000–D999, R000–R999 and 192.0.2.1–254. No money moves.
        </small>
        {error && <p role="alert">{error}</p>}
        <button className="primary" aria-busy={busy} disabled={busy}>
          <Play size={16} />
          {busy ? "Analyzing…" : "Run simulation"}
        </button>
      </form>
    </Dialog>
  );
}
export function Graph({ d }) {
  const [selected, S] = useState(d.reason === "Connected accounts" ? 2 : 0);
  const entries = Object.entries(d.links);
  const [entity, others] = entries[selected];
  return (
    <div>
      <div className="graphlabels">
        <small>Account</small>
        <small>Observed entity</small>
        <small>Prior accounts</small>
      </div>
      <div className="graph">
        {entries.map(([node, items], i) => (
          <div key={node} className="graphrow">
            <div>{i === 1 && <strong>{d.account}</strong>}</div>
            <button
              className={i === selected ? "chosen" : ""}
              onClick={() => S(i)}
            >
              <small>{["Device", "IP address", "Recipient"][i]}</small>
              {node}
            </button>
            <div>{items.length ? items.join(" · ") : "New link"}</div>
          </div>
        ))}
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          {[16.7, 50, 83.3].map((y) => (
            <path
              key={y}
              d={"M16 50 C32 50 25 " + y + " 44 " + y + " H84"}
              stroke="#99afd3"
              fill="none"
              vectorEffect="non-scaling-stroke"
              strokeWidth="2"
            />
          ))}
        </svg>
      </div>
      <p>
        <b>{entity}</b> ·{" "}
        {others.length
          ? "Seen in the trusted history of " + others.join(", ") + "."
          : "No prior link in the trusted history."}{" "}
        Shared infrastructure alone cannot establish fraud.
      </p>
    </div>
  );
}
export function Review({ d: initial, close, done, role, username }) {
  const [d, offline] = usePayment(initial);
  const [tab, T] = useState("Risk score");
  return (
    <Dialog wide title={"Transaction " + tx(d.id)} close={close}>
      <div className="detail">
        <div className="tabs">
          {["Risk score", "Evidence", "Network", "History"].map((t) => (
            <button
              aria-pressed={tab === t}
              key={t}
              className={tab === t ? "selected" : ""}
              onClick={() => T(t)}
            >
              {t}
            </button>
          ))}
        </div>
        <TicketContext d={d} role={role} />
        <DecisionPanel {...{ d, role, username, done }} />
        {tab === "Risk score" ? (
          <Assessment d={d} history={() => T("History")} />
        ) : (
          <>
            {" "}
            <div className="row">
              <Person e={d} />
              <h2>{rupees(d.amount)}</h2>
              <Status s={d.status} />
            </div>
            <p>
              {when(d.ts)} IST · Recipient {d.recipient}
            </p>
          </>
        )}{" "}
        <div className="scorebox">
          <div className="row">
            <Pill band={d.band} />
            <RiskScore score={d.score} labeled />
            <b>{d.reason}</b>
          </div>
          <h3>
            {d.source === "Customer report"
              ? "Reported by customer"
              : d.score >= 70
                ? "Why this was flagged"
                : "Why this score"}
          </h3>
          <p>{d.explanation || d.reason}</p>
          <small>{d.recommendation}</small>
        </div>
        {tab === "Evidence" && (
          <>
            {d.status && <Reports id={d.id} key={d.workflow?.report?.id} />}
            {d.activity && (
              <>
                <h3>Payment counts including this transaction</h3>
                <Activity stats={d.activity} />
              </>
            )}
            <h3>Investigation evidence</h3>
            <small>
              Isolation Forest sample score {d.raw} · {d.version}
            </small>
            {d.trace.map((t) => (
              <div className="evidence" key={t.id}>
                <span>{t.id}</span>
                <div>
                  <b>{t.agent}</b> <small> · {t.tool}</small>
                  <p>{t.finding}</p>
                </div>
              </div>
            ))}
          </>
        )}
        {tab === "Network" && <Graph d={d} />}
        {tab === "Risk score" &&
          (d.workflow ? (
            <div className="reviewSplit">
              <Progress {...{ d, role, done, offline }} />
              <Contributions d={d} />
            </div>
          ) : (
            <Contributions d={d} />
          ))}
        {tab === "History" &&
          d.history.map((h, i) => (
            <div className="history" key={i}>
              <b>{h.action}</b>
              <small>
                {h.actor} · {when(h.ts)} IST
              </small>
              <p>{h.note}</p>
            </div>
          ))}
      </div>
    </Dialog>
  );
}
export function NetworkPage({ events, open }) {
  const [d, D] = useState(null),
    [id, I] = useState(
      events.find((x) => x.reason === "Connected accounts")?.id ||
        events[0]?.id,
    ),
    [error, E] = useState("");
  useEffect(() => {
    let ok = true;
    if (id)
      api("events/" + id)
        .then((v) => {
          if (ok) D(v);
        })
        .catch((e) => E(e.message));
    return () => {
      ok = false;
    };
  }, [id]);
  return (
    <section className="panel pad stack">
      <h2>Connected entities</h2>
      <label>
        Transaction
        <select value={id} onChange={(e) => I(e.target.value)}>
          {events.map((e) => (
            <option key={e.id} value={e.id}>
              {tx(e.id)} · {e.name} · {rupees(e.amount)} · {e.reason}
            </option>
          ))}
        </select>
      </label>
      {error && <p role="alert">{error}</p>}
      {d && (
        <>
          <Graph key={id} d={d} />
          <button className="outline" onClick={() => open(d)}>
            View investigation <ChevronRight size={16} />
          </button>
        </>
      )}
    </section>
  );
}
export function Bursts({ profiles }) {
  const [analyzing, setAnalyzing] = useState(false);
  const [sample, setSample] = useState(null);
  async function openSample() {
    E("");
    try {
      setSample(await api("burst/example"));
    } catch (e) {
      E(e.message);
    }
  }
  const [account, A] = useState("A000"),
    [text, T] = useState(Array(23).fill("1700").join(", ")),
    [result, R] = useState(null),
    [err, E] = useState("");
  async function run(e) {
    e?.preventDefault();
    setAnalyzing(true);
    E("");
    try {
      const values = text.split(",").map((x) => x.trim());
      if (values.some((x) => !/^\d+(\.\d{1,2})?$/.test(x)))
        throw Error("Use positive values with up to two decimal places.");
      R(
        await api("burst", {
          account,
          amounts: values.map((v) => Math.round(+v * 100)),
        }),
      );
    } catch (ex) {
      E(ex.message);
    } finally {
      setAnalyzing(false);
    }
  }
  useEffect(() => {
    run();
  }, []);
  return (
    <>
      <form className="panel pad stack" onSubmit={run}>
        <div className="row">
          <h2>One-hour simulation</h2>
          <ActionButton type="button" className="outline" onClick={openSample}>
            ₹15,000 risk example <ChevronRight size={15} />
          </ActionButton>
        </div>
        <label>
          Customer
          <select
            value={account}
            onChange={(e) => {
              A(e.target.value);
              R(null);
            }}
          >
            {Object.entries(profiles).map(([a, p]) => (
              <option key={a} value={a}>
                {a} · {p.name}
              </option>
            ))}
          </select>
        </label>
        <div className="row">
          <button
            type="button"
            className="outline"
            onClick={() => {
              T(Array(23).fill("1700").join(", "));
              R(null);
            }}
          >
            23 equal transfers
          </button>
          <button
            type="button"
            className="outline"
            onClick={() => {
              T(
                "500, 1200, 300, 870, 2300, 750, 420, 3000, 450, 2450, 710, 900",
              );
              R(null);
            }}
          >
            Varying amounts
          </button>
        </div>
        <label>
          Amounts in ₹, separated by commas
          <textarea
            value={text}
            required
            onChange={(e) => {
              T(e.target.value);
              R(null);
            }}
          />
        </label>
        <small>
          Up to 100 transfers, evenly spaced across one hour. This uses a fixed
          reference profile and leaves saved history unchanged.
        </small>
        <button className="primary" aria-busy={analyzing} disabled={analyzing}>
          Analyze burst
        </button>
        {err && <p role="alert">{err}</p>}
      </form>
      {sample && (
        <Dialog
          wide
          title="Six-factor risk example"
          close={() => setSample(null)}
        >
          <div className="detail">
            <div className="exampleHead">
              <div>
                <strong>₹15,000 at 03:00</strong>
                <p>Transfer 23 of 23 · New beneficiary</p>
                <p>
                  This example uses a separate synthetic history of ₹500
                  payments, normally 30 minutes apart. No case or transaction is
                  saved.
                </p>
              </div>
              <Gauge score={sample.score} band={sample.band} />
            </div>
            <Contributions d={sample} />
            <div className="scorebox">
              <b>Recommended action</b>
              <p>{sample.recommendation}</p>
            </div>
          </div>
        </Dialog>
      )}
      {result && (
        <section className="panel pad stack">
          <h2>
            {rupees(result.total)} · {result.count} transfers
          </h2>
          <p>
            {result.ratio}× the reference hourly total of{" "}
            {rupees(result.baseline)}. Bar height shows risk out of 100.
          </p>
          <div className="bars">
            {result.points.map((x) => (
              <div
                title={"#" + x.index + " " + x.score + " / 100"}
                key={x.index}
                style={{
                  height: Math.max(2, x.score) + "%",
                  background: colors[levels.indexOf(x.band)],
                }}
              />
            ))}
          </div>
          <div className="scroll transactionData">
            <table>
              <thead>
                <tr>
                  {[
                    "Transfer",
                    "Amount",
                    "Running total",
                    "Risk score",
                    "Risk level",
                    "Reason",
                  ].map((x) => (
                    <th key={x}>{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.points.map((x) => (
                  <tr key={x.index}>
                    <td>{x.index}</td>
                    <td>{rupees(x.amount)}</td>
                    <td>{rupees(x.total)}</td>
                    <td>{x.score}</td>
                    <td>
                      <Pill band={x.band} />
                    </td>
                    <td className="wrap">
                      <details>
                        <summary>Why this score</summary>
                        {x.explanation}
                      </details>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}
