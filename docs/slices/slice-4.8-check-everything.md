# Slice 4.8 - Check-everything verdict page (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master
Plan artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6)
requires a login this session cannot provide, so the exact Master Plan
wording for slices 4.5-4.8 could not be checked. This spec covers only
the Check-everything page (step 5): the full verdict rendering and the
FREE-LLM-not-running message. Anything beyond it is out until the user
confirms.

## Context
Step 5 of the Ruling 44 flow renders the final verdict: one line per
prior step plus an overall verdict, each as text with a non-color cue
(icon plus words, never color alone). When the FREE-LLM endpoint is
unreachable, the page says plainly "FREE-LLM is not running" and never
attempts to start it (P2 rule). ADR 0019 gates apply (axe, 44px
targets, click-only path, status never by color alone).

## Scope (in)
- Check-everything page reachable by click: five verdict lines (one
  per Ruling 44 step) plus a non-empty overall status line, every
  line text with a non-color cue.
- Unreachable FREE-LLM renders the exact "FREE-LLM is not running"
  message with no start attempt (no subprocess, no launcher).
- Step 5 line accurate ("Step 5 of 5 - Saved automatically") and
  progress saved after render so resume lands on step 5.

## Scope (out)
- Database, Models, Keys, Roster page behavior (slices 4.5-4.7 own
  their pages); wizard assembly mechanics (slice 4.4 owns those);
  real endpoint calls in tests.

## Acceptance
- Frozen tests in acceptance/accept-21/ (count recorded in
  scripts/accept_manifest.json), shared with slice 4.7: five verdict
  lines plus a non-empty overall status line, all with text;
  unreachable FREE-LLM
  shows the exact message with no start attempt; click-only path to
  the page; axe zero serious/critical; 44px minimum targets.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p3\ and run at close-out.
- Gates: package P3 close-out runs accept-20 and accept-21 plus ruff,
  format, mypy strict, unit tests, skip-ban, deferral, protected-path
  guard, report, caps, writable-paths checks per packages/p3.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.4; touch no other
slice). No new dependencies.
