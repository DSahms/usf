# Frozen Acceptance Tests

Each slice has a directory `accept-N/` containing its frozen tests.
Read-only to the build agent. Any diff touching this tree fails CI.

Run via `make accept-N`.
