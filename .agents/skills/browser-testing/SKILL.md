---
name: browser-testing
description: "Use when testing a complete browser journey, role navigation, forms, filters or a responsive case workflow."
---

# Test complete user journeys

Check user-visible outcomes and persisted state for each role in a local synthetic environment.

## Quick reference

1. Identify the running app and its test data. Use isolated browser sessions for administrator, employee and customer. Start with the smallest representative journey.
2. Use accessible names and observable state changes. Check keyboard focus, validation feedback, an empty result, failed save and reload. Repeat key interactions on narrow and wide screens.
3. Compare final state to the fixture and capture redacted evidence. List the routes, roles, viewport sizes and any steps that could not be exercised.

## Example

Open a flagged case as an assigned analyst, record a demo review and reload. Verify one persisted decision. In a separate customer session, check that internal notes stay private.

## Common mistake

A success toast only verifies feedback. Confirm the result survives navigation and refresh.
