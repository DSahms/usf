# The Two-Step Loop (2SL)

Invoke in any session: "Run the Two-Step Loop. Last accepted tag is X."

## Cycle
1. Assistant sends STEP 1 (PowerShell) and STEP 2 (Factory dispatch).
2. Approver runs STEP 1. Green DONE = proceed. Red error = paste last 30 lines to the assistant.
3. Approver pastes STEP 2 into a FRESH Factory session.
4. Factory builds, runs gates, pushes a -draft tag, and reports.
5. If open questions and assumptions are both empty, approver says "next".
6. Assistant sends the close-out for the finished slice plus the next slice's STEP 1 and STEP 2.

## Rules
- Every STEP 1 begins with hard checks (clean tree, expected tag, expected files) and ends with a green DONE line.
- STEP 2 is labelled in bold and sits below STEP 1. Scroll down.
- No reply is needed on a green run.
- Only the approver tags (v0.N) and edits BUILD_STATE.md. Factory pushes only -draft tags.
- A close-out refuses to tag unless the Factory draft tag and the slice code both exist.
- Tags are never deleted or reused. Mistakes are voided by ruling (see Ruling 17).
- Related slices may be batched under a size cap (Ruling 15).