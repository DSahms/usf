# Slice 4.10 - Manual analyst invocation (Milestone 4, P7)

Status: proposed - Date: 2026-12-05

Scope per Ruling 47 (P7 = operator actions). The GUI gains one
consequential run button: invoke the analyst cell on a project, show the
result artifact, mark live runs manual. Service path exists
(PgExecutor.execute / execute_with_agent with cell + agent budgets via
usf/services/cost.py, FakeGateway in tests, LiteLLMGateway in prod).

## Context
Invocation costs money and is the only P7 route that calls a model. The
GUI route: pick project + cell (pick-lists, FREE-LLM default per
Ruling 49), cost pre-check BEFORE any gateway call (cell budget and agent
budget from cell/agent configs; over-budget renders the block text and
emits no gateway call, no cost row), then execute with the fake provider
in tests, render the result artifact (type, version, content hash as
text), and mark live-provider runs with the "manual" marker in the audit
event. The FREE-LLM-not-running rule still applies: unreachable FREE-LLM
renders the exact NOT_RUNNING_MESSAGE and never starts a process (P2
rule, accept-21 test_7 shape kept).

## Scope (in)
- Invocation page (new `/invoke` route + rail entry): project + cell
  pick-lists with defaults; cost pre-check display (budgets vs estimate
  as text); invoke POST runs the executor service path with the fake
  gateway in tests; result artifact shown (type/version/hash/status);
  live runs carry the manual marker in the recorded event.
- Over-budget runs blocked pre-call: no gateway call, no cost row, block
  text plus the budget numbers, other input preserved.
- Admin required; cross-project invocation denied; unknown cell/project
  renders the empty state, not a traceback.
- ADR 0019 gates: axe zero serious/critical, 44px minimum targets,
  click-only path, status never by color alone. POST + HTMX partials per
  ADR 0020; plain form posts work without scripting.

## Scope (out)
- Approval flows (slice 4.9); cost dashboard (slice 4.11); wizard/read
  surfaces (P4-P6); gateway or executor service changes (none).

## DB note (P6 lesson)
- Tests executing the executor service path REQUIRE DATABASE_URL
  (Postgres: cost_records, attempt_history, artifacts, events). Without
  it, frozen tests run the pre-check + rendering logic against service
  fakes (fake gateway, in-memory budgets) with the same block/allow
  contract; DB-backed assertions are marked and skip cleanly so no frozen
  test fails for lack of DATABASE_URL.

## Acceptance
- New frozen tests in acceptance/accept-31/ (count in
  scripts/accept_manifest.json): invoke with fake gateway shows result
  artifact; over-budget blocked with no gateway call recorded; live run
  carries the manual marker; FREE-LLM-not-running exact message +
  no-start spy; cross-project denial; unknown-cell empty state; axe;
  44px; click-only; pass with and without DATABASE_URL per the DB note.
- Amendment: none to accept-24..29.
- Held-out at D:/dev/OpenAnthropicSeek/usf-heldout/p7/. Gates per
  docs/PROMPT_RULES.md.

## Affected
Milestone 4 only. Touches usf/web/ (invoke routes) and calls
usf/services/ + usf/executor/ + usf/gateway/ (read-only use, no service
changes). No new dependencies. No ADR change. No protected-path edit.
