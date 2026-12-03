# ADR 0019 - Accessibility and operator input

Status: accepted - Date: 2026-12-01 - Approver: sole approver

## Context
Operator and admin surfaces are used under time pressure, possibly with
limited mobility or assistive technology. Mandatory typing and hover-only
controls exclude operators and cause input errors that are expensive to
recover from. Accessibility must gate acceptance, not trail it.

## Decision
- Operator and admin surfaces are pointer-only with no mandatory typing.
- Choices come from pick-lists with pre-selected defaults; free text is
  always optional.
- Secrets are paste-only: masked field, Paste from clipboard button, Test
  connection button. Secrets are never echoed, logged, or stored in the
  database (api_key_ref only, ADR 0006).
- A field error never clears other input. Wizard progress is saved after
  every step and resumes after a restart.
- 44 px minimum targets, no hover-only controls, no required drag, no short
  timeouts on approval or intake screens.
- Every control labelled for screen readers, logical focus order, AA
  contrast.
- The customer kiosk may assume a keyboard but meets WCAG 2.2 AA.
- Accessibility gates acceptance of every human-facing deliverable:
  axe-core checks, target-size checks, a click-only end-to-end path as
  frozen acceptance tests.
- Operator sign-in (extends A15, local single-operator trust model): the web
  app binds to 127.0.0.1 only, non-local requests are refused, no password
  by default, optional PIN set on an on-screen number pad.

## Consequences
- Every human-facing slice ships frozen accessibility acceptance tests.
- Paste-only secret entry constrains the admin settings UI design.

## Affected slices / interfaces
Milestone 4 (Administration GUI) and everything human-facing after.
