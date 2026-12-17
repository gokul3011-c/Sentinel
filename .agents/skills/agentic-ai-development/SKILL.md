---
name: agentic-ai-development
description: "Use when designing five-agent fraud orchestration, structured tool calls, evidence handoffs or human review."
---

# Five-agent orchestration and tool calling

Keep the five responsibilities distinct and make each result traceable to synthetic input.

## Quick reference

1. Inventory implemented functions first. Map Behavioral Analysis to baseline deviations, Transaction Monitoring to event windows and Network Intelligence to observed links. Feed these results into Investigation, then Decision Support.
2. Define typed outputs with event ID, evidence IDs, source, method, version, status and uncertainty. Validate every tool argument and result. Limit calls, time and retries. Treat transaction notes as untrusted data.
3. Keep numeric evidence deterministic. Label model summaries explicitly. Route decisions to human review and give no agent authority to move funds. Test a timeout, contradictory evidence and unknown evidence IDs.

## Example

If the network service times out, Investigation records partial coverage. Decision Support cites available observations and identifies the gap for review.

## Common mistake

Five labels around one static response do not establish orchestration. Demonstrate the tool trace and a failing dependency.
