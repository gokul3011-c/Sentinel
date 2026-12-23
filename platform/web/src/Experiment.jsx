import React, { useState, useEffect } from "react";
import { api } from "./base";
import { Skeleton } from "./Care";
const fields = [
  ["accuracy", "Accuracy", 92.89],
  ["precision", "Precision", 96.35],
  ["recall", "Recall", 88.1],
  ["f1", "F1", 92.04],
  ["false_positive_rate", "False positive rate", 2.92],
];
const pct = (x) => (x == null ? "Unavailable" : (100 * x).toFixed(2) + "%");
function Curve({ data, metric, title, axes }) {
  return (
    <div>
      <b>{title}</b>
      <svg
        viewBox="0 0 300 177"
        role="img"
        aria-label={
          title +
          " · policy " +
          data.policy[metric + "_auc"].toFixed(4) +
          " · candidate " +
          data.candidate[metric + "_auc"].toFixed(4)
        }
      >
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <path
              d={`M32 ${146 - t * 130}H284 M${32 + 252 * t} 16V146`}
              stroke="var(--control)"
            />
            <text
              x="26"
              y={150 - t * 130}
              textAnchor="end"
              fill="currentColor"
              fontSize="10"
            >
              {t}
            </text>
            <text
              x={32 + 252 * t}
              y="164"
              textAnchor="middle"
              fill="currentColor"
              fontSize="10"
            >
              {t}
            </text>
          </g>
        ))}
        {["policy", "candidate"].map((k, i) => (
          <polyline
            fill="none"
            stroke={i ? "var(--accent)" : "var(--warn)"}
            strokeDasharray={i ? "" : "4 3"}
            strokeWidth="2"
            key={k}
            points={data[k][metric]
              .map(([x, y]) => 32 + x * 252 + "," + (146 - y * 130))
              .join(" ")}
          />
        ))}
      </svg>
      <small>{axes} · Area under curve</small>
      <p>
        Dashed policy {data.policy[metric + "_auc"].toFixed(4)} · Solid
        candidate {data.candidate[metric + "_auc"].toFixed(4)}
      </p>
    </div>
  );
}
export function Experiment({ baseline }) {
  const [data, D] = useState(null),
    [err, E] = useState(""),
    [n, N] = useState(0),
    [cut, C] = useState(null);
  useEffect(() => {
    let ok = true;
    E("");
    api("research")
      .then((d) => {
        if (ok) D(d);
      })
      .catch((ex) => {
        if (ok) E(ex.message);
      });
    return () => {
      ok = false;
    };
  }, [n]);
  if (err)
    return (
      <p role="alert">
        {err}
        <button onClick={() => N(n + 1)} className="link">
          Retry
        </button>
      </p>
    );
  if (!data) return <Skeleton label="model comparison" />;
  if (!data.current)
    return (
      <p>Evaluation pending. Run the offline evaluation to compare models.</p>
    );
  const d = data.current,
    c = d.candidate,
    s = d.thresholds.find((x) => x.threshold === (cut ?? c.threshold));
  return (
    <section className="panel pad stack research">
      <div className="row">
        <h2>Offline model comparison</h2>
        <span className="status">Research only</span>
      </div>
      <p>
        {d.selected} · {d.version} ·{" "}
        {new Date(d.created * 1000).toISOString().slice(0, 10)} UTC
      </p>
      <p>
        {d.dataset} · {c.count.toLocaleString()} unseen synthetic payments ·
        Fixed threshold {c.threshold.toFixed(2)}. The original benchmark uses{" "}
        {baseline.count} payments. Both holdout columns use the same separate
        test set.
      </p>
      <div
        className="scroll metricCompare"
        aria-label="Model results"
        role="region"
        tabIndex={0}
      >
        <table>
          <thead>
            <tr>
              {[
                "Metric",
                "Supplied",
                "Reproduced",
                "Policy · holdout",
                "Candidate · holdout",
                "Target",
                "Result",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {fields.map(([k, title, val], i) => {
              const good = i === 4 ? c[k] <= 0.03 : c[k] >= 0.95;
              return (
                <tr key={k}>
                  <td>{title}</td>
                  <td data-label="Supplied">{val.toFixed(2)}%</td>
                  <td data-label="Reproduced">{pct(baseline[k])}</td>
                  <td data-label="Policy · holdout">{pct(d.policy[k])}</td>
                  <td data-label="Candidate · holdout">
                    <b>{pct(c[k])}</b>
                  </td>
                  <td data-label="Target">{i === 4 ? "≤ 3%" : "≥ 95%"}</td>
                  <td
                    data-label="Result"
                    style={{ color: good ? "var(--good)" : "var(--bad)" }}
                  >
                    {good ? "Target achieved" : "Below target"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="matrix">
        <span>Candidate</span>
        <span>Referred</span>
        <span>Below cut</span>
        <b>Suspicious</b>
        <div className="hit">
          <strong>{c.tp}</strong>Detected
        </div>
        <div className="miss">
          <strong>{c.fn}</strong>Missed
        </div>
        <b>Legitimate</b>
        <div className="miss">
          <strong>{c.fp}</strong>False alerts
        </div>
        <div className="hit">
          <strong>{c.tn}</strong>Cleared
        </div>
      </div>
      <p>
        False negatives {pct(c.false_negative_rate)} · 95% intervals for recall{" "}
        {c.recall_ci.map(pct).join(" – ")} and false positives{" "}
        {c.fpr_ci.map(pct).join(" – ")}. Synthetic scenarios have distinctive
        patterns and high fraud prevalence. Results may differ at a bank.
      </p>
      <div className="careGrid curves">
        <Curve
          data={d}
          metric="roc"
          title="ROC curve"
          axes="False positive rate (x) / Recall (y)"
        />
        <Curve
          data={d}
          metric="pr"
          title="Precision and recall"
          axes="Recall (x) / Precision (y)"
        />
      </div>
      <h3>Validation threshold</h3>
      <label>
        Preview cut · {s.threshold.toFixed(2)}
        <input
          aria-label="Validation cut"
          type="range"
          min="1"
          max="99"
          step="1"
          value={Math.round(s.threshold * 100)}
          onChange={(e) => C(+e.target.value / 100)}
        />
      </label>
      <p>
        Recall {pct(s.recall)} · Precision {pct(s.precision)} · F1 {pct(s.f1)} ·
        False positives {pct(s.false_positive_rate)} on {s.count} validation
        payments. The slider leaves the test result and live policy unchanged.
      </p>
      <details>
        <summary>Compare {d.models.length} validation runs</summary>
        <div className="scroll" tabIndex={0}>
          <table>
            <thead>
              <tr>
                {[
                  "Model",
                  "Cut",
                  "Recall",
                  "Precision",
                  "F1",
                  "False positives",
                  "Batch ms",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {d.models.map((r) => (
                <tr key={r.model}>
                  <td>{r.model}</td>
                  <td>{r.threshold}</td>
                  <td>{pct(r.recall)}</td>
                  <td>{pct(r.precision)}</td>
                  <td>{pct(r.f1)}</td>
                  <td>{pct(r.false_positive_rate)}</td>
                  <td>{r.batch_ms}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {!!Object.keys(d.importance).length && (
        <>
          <h3>Feature importance</h3>
          <small>
            Largest drops in validation average precision after shuffling one
            input
          </small>
          {Object.entries(d.importance)
            .slice(0, 5)
            .map(([name, v]) => (
              <div key={name}>
                <div className="row">
                  <b>{name}</b>
                  <small>{pct(v)}</small>
                </div>
                <div className="track">
                  <i
                    style={{
                      width: pct(
                        Math.max(0, v) / Object.values(d.importance)[0],
                      ),
                      background: "var(--accent)",
                    }}
                  />
                </div>
              </div>
            ))}
        </>
      )}
      {data.history.length > 1 && (
        <details>
          <summary>Recent experiment recall</summary>
          {data.history.map((r) => (
            <p key={r.created}>
              {new Date(r.created * 1000).toLocaleString()} · {pct(r.recall)}
            </p>
          ))}
        </details>
      )}
    </section>
  );
}
