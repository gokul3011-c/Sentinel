---
name: responsive-design
description: "Use when a table, sidebar, chart or review form needs to work on mobile, tablet and desktop."
---

# Desktop, tablet and mobile support

Preserve the decision and its context as screen space changes.

## Quick reference

1. Inspect the longest realistic synthetic case ID and translated status. Locate the first width where content overlaps.
2. Prefer wrapping and flexible grids. Collapse secondary filters into a labeled control with an active count. Preserve table headings or label each value in a stacked row.
3. Test at 320, 768 and 1440 CSS pixels, 200% zoom and keyboard-only navigation. Check that sticky controls leave focused fields visible.

## Example

On a narrow case list, keep status, amount and review action in each row. Move the event timeline into a keyboard-accessible disclosure.

## Common mistake

Hiding columns can hide evidence. Keep secondary fields reachable and limit horizontal scrolling to genuine two-dimensional data.
