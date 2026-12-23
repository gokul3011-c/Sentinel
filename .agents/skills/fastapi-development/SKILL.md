---
name: fastapi-development
description: "Use when defining FastAPI routes, request validation, idempotent retries or response schemas for cases and transactions."
---

# REST APIs and backend services

Design the API around a documented resource and a testable authorization boundary.

## Quick reference

1. Check existing routes and OpenAPI schemas. Validate currency, amount and timezone-aware timestamps with typed request models. Derive actor identity from the authenticated dependency.
2. For writes, scope an idempotency key to actor and operation. Persist the request fingerprint and result atomically. Document conflict handling and response codes.
3. Test success, bad input, wrong role, missing record and concurrent retry with a temporary database. Verify the response model omits private fields.

## Example

A second identical case creation request with the same key returns the saved case. A changed payload with that key returns the documented conflict response.

## Common mistake

An in-memory key cache loses its guarantees across workers or restarts. Use durable uniqueness.
