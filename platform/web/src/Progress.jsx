import React, { useState, useEffect } from "react";
import { Check, X, Minus, RefreshCw } from "lucide-react";
import { api, when } from "./base";
import "./progress.css";

const agents = [
  "Behavioral Analysis",
  "Transaction Monitoring",
  "Network Intelligence",
  "Investigation",
  "Decision Support",
];
const stamp = (ts) => when(ts) + " IST";

// Refresh the open record without remounting the tabs or discarding a draft decision.
export function usePayment(initial) {
  const [payment, set] = useState(initial),
    [offline, warn] = useState(false);
  useEffect(() => {
    set(initial);
    if (!initial.workflow) return;
    let alive = true,
      busy = false,
      timer;
    async function poll() {
      if (busy || document.hidden || !alive) return;
      busy = true;
      clearTimeout(timer);
      let delay = 1500;
      try {
        const next = await api("events/" + initial.id);
        if (alive) {
          set(next);
          warn(false);
          if (next.workflow?.run?.state === "Running") delay = 350;
        }
      } catch {
        if (alive) warn(true);
        delay = 3500;
      } finally {
        busy = false;
        if (alive) timer = setTimeout(poll, delay);
      }
    }
    timer = setTimeout(poll, 1500);
    document.addEventListener("visibilitychange", poll);
    return () => {
      alive = false;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", poll);
    };
  }, [initial]);
  return [payment, offline];
}

export function Progress({ d, role, done, offline }) {
  const [retry, setRetry] = useState(""),
    [error, setError] = useState("");
  const { run, report, notices, alert, issues, reviewer } = d.workflow;
  const pending = d.tickets.find((t) => !t.outcome);
  const decision = [...d.history]
    .reverse()
    .find((h) => ["Cleared", "Fraud"].includes(h.action));
  const finished = ["Fraud", "Cleared"].includes(d.status);
  const manual = !!d.status;
  const followUp =
    finished && issues.find((t) => !["Closed", "Resolved"].includes(t.state));
  const originalDecline =
    d.tickets.some((t) => t.kind === "Appeal") &&
    d.history.find((h) => h.action === "Fraud");
  const next = reviewer === "manager" ? "Bank manager" : "Bank employee";
  const steps = [];
  function step(label, status, detail, more = null, action = null) {
    steps.push({ label, status, detail, more, action });
  }
  async function attempt(path) {
    setError("");
    setRetry(path);
    try {
      await api("events/" + d.id + "/" + path + "/retry", {});
      await done(d.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setRetry("");
    }
  }
  function button(path) {
    return (
      <button
        className="link"
        disabled={!!retry}
        aria-busy={retry === path}
        onClick={() => attempt(path)}
      >
        <RefreshCw size={14} />
        {retry === path ? "Retrying…" : "Retry"}
      </button>
    );
  }
  step(
    issues.length ? "Ticket received" : "Payment received",
    "Done",
    issues.length
      ? issues.map((t) => (
          <span className="flowRef" key={t.ref}>
            {t.ref} · {t.category} · {t.state} · {stamp(t.submitted)}
          </span>
        ))
      : stamp(d.ts),
  );
  const checks = agents.map((name, i) => {
    const evidence = (run ? run.result?.trace : d.trace)?.find(
      (t) => t.id === "E" + (i + 1),
    );
    let status = evidence?.finding ? "Done" : "Unavailable";
    if (run) {
      if (i < run.stage) status = "Done";
      else if (i > run.stage) status = "Waiting";
      else if (run.state === "Failed")
        status = retry === "workflow" ? "Retrying" : "Failed";
      else status = "In progress";
    }
    return { name, status, evidence, timing: run?.timings[i] };
  });
  const current = checks.find((check) => check.status !== "Done");
  const count = checks.filter((check) => check.status === "Done").length;
  step(
    "Agent checks",
    current?.status || "Done",
    current
      ? current.name + " · " + count + " of 5 complete"
      : "All five checks complete",
    <>
      {checks.map(({ name, status, evidence, timing }) => (
        <div className="agentFinding" key={name} data-state={status}>
          <div className="flowTitle">
            <b>{name}</b>
            <span>{status}</span>
          </div>
          {evidence && <p>{evidence.finding}</p>}
          {timing != null && <small>Completed at +{timing} ms</small>}
        </div>
      ))}
    </>,
    current?.status === "Failed" && reviewer === role
      ? button("workflow")
      : null,
  );
  const reportFailed = report && !report.ok;
  step(
    "Risk assessment",
    reportFailed ? (retry === "reports" ? "Retrying" : "Failed") : "Done",
    d.band +
      " · " +
      d.score +
      " / 100" +
      (reportFailed
        ? " · Report unavailable"
        : report
          ? " · Report ready"
          : ""),
    null,
    reportFailed ? button("reports") : null,
  );
  const referral = d.tickets.find((t) => t.kind === "Escalation");
  const reviewStatus = finished
    ? "Done"
    : !manual
      ? "Not required"
      : run?.state === "Running"
        ? "Waiting"
        : "In progress";
  const reviewDetail = finished
    ? (d.status === "Cleared" ? "Approved" : "Declined") +
      " · " +
      (decision
        ? decision.actor + " · " + stamp(decision.ts)
        : d.owner || "Recorded")
    : !manual
      ? d.band === "Low"
        ? "Bank review is not needed because the risk score is low (" +
          d.score +
          "/100)."
        : "Monitor only. The " +
          d.band.toLowerCase() +
          " score of " +
          d.score +
          "/100 is below the 70-point bank review threshold."
      : pending
        ? next + " · " + (pending.kind === "Appeal" ? "Appeal" : "Escalation")
        : d.status === "Review"
          ? "Assigned to " + d.owner
          : "Awaiting employee review";
  step(
    "Bank review",
    reviewStatus,
    <>
      {reviewDetail}
      {manual && (
        <span className="flowRef">
          {alert
            ? "Team notified · " + stamp(alert.ts)
            : "No team alert recorded"}
        </span>
      )}
      {referral && (
        <span className="flowRef">
          Manager handoff · TKT-{String(referral.id).padStart(5, "0")}
        </span>
      )}
      {originalDecline && (
        <span className="flowRef">
          Original decline · {originalDecline.actor} ·{" "}
          {stamp(originalDecline.ts)}
        </span>
      )}
    </>,
  );
  const notice = notices[0];
  step(
    manual ? "Decision sent" : "Payment status",
    !manual ? "Done" : !finished ? "Waiting" : notice ? "Done" : "Unavailable",
    !manual
      ? "Approved · Available to customer"
      : !finished
        ? "After the reviewer decides"
        : notice
          ? (notice.read_at ? "Read" : "Posted to customer inbox") +
            " · " +
            stamp(notice.created)
          : "No recorded notice",
  );
  if (followUp)
    step(
      "Follow-up review",
      "In progress",
      followUp.ref + " · " + followUp.state,
    );
  const state = steps.some((x) => x.status === "Failed")
    ? "Needs attention"
    : followUp || run?.state === "Running" || (manual && !finished)
      ? "In progress"
      : "Complete";
  return (
    <section
      className="assessmentCard progressCard"
      aria-label="Investigation progress"
    >
      <div className="transferHead">
        <h3>Investigation progress</h3>
        <span className={"liveTag" + (offline ? " delayed" : "")} role="status">
          {offline ? "Reconnecting" : "Live"}
        </span>
      </div>
      <div className="flowSummary">
        <b>{state}</b>
        <small>
          {run
            ? "Ticket check #" + run.id + " · " + stamp(run.started)
            : "Original payment assessment"}
        </small>
        {run?.result && run.result.score !== d.score && (
          <small>
            Replay score {run.result.score}. The original score still governs
            review.
          </small>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      <ol
        className="flowSteps"
        aria-live="polite"
        aria-relevant="additions text"
      >
        {steps.map(({ label, status, detail, more, action }, i) => (
          <li key={label} data-state={status}>
            <span className="flowNode" aria-hidden="true">
              {status === "Done" ? (
                <Check size={17} strokeWidth={3} />
              ) : status === "Failed" ? (
                <X size={16} />
              ) : status === "Not required" ? (
                <Minus size={15} />
              ) : (
                i + 1
              )}
            </span>
            <div>
              <div className="flowTitle">
                <b>{label}</b>
                <span>{status}</span>
              </div>
              <small>{detail}</small>
              {more && (
                <details>
                  <summary>Agent details</summary>
                  {more}
                </details>
              )}
              {action}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
