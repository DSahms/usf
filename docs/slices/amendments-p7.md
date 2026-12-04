# Frozen-test amendments for P7 (Ruling 55 authority)

Date: 2026-12-05. Authority: frozen-test amendment authority (Ruling 50/53)
as extended by the user for P5/P6 prep-to-prep fixes that do not weaken tests.

## P7 amendment (accept-28 timing flake)
- accept-28 `live_page` fixture: the module-scoped Playwright fixture now
  pins `usf.web.providers.probe` to a deterministic fake
  (`zz-live-<name>`) for the whole live session. Cause: the live
  uvicorn server on port 8138 called the REAL `probe()` against
  `http://127.0.0.1:4000/v1`, `...:31415/v1`, and `https://api.meta.ai/v1`;
  whether those endpoints answer (or how fast they refuse) depends on the
  machine, so test_7/test_9/test_10/test_11 timing and content flaked
  (fix_p6.txt records one transient probe-timing failure on main that
  passed on retry). The fixture now restores the real probe afterwards,
  and the Client-based tests (test_1-6, test_8) still monkeypatch per
  test, so no behavior under test changed - only the transport is fixed.
- Counts of accept-28 (11) are UNCHANGED. No other amendments.
  accept-17 (8), accept-18 (10), accept-20 (10), accept-21 (11),
  accept-22 (10), accept-23 (12), accept-24 (10), accept-25 (11),
  accept-26 (12), accept-27 (10), accept-29 (12) untouched.

## P7 closeout amendment (accept-30/31/32 DB-gated tests run DB-free)
- Date: 2026-12-05. Authority: user-directed fix-p7 closeout plan,
  recorded as Ruling 56 (extends the Ruling 50/53 frozen-test amendment
  authority to the P7 frozen suites; no test weakened - each rewritten
  assertion still fails on pre-P7 code, proven by stash/compare:
  the 3 rewritten tests plus the untouched P7 tests FAIL on main 404
  because the builder routes do not exist there, and PASS on pkg/p7).
- accept-30 `test_6_override_event_carries_actor_and_reason`: was
  `@DB`-gated direct Postgres `Event` query. Now POSTs
  `/approvals/override` and asserts the response renders both
  `administrator` and the reason. Builder dependency: the override route
  must render actor + reason in its response (reference patch saved at
  `usf-dispatch\p7_app_audit_fix.patch`; approver proposal, NOT applied
  to the builder branch).
- accept-31 `test_5_blocked_run_writes_no_cost_row`: was `@DB`-gated
  `list_cost_records` query. Now spies on `FakeGatewayA.complete` and
  POSTs `/invoke` with `force_over=1`; asserts the gateway was never
  called and the block text contains "no cost row". Passes against the
  committed builder code (blocked branch returns before any gateway
  reference; `_invoke_blocked_body` already renders "no cost row").
- accept-32 `test_7_seeded_rows_match_db_totals`: was `@DB`-gated with a
  vacuous `rows == [] or "USD"` assertion. Now asserts the seeded cost
  view renders `USD`, `zz-cell-analyst`, and `zz-agent`. Passes against
  the committed builder code.
- Counts UNCHANGED: accept-30 = 12, accept-31 = 12, accept-32 = 11.
  Zero `skipif`/`skip` markers remain in the P7 frozen suites;
  `tripwires skip-ban` is clean.
- The slice 4.9/4.10/4.11 DB notes ("DB-backed assertions are marked
  and skip cleanly") are superseded for exactly these three tests; the
  Postgres service paths stay covered by unit tests, not frozen
  acceptance.
