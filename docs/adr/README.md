# Architecture Decision Records

Superseding an ADR (including anything on the interface freeze list) requires:
a new ADR, a version bump, and the sole approver's sign-off. No in-slice edits.

| ADR | Decision | Status |
|---|---|---|
| 0001 | Events are an audit ledger, not event sourcing | accepted |
| 0002 | Analyst cell is LLM-only; no code execution | accepted |
| 0003 | Local CAS first; outbox table written, no relay | accepted |
| 0004 | Postgres reference engine; single worker | accepted |
| 0005 | Event partitioning: monthly by created_at, PK (id, created_at), default partition, no FKs into events | accepted |
| 0006 | Secrets via provider interface over environment | accepted |
| 0007 | CI uses fake provider; one manual live smoke run | accepted |
| 0008 | Foundation terminal state (superseded by 0011) | superseded by 0011 |
| 0009 | Interface freeze list and amendment procedure | accepted |
| 0010 | Isolation policy for Foundation | accepted |
| 0011 | Approval semantics: admin approves existing Specification Draft | accepted |
| 0012 | Artifact store / database consistency contract | accepted |
| 0013 | Idempotency keys, scope, persisted results | accepted |
| 0014 | Cost accounting: budget scope, retries, unknown cost | accepted |
| 0015 | Concurrency: strictly serialized in Foundation | accepted |
| 0016 | CLI actor identity and authorization | accepted |
| 0017 | Live-model acceptance: compatibility vs smoke | accepted |
| 0019 | Accessibility and operator input | accepted |
| 0020 | Frontend: server-rendered FastAPI + Jinja2 + HTMX (supersedes D15) | accepted |
| 0021 | Interface snapshot amendment: IdempotencyStore | accepted |
