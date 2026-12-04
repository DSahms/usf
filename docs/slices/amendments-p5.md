# Frozen-test amendments for P5 (Ruling 50 authority)

Date: 2026-12-04. Authority: Ruling 50 as extended by the user approval for P5
(C4 resolution). Amend ONLY tests that lock behavior contradicting the plan,
never to weaken a test. C3 stays deferred to P6.

## P5 amendments (C4 resolution - replace vacuous with real)

- SUPERSEDED accept-18 test_4 (`test_4_field_error_keeps_other_input`) and
  accept-21 test_4 (same name): both click the inert `button#test-key`
  (no handler, no POST, no validation path) and assert the select value is
  unchanged, so they pass without any error ever occurring (drift_m4.txt C4).
  They are NOT deleted (frozen dirs are read-only); they are marked superseded
  here and their scenario is replaced by real failing-test-connection
  error-path tests in accept-24 that assert (a) the failure word renders and
  (b) all other input is preserved. Counts of accept-18 (10) and accept-21
  (11) are UNCHANGED - the old tests stay green, the new tests prove the
  real behavior.
- No other amendments. accept-17 (8), accept-20 (10), accept-22 (10),
  accept-23 (12) untouched.

## Pre-existing breakage found during P5 prep (NOT amended, reported)
- accept-21 test_11 (`test_11_no_key_material_in_source`) FAILS on the clean
  main tip (73c059b) with zero prep changes applied: the P4 builder's Models
  page renders a pasted-URL input with a `value=` attribute (Ruling 49), and
  the test's fallback branch asserts `"value=" not in r.text`. The `value=`
  holds a non-secret base URL, not key material - the P2-lesson-3 pattern
  (do not forbid a normal HTML attribute). Left untouched per Ruling 50
  (P5 amends nothing except the C4 supersede above); flagged for the P6
  prep to amend the assertion to ban key material / password values
  instead of all `value=` attributes.

## New frozen dirs
accept-24 (slice 4.3 real database step, 10 tests), accept-25 (slice 4.4
real provider keys, 11 tests), accept-26 (slice 4.5 roster/review/finish,
12 tests). All registered in scripts/accept_manifest.json.
