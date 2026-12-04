# Slice 4.3 - Database step with real test-connection (Milestone 4, re-split P5)

Status: proposed - Date: 2026-12-04

Replaces docs/slices/slice-4.5-database-step.md (drifted: static status text,
inert buttons). Scope per drift_m4.txt, Ruling 47 (re-split), Ruling 48 (keep
the Ruling 44 rail; admin actor auto-created after the Database step, no extra
screen). Resolves C4 for this page: the old vacuous field-error test is
replaced with a real failing test-connection error path (see
docs/slices/amendments-p5.md).

## Context
Step 1 grounds the wizard. The operator confirms the local store, Paste fills
the masked database-secret field, and Test connection reports success AND
failure as text. The secret is written through the secrets provider, never the
database. A REAL field error (failed test-connection) never clears other input.
POST routes + HTMX partials per ADR 0020. Look A per docs/UI_CONVENTIONS.md.

## Scope (in)
- Database page: local-store status row; masked secret field (paste-only);
  Paste button fills the masked field via the clipboard (no typing required);
  Test connection button POSTs to a test route and swaps an HTMX partial with
  the result text ("Database ready: local store connected" on success, a named
  failure word on failure).
- Real error path: failed test-connection re-renders the page with the error
  text AND all other input (selections, pasted-but-unsubmitted values shown as
  masked placeholders) intact.
- Secret written through the secrets provider (EnvSecretsProvider / USF_*
  env), never the database, never logged, never rendered back.
- First Database visit still auto-creates the admin actor (Ruling 48, P4 work
  reused, not reimplemented).
- Progress saved after every step; resume after restart (P4/accept-18 behavior
  reused).

## Scope (out)
- Provider keys pick-list/Test/skip (slice 4.4 owns those); roster/review/PIN
  (slice 4.5 owns those); dashboard/cells/events (P6); approvals/invocation/
  costs (P7).

## Acceptance
- New frozen tests in acceptance/accept-24/ (count in
  scripts/accept_manifest.json): success path shows exact ready text; failure
  path (unreachable store) shows a failure word AND preserves other input;
  Paste fills masked field with no value= secret in served HTML; secret lands
  in the provider, not the database; axe zero serious/critical; 44px targets;
  click-only path.
- Amendment under Ruling 50: accept-20 test_7/test_10 shape assertions stay;
  the C4 vacuous error test (accept-18 test_4, accept-21 test_4) is SUPERSEDED
  by the real error-path tests in accept-24. See amendments-p5.md.
- Held-out tests (Ruling 40) at D:/dev/OpenAnthropicSeek/usf-heldout/p5/.
- Gates per docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (test route, HTMX partial, Paste wiring)
and usf/services/ (secret write via provider). No new dependencies
(python-multipart stays out: JSON POST bodies as in P4). No ADR change. No
protected-path edit.
