import React, { useState } from "react";
import { Landmark, ShieldCheck, RefreshCw } from "lucide-react";
import { api, rupees, Pill, Status, when } from "./base";
import "./assessment.css";
import { Contributions } from "./Contributions";

const tones = {
  Low: "#10b890",
  Medium: "#e7a31e",
  High: "#ff8c24",
  Critical: "#f34f6a",
};
export function Gauge({ score, band }) {
  const arc = "M 22 151 A 128 128 0 0 1 278 151";
  return (
    <div
      className="gauge"
      style={{ "--tone": tones[band] }}
      role="meter"
      aria-label="Transaction risk"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={score}
      aria-valuetext={score + " out of 100, " + band}
    >
      <svg viewBox="0 0 300 178" aria-hidden="true">
        <path
          d={arc}
          fill="none"
          stroke="var(--line)"
          strokeWidth="16"
          strokeLinecap="round"
        />
        {score > 0 && (
          <path
            d={arc}
            className="liveArc"
            fill="none"
            stroke="var(--tone)"
            strokeWidth="16"
            strokeLinecap="round"
            pathLength="100"
            strokeDasharray="100 100"
            strokeDashoffset={100 - score}
          />
        )}
        <text x="22" y="175">
          0
        </text>
        <text x="278" y="175">
          100
        </text>
        <text className="gaugeValue" x="150" y="131">
          {score}
        </text>
        <text className="gaugeLabel" x="150" y="154">
          RISK SCORE
        </text>
      </svg>
      <Pill band={band} />
    </div>
  );
}

function Pairs({ items }) {
  return (
    <dl className="pairs">
      {items.map(([k, v]) => (
        <div key={k}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Assessment({ d, history }) {
  const [result, set] = useState(null),
    [running, busy] = useState(false),
    [error, fail] = useState("");
  const stats = d.activity,
    personal = stats?.basis === "personal";
  const isNew = d.novel?.includes("recipient");
  const quality = !stats
    ? "Unavailable"
    : !personal
      ? "Limited"
      : stats.trusted >= 30
        ? "Strong"
        : "Moderate";
  async function recheck() {
    busy(true);
    set(null);
    fail("");
    try {
      set(await api("events/" + d.id + "/recheck", {}));
    } catch (e) {
      fail(e.message);
    } finally {
      busy(false);
    }
  }
  return (
    <>
      <div className="riskTools">
        <small>{when(d.ts)} IST</small>
        <button
          className="outline"
          aria-busy={running}
          disabled={running}
          onClick={recheck}
        >
          <RefreshCw size={15} />
          {running
            ? "Checking…"
            : d.diagnostics
              ? "Re-run investigation"
              : "Compare six-factor score"}
        </button>
        {d.status && (
          <button
            className="caseLink"
            title="Show case history"
            onClick={history}
          >
            <ShieldCheck size={16} />
            CASE-{String(d.id).padStart(5, "0")}
          </button>
        )}
      </div>
      {!d.diagnostics && (
        <p className="rechecked">
          This payment was scored under an earlier policy. Compare it with the
          current six factors using the history available at that time.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {result && (
        <div className="rechecked" role="status">
          <b>
            Rechecked · {result.score} / 100 · {result.band}
          </b>
          <p>
            {result.reason}.{" "}
            {result.score === d.score
              ? "The score matches the saved result."
              : "The original score remains unchanged."}{" "}
            No case changes were made.
          </p>
        </div>
      )}
      {result && !d.diagnostics && (
        <>
          <h3>Current policy · {result.version} · Comparison only</h3>
          <Contributions d={result} />
          <button className="outline" onClick={() => set(null)}>
            Close comparison
          </button>
          <h3>Original assessment</h3>
        </>
      )}
      <div className="assessGrid">
        <section className="assessmentCard transferCard">
          <div className="transferHead">
            <div>
              <small>Transfer</small>
              <strong>{rupees(d.amount)}</strong>
            </div>
            <span>
              <Landmark size={23} />
            </span>
          </div>
          <Pairs
            items={[
              ["From", d.name + " · " + d.account],
              [
                "Beneficiary account",
                d.payee_name ? d.payee_name + " · " + d.recipient : d.recipient,
              ],
              ["Channel", d.channel],
              ["Device", d.device],
              ["IP address", d.ip],
              ["Country", d.country],
            ]}
          />
          <div className="trustRow">
            <div>
              <small>Beneficiary trust</small>
              <strong>{d.recipient}</strong>
            </div>
            <span className={"status " + (isNew ? "Pending" : "Approved")}>
              {isNew ? "New" : "Familiar"}
            </span>
          </div>
          <div className="caseState">
            <span>Case status</span>
            <Status s={d.status} />
          </div>
        </section>
        <section className="assessmentCard scoreCard">
          <div className="transferHead">
            <h3>Risk assessment</h3>
            <small>Engine · {d.version}</small>
          </div>
          <Gauge score={d.score} band={d.band} />
          <div className="indicators">
            {[
              [
                "ML anomaly",
                (d.diagnostics?.anomaly ?? d.components.A) + "/100",
              ],
              ["Network", (d.diagnostics?.network ?? d.components.N) + "/100"],
              ["Confidence", "Uncalibrated"],
              ["Data quality", quality],
            ].map(([k, v]) => (
              <div key={k}>
                <small>{k}</small>
                <b>{v}</b>
              </div>
            ))}
          </div>
        </section>
      </div>
      <div className="assessmentCard baseline">
        <div className="transferHead">
          <h3>Customer baseline</h3>
          <small>
            {personal
              ? "Personal · 30 days"
              : stats
                ? "Reference profile"
                : "Saved profile"}
          </small>
        </div>
        <Pairs
          items={[
            ["Median transfer", rupees(d.median)],
            [
              "95th percentile",
              stats?.p95 != null ? rupees(stats.p95) : "Unavailable",
            ],
            [
              "Samples",
              stats?.samples ?? (personal ? stats.trusted : "Unavailable"),
            ],
          ]}
        />
        <details>
          <summary>How to read these values</summary>
          <p>
            The score measures review priority. Isolation Forest does not
            provide calibrated confidence. Data quality here measures personal
            history coverage. It is limited when using a reference profile,
            moderate with 8–29 eligible payments across at least 3 days, and
            strong with 30 or more across at least 3 days.
          </p>
          <p>
            The 95th percentile is the amount at or below which at least 95% of
            baseline payments fall.{" "}
            {d.diagnostics
              ? "A familiar beneficiary is the reference recipient or appears in eligible history."
              : "This archived assessment compares the beneficiary with the reference recipient."}{" "}
            A new recipient alone cannot establish fraud.
          </p>
        </details>
      </div>
    </>
  );
}
