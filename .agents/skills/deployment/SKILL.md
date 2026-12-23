---
name: deployment
description: "Use when preparing a Streamlit or FastAPI release, frontend deployment, environment configuration, health checks or rollback."
---

# Environment configuration and cloud deployment

Start with a reproducible local build. Keep preparation separate from publishing and changing cloud resources.

## Quick reference

1. Inspect manifests, lockfiles and hosting constraints. Document runtime versions, build command, entry point, assigned port, health endpoint and environment variable names. Keep values out of version control.
2. Check persistence and backups before migration. SQLite needs durable storage and compatible writer concurrency. Verify any separate frontend API origin and session configuration.
3. Run a clean build and smoke test with synthetic data. Rehearse rollback to the prior artifact and compatible schema on a copy. Publish only to a target the user authorized.

## Example

For a demo service, restart the process after saving a synthetic case. Verify the health endpoint and the case after restart.

## Common mistake

An ephemeral filesystem can pass initial checks and lose every case on redeploy. Record the persistent storage decision.
