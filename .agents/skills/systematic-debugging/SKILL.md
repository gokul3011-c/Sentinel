---
name: systematic-debugging
description: "Use when a fraud score drifts, a case is created twice, a Streamlit rerun breaks state or a regression is intermittent."
---

# Identify and fix root causes

Locate the first divergence between expected and observed behavior before changing code.

## Quick reference

1. Reproduce the incident with the smallest synthetic event sequence. Record seed, clock, dependency versions, reruns and expected output.
2. Trace one correlation ID across UI, API, scoring and persistence. Compare a passing run and a failing run. Test one hypothesis at a time without exposing credentials or raw records.
3. Add a failing regression test at the first incorrect boundary. Apply the narrow fix, rerun the reproduction and neighboring cases, and record the result.

## Example

When a retry creates two cases, count handler calls and committed rows separately. Check whether the second write reused the event ID.

## Common mistake

A longer sleep can conceal a race. Synchronize on the observable completion condition and repeat the test.
