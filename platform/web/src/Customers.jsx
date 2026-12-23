import React, { useState } from "react";
import { Listing, rupees } from "./base";

export function Activity({ stats: s }) {
  if (!s) return null;
  return (
    <div className="activity">
      <div className="counts">
        {[
          [s.five, "5 minutes"],
          [s.hour, "60 minutes"],
          [s.day, "24 hours"],
        ].map(([count, period]) => (
          <div key={period}>
            <small>{period}</small>
            <strong>{count}</strong>
          </div>
        ))}
      </div>
      <p>
        Typical activity · {rupees(s.median)} per payment, {s.rate} per active
        hour and {s.daily} per active day.
      </p>
      <small>
        {s.basis === "personal" ? "Personal baseline" : "Reference baseline"} ·{" "}
        {s.trusted} eligible out of {s.prior} prior payments in 30 days.{" "}
        {s.basis !== "personal" &&
          "Personalization starts after 8 eligible payments across at least 3 days."}
      </small>
    </div>
  );
}
export function Customers({ profiles, events, open, now, flaggedDefault }) {
  const [account, setAccount] = useState("A000");
  const s = profiles[account];
  return (
    <>
      <section className="panel pad stack">
        <div className="row">
          <label>
            Customer account
            <select
              value={account}
              onChange={(e) => setAccount(e.target.value)}
            >
              {Object.entries(profiles).map(([id, p]) => (
                <option key={id} value={id}>
                  {id} · {p.name}
                </option>
              ))}
            </select>
          </label>
          <div>
            <small>Payments in 30 days</small>
            <h2>{s.prior}</h2>
          </div>
          <div>
            <small>Flagged by score</small>
            <h2>{s.flagged}</h2>
          </div>
          <div>
            <small>Value in last hour</small>
            <h2>{rupees(s.previous_hour_value)}</h2>
          </div>
        </div>
        <div>
          <h3>Recent payment counts</h3>
          <Activity stats={s} />
        </div>
        <details>
          <summary>How is typical activity calculated?</summary>
          <p>
            We use the median amount and counts in active hours and days from
            the last 30 days. Only cleared or low-risk, unreported payments at
            least 24 hours old qualify. All payments count toward recent
            activity.
          </p>
        </details>
        <details>
          <summary>What triggers a review?</summary>
          <p>
            New payments use six factors. Transaction frequency contributes 25%,
            amount deviation 20%, count deviation 20%, cumulative spending 15%,
            beneficiary behaviour 10% and unusual time 10%.
          </p>
          <p>
            Frequency uses the gap since the previous payment. Counts compare
            the last hour and day with typical activity. Spending compares the
            last hour’s total with a typical active hour.
          </p>
          <p>
            Ten or more payments in an hour at five times the usual rate or
            higher raise the score to at least 75. A payment at least 20 times
            the median has the same minimum. A new payee with five or more
            payments across the account in five minutes and at least five times
            typical hourly spending triggers a minimum of 90.
          </p>
          <p>
            A new device and country together with a changed IP or a recipient
            other than the primary reference beneficiary set a takeover minimum
            of 85. A high-value takeover or synthetic watchlist match raises it
            to 95. Scores of 70 or above open a case. A bank employee reviews
            the evidence before deciding.
          </p>
        </details>
      </section>
      <Listing
        flaggedDefault={flaggedDefault}
        key={account}
        events={events.filter(
          (e) => e.account === account && e.ts > now - 30 * 86400,
        )}
        open={open}
      />
    </>
  );
}
