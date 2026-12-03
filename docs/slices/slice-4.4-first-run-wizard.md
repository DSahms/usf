# Slice 4.4 - First-run wizard assembly (Milestone 4)

Status: proposed - Date: 2026-12-03

TO-CONFIRM: HANDOFF5.md / HANDOFF4.md are not on disk and the Master Plan
artifact (https://claude.ai/artifact/XMW5JjDohtMaaWvUVhzVR6) requires a
login this session cannot provide, so the exact Master Plan wording for
slice 4.4 could not be checked. This spec covers only the first-run
assembly of slices 4.0-4.3 plus the Check-everything verdict. Anything
beyond it is out until the user confirms.

## Context
On first run the wizard assembles the slice 4.1 shell, the slice 4.0
registry, slice 4.2 navigation and persistence, and the slice 4.3
selectors into the ordered Ruling 44 flow, ending in Check everything
(step 5), which renders a plain-language verdict over all prior steps.
Look A comes from docs/UI_CONVENTIONS.md; accessibility gates come from
ADR 0019 (axe, 44px targets, click-only path, text-plus-cue status).

## Scope (in)
- First run with fresh state lands on step 1 (Database); steps unlock
  in order 1-5; completed steps stay revisitable by click.
- Check everything (step 5) renders one verdict line per step plus an
  overall verdict, each as text with a non-color cue (icon plus words,
  never color alone).
- When the FREE-LLM endpoint is unreachable, Check everything says
  plainly "FREE-LLM is not running" and never attempts to start it.
- The assembled wizard passes axe zero serious/critical on every page,
  keeps 44px minimum targets, and keeps the "Step N of 5 - Saved
  automatically" line accurate end to end.

## Scope (out)
- Anything outside the five Ruling 44 steps; database writes beyond
  wizard progress; authentication beyond loopback plus optional PIN
  (ADR 0019); WebSocket; background tasks.

## Acceptance
- Frozen tests in acceptance/accept-19/ (count recorded in
  scripts/accept_manifest.json): fresh state opens step 1; step order
  enforced and completed steps revisitable; every verdict line has
  text plus a non-color cue; unreachable FREE-LLM shows the exact
  "not running" message with no start attempt; axe and 44px targets
  hold on all five pages.
- Held-out tests (Ruling 40) live outside the repo at
  D:\dev\OpenAnthropicSeek\usf-heldout\p2\ and run at close-out.
- Gates: package P2 close-out runs accept-17, accept-18, and accept-19
  plus ruff, format, mypy strict, unit tests, skip-ban, deferral,
  protected-path guard, report, caps, writable-paths checks per
  packages/p2.json.

## Affected
Milestone 4 only (extends `usf/web` from slice 4.1; touch no other
slice). No new dependencies.
