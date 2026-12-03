# UI Conventions - Look A, Slate and Clay (dark)

Approved visual design for the Administration GUI (Milestone 4).
Reference: Design artifact artboard A only; the other two artboards
are not approved and must not be copied.

Implements ADR 0019 (accessibility and operator input) and ADR 0020
(server-rendered FastAPI + Jinja2 + HTMX). No web fonts, no network.

## Color tokens (CSS custom properties)

```css
:root {
  --bg: #141413;
  --sidebar: #1c1b1a;
  --panel: #1f1e1d;
  --border: #3a3936;
  --text: #FAF9F5;
  --muted: #B0AEA5;
  --accent: #D97757;
  --on-accent: #141413;
  --ok: #8FC9A0;
  --warn: #E3B341;
  --error: #E2857A;
  --focus: #D97757;
}
```

Contrast on --panel (all pass): --text 15.8:1, --muted 7.5:1,
--accent 5.3:1, --ok 8.7:1, --warn 8.6:1, --error 6.2:1.
--focus ring vs --panel is 5.3:1 (needs at least 3:1).
--on-accent text on accent fill is dark-on-clay by construction.

## Type

- Headings: Georgia, "Times New Roman", serif; weight 400.
- Body: system-ui, -apple-system, "Segoe UI", sans-serif.
- Base 17px; muted/secondary text 14px; page title 44px; brand 28px.
- No web fonts, no network requests for type.

## Layout

- 260px left step rail; main area padding 48px 56px.
- Panels: radius 16px with 1px var(--border) border on var(--panel).
- Buttons: radius 10-12px.
- Primary button: accent fill (var(--accent) with var(--on-accent)
  text), 52px high.
- Secondary button: transparent with 1px border, 44px high minimum.

## Rules (from ADR 0019)

- All interactive targets at least 44px in both dimensions.
- Real button / a / input / label elements only; no div-click handlers.
- No hover-only controls; no required drag; no short timeouts on
  approval or intake screens.
- Focus always visible: 2px solid var(--focus) outline, never removed.
- Status never by color alone: every status carries a text word such
  as Works or Needs a key next to the dot.
- WCAG 2.2 AA throughout.
- Every key and model row has Paste and Test buttons (paste-only
  secrets: masked field, Paste from clipboard, Test connection).
- A page never loses input: a field error never clears other input,
  progress saves after every step and resumes after a restart.
- Steps show "Step N of 5 - Saved automatically".
