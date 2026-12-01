# ADR 0002 — Analyst cell is LLM-only

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
The Foundation Release proves the orchestration machinery. Code execution
inside cells requires container isolation, which is a large infrastructure
surface (Docker sandbox, deferred to first coding cell).

## Decision
The analyst cell executes no code. It is an LLM call wrapped in a contract.
No subprocess, no eval, no file execution.

## Consequences
- Isolation is a written policy, an `Executor` stub, and cross-project denial
  tests — not container isolation.
- Container isolation becomes a locked acceptance criterion with the first
  code-executing cell (Milestone 6).

## Affected
Slices 08, 10a, 11a, 15. ADR 0010.
