# ADR 0013 — Idempotency keys, scope, persisted results (resolves O3)

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
Idempotency was stated as a principle but not a mechanism. Consequential
operations must survive duplicate delivery.

## Decision
- **Key:** `(project_id, operation_type, natural_key)`, SHA-256 hex.
- **Scope:** per project.
- **Table:** `idempotency_keys(key_hash PK, project_id, operation_type,
  natural_key, result_json, created_at)` with unique triple.
- **First call:** executes; writes result in the same transaction as the effect;
  returns.
- **Duplicate call:** returns the persisted result. No re-execution, no second
  event.
- **Operations covered:** workflow signals, admin approvals, agent invocations,
  artifact registrations, admin overrides.
- **Natural keys:** in CONVENTIONS.md.

## Consequences
- Slice 03 delivers the table and helper; slices 05, 13a–13b exercise it.

## Affected
Slices 03, 05, 13a, 13b, 13c.
