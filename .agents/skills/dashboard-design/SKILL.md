---
name: dashboard-design
description: "Use when designing analyst dashboards, case queue metrics, role-specific KPIs or interactive filters."
---

# Interactive and accessible dashboards

Every count needs a population, time window and route to the underlying records.

## Quick reference

1. Write down metric name, numerator, denominator, role scope, timezone and freshness. Separate transaction counts from distinct cases.
2. Apply the same filter to summary, chart and drill-down query. Expose active filters and a reset action. Announce result changes to keyboard and screen-reader users.
3. Reconcile displayed values against a tiny synthetic fixture. Verify zero records, stale data, failed refresh and restricted roles.

## Example

If two flagged events belong to one open case, the queue displays one case. Its drill-down shows both events under that case.

## Common mistake

Dividing by an empty population yields an undefined rate. Show an unavailable state with a reason.
