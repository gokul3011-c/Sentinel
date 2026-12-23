import React from "react";
import { Pill, levels, colors } from "./base";

const originalLabels = {
  A: "ML anomaly",
  M: "Amount deviation",
  F: "Frequency",
  C: "Context",
  N: "Network",
};
const ranges = ["0–34.99", "35–69.99", "70–89.99", "90–100"];
const actions = ["Allow", "Monitor", "Hold for review", "Urgent investigation"];

export function Contributions({ d }) {
  const current = !!d.diagnostics;
  const rules =
    d.rules ?? d.floors.map(([name, minimum]) => ({ name, minimum }));
  const tone = colors[levels.indexOf(d.band)];
  const max = Math.max(...Object.values(d.weights)) * 100;
  return (
    <section className="assessmentCard breakdown" style={{ "--tone": tone }}>
      <div className="transferHead">
        <h3>Risk contribution breakdown</h3>
        <div>
          <Pill band={d.band} />
        </div>
      </div>
      <div className="riskMath">
        <span>
          Weighted score <b>{d.base}</b>
        </span>
        <span>
          Escalation <b>+{Number((d.score - d.base).toFixed(2))}</b>
        </span>
        <span>
          Final score <b>{d.score} / 100</b>
        </span>
      </div>
      <div>
        {Object.entries(d.weights).map(([k, w]) => {
          const factor = d.factors?.find((f) => f.key === k);
          const points =
            factor?.points ?? Number((d.components[k] * w).toFixed(4));
          const label = factor?.label ?? originalLabels[k];
          return (
            <div className="factor" key={k}>
              <div className="pointsTitle">
                <b>
                  {label} <span>· {Math.round(w * 100)}%</span>
                </b>
                <strong>+{points} pts</strong>
              </div>
              <div
                className="factorBar"
                role="img"
                aria-label={
                  label +
                  " contributes " +
                  points +
                  " points out of " +
                  Math.round(w * 100)
                }
              >
                <i style={{ width: (100 * points) / max + "%" }} />
              </div>
              <small>
                <b>{d.components[k]} / 100</b> · {factor?.detail}
              </small>
              {k === "F" && d.frequency_signals?.five != null && (
                <p>
                  Highest index only · 5 min{" "}
                  {d.frequency_signals.five.toFixed(1)} · 1 hr{" "}
                  {d.frequency_signals.hour.toFixed(1)} · 24 hr{" "}
                  {d.frequency_signals.day.toFixed(1)}
                </p>
              )}
            </div>
          );
        })}
      </div>
      <small>
        Bars share a {max}-point scale. Each factor is scored out of 100 and
        multiplied by its weight. The total is rounded to two decimals.
      </small>
      {rules.length > 0 && (
        <div className="ruleList">
          <h3>Escalation rules</h3>
          <p>
            Only the highest minimum applies.{" "}
            {d.floor > d.base
              ? "It raised the final score."
              : "The weighted score already meets it."}
          </p>
          {rules.map((rule) => (
            <div key={rule.name}>
              <b>
                {rule.name} · minimum {rule.minimum}
              </b>
              <p>{rule.detail}</p>
            </div>
          ))}
        </div>
      )}
      <div className="priorityScale">
        <h3>Risk classification</h3>
        <div aria-hidden="true">
          {levels.map((level, i) => (
            <i key={level} style={{ background: colors[i] }} />
          ))}
        </div>
        {levels.map((level, i) => (
          <div key={level} className={d.band === level ? "priorityActive" : ""}>
            <b>
              <i style={{ background: colors[i] }} />
              {level}
            </b>
            <span>{ranges[i]}</span>
            <span>{actions[i]}</span>
          </div>
        ))}
      </div>
      <small>
        Scores indicate investigation priority. They do not estimate the
        probability of fraud.{" "}
        {current &&
          "Isolation Forest and network indicators provide supporting evidence. They carry no direct weight."}
      </small>
    </section>
  );
}
