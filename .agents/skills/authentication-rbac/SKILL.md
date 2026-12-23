---
name: authentication-rbac
description: "Use when implementing login, session handling, administrator privileges, employee case access or customer ownership rules."
---

# Admin, employee and customer authorization

Define permissions for each role and resource in the service layer. Default to denial when a rule is absent.

## Quick reference

1. Map actor, action, resource ownership and assignment to an expected decision. Distinguish administrator configuration rights from analyst decision rights.
2. Validate session or token expiry, issuer and audience where applicable. Use a maintained authentication library. Scope queries to the authenticated principal and authorized records.
3. Test the permission matrix with synthetic users in an isolated service. Cover list, detail, export and write operations. Assert denied writes leave business state unchanged.

## Example

Customer A may see their own transaction. A request for customer B’s record must yield the documented denial without exposing B’s details.

## Common mistake

A hidden navigation item only changes presentation. Enforce the same policy on the backend and redact authentication material from logs.
