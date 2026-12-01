# Unified Software Factory — Foundation Release

Python-owned orchestration. Agents work inside versioned, contract-bound
production cells. Typed artifacts carry information between stages.

## Where the governing document lives
The master plan ("the bible") is **not** in this repository. It lives in the
private `usf-bible` repository. This repo contains only what a build agent may
see: ADRs, CONVENTIONS.md, transitions.yaml, DEFERRED.md, frozen acceptance
tests, and code.

## Ground rules
- The build agent receives a slice spec, not the plan.
- Protected paths (see CONVENTIONS.md) are read-only to the agent. CI enforces
  this on every slice diff.
- One slice per dispatch. Tag on acceptance.

## Entry points
- Ledger: `BUILD_STATE.md`
- Deferral registry: `docs/DEFERRED.md`
- Conventions: `CONVENTIONS.md`
- Active transitions: `transitions.yaml`
- ADRs: `docs/adr/`
