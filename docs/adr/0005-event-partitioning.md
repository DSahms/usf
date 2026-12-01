# ADR 0005 — Event partitioning

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Events grow unbounded and dominate table size. Partitioning by time is the
standard approach.

## Decision
- Partition `events` **monthly by `created_at`**.
- Primary key `(id, created_at)` (partition column must be in PK).
- A catch-all default partition exists for out-of-range inserts.
- No foreign keys **into** the events table (partitioned tables cannot be FK
  targets in PostgreSQL).

## Consequences
- Queries scoped by time prune partitions; unscoped queries scan all.
- Historical backfill outside the partition range lands in default; sweep is
  operator-controlled.

## Affected
Slices 03, 05, 13c.
