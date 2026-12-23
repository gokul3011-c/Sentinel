---
name: security-review
description: "Use when reviewing defensive controls for authentication, authorization, input validation, API responses or application logs."
---

# Authentication, authorization and API security

Check the intended security contract against code and isolated tests using synthetic records.

## Quick reference

1. List protected resources, authorized actors and data returned by each operation. Compare request validation, service policy and database scoping against that list.
2. Check expiration handling, secure cookie options where applicable, secret loading, error responses and audit retention. Redact tokens, personal details and full account identifiers from logs.
3. Use the local test suite to verify expected denials, unchanged records and safe errors. Report each observed issue with the affected code, potential impact, corrective change and verification status.

## Example

Pass a synthetic expired session through the test client. Confirm the documented failure, no state change and a sanitized audit event.

## Common mistake

Full request dumps can retain credentials. Log a correlation ID and a bounded reason code instead.
