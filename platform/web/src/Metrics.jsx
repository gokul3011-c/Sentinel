import { Experiment } from "./Experiment";
import React, { useState } from "react";
import { Select } from "./base";
const pct = (x) => (x == null ? "—" : (x * 100).toFixed(2) + "%");
export function Evaluation({ data: d }) {
  const [cut, C] = useState("70");
  const row = d.thresholds.find((x) => x.threshold === +cut);
  return (
    <>
      <div className="tiles metricTiles">
        {["Accuracy", "Precision", "Recall", "F1"].map((name, i) => {
          const k = name.toLowerCase(),
            v = d[k];
          return (
            <section key={k} className="panel pad">
              <b>{name === "F1" ? "F1 score" : name}</b>
              <strong>{pct(v)}</strong>
              <div className="track">
                <i
                  style={{
                    width: pct(v),
                    background: ["#517cff", "#0ab49a", "#ec9346", "#9570ee"][i],
                  }}
                />
              </div>
              <small>
                {
                  [
                    "Correct decisions",
                    "Alerts that were suspicious",
                    "Suspicious cases found",
                    "Precision and recall balance",
                  ][i]
                }
              </small>
            </section>
          );
        })}
      </div>
      <Experiment baseline={d} />
      <div className="compare">
        <section className="panel pad stack">
          <h2>Classification results</h2>
          <p>{d.count} synthetic payments · Review threshold 70</p>
          <div className="matrix">
            <span>Actual / decision</span>
            <span>Referred</span>
            <span>Below 70</span>
            <b>Suspicious</b>
            <div className="hit">
              <strong>{d.tp}</strong>Detected
            </div>
            <div className="miss">
              <strong>{d.fn}</strong>Missed
            </div>
            <b>Legitimate</b>
            <div className="miss">
              <strong>{d.fp}</strong>False alerts
            </div>
            <div className="hit">
              <strong>{d.tn}</strong>Cleared
            </div>
          </div>
          <p>
            {pct(d.false_positive_rate)} of legitimate payments triggered a
            review.
          </p>
        </section>
        <section className="panel pad stack">
          <h2>Referrals by scenario</h2>
          <div className="key">
            <span>Suspicious</span>
            <span>Legitimate</span>
          </div>
          {d.breakdown.map((r) => (
            <div className="scenario" key={r.scenario}>
              <div>
                <span>{r.scenario}</span>
                <b>
                  {r.referred} / {r.total} · {pct(r.referred / r.total)}
                </b>
              </div>
              <div className="track">
                <i
                  style={{
                    width: pct(r.referred / r.total),
                    background: r.positive ? "#517cff" : "#ed9847",
                  }}
                />
              </div>
            </div>
          ))}
        </section>
      </div>
      <section className="panel pad stack">
        <div className="row">
          <h2>Threshold comparison</h2>
          <Select
            label="Test threshold"
            value={cut}
            set={C}
            options={d.thresholds.map((x) => [
              String(x.threshold),
              "Score ≥ " + x.threshold,
            ])}
          />
        </div>
        <p>
          Explore the same {d.count} payments at different cutoffs. The live
          review threshold stays at 70.
        </p>
        <div className="whatif" aria-live="polite">
          {[
            [row.per_thousand.toFixed(1), "Alerts per 1,000"],
            [row.fp, "False alerts"],
            [row.fn, "Missed cases"],
            [pct(row.recall), "Recall"],
          ].map(([n, l]) => (
            <div key={l}>
              <small>{l}</small>
              <h2>{n}</h2>
            </div>
          ))}
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Threshold",
                  "Referred",
                  "Precision",
                  "Recall",
                  "F1 score",
                  "False positive rate",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {d.thresholds.map((r) => (
                <tr
                  className={+cut === r.threshold ? "picked" : ""}
                  key={r.threshold}
                >
                  <td>
                    {r.threshold}
                    {r.threshold === 70 ? " · Live" : ""}
                  </td>
                  <td>{r.tp + r.fp}</td>
                  <td>{pct(r.precision)}</td>
                  <td>{pct(r.recall)}</td>
                  <td>{pct(r.f1)}</td>
                  <td>{pct(r.false_positive_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel pad stack">
        <h2>Evaluation method</h2>
        <p>
          Average precision across thresholds · Six-factor score with
          escalations {pct(d.average_precision)} · Isolation Forest alone{" "}
          {pct(d.model_ap)}.
        </p>
        <p>
          Five seeded runs of 180 labeled synthetic payments use separate
          histories and six scenarios. The model trains on 720 separate normal
          examples. Employee imports are excluded. The generator deliberately
          includes many suspicious payments, so these results cannot predict
          performance at a bank.
        </p>
        <details>
          <summary>Results by run</summary>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Seed</th>
                  <th>Accuracy</th>
                  <th>Precision</th>
                  <th>Recall</th>
                  <th>F1 score</th>
                </tr>
              </thead>
              <tbody>
                {d.runs.map((r) => (
                  <tr key={r.seed}>
                    <td>{r.seed}</td>
                    <td>{pct(r.accuracy)}</td>
                    <td>{pct(r.precision)}</td>
                    <td>{pct(r.recall)}</td>
                    <td>{pct(r.f1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>
    </>
  );
}

export function RiskMap({ events, open }) {
  const [selected, set] = useState(null);
  const labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const grid = Array.from({ length: 42 }, () => []);
  events.forEach((e) => {
    const date = new Date((e.ts + 19800) * 1000);
    grid[
      ((date.getUTCDay() + 6) % 7) * 6 + Math.floor(date.getUTCHours() / 4)
    ].push(e);
  });
  const format = (i) => String(i * 4).padStart(2, "0") + ":00";
  const caption = (i) =>
    labels[Math.floor(i / 6)] +
    " " +
    format(i % 6) +
    "–" +
    format((i % 6) + 1) +
    " IST";
  const flagged = (arr) => arr.filter((e) => e.score >= 70);
  const arr = grid[selected] || [];
  return (
    <section className="panel pad stack">
      <div className="row">
        <h2>When payments are flagged</h2>
        <small>Day and time · IST</small>
      </div>
      <p>
        Share of payments scoring 70 or higher. Select a cell to see the count
        and inspect the latest alert.
      </p>
      <div className="heatGrid">
        <span />
        {Array.from({ length: 6 }, (_, i) => (
          <small key={i}>{format(i)}</small>
        ))}
        {grid.map((rows, i) => {
          const n = rows.length,
            flags = flagged(rows).length,
            rate = n ? (100 * flags) / n : 0;
          return (
            <React.Fragment key={i}>
              {i % 6 === 0 && <b>{labels[i / 6]}</b>}
              <button
                disabled={!n}
                aria-pressed={selected === i}
                aria-label={caption(i) + " · " + flags + " flagged of " + n}
                key={i}
                className={
                  "cell c" +
                  (!n
                    ? "x"
                    : rate === 0
                      ? 0
                      : rate < 10
                        ? 1
                        : rate < 25
                          ? 2
                          : 3)
                }
                onClick={() => set(i)}
              >
                {n ? Number(rate.toFixed(1)) + "%" : "—"}
              </button>
            </React.Fragment>
          );
        })}
      </div>
      <div className="heatKey">
        {["0%", "Under 10%", "10 to <25%", "25% or more", "No payments"].map(
          (s, i) => (
            <span key={i}>
              <i className={"c" + (i === 4 ? "x" : i)} />
              {s}
            </span>
          ),
        )}
      </div>
      {selected !== null && (
        <div className="row" aria-live="polite">
          <b>
            {caption(selected)} · {flagged(arr).length} flagged of {arr.length}
          </b>
          {flagged(arr).length > 0 && (
            <button className="link" onClick={() => open(flagged(arr)[0])}>
              View latest alert
            </button>
          )}
        </div>
      )}
      <details>
        <summary>View counts as a table</summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Period</th>
                <th>Payments</th>
                <th>Flagged</th>
                <th>Rate</th>
              </tr>
            </thead>
            <tbody>
              {grid.map((r, i) => (
                <tr key={i}>
                  <td>{caption(i)}</td>
                  <td>{r.length}</td>
                  <td>{flagged(r).length}</td>
                  <td>{r.length ? pct(flagged(r).length / r.length) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
