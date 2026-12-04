# Slice 4.5 - Roster, review/finish, PIN on last step (Milestone 4, P5)

Status: proposed - Date: 2026-12-04

Replaces the Roster half of docs/slices/slice-4.7-keys-roster-steps.md and the
static-verdict docs/slices/slice-4.8-check-everything.md (drifted: static
dropdown, no model list, no presets, no review, no finish, PIN pad unposted).
Scope per drift_m4.txt, Ruling 47, Ruling 48 (PIN on the last step), Ruling 49
(skippable providers). C3 stays deferred to P6 (per-Ruling-50 real per-key/
per-model Check-everything results are a P6 read-surface).

## Context
Steps 4-5 complete the wizard. The Roster page offers a model dropdown built
from the provider list endpoint with a static fallback, per-role defaults
pre-selected, and presets Balanced / Max quality / Budget; saving the roster
persists agent_versions data. The Check-everything page becomes review/finish:
shows EVERY choice (provider, base URLs incl. pasted, skipped, models, roster,
presets), marks setup complete, and hosts the P4 PIN pad as the optional PIN
screen on this last step. Full wizard completable by clicks only.

## Scope (in)
- Roster page: model dropdown from provider list endpoint (fake endpoints in
  tests) with static fallback when unreachable; per-role defaults
  pre-selected (Ruling 49 default FREE-LLM where applicable); presets
  Balanced / Max quality / Budget as click-only pick-list; save persists
  roster entries via progress selections (`roster_entries`), hydrated into
  real agent_versions by the P6 read surface (slices 4.9+, Ruling 47) - no
  DB write on this page, keeping the wizard admin-action-free until finish.
- Review/finish (Check-everything page): renders every choice as text + cue;
  "setup complete" marker persisted (non-secret selection); PIN pad from P4
  presented here as the optional PIN screen (no extra step added, Ruling 48).
- Verdict lines per step stay (accept-21 test_6 shape); per-key/per-model live
  results are P6 (C3 deferred, stated here so the builder does not pretend).
- Click-only end to end; progress saved every step; resume after restart.

## Scope (out)
- Live per-key/per-model Check-everything probing (P6, C3); Database/Keys
  behaviors (slices 4.3/4.4); dashboard/cells/events (P6); approvals/
  invocation/costs (P7).

## Acceptance
- New frozen tests in acceptance/accept-26/: model dropdown from list
  endpoint + fallback; per-role defaults pre-selected; preset select
  persists; roster save writes agent_versions; review shows every choice +
  setup-complete marker; PIN settable from this page; axe; 44px; click-only.
- Amendment: none to accept-21 verdict-shape tests (C3 deferred to P6).
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p5/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (roster + review routes) and
usf/services/ (roster save to agent_versions). No new dependencies. No ADR
change. No protected-path edit.

## Already satisfied (no builder work)
- Roster-entry persistence read path (usf/web progress selections; hydrated
  to agent_versions by the P6 read surface, tested there).
- PIN pad UI + salted-hash storage (P4, accept-23). This slice only hosts
  it on the review page as the PIN screen.
- Verdict-line rendering + not-running message (accept-21 test_6/test_7).
