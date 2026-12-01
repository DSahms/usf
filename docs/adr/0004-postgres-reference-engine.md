# ADR 0004 — Postgres reference WorkflowEngine; single worker

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
The domain FSM must be independent of any execution engine. Temporal is the
likely durable-execution engine later, but adding it now buys nothing.

## Decision
- `WorkflowEngine` protocol: `start`, `signal`, `query`, `cancel`, `get_history`.
- Foundation ships `PgWorkflowEngine` over explicit transition tables.
- Single worker. Worker leasing and multi-worker deferred to Milestone 3.

## Consequences
- Temporal adapter is a Milestone 3 swap behind the same protocol.
- The engine owns execution durability, never business rules.

## Affected
Slice 05. `WorkflowEngine` (frozen at 7.5).
