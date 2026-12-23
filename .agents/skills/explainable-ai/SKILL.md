---
name: explainable-ai
description: "Use when explaining a transaction flag, generating an analyst narrative or validating model evidence citations."
---

# Evidence-based risk explanations

Write explanations that a reviewer can verify against recorded events and model outputs.

## Quick reference

1. Collect event IDs, feature values, units, observation windows, baseline, rule version and model metadata. Mark unavailable facts unknown.
2. Separate observations, deterministic rule outcomes, statistical estimates and proposed next steps. Attach a source to each factual claim. Allow only audience-appropriate details.
3. Check every number and citation against the synthetic input. If evidence is missing or contradictory, report the limitation and request human assessment.

## Example

If event E7 shows four payments in ten minutes and no baseline is available, cite E7 for the observed count and label the usual rate unknown.

## Common mistake

A high score alone cannot support a causal statement about intent. Omit unsupported explanations and protect customer identifiers.
