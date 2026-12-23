---
name: technical-documentation
description: "Use when writing a README, architecture overview, API reference, demo script or reproducible setup guide."
---

# Architecture, README and API documentation

Describe the current implementation from inspected code and verified commands. Identify proposals explicitly.

## Quick reference

1. Trace entry points, dependency files, configuration, database initialization and tests. List prerequisites, environment names, synthetic seed procedure, run command and expected health signal.
2. Document role permissions, data flow, risk inputs, model limitations, human review and audit history. Derive API examples from current schemas with fictitious values.
3. Repeat README setup in a clean directory. Record platform, versions, results and unverified steps. Provide a reversible demo reset that preserves user data.

## Example

If the current project runs Streamlit and FastAPI is only planned, put Streamlit in Quick start and FastAPI under Proposed changes.

## Common mistake

A command that depends on a preexisting database will fail for a new contributor. Verify initialization from an empty test directory.
