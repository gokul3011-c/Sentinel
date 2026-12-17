---
name: network-intelligence
description: "Use when analyzing NetworkX graphs of connected accounts, shared devices, IP addresses or transaction paths."
---

# Connected accounts, IPs and devices

Use observed links as contextual evidence. Record the relationship and time window behind each edge.

## Quick reference

1. Namespace account, device and IP nodes by type. Use synthetic pseudonymous IDs. Track edge direction, timestamp, relationship and source event ID.
2. Preserve repeated observations with a multigraph or count unique events explicitly. Bound traversal depth and time to the decision point. Flag high-degree shared infrastructure separately.
3. Test an isolated account, shared household device, public network and repeated event. Return a short path, evidence IDs and alternative explanations for analyst review.

## Example

Two accounts observed on the same device establish an association. A family tablet is a plausible explanation and the link alone cannot prove fraud.

## Common mistake

Using one raw identifier space can merge unrelated node types. Verify node counts and deduplication against the fixture.
