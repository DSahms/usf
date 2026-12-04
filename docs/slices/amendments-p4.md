# Frozen-test amendments for P4 (Ruling 50 authority)

Date: 2026-12-04. Authority: Ruling 50 - amend frozen accept-17/18/20/21 ONLY where
drift_m4.txt shows they lock behavior contradicting the plan, approver-side only,
never to weaken a test. C3 and C4 are deferred to P5 and P6.

## P4 amendments: NONE

- accept-17 (display registry, 8 tests): stays valid. The new gateway call-path
  behavior (base_url passed to the completion function, env fallback, no secrets in
  events) is new coverage in accept-22, not a correction of accept-17. No test
  amended, count unchanged (8).
- accept-18 (navigation/persistence, 10 tests): stays valid. The new session
  behavior (admin actor, PIN pad, route authorization) is new coverage in accept-23.
  No test amended, count unchanged (10).
- accept-20 / accept-21: untouched by P4 (C3/C4 deferred to P5/P6). Counts unchanged
  (10/11).

New frozen dirs: accept-22 (slice 4.0 call-path), accept-23 (slice 4.2 session).
Both registered in scripts/accept_manifest.json. If any amendment becomes necessary
during P4 prep, it will be listed here before freezing.
