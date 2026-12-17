---
name: python-backend
description: "Use when changing Python services, Streamlit business logic, scoring modules or persistence boundaries."
---

# Clean and modular Python development

Keep scoring reproducible outside the UI. Preserve the behavior of existing entry points before extracting logic.

## Quick reference

1. Trace a synthetic transaction through input validation, feature preparation, scoring and persistence. Capture current outputs as a regression fixture.
2. Represent money with integer minor units or Decimal and currency. Inject the UTC clock, model version and storage interface. Return typed results with reason codes.
3. Put database writes behind one transaction boundary. Exercise failure and retry, and check no raw identifiers reach logs.

## Example

Run the same event twice against a frozen history and clock. Both computations must return the same score and reasons, while storage records one logical event.

## Common mistake

Reading mutable Streamlit session state from the scorer makes a replay depend on the current screen.
