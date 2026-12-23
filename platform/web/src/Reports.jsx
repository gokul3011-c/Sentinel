import {
  ChevronRight,
  Activity,
  CheckCircle2,
  ShieldAlert,
  Ticket,
} from "lucide-react";
import React, { useEffect, useState } from "react";
import { api, when, tx } from "./base";
import { Skeleton, pdf } from "./Care";

export function Reports({ id }) {
  const [rows, R] = useState(null),
    [v, V] = useState(0),
    [err, E] = useState(""),
    [q, Q] = useState(""),
    [tick, T] = useState(0),
    [busy, B] = useState(false);
  const path = "events/" + id + "/reports";
  useEffect(() => {
    let alive = true;
    E("");
    api(path)
      .then((data) => {
        if (alive) {
          R(data);
          V(0);
        }
      })
      .catch((ex) => {
        if (alive) E(ex.message);
      });
    return () => {
      alive = false;
    };
  }, [path, tick]);
  const r = rows?.[v],
    matches = (s) => String(s).toLowerCase().includes(q.trim().toLowerCase());
  async function run(action, fn) {
    B(action);
    E("");
    try {
      await fn();
    } catch (ex) {
      E(ex.message);
    } finally {
      B(false);
    }
  }
  const fields = Object.entries({ ...r?.fields, ...r?.evidence }).filter(
    ([k, val]) => matches(k + " " + val),
  );
  const tasks = r?.plans.filter((t) => matches(JSON.stringify(t))) || [];
  return (
    <section className="staffReport stack">
      <h3>Investigation report</h3>
      {err && (
        <div role="alert">
          {err}{" "}
          <button className="link" onClick={() => T(tick + 1)}>
            Retry
          </button>
        </div>
      )}
      {!rows && !err && <Skeleton label="report" />}
      {rows && !r && <p>No recorded version for this case.</p>}
      {r && (
        <>
          <div className="row">
            <select
              aria-label="Report version"
              value={v}
              onChange={(e) => V(+e.target.value)}
            >
              {rows.map((x, i) => (
                <option key={x.id} value={i}>
                  V{x.id} · {when(x.created)} IST {i === 0 ? "· Latest" : ""}
                </option>
              ))}
            </select>
            <button
              aria-busy={busy === "export"}
              disabled={!!busy}
              className="outline"
              onClick={() =>
                run("export", () =>
                  pdf(
                    "reports/" + r.id + "/pdf",
                    "Investigation-" + id + "-V" + r.id,
                  ),
                )
              }
            >
              Export report PDF
            </button>
          </div>
          {!r.available && v === 0 && (
            <button
              aria-busy={busy === "retry"}
              disabled={!!busy}
              className="outline"
              onClick={() =>
                run("retry", async () => {
                  await api(path + "/retry", {});
                  T(tick + 1);
                })
              }
            >
              Retry analysis
            </button>
          )}
          <input
            type="search"
            aria-label="Search report"
            placeholder="Search this version"
            value={q}
            onChange={(e) => Q(e.target.value)}
          />
          {!q && <p>{r.fields.Summary}</p>}
          {tasks.map((t) => (
            <details className="plan" key={t.action} open={!!q || undefined}>
              <summary>
                <b>
                  {t.priority} · {t.action}
                </b>
                <small> {t.evidence.join(" · ")}</small>
              </summary>
              <dl>
                {Object.entries(t)
                  .slice(3)
                  .map(([k, val]) => (
                    <React.Fragment key={k}>
                      <dt>{k}</dt>
                      <dd>{val}</dd>
                    </React.Fragment>
                  ))}
              </dl>
            </details>
          ))}
          {fields.length > 0 && (
            <details open={!!q || !r.available || undefined}>
              <summary>Review report and sources ({fields.length})</summary>
              <dl>
                {fields.map(([k, val]) => (
                  <React.Fragment key={k}>
                    <dt>{k}</dt>
                    <dd>{val}</dd>
                  </React.Fragment>
                ))}
              </dl>
            </details>
          )}
          {!fields.length && !tasks.length && (
            <p>No matching evidence. Try a different search.</p>
          )}
          <small>
            Deterministic analysis · A human reviewer decides each case.
          </small>
        </>
      )}
    </section>
  );
}
export function Alerts({ open, go }) {
  const [rows, R] = useState(null),
    [err, E] = useState(""),
    [tick, T] = useState(0);
  useEffect(() => {
    let live = true;
    async function get() {
      try {
        const data = await api("staff-alerts");
        if (live) {
          R(data);
          E("");
        }
      } catch (ex) {
        if (live) E(ex.message);
      }
    }
    get();
    const timer = setInterval(get, 12000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [tick]);
  return (
    <>
      <div className="feedHeading">
        <b>Recent team activity</b>
        <span>Latest updates</span>
      </div>
      {err ? (
        <p role="alert">
          {err}{" "}
          <button className="link" onClick={() => T(tick + 1)}>
            Retry
          </button>
        </p>
      ) : !rows ? (
        <Skeleton label="notifications" />
      ) : !rows.length ? (
        <p>You’re all caught up.</p>
      ) : (
        rows.map((r) => {
          const failed =
            r.action === "Fraud" || r.action === "Ticket checks failed";
          const success =
            r.action === "Cleared" || r.action === "Ticket checks done";
          const Icon = failed
            ? ShieldAlert
            : success
              ? CheckCircle2
              : r.action.includes("ticket")
                ? Ticket
                : Activity;
          return (
            <button
              className="feedRow"
              key={r.id}
              onClick={() =>
                r.event_id ? open({ id: r.event_id }) : go("Customer tickets")
              }
            >
              <span
                className={
                  "feedSymbol " +
                  (failed ? "negative" : success ? "positive" : "")
                }
              >
                <Icon size={18} />
              </span>
              <span className="feedText">
                <b>{r.action === "Review" ? "Case assigned" : r.action}</b>
                <small>
                  {r.event_id && tx(r.event_id) + " · "}
                  {when(r.ts)} IST
                </small>
              </span>
              {r.report && (
                <span
                  className={
                    "feedFlag " + (r.available ? "positive" : "negative")
                  }
                >
                  {r.available ? "Report ready" : "Analysis unavailable"}
                </span>
              )}
              <ChevronRight className="feedArrow" size={17} />
            </button>
          );
        })
      )}
    </>
  );
}
