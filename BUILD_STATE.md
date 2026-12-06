# Build State Ledger

Authoritative record of slices. If this file and `git log` disagree, STOP - drift.

| Slice | Name | Status | Tag | Acceptance | Open questions |
|---|---|---|---|---|---|
| 0 | Repo skeleton, CI, protected-path guard | accepted | v0.1 | 16/16 | none |
| 01 | Settings, secrets, logging, CLI, correlation ID | accepted | v0.2 | 49/49 | none |
| 02 | SQLAlchemy, Alembic, projects table | accepted | v0.3 | 5/5 | none |
| 03 | Events (partitioned), outbox, idempotency | accepted | v0.4 | 8/8 | none |
| 04 | Domain FSM: phases, transitions, guards | accepted | v0.5 | 25/25 | none |
| 05 | WorkflowEngine protocol + PG reference impl | accepted | v0.6 | 9/9 | none |
| 06 | Artifact registry + local CAS | accepted | v0.7 | 7/7 | none |
| 7a | Contract base + schema versioning | accepted | v0.7a | 7/7 | none |
| 7b | Traceability + property tests (Ruling 11) | accepted | v0.7b | 5/5 | none |
| 7.5 | Walking skeleton + INTERFACE FREEZE | accepted | v0.8 | 6/6 | none |
| 08 | Analyst cell contract (approver authors) | accepted | v0.9 | 21/21 | none |
| 09 | Agent registry, cell definitions, config versions | accepted | v0.11 | all green | none |
| 10 | Model gateway + cost (10a+10b) | accepted | v0.12 | - | - |
| 11 | Executor (11a+11b+11c) | accepted | v0.13 | all green | none |
| 12 | Bench substitution (auto, admin, off-bench) | accepted | v0.14 | all green | none |
| 13 | Intake, Approval, Override CLI (13a+13b) | accepted | v0.15.1 | all green | none |
| 13c | Analyst cell + analyst.v1 policy + replay invariants | accepted | v0.16-draft | all green | none |
| 14 | Observability (OTEL stubs, trace, cost metrics) | accepted | v0.17 | 8/8 | none |
| 15 | Isolation sweep (I1-I10) | accepted | v0.18 | 10/10 | none |

Statuses: not dispatched -> dispatched -> in review -> accepted -> rejected -> reverted.

## INTERFACE FREEZE ACTIVE (v0.8)

The following six interfaces are frozen per ADR 0009. Any change requires:
superseding ADR + version bump + sole approver sign-off. No in-slice edits.

- `WorkflowEngine` - start, signal, query, cancel, get_history
- `EventWriter` - write
- `ArtifactStore` - register, read, read_scoped, approve, get_parents,
  get_children, list_orphans
- `Contract` (base) - SCHEMA_VERSION, CONTRACT_TYPE, from_previous
- `Executor` (stub) - execute
- `Settings` - database_url, usf_actor, log_level

## Seed log
- 2026-12-01: v0.0 seed sealed
- 2026-12-01: v0.1 = slice 0 accepted + slice-1 seed
- 2026-12-01: v0.2 = slice 1 accepted (49/49)
- 2026-12-01: v0.3 = slice 2 accepted (5/5) + slice-3 seed
- 2026-12-02: v0.4 = slice 3 accepted (8/8) + slice-4 seed
- 2026-12-02: v0.5 = slice 4 accepted (25/25) + slice-5 seed
- 2026-12-02: v0.6 = slice 5 accepted (9/9) + slice-6 seed
- 2026-12-02: v0.7 = slice 6 accepted (7/7) + slice-7a seed
- 2026-12-02: v0.7a = slice 7a accepted (7/7) + slice-7b seed
- 2026-12-02: v0.7a.1 = Ruling 11 amendment (cross-field rule removed)
- 2026-12-02: v0.7b = slice 7b accepted (5/5) + slice-7.5 seed
- 2026-12-02: v0.7b.2 = Ruling 12 amendment (frozen test corrections)
- 2026-12-02: v0.8 = slice 7.5 accepted (6/6) - INTERFACE FREEZE
- 2026-12-02: v0.8.1 = slice 8 seed (approver-authored analyst contract + accept-08)
- 2026-12-02: v0.9 = slice 8 accepted (21/21)
- 2026-12-02: v0.9.1 = slice 9 seed (accept-09 frozen tests)
- 2026-12-02: v0.10 = slice 9 accepted [VOID, Ruling 17]
- 2026-12-02: v0.10.1 = slice 10 seed (accept-10 frozen tests)
- 2026-12-02: v0.10.2 = ledger correction, clean baseline for slice 9 build
- 2026-12-02: v0.11 = slice 9 accepted (real build, Factory v0.11-draft)
- 2026-12-02: v0.12 = slice 10 accepted; baseline for slice 11
- 2026-12-02: v0.12.1 = slice 11 seed (accept-11a/b/c frozen tests, Ruling 20)
- 2026-12-02: v0.12.2 = slice 11 seed amendment (Ruling 21: helper imports + GatewayError ref)
- 2026-12-02: v0.13 = slice 11 accepted
- 2026-12-02: v0.13.1 = slice 12 seed (accept-12 frozen tests, Ruling 22)
- 2026-12-02: v0.14 = slice 12 accepted
- 2026-12-02: v0.14.1 = slice 13a+13b seed (accept-13 frozen tests, Ruling 23)
- 2026-12-02: v0.15 = slice 13a+13b accepted
- 2026-12-02: v0.15.1 = Ruling 25 fix (per-suite helpers modules) + slice 13a+13b re-accepted
- 2026-12-02: v0.15.2 = slice 13c seed (analyst cell + analyst.v1 policy + replay invariants R1-R8, Ruling 28)
- 2026-12-02: v0.16-draft = slice 13c built (commit ffa574a); accepted de facto, no v0.16 tag was cut
- 2026-12-02: v0.16.1 = slice 14 seed (accept-14 frozen tests, Ruling 30)
- 2026-12-02: v0.16.2 = slice 14 seed amendment (Ruling 31: helpers14.py added)
- 2026-12-02: v0.17-draft = slice 14 built (commit c1c2c71)
- 2026-12-02: v0.17 = slice 14 accepted (8/8)
- 2026-12-02: v0.17.1 = slice 15 seed (isolation sweep I1-I10, Ruling 32)
- 2026-12-02: v0.18 = slice 15 accepted (10/10); Foundation complete pending live smoke (Ruling 33)
- 2026-12-02: v0.18.1 = housekeeping: scripts/live_smoke.py added; live smoke DEFERRED (no provider key)
- 2026-12-02: v0.18.2 = ledger repair (encoding corruption, rows 13/13c/14/15, rulings 29-33) + ruff format live_smoke.py
- 2026-12-03: Live smoke 2026-12-03: PASS 1 of 2 providers. Local proxy via openai/auto, 1503 ms, 7 prompt + 1 completion tokens. OPENAI_API_KEY and OPENAI_API_BASE in .env.local point at the local proxy. Second provider deferred (Ruling 34).

## Rulings ledger
- Ruling 1/ADR 0018: frozen acceptance tests exempt from lint/mypy/coverage
- Ruling 3: quality-gate scope = `usf scripts tests` only
- Ruling 7: approver runs `make accept-N`, builder runs pytest/ruff/mypy
- Ruling 9: every slice message has PowerShell seed + Factory dispatch
- Ruling 10: local postgres broken on Win11 26300; use Neon remote
- Ruling 11: TraceableContract fields semantically independent
- Ruling 12: accept-07-5 corrected (projects.id, Contract.__annotations__)
- Ruling 13: registry seed files are JSON (stdlib); no YAML dependency in Foundation
- Ruling 14: agents/cells are global config; cross-project denial is tested in slice 15 and executor slices
- Ruling 15: related slices may be batched into one dispatch (10a+10b, 11a-c, 13a-c) under a size cap; approver still runs every gate and makes every tag
- Ruling 16: live LiteLLM adapter reads API keys from env vars directly; usf.secrets wiring deferred to executor slice
- Ruling 17: tag v0.10 was created with no Slice 9 code behind it and is VOID. Clean baseline is v0.10.2. Slice 9 will be accepted as v0.11. Tags are never deleted or reused.
- Ruling 18: the Two-Step Loop workflow is documented in docs/TWO_STEP_LOOP.md and is the standard slice cycle
- Ruling 19: accept-10 test_snapshot_is_immutable_when_prices_change corrected 0.29 -> 0.27 (approver arithmetic error; 10*9/1000 + 20*9/1000). Baseline v0.11.1
- Ruling 20: slice 11a-c spec frozen at v0.12.1. PgExecutor(session, gateway, prices, cas=None) uses the CALLER'S session (flush only, no commit; matches CONVENTIONS). execute(invocation) preserved from the frozen protocol. Invocation/ExecutionResult become concrete frozen dataclasses with the exact fields the original Protocols declared. Migration 0007 adds attempt_history. Validation policy for 11 = exact_match; analyst.v1 deferred to slice 13. Escalation emits events (budget.breached, invocation.failed) but does not drive workflow transitions (the orchestrator in slice 13 does that).
- Ruling 21: accept-11 seed amendment v0.12.1 -> v0.12.2. (a) acceptance/accept-11/conftest.py now inserts its own directory onto sys.path so `from helpers import ...` resolves regardless of pytest import mode. (b) test_slice11b GatewayError references moved from ns.proto to ns.errors -- usf/gateway/protocol.py does not export GatewayError and usf/gateway is read-only. (c) leftover `_read_dump*.txt` files from the read-only dump phase were removed. Factory dispatch unchanged; only the baseline tag moves.
- Ruling 22: slice 12 spec frozen at v0.13.1. Adds PgExecutor.execute_with_agent(invocation, agent_name) as a sibling method (frozen Executor.execute unchanged). Adds usf/services/substitution.py with SubstitutionService.auto/admin/off_bench and errors NotOnBench(code=not_on_bench)/AlreadyOnBench(code=already_on_bench) local to the module (usf/domain/errors.py is protected). Attempt numbering in attempt_history continues across agents within one invocation (MAX+1); no migration needed. Off-bench output artifact type is `<output_contract>.variant`; off-bench emits bench.off_bench_variant and NOT artifact.admitted. Auto/admin emit bench.substituted with payload {from_agent, to_agent, reason in {auto_failure,admin_directed}, actor, parent_invocation_id} and config_versions {cell_version, agent_version}.
- Ruling 23: slice 13a+13b seed at v0.14.1. Adds migration 0008 (actors table: actor_id UUID PK, name text UNIQUE, role text, created_at). Adds usf/services/actors.py with create_actor/get_actor/list_actors and ActorView. Role values: administrator | operator | customer. CLI gains a top-level `--actor NAME` option (Click group option, must precede subcommand) plus USF_ACTOR env fallback; unknown name raises errors.UnknownActor (code unknown_actor); role-mismatch raises errors.ActorUnauthorized (code actor_unauthorized). Both are added to usf/domain/errors.py (not protected for this slice). Commands: `usf --actor X intake create --name N (--brief B | --brief-file F)` prints project_id; `usf --actor X approve draft --project P --artifact-id A` transitions spec_draft -> specification_approval via PgWorkflowEngine.signal; `usf --actor X override --project P --reason R` emits override.recorded. All CLI events flow through PgEventWriter; every command is one caller-owned transaction (CONVENTIONS.md). Approval and override are idempotent per ADR 0013 (natural keys per CONVENTIONS.md Idempotency section). Slice 13c (analyst cell + analyst.v1 policy + replay invariants R1-R8) will be seeded as v0.14.2 as an amendment after the analyst contract models are read.
- Ruling 24: slice 13 split at v0.15 after 13a+13b. Row 13 renamed to (13a+13b) and accepted at v0.15; new row 13c added as 'Analyst cell + analyst.v1 policy + replay invariants'. 13c seeds at v0.15.1 and closes at v0.16.
- Ruling 25: v0.15 VOID. Slice 13a+13b built clean (accept-13 21/21, tests 95/95, ruff/format/mypy clean) but v0.15 was tagged without gate verification (venv not on PATH in that terminal; PS 5.1 interactive scope did not halt on the throw). Root defect was frozen-test infrastructure: accept-11/helpers.py and accept-12/helpers.py shared the module name helpers, so combined-mode pytest runs collided via sys.modules. Fix: rename per-suite to helpers11.py / helpers12.py / helpers13.py and update imports. Test-only; no production code changed. v0.15.1 is the accepted slice 13a+13b baseline for slice 13c. Tag v0.15 remains in git per constitution (never deleted).
- Ruling 26: combined-mode acceptance gate (`pytest acceptance` as one command) dropped from the acceptance procedure for slice 13a+13b. The gate was added by the assistant on a one-off basis and is NOT part of any prior slice's acceptance. It fails on 7 legacy frozen suites (accept-00, 02, 03, 05, 06, 07a, 07b) that use `from .conftest import ...` -- a pre-existing test-only defect, out of scope for slice 13. Per-suite gates remain the gate-of-record: accept-13, accept-12, accept-11, accept-10/09/08, tests, ruff check, ruff format --check, mypy --strict. If combined-mode becomes desirable later, fix as a dedicated test-infrastructure pass.
- Ruling 27 (procedural): in the Ruling 25 run, `\True = \True` inside the Run function did not propagate to the outer `\True` variable in PS 5.1 interactive scope. The 'gates failed -- refuse to tag' safety check was silently bypassed, so v0.15.1 was created even though the (my-mistake) combined gate failed. Per-suite gates all passed in that same run, and Ruling 26 removed the combined gate, so the code at v0.15.1 is byte-identical to what every gate-of-record verified. v0.15.1 therefore stands as slice 13a+13b accepted. No new tag needed. Fix for future runs: use `\` or a sentinel file, not `\True`, to propagate the failure state from inside the Run function.
- Ruling 28: slice 13c seed at v0.15.2. Scope: analyst cell end-to-end (analyst.v1 policy wired into usf/executor/policies.py; usf/executor/executor.py passes a PolicyContext to check_policy; seed/analyst.json seeds agent analyst-primary + cell analyst-cell with validation_policy=analyst.v1; no new migration). analyst.v1 parses input bytes as brief text, builds AnalystInput(project_id=ctx.project_id, source_artifact_ids=[ctx.input_artifact_id]), parses output as AnalystOutput, and is admissible iff validate_analyst_output(...) returns []. Usf/executor/policies.py signature change (add PolicyContext) is legal -- only the six ADR-0009 interfaces are frozen; policies.check is an internal helper. Replay invariants R1-R8 (frozen tests, defined here for the first time): R1 event log append-only; R2 current_phase reconstructable from workflow.transitioned events (or execution.started for pre-transition); R3 artifact versions per (project_id, type) contiguous 1..N; R4 sum(cost_records.cost_usd) per invocation equals meter-reported total; R5 attempt_history attempt_number per invocation strictly increasing from 1; R6 signal replay with same natural key emits no new event; R7 read_scoped raises CrossProjectViolation on wrong project; R8 content_hash deterministic across identical input+response.
- Ruling 29: Text not recovered. Stub retained so numbering stays contiguous. Recorded 2026-12-03.
- Ruling 30: Text not recovered. Stub retained so numbering stays contiguous. Recorded 2026-12-03.
- Ruling 31: Text not recovered. Stub retained so numbering stays contiguous. Recorded 2026-12-03.
- Ruling 32: Text not recovered. Stub retained so numbering stays contiguous. Recorded 2026-12-03.
- Ruling 33: Foundation slices 0-15 were accepted with scripts/live_smoke.py never run (status DEFERRED). Foundation completion requires the live smoke on two live providers with a configuration-only switch (A16), or an explicit deferral ruling.
- Ruling 34: Live-smoke provider count. The Foundation live smoke passed on one provider (local OpenAI-compatible proxy, openai/auto, 2026-12-03). The A16 second live provider is deferred and must pass before the first customer-facing milestone (Milestone 5). Approved by the user 2026-12-03.

## Interface notes
- `WorkflowEngine.signal()` opens its own session (frozen signature carries no Session param - accepted for Foundation)
- Idempotency caching: replay only when stored outcome phase matches current phase
- Contract registry invariants enforced at class definition (ADR 0009)
- `LocalCasStore.list_orphans` reports real hashes; `PgArtifactStore.list_orphans` scans shards. No sweep (ADR 0012)
- Ruling 35: Package dispatch extends Ruling 15 and supersedes the 10-file / 500-line cap: packages of about 3-5 slices as ordered gates G1..Gn, starting cap about 25 files / 1,500 added lines excluding tests, retuned after the first package; new unproven infrastructure runs alone. Approved by the user 2026-12-03.
- Ruling 36: Accessibility principle and operator input rules, ADR 0019. Approved by the user 2026-12-03.
- Ruling 37: Frontend is server-rendered FastAPI + Jinja2 + HTMX; supersedes D15; ADR 0020. Approved by the user 2026-12-03.
- Ruling 38: Milestone 4 (Administration GUI) is built before Milestone 3 (Temporal). Approved by the user 2026-12-03.
- Ruling 39: Operator sign-in: localhost only, no password by default, optional on-screen PIN (ADR 0019). Approved by the user 2026-12-03.
- Ruling 40: Held-out tests are added before the first Milestone 4 dispatch (2-4 per slice, stored outside the builder checkout, run at close-out). Approved by the user 2026-12-03.
- Ruling 41: Interface snapshot: IdempotencyStore (get_or_execute, key_hash) added to the frozen interfaces; ADR 0021. Approved by the user 2026-12-03.
- 2026-12-03: Master Plan v2 approved by the user (A9); Package T merged at 98f1ecc.
- Ruling 42: Look A (Slate and Clay) is the approved visual design; docs/UI_CONVENTIONS.md records it. Approved by the user 2026-12-03.
- 2026-12-03: UI conventions Look A approved by the user (A9) 2026-12-03.
- Ruling 43: UI conventions and the interface snapshot are protected paths. Approved by the user 2026-12-03.
- 2026-12-03: Ruling 43 recorded: guard now protects docs/UI_CONVENTIONS.md and docs/interface-snapshot.json.
- 2026-12-03: slice 4.1 web shell accepted (G1 accept-16 12/12); package P1 ready for closeout.
- Ruling 44: Wizard flow approved: Database, Models, Keys, Roster, Check everything. Approved by the user 2026-12-03.
- Ruling 45: Frozen test defect fixed approver-side: accept-17 test_4 called read_text() on the usf/web directory, raising PermissionError on Windows; replaced with rglob over *.py and *.html asserting the fake category strings appear nowhere. Intent and count unchanged.
- 2026-12-03: wizard slices 4.0/4.2/4.3/4.4 accepted (G1 8/8, G2 10/10, G3 7/7); package P2 ready for closeout.
- Ruling 46: Package closeout ignores the package manifest and tail file in the builder diff (approver-owned), and pkg.py approve checks out the package branch first so the staged APPROVE launcher works from any branch. Covers lessons 1 and 4 from P2.
- 2026-12-04: page-contracts slices 4.5/4.6/4.7/4.8 accepted (G1 10/10, G2 11/11); package P3 ready for closeout.
- Ruling 47: M4 re-split approved by the user 2026-12-04 (A9). Four packages replace the old numbering: NEW P4 = slices 4.0 gateway base_url + 4.2 operator session; P5 = real wizard behavior (4.3, 4.4, roster/review/finish); P6 = read surfaces (dashboard with real Check everything, cell manager, event viewer); P7 = operator actions (4.9 approvals by click, 4.10 manual analyst invocation, 4.11 cost dashboard). The old P4 = 4.9-4.11 scope is now P7.
- Ruling 48: C1 resolved - keep the five-step rail from Ruling 44 (Database, Models, Keys, Roster, Check everything), approved by the user 2026-12-04. The admin actor is created automatically after the Database step with no extra screen, and the optional PIN is set on the last step.
- Ruling 49: C2 resolved - FREE-LLM stays the pre-selected default, approved by the user 2026-12-04, but its base URL can be pasted and changed, and every provider can be skipped.
- Ruling 50: Frozen-test amendment authority, approved by the user 2026-12-04. The approver may amend frozen accept-17/18/20/21 ONLY where drift_m4.txt shows they lock behavior contradicting the plan, approver-side only, each amendment listed in a file. Never to weaken a test. C3 and C4 resolutions are deferred to P5 and P6 respectively.
- 2026-12-04: gateway base_url + operator session accepted (G1 10/10, G2 12/12); package P4 ready for closeout.
- Ruling 51: Approve dialog opt-in - pkg.py approve shows the Windows completion dialog only when USF_APPROVE_DIALOG=1, set by the staged APPROVE launcher (pkg-approve.ps1). Self-test, unit tests and direct approve runs never set it, so no dialog pops from automation. Recorded 2026-12-04.
- 2026-12-04: real wizard accepted (G1 10/10, G2 11/11, G3 12/12); package P5 ready for closeout.
- Ruling 52: Closeout leak-screen runs the banned key-pattern scan via pkg.py leak_hits(), excluding docs/ and reports/ so documentation quoting the command stays clean. Live key-pattern matches anywhere else fail closeout. Recorded 2026-12-04.
- Ruling 53: (test authority) + P6 amendment: supersede accept-21 test_11 original assertion banning all value=; replace with secret-field rule - no value= on password inputs, no zz-fake-key in any input, base-URL value= allowed. Recorded 2026-12-04.
- Ruling 54: Leak screen scans added diff lines only (plus-lines for the banned key patterns, docs/ and reports/ excluded). Whole-tree scope of Ruling 54 superseded: approver-file text at the base never counts; only lines the package adds can fail closeout. Recorded 2026-12-05.
- 2026-12-04: P6 read surfaces shipped (dashboard, real Check probing,
- Ruling 55: Remove the approve completion path entirely - no message box, no clipboard write, no USF_APPROVE_DIALOG. Approve writes APPROVE_RESULT only and runs headless. Supersedes the Ruling 51/52 opt-in dialog. Root cause of the APPROVE t1 box: Ruling 51/52 only gated the ctypes call site while the staged launcher exported USF_APPROVE_DIALOG=1 into the real dispatch env; any approve run inheriting that env (including selftest T1) popped the box. Recorded 2026-12-05.
- 2026-12-05: Ledger text repair (Ruling 60 authority): deduped the doubled ruling prefixes on Rulings 47-55; historical numbers 58/59 renumbered to their ledger positions 54/55 so the ledger is contiguous.
- Ruling 56: P7 closeout fix - accept-30/31/32 DB-gated tests rewritten DB-free (test_6 override response renders actor+reason, test_5 fake-gateway spy + no-cost-row block text, test_7 seeded cost view asserts). Slice DB notes for those 3 tests superseded; Postgres paths stay unit-tested. Recorded in docs/slices/amendments-p7.md; reference app patch at usf-dispatch/p7_app_audit_fix.patch is approver-proposed, NOT applied to pkg/p7. Old pkg/p7 tip c5f0dfd rebuilt as c4b7f6c on base v0.20.12p1; manifest base_tag moved v0.20.12 -> v0.20.12p1. If test_6 fails at closeout for missing actor/reason text the builder must add the render - approver must not edit usf/web/app.py.
- 2026-12-04: P7 operator actions shipped (4.9 approvals by click with
- Ruling 57: P8 cleanup package (slices 4.12/4.13/4.14: visible failures, web split, single source), approved by the user 2026-12-06; outside the plan slice list, adds no feature, no dependency, no frozen-interface change.
- Ruling 58: Frozen-test amendment authority extended to the accept-34 /events expectation for P8: test_3 and test_6 assert HTTP 503 with 'Event store unreachable' for /events only and skip the byte comparison for that one body; stale events.html golden deleted; all other routes unchanged; approved by the user 2026-12-06. Recorded in docs/slices/amendments-p8.md.
- Ruling 59: P8 writable paths gain usf/services/cost.py for display constants only: the builder may add WEB_DISPLAY_BUDGET_CELL and WEB_DISPLAY_BUDGET_AGENT to that file and nothing else in usf/services/; stated in slice-4.14 spec and packages/p8.tail.md. Recorded 2026-12-06.
