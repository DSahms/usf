# Slice 4.14 - Single source and test isolation (Milestone 4 follow-up, P8)

Status: proposed - Date: 2026-12-06

Scope: one source of truth for web-displayed numbers and seeds, plus test
isolation for server-side state files. No new feature, no new dependency,
no frozen-interface change, no visible text change on the happy path.

## Context
Budget and pre-check numbers shown by the web layer ("cell 1000 tokens /
1.00 USD" and friends) are hardcoded strings in `usf/web/app.py`, separate
from the service-layer budgets in `usf/services/cost.py`. Seed constants
(the `zz-*` ids, `OTHER_PROJECT_ID`) are scattered across app.py and the
frozen tests each redefine their own copies. Server-side state files
(`wizard-state.json`, `session-actors.json`) live next to the checkout and
a test run can write into them. This slice fixes all three without changing
any served text.

## Scope (in)
- Budget/pre-check numbers shown by the web layer come from the service
  config in `usf/services/cost.py` (read-only import). The builder may add
  display-budget constants (`WEB_DISPLAY_BUDGET_CELL` and
  `WEB_DISPLAY_BUDGET_AGENT`) to that file and nothing else in
  `usf/services/`. Displayed text stays character-identical: add one test
  asserting the displayed budget text equals the service value.
- Seed constants move into one module `usf/web/fixtures.py`: `zz-*` seed
  ids, `OTHER_PROJECT_ID`, and any other fake-state constant the web layer
  uses. Web code imports from fixtures; served text unchanged.
- State-file locations honor ONE environment variable, `USF_STATE_DIR`:
  when set, `wizard-state.json` and `session-actors.json` (and the PIN
  file) resolve under that directory; when unset, default behavior is
  unchanged (next to the checkout). New tests set `USF_STATE_DIR` to a
  temp folder and assert nothing is written in the checkout.
- Plain-words trust note at the top of `usf/web/session.py` and
  `usf/web/serve.py`: loopback only, one shared admin, anyone who can reach
  loopback is admin, allowed by ADR 0019, PIN gating of `/approvals/*` and
  `/invoke` is planned for a later milestone and NOT done here.
- ADR 0019 gates unchanged; no visual change of any kind.

## Scope (out)
- No behavior, text, status, route, dependency, interface, or frozen-test
  change. No logging change (4.12) and no file move (4.13) repeated here.
  PIN gating itself is explicitly out of scope.

## DB note (P7 lesson, Ruling 56)
- All new tests are DB-free with fakes. No `skipif`/`skip`/`xfail` in any
  frozen `accept-*/test_slice*.py`. State-dir tests use `tmp_path` and
  never touch the checkout. `tripwires skip-ban` must be clean.

## Acceptance
- New frozen tests in acceptance/accept-35/ (count in
  scripts/accept_manifest.json): displayed budget text equals the service
  value from `usf/services/cost.py`; `USF_STATE_DIR` is honored (files
  land in the temp dir, checkout untouched); trust note present in both
  `session.py` and `serve.py` (plain-words marker strings).
- Golden reference: each test passes against a throwaway reference first;
  the reference is reverted so only specs + frozen tests remain.
- Amendment: none to accept-16..34 (all keep passing unchanged).
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p8/ (trust-note plus
  budget-value checks from a second angle). Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 follow-up only. Touches `usf/web/` (fixtures.py, state-dir
support, trust notes; reads `usf/services/cost.py`) plus display-budget
constants (`WEB_DISPLAY_BUDGET_CELL`, `WEB_DISPLAY_BUDGET_AGENT`) added to
`usf/services/cost.py` and nothing else in `usf/services/`. No new
dependencies. No ADR change. No protected-path edit.
