# Slice 4.4 - Provider keys with working Test, pasted URL, skip (Milestone 4, P5)

Status: proposed - Date: 2026-12-04

Replaces the Keys half of docs/slices/slice-4.7-keys-roster-steps.md
(drifted: inert Test button, no pick-list write, no pasted URL, no skip).
Scope per drift_m4.txt, Ruling 47, Ruling 49 (C2: FREE-LLM stays the
pre-selected default, base URL pastable/changeable, every provider
skippable). Resolves C4 for this page (see amendments-p5.md).

## Context
Step 3 attaches credentials. The Keys page shows a provider pick-list backed
by the registry (add/select provider writes the registry entry, not a static
dropdown); each key row has a masked paste-only field plus Paste and Test
buttons; Test wires probe() to the selected provider's base URL and renders
the category pick-list from the endpoint response (fake endpoints in tests);
a pasted base URL makes the row OpenAI-compatible; each provider row has a
skip control persisted as a non-secret selection. POST + HTMX per ADR 0020.

## Scope (in)
- Registry-backed provider pick-list (add/select persists the provider entry
  with its base URL; default selection FREE-LLM per Ruling 49).
- Working Test button per key row: calls probe() against that row's base URL,
  renders returned categories verbatim (never hardcoded), success/failure as
  text with a non-color cue.
- Pasted base URL per row: saved as a non-secret selection, used by that row's
  Test call; key itself goes only through the secrets provider to .env.local.
- Per-provider skip control; skipped providers excluded from Check-everything
  probing but still listed.
- Key never echoed, logged, stored, rendered in HTML, or committed
  (test_11-style no-key-material assertions extended to the new routes).

## Scope (out)
- Database test-connection (slice 4.3 owns it); roster/review/PIN (slice 4.5);
  dashboard/cells/events (P6); approvals/invocation/costs (P7).

## Acceptance
- New frozen tests in acceptance/accept-25/: pick-list backed by registry
  (add provider persists + renders); Test hits the row's own base_url (fake
  transports per row); pasted URL used by Test; skipped provider excluded
  from probing; key hygiene on all new routes; axe; 44px; click-only.
- Amendment: none to accept-17 (display registry stays); none to accept-22
  (call-path stays). C4 supersede recorded in amendments-p5.md.
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p5/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (keys routes, probe wiring, skip) and
usf/services/ (provider entry persistence). No new dependencies. No ADR
change. No protected-path edit.
