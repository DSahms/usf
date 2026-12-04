# Frozen-test amendments for P6 (Ruling 55 authority)

Date: 2026-12-04. Authority: Ruling 55 as recorded in BUILD_STATE.md.

## P6 amendment (C4 follow-through from amendments-p5.md)

- SUPERSEDED the accept-21 test_11 original assertion
  (`assert 'type="password"' in r.text or "value=" not in r.text`): the P4
  builder's Models page renders a pasted-URL text input with a `value=`
  attribute holding a non-secret base URL (Ruling 49). The old fallback
  branch forbade ALL `value=` attributes anywhere, so it failed on clean
  main with zero prep changes applied. This is the P2-lesson-3 pattern (do
  not forbid a normal HTML attribute).
- REPLACED with the secret-field rule: no `value=` on password inputs, no
  `zz-fake-key` inside any input tag, base-URL `value=` explicitly allowed.
  Frozen-dir rule respected: the file stays in its frozen dir, only the
  assertion changes so it locks the behavior the P6 plan actually requires.
  Counts of accept-21 (11) are UNCHANGED.
- No other amendments. accept-17 (8), accept-18 (10), accept-20 (10),
  accept-22 (10), accept-23 (12), accept-24 (10), accept-25 (11),
  accept-26 (12) untouched.

## Deferred to the P6 builder (not amended here)
- C3 real per-key/per-model Check-everything results: NEW frozen tests in
  the P6 accept dirs, not amendments to accept-21 (whose verdict-shape
  tests keep passing unchanged).
