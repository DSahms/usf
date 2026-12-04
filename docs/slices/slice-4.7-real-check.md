# Slice 4.7 - Real Check everything (Milestone 4, P6)

Status: proposed - Date: 2026-12-04

Replaces the Keys half of docs/slices/slice-4.7-keys-roster-steps.md and
the static-verdict docs/slices/slice-4.8-check-everything.md (drifted:
inert Test buttons, static verdict words, no per-provider results). Scope
per Ruling 47 (P6 read surfaces) and Ruling 49. Resolves C3: real
Check-everything probing with per-item results.

## Context
Steps 1-4 collect configuration; step 5 proves it. The Check-everything
page probes what can be probed without secrets: the Database store through
wizard_store (local connects, anything else fails with the failure word),
each UNSKIPPED provider through probe() against its own base URL (fake
endpoints in tests; skipped providers render "Skipped:" lines, never
probed). FREE-LLM unreachable renders the exact NOT_RUNNING_MESSAGE and
never attempts to start it (P2 rule). No key material is probed, echoed,
logged, stored, or rendered. POST + HTMX partial per ADR 0020; the page
also renders server-side on GET so the click-only path never depends on
scripting.

## Scope (in)
- Check-everything page: per-item rows - Database probe result word,
  one row per provider (probed category list verbatim from the endpoint
  response, or "not running"/failure word), one row per skipped provider
  marked "Skipped:"; overall verdict line plus the P5 review block
  (every choice as text + cue) and the setup-complete marker; Step "5 of
  5 - Saved automatically" stays accurate.
- FREE-LLM-not-running exact message with no start attempt (no
  subprocess, no launcher) - accept-21 test_7 shape kept, content now
  real per-provider rows.
- Probe failures preserve other input and never clear saved selections.
- ADR 0019 gates: axe zero serious/critical, 44px minimum targets,
  click-only path, status never by color alone.

## Scope (out)
- Database/Models/Keys/Roster page behaviors (P4/P5 own those);
  dashboard/cells/events pages (slices 4.6/4.8); approvals/invocation/
  costs (P7).

## Acceptance
- New frozen tests in acceptance/accept-28/ (count in
  scripts/accept_manifest.json): per-provider rows from fake transports
  (categories verbatim, never hardcoded); skipped provider excluded from
  probing but listed; FREE-LLM-not-running exact message + no-start spy;
  no key material in any new route (secret-field rule from amendments-p6);
  axe; 44px; click-only; error preserves selections.
- Amendment: none to accept-21 (verdict-shape tests keep passing; only
  test_11's assertion was superseded under Ruling 55, see
  docs/slices/amendments-p6.md).
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p6/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (check probe wiring, per-item rows)
and usf/services/ (wizard_store + provider probe use). No new
dependencies. No ADR change. No protected-path edit.
