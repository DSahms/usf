# Frozen-test amendments for P8 (Ruling 58 authority)

Date: 2026-12-06. Authority: frozen-test amendment authority (Ruling 50/53)
as extended by the user for P8 (Ruling 58: accept-34 /events expectation);
no test weakened - the amended assertions still fail on pre-P8 code.

## P8 amendment (accept-34 /events expectation recorded pre-4.12)
- accept-34 `test_3_golden_read_pages`: for the `/events` route ONLY, asserts
  HTTP 503 with the text "Event store unreachable" and skips the
  byte-for-byte golden comparison for that one body. Every other route keeps
  its byte-for-byte golden comparison.
- accept-34 `test_6_golden_files_match_live`: for the `/events` route ONLY,
  asserts HTTP 503 with the text "Event store unreachable" and asserts the
  `events.html` golden file is absent. Every other route keeps its
  golden-file-exists + HTTP 200 check.
- Deleted the now-unused golden file `acceptance/accept-34/golden/events.html`.
- Cause: the P8 builder (slice 4.12, accept-33 test_10, held-out p8/h1)
  requires HTTP 503 with "Event store unreachable" when the event store
  raises. The accept-34 client fixture makes the store raise ConnectionError
  for the whole session, while its test_3/test_6 expected HTTP 200 plus the
  old golden events page recorded before slice 4.12. Same input, two answers;
  the 503 stands per approver decision (user approval 2026-12-06).
- Counts UNCHANGED: accept-34 = 12. No other frozen test edited.
  accept-33 (12), accept-35 (10) untouched.
