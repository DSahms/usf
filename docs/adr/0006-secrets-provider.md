# ADR 0006 — Secrets via provider interface over environment

Status: accepted · Date: 2026-12-01 · Approver: sole approver

## Context
API keys for model providers must never be stored in the database, logs,
events, or artifacts. A provider interface keeps the source of secrets
replaceable.

## Decision
- `SecretsProvider` protocol: `get(ref: str) -> Secret`.
- Foundation implementation: `EnvSecretsProvider` (reads environment variables).
- `Secret` wraps the value and redacts via `__repr__`/`__str__`.
- Agents store `api_key_ref` only.

## Consequences
- Vault / AWS Secrets Manager / etc. are drop-in later.
- Tests assert no secret value appears in logs or events.

## Affected
Slices 01, 09, 10a.
