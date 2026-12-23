---
name: fraud-risk-engine
description: "Use when changing behavioral scoring, burst windows, hybrid risk thresholds, escalation rules or risk regression tests."
---

# Behavioural scoring and escalation rules

Pin the current rule version and compare every change against a reproducible synthetic baseline.

## Quick reference

1. Extract the existing formula, feature ranges, missing-value rules, threshold operators and escalation priority. Record any unknown semantics before changing them.
2. Build chronological cases for cold start, repeated amounts, varied amounts, duplicate event IDs and a burst at a window boundary. Exclude future events from history.
3. Test just below, at and above each cutoff using the actual score precision. Compare old and new scores, reason codes, case counts and analyst referrals. Require human review for consequential decisions.

## Example

For a hypothetical inclusive threshold of 70 on an integer scale, 69 stays below, while 70 and 71 meet it. Read the real threshold from configuration.

## Common mistake

Rounding the display score before routing can change the assigned band. Test the configured decision precision explicitly.
