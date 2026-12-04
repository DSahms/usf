# Slice 4.9 - Approvals by click (Milestone 4, P7)

Status: proposed - Date: 2026-12-05

Scope per Ruling 47 (P7 = operator actions). First GUI surface with audit
consequences: mirrors the slice 13b CLI approval path (`usf approve draft`,
idempotent natural key `approval.recorded: project_id, phase,
artifact_id` per CONVENTIONS.md) as click-only routes. Override reasons
come from a pick-list with pre-selected default; free text stays optional
(ADR 0019).

## Context
Approvals gate phase transitions. The service path exists (CLI approve +
override, PgArtifactStore.approve, PgWorkflowEngine.signal,
PgEventWriter, idempotency get_or_execute). The GUI adds: a pending list
(spec_draft artifacts awaiting approval), an approve-by-click with a
confirmation step (confirm page re-states artifact + phase + actor before
the POST commits), an override-reason pick-list (fixed reasons, free-text
detail optional), double-click idempotency (same natural key returns the
recorded approval, no second event; audit event written once with the
actor recorded), and admin-required gates on every route
(session.require_operator parity with wizard routes).

## Scope (in)
- Approvals page (new `/approvals` route + rail entry): pending list
  (artifact id, type, project, phase as text); per-row approve control
  leading to a confirmation step stating artifact + phase + actor; POST
  commits approval via the 13b service path and writes the audit event
  with the actor recorded.
- Override control with reason pick-list (pre-selected default) + optional
  free-text detail; unknown reason rejected with a field error that keeps
  other input (ADR 0019).
- Double-click idempotency: second identical POST returns the recorded
  approval text, emits no duplicate event (natural-key assertion in tests
  via the idempotency record, not message text).
- Cross-project reads denied, never leaked; unknown artifact renders the
  empty state, not a traceback.
- ADR 0019 gates: axe zero serious/critical, 44px minimum targets,
  click-only path, status never by color alone. POST + HTMX partials per
  ADR 0020; every POST also works as plain form posts without scripting.

## Scope (out)
- Manual invocation and cost dashboard (slices 4.10/4.11); wizard and read
  surfaces (P4-P6 own those); CLI behavior changes (none).

## DB note (P6 lesson)
- Tests needing persisted approvals/overrides/events REQUIRE DATABASE_URL
  (Postgres; partitioned events table, FK-free by ADR 0005). Without it,
  the frozen tests run against fakes: an in-memory approval service stub
  with the same natural-key idempotency contract, and seeded rows rendered
  from progress selections. The manifest marks which tests skip without a
  database; no frozen test fails for lack of DATABASE_URL.

## Acceptance
- New frozen tests in acceptance/accept-30/ (count in
  scripts/accept_manifest.json): pending list renders seeded drafts;
  approve posts with confirmation text then commits; double POST emits one
  event; override pick-list persists reason + optional detail; unknown
  reason keeps input; cross-project denial; unknown-artifact empty state;
  axe; 44px; click-only; all pass with and without DATABASE_URL (DB tests
  marked, fake path otherwise).
- Amendment: none to accept-24..29 (P5/P6 tests keep passing unchanged).
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p7/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (approval routes + confirm pages) and
reads usf/services/ (artifacts, workflow_engine, event_writer,
idempotency, actors). No new dependencies. No ADR change. No
protected-path edit.
