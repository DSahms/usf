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
