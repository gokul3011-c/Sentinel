---
name: automated-testing
description: "Use when building unit, integration or regression tests for synthetic payments, risk decisions and case lifecycles."
---

# Unit, integration and regression tests

Make each test state the invariant it protects and run it against disposable data.

## Quick reference

1. Identify the existing runner and baseline failures. Use an isolated fixture with deterministic seed, fixed UTC clock, synthetic identities and a fresh database.
2. Parameterize ordinary payments, repeated and varied amounts, duplicate IDs, threshold boundaries, missing history and role changes. Cover ingestion through review and audit history.
3. Assert exact dispositions and reason codes, row counts and absence of unauthorized side effects. Run focused tests then the relevant suite. Record commands, passes, failures and skips.

## Example

A retry fixture submits the same logical event twice. Expect one payment, one case if eligible and the documented retry audit trail.

## Common mistake

Two separately generated payments can share an amount. Keep distinct IDs to verify that they both survive deduplication.
