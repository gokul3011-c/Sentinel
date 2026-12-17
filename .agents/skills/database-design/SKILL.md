---
name: database-design
description: "Use when changing SQLite schemas, indexes, migrations, audit history or query performance."
---

# SQLite schemas and query optimisation

Protect the integrity of case history and make migrations reversible on a disposable copy.

## Quick reference

1. Inspect existing tables, indexes, constraints and query plans. Define event identity, ownership, currency and timestamps before changing the schema.
2. Enable PRAGMA foreign_keys on each SQLite connection before opening a transaction. Keep related writes atomic. Add uniqueness for logical event IDs and index measured access paths.
3. Rehearse migration and rollback on a synthetic database. Check row counts, PRAGMA foreign_key_check and representative results. Compare EXPLAIN QUERY PLAN before and after indexing.

## Example

For a case timeline ordered by event time, test an index on case_id and event_time with cases of different sizes.

## Common mistake

A cascading delete can erase audit history. Specify retention and test deletion semantics before changing relationships.
