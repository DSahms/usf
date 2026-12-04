# PROMPT RULES (shared standing instructions for USF package prompts)

Follow this file whenever a task prompt says "follow docs/PROMPT_RULES.md".
Task-specific text overrides this file on conflict.

## Providers (fixed, every Milestone 4 package)
- FREE-LLM (DEFAULT, pre-selected): base_url `http://127.0.0.1:4000/v1`,
  model `auto:coding`.
- freeLLMAPI: base_url `http://127.0.0.1:31415/v1`, model `auto`.
- META: base_url `https://api.meta.ai/v1`, models
  `muse-spark-1.3-contributor` and `muse-wonder-1.0`.
- FREE-LLM's base URL is pastable and changeable; every provider can be
  skipped (skip state persists as a non-secret selection).
- Never hardcode FREE-LLM category names; the category pick-list is built
  from the endpoint response only.
- Keys are paste-only, live in `.env.local` only, and are never printed,
  logged, stored (database, files, events), echoed, rendered, or committed.
- Fakes in all tests; no real endpoint is ever contacted (`USF_LIVE_SMOKE`
  stays unset).
- Leak check over the branch: `pkg.py` closeout runs `leak_hits()` on
  added lines of `git diff base_tag..HEAD` for `-e freellmapi- -e fllm-`,
  excluding `docs/` and `reports/` (documentation may quote the command
  itself). A branch is clean when no added line in the diff contains the
  banned patterns; approver-file text already at the base never counts
  (Ruling 58, supersedes Ruling 54 whole-tree scope).

## Gates (run in this order, commit after each gate on the package branch)
1. `pytest <each manifest gate dir> -q --import-mode=importlib` (exact counts
   from scripts/accept_manifest.json).
2. `ruff check usf scripts tests`; `ruff format --check usf scripts tests`.
3. `mypy --strict usf scripts`; `pytest tests -q`; `tripwires skip-ban`.
4. Commit after each gate on the package branch.
5. Write the report at the manifest's report_path with sections: files
   changed; tests run; deviations; open questions; assumptions; proposed
   ledger entry (bare `proposed ledger entry` marker line, no `##` heading,
   so closeout extracts it).
6. Stop only for an ADR conflict, a protected-path need, or a gate still
   failing after 3 of its own retries.

## Merge + base tag + prepare (ff-only block)
- Preconditions: `git status` clean, tip hash recorded, main matches
  `git ls-remote origin main`, leak check clean on the branch.
- `git checkout main`, `git merge --ff-only <prep-branch>` (fail = stop).
- `git push origin main`; re-check local == `git ls-remote origin main`.
- Tag the merged tip for the base (`git tag <base_tag> <tip>` +
  `git push origin <base_tag>`); verify via `git ls-remote --tags`.
- Base tag is self-consistent in ONE step: tag AFTER the prep merge lands,
  and pkg.py treats packages/pN.json + pN.tail.md as approver files (never
  builder changes), so the manifest diff never counts.
- Then `pkg.py prepare pN`; confirm DISPATCH_pN.md exists.
- The staged APPROVE launcher checks out `pkg/<id>` itself before
  `pkg.py approve`, so approve works from any branch (selftest T8 proves it).
- Approve writes the result file only (`APPROVE_RESULT_<id>.txt`); there is
  no completion dialog, no clipboard write, and no `USF_APPROVE_DIALOG`
  variable. Approve runs headless (selftest T9 + unit tests prove it).
- Prep and fix agents NEVER merge a `pkg/<id>` branch into main and NEVER
  tag a close tag: only approve merges and tags. Prep merges the prep
  branch, tags the BASE tag, and prepares the builder branch; fix agents
  only rebase the builder branch onto new main and move the manifest
  `base_tag` forward.

## Lessons (P2/P3/P4, apply every package)
1. Frozen tests must be Windows-safe (no `read_text()` on directories, no
   POSIX-only paths/assumptions) and each must be PROVEN passable against a
   throwaway reference implementation before freezing; revert the reference
   afterwards so only specs + frozen tests remain. New tests fail pre-build
   by design; held-out tests (outside the repo, Ruling 40) are proven the
   same way.
2. Do not forbid a normal HTML attribute in a test unless the spec requires
   it (e.g. asserting key-field emptiness must not ban `value=` globally;
   the paste-only rule is about served secrets, not attributes).
3. Self-consistent base tag in one step (see merge block above).
4. APPROVE launcher does its own checkout (see merge block above).
5. P5 addition: replace vacuous tests, never work around them. A test that
   passes on an inert button (no handler, no POST, no validation path) is
   deleted and replaced with a real error-path test (C4 resolution); the
   amendment file lists every amendment under the amendment ruling.
6. P7 addition (Ruling 56): frozen suites run DB-free at closeout. No
   `skipif`/`skip`/`xfail` in frozen `accept-*/test_slice*.py` - rewrite
   DB-gated assertions against the fake path (response text, gateway spy,
   seeded view) or record a held-out/manual exception in the amendment
   file. Prep must run `tripwires skip-ban` over `acceptance/` and must run
   all frozen suites it adds with `DATABASE_URL` unset before freezing.

## Result files
- First line is `VERDICT: GREEN` or `VERDICT: STOPPED`.
- State commit hash, files changed, gates with counts, open questions.
- Open in Notepad (`Start-Process notepad <path>`). No clipboard.
- End replies with one VERDICT line.
