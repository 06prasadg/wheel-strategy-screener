# Dashboard Visual Redesign — Design

**Date:** 2026-08-10
**Status:** Approved, pending spec review sign-off

## Purpose

`wheel_screener_dashboard.html` (built in the original implementation plan's
Task 10) works correctly but reads as a dense, undifferentiated spreadsheet —
15 flat columns of numbers with no visual hierarchy. This redesign makes it
easier to scan at a glance and more presentable to share with others, without
changing what data it shows or how sorting/filtering behaves.

## Non-Goals

- No new data, filters, or columns beyond what's already in `results.json`
  (the earlier final-review fix wave already added the exclusion-reason
  display, has-validation-data filter, and assignment-rate/cycles columns —
  this redesign only changes their visual presentation).
- No change to `flatten()`, `flattenAndFilter()`, sorting logic, or the
  staleness-banner logic — those are proven and stay as-is.
- No backend/build step — still a single static HTML file, vanilla JS, read
  over `results.json` via `fetch()` served with `python3 -m http.server`.
- Keeps the full dense table (all stocks, all columns) — this was explicitly
  chosen over a condensed "top picks" card view. The ask is visual polish
  within the table, not less data.

## Visual System

**Light theme** (default, Apple.com-inspired):
- Page background `#f5f5f7`; cards/table surface `#fff`; borders `#e5e5e7`
  (hairlines) / `#f2f2f4` (row dividers).
- Text: primary `#1d1d1f`, secondary/muted `#6e6e73` / `#86868b`.
- Font stack: `-apple-system, "SF Pro Display", "Segoe UI", Helvetica, Arial, sans-serif`.
- 12-16px corner radii on the page card, toolbar controls, and table container.
- Ticker column: semi-bold (`font-weight: 600`). Sector: smaller, muted.

**Dark theme** (opt-in, same structure): keeps the existing dashboard's
current dark palette as the base (`#0d1117` background, `#e6edf3` text,
`#161b22` surfaces, `#30363d` borders) since that was never the complaint —
only density/layout was. Pills use desaturated green/red variants that stay
legible on dark (e.g. `#1a3d2a` bg / `#3fb96a` text for positive,
`#3d1f1a` bg / `#e06456` text for negative — exact values tuned during
implementation for contrast, not pinned here).

**Pills (color-coded values):** applied ONLY to `Monthly Return%` and
`Weekly Return%` — this was the exact scope of the approved mockup (not win
rate, assignment rate, or drawdown, which stay plain numbers; extending
pills to those was floated in conversation but not what was actually shown
and approved, so this spec follows the mockup). Two intensity tiers per
direction, split at ±25% annualized return (roughly matching what read as
"strong" vs "modest" in the real sample data used during brainstorming):

| Class | Condition | Light bg / text |
|---|---|---|
| `pill-pos-hi` | return ≥ 25% | `#d8f3e0` / `#0a7a37` |
| `pill-pos-lo` | 0% ≤ return < 25% | `#e6f7ec` / `#2b9457` |
| `pill-neg-lo` | -25% < return < 0% | `#fdece9` / `#c14a3f` |
| `pill-neg-hi` | return ≤ -25% | `#fbdedb` / `#b8291f` |

A `null`/`undefined` return value (screen-failed tickers, or a profile with
no completed cycles) renders as the existing em-dash `—`, no pill.

**Header:** page title "Wheel Strategy Screener" (28px, weight 700, tight
letter-spacing) with a one-line meta subtitle showing pass count and last-run
date (reusing data already available from `run_log.json`'s last entry — the
existing `checkStaleness()` fetch already loads this, it just wasn't
surfaced as normal-case text, only as a stale-warning banner). Light/dark
segmented toggle control top-right.

**Toolbar (filters):** each control (`Sector` select, `Min/Max price`
inputs, `Show excluded` / `Has validation data` checkboxes) gets a
individual rounded pill-shaped container (`border-radius: 10px`, white/dark
surface, hairline border) instead of bare inline form elements.

## Structural Changes

**Two-row `<thead>`** replaces the current single flat header row:
1. A "group row": empty cells over Ticker/Sector/Price/HV%, then a
   `MONTHLY` header spanning its 5 columns (colspan 5: Return%, Win%,
   Assign%, MaxDD%, Cycles) in green-tinted text, then `WEEKLY` spanning its
   5 columns in purple-tinted text, then empty over Validation.
2. A "subhead row" with the actual sortable `<th data-key="...">` cells,
   shortened where the group header already disambiguates (`Return%` instead
   of `Monthly Return%`/`Weekly Return%`, etc.) — the `data-key` values
   themselves are unchanged so no JS logic changes.

Both header rows get `position: sticky` (stacked at `top: 0` and
`top: <row-1-height>`) so both stay visible when scrolling a long list, same
intent as the current single sticky header.

**Column group tinting:** every `<td>` under the Monthly group gets a class
`monthly-col` (very faint green-tinted background), every Weekly `<td>` gets
`weekly-col` (very faint purple-tinted background) — reinforces which side
of the table you're reading without needing to look back at the header.

**Excluded rows:** keep the existing `tr.failed` treatment (the ticker cell
already shows `TICKER (excluded: reason)` per the final-review fix wave) but
restyle the muted color to fit the new palette (`#c7c7cc` text on light,
existing dimmed style on dark) rather than the current flat `opacity: 0.5`.

## Data Flow / JS Changes

No changes to `flatten()`, `flattenAndFilter()`, `populateSectorFilter()`,
the sort-on-click handler, or `checkStaleness()`'s core logic. Additions:

- A `pillClass(value)` helper: given a numeric return value, returns one of
  the four pill class names above (or `null` for missing values), used only
  when rendering the two Return% cells in `render()`.
- A `initTheme()` / theme-toggle click handler: reads `localStorage` for a
  saved preference; if none, checks `window.matchMedia('(prefers-color-scheme: dark)')`;
  applies a `data-theme="light"|"dark"` attribute on `<html>` that the CSS
  keys off; clicking the toggle updates both the attribute and
  `localStorage`.
- `main()`'s meta subtitle line gets populated from the same `run_log.json`
  fetch `checkStaleness()` already performs (refactored slightly so the
  pass-count/last-run text always renders, and the amber stale-warning
  banner is an additional element shown only when the run is old, not a
  replacement for the meta line).

## Error Handling

Unchanged from the original Task 10 design — `results.json` fetch failure
still shows "No results yet"; `run_log.json` fetch failure is still silently
swallowed (the meta line simply won't populate, table still renders from
`results.json` alone).

## Testing

Same approach as the original dashboard task (no automated tests for a
static page):
- HTML well-formed (tag-stack check).
- Extracted `<script>` content passes `node --check`.
- `python3 -m http.server` + `curl` confirms the page and `results.json`
  both serve with 200.
- Unlike the original Task 10 (which could only do the above), this time
  actually open the page in a real browser (the user's Windows browser via
  WSL2 localhost forwarding) and confirm: sorting still works, filters still
  work, pills render with correct colors on real data, the two-row header
  stays sticky on scroll, the light/dark toggle switches and persists
  across a reload.
