# Dashboard Visual Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restyle `wheel_screener_dashboard.html` with an Apple.com-inspired visual system (color-coded return pills, grouped Monthly/Weekly headers, light/dark theme toggle) without changing any data, sorting, or filtering behavior.

**Architecture:** All changes land in the single existing `wheel_screener_dashboard.html` file, in sequence: (1) CSS design system + static HTML structure, (2) render() restructured to match, (3) pill color-coding on the two Return% cells, (4) light/dark theme toggle, (5) a meta line showing pass-count/last-run-date, (6) manual verification including a real browser check.

**Tech Stack:** Vanilla HTML/CSS/JS, no build step, no framework (unchanged from the original dashboard).

## Global Constraints

- No new data, filters, or columns beyond what `results.json` already provides (spec: Non-Goals).
- No changes to `flatten()`, `flattenAndFilter()`, sort-on-click logic, or the `results.json`/`run_log.json` fetch error handling (spec: Non-Goals, Error Handling).
- Keep the full dense table — every stock, every existing column — this redesign is visual polish, not a condensed view (spec: Non-Goals).
- Pills apply ONLY to Monthly Return% and Weekly Return% — not win rate, assignment rate, or drawdown (spec: Visual System — this was the exact scope of the approved mockup).
- Pill thresholds: `>= 25` -> `pill-pos-hi`, `0 <= x < 25` -> `pill-pos-lo`, `-25 < x < 0` -> `pill-neg-lo`, `<= -25` -> `pill-neg-hi` (spec: Visual System table).
- Theme defaults to `prefers-color-scheme`, then persists the user's explicit choice in `localStorage` (spec: Theme Toggle).
- Still a single static file, still served via `python3 -m http.server`, no backend (spec: Non-Goals).

---

## File Structure

Only one file changes: `wheel_screener_dashboard.html`. Each task below is a sequential, non-overlapping edit to it — Task 1 touches the `<style>` block and the static `<body>` markup up through `</table>`; Tasks 2-5 touch only the `<script>` block (each building on the previous task's edit to the same functions). No other files are created or modified.

---

### Task 1: CSS design system + static HTML structure (header, toolbar, two-row grouped table header)

**Files:**
- Modify: `wheel_screener_dashboard.html` (the `<style>` block and everything in `<body>` up through the closing `</table>`)

**Interfaces:**
- Produces: CSS custom properties (`--bg`, `--surface`, `--border`, `--text`, `--text-muted`, `--text-faint`, `--excluded-text`, `--monthly-tint`, `--weekly-tint`, `--monthly-accent`, `--weekly-accent`, `--pill-*-bg`/`--pill-*-text` x4, `--banner-bg`, `--banner-text`) under `:root` (light defaults) and `:root[data-theme="dark"]` (dark overrides) — Task 4's theme toggle sets the `data-theme` attribute these key off.
- Produces: `#metaLine` element — Task 5 populates its text.
- Produces: `#themeToggle` element with two `<button data-theme-choice="light|dark">` children — Task 4 wires click handlers to these.
- Produces: CSS classes `.ticker`, `.sec`, `.excl-reason`, `.monthly-col`, `.weekly-col`, `.pill`, `.pill-pos-hi`, `.pill-pos-lo`, `.pill-neg-lo`, `.pill-neg-hi` — Tasks 2-3 apply these in `render()`'s generated markup.
- Consumes: nothing — this task only touches static markup/CSS, not the `<script>` block.

- [ ] **Step 1: Replace the `<style>` block and the static body markup through `</table>`**

Find this exact block in `wheel_screener_dashboard.html` (from the opening `<style>` tag through the `<tbody></tbody>\n</table>` that ends the static markup, right before `\n\n<script>`):

```html
<style>
  body { font-family: -apple-system, Segoe UI, Arial, sans-serif; margin: 24px; background: #0d1117; color: #e6edf3; }
  h1 { font-size: 20px; }
  #banner { padding: 8px 12px; border-radius: 6px; margin-bottom: 16px; display: none; }
  #banner.stale { display: block; background: #7d4e00; color: #fff; }
  .controls { display: flex; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; align-items: center; }
  .controls input, .controls select { padding: 4px 8px; background: #161b22; color: #e6edf3; border: 1px solid #30363d; }
  table { border-collapse: collapse; width: 100%; font-size: 13px; }
  th, td { border: 1px solid #30363d; padding: 6px 8px; text-align: right; }
  th:first-child, td:first-child { text-align: left; }
  th { cursor: pointer; background: #161b22; position: sticky; top: 0; user-select: none; }
  th.sorted::after { content: " \25BC"; }
  th.sorted-asc::after { content: " \25B2"; }
  tr.failed { opacity: 0.5; }
</style>
</head>
<body>
<h1>Wheel Strategy Screener</h1>
<div id="banner"></div>
<div class="controls">
  <label>Sector: <select id="sectorFilter"><option value="">All</option></select></label>
  <label>Min price: <input id="minPrice" type="number" style="width:70px"></label>
  <label>Max price: <input id="maxPrice" type="number" style="width:70px"></label>
  <label><input id="showExcluded" type="checkbox"> Show excluded</label>
  <label><input id="hasValidation" type="checkbox"> Has validation data</label>
</div>
<table id="resultsTable">
  <thead>
    <tr>
      <th data-key="ticker">Ticker</th>
      <th data-key="sector">Sector</th>
      <th data-key="price">Price</th>
      <th data-key="hv_annualized">HV%</th>
      <th data-key="monthly_return">Monthly Return%</th>
      <th data-key="monthly_win">Monthly Win%</th>
      <th data-key="monthly_assignment">Monthly Assign%</th>
      <th data-key="monthly_maxdd">Monthly MaxDD%</th>
      <th data-key="monthly_cycles">Monthly Cycles</th>
      <th data-key="weekly_return">Weekly Return%</th>
      <th data-key="weekly_win">Weekly Win%</th>
      <th data-key="weekly_assignment">Weekly Assign%</th>
      <th data-key="weekly_maxdd">Weekly MaxDD%</th>
      <th data-key="weekly_cycles">Weekly Cycles</th>
      <th data-key="validation">Est vs Actual</th>
    </tr>
  </thead>
  <tbody></tbody>
</table>
```

Replace it with:

```html
<style>
  :root {
    --bg: #f5f5f7;
    --surface: #ffffff;
    --border: #e5e5e7;
    --border-soft: #f2f2f4;
    --text: #1d1d1f;
    --text-muted: #6e6e73;
    --text-faint: #86868b;
    --excluded-text: #c7c7cc;
    --monthly-tint: #fbfdfc;
    --weekly-tint: #fbfaff;
    --monthly-accent: #0a7a37;
    --weekly-accent: #6e42c1;
    --pill-pos-hi-bg: #d8f3e0; --pill-pos-hi-text: #0a7a37;
    --pill-pos-lo-bg: #e6f7ec; --pill-pos-lo-text: #2b9457;
    --pill-neg-lo-bg: #fdece9; --pill-neg-lo-text: #c14a3f;
    --pill-neg-hi-bg: #fbdedb; --pill-neg-hi-text: #b8291f;
    --banner-bg: #fff3cd; --banner-text: #7a5b00;
  }
  :root[data-theme="dark"] {
    --bg: #0d1117;
    --surface: #161b22;
    --border: #30363d;
    --border-soft: #21262d;
    --text: #e6edf3;
    --text-muted: #9198a1;
    --text-faint: #7d8590;
    --excluded-text: #545d68;
    --monthly-tint: #12201a;
    --weekly-tint: #1a1526;
    --monthly-accent: #3fb96a;
    --weekly-accent: #b18cf0;
    --pill-pos-hi-bg: #1a3d2a; --pill-pos-hi-text: #3fb96a;
    --pill-pos-lo-bg: #142a1e; --pill-pos-lo-text: #2f8f52;
    --pill-neg-lo-bg: #2e1a17; --pill-neg-lo-text: #e0796c;
    --pill-neg-hi-bg: #3d1f1a; --pill-neg-hi-text: #e06456;
    --banner-bg: #4a3300; --banner-text: #f0c04a;
  }
  * { box-sizing: border-box; }
  body {
    font-family: -apple-system, "SF Pro Display", "Segoe UI", Helvetica, Arial, sans-serif;
    margin: 0;
    padding: 28px 32px;
    background: var(--bg);
    color: var(--text);
  }
  .top-row { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 22px; }
  .title-block h1 { font-size: 28px; font-weight: 700; letter-spacing: -0.02em; margin: 0 0 4px; color: var(--text); }
  .title-block .meta { font-size: 13px; color: var(--text-faint); }
  #banner { display: none; padding: 8px 14px; border-radius: 8px; margin-bottom: 16px; font-size: 13px; }
  #banner.stale { display: block; background: var(--banner-bg); color: var(--banner-text); }

  .theme-toggle { display: flex; align-items: center; gap: 4px; background: var(--surface); border: 1px solid var(--border); border-radius: 999px; padding: 4px; flex-shrink: 0; }
  .theme-toggle button { border: none; background: transparent; padding: 6px 14px; border-radius: 999px; font-size: 12.5px; font-weight: 600; color: var(--text-faint); cursor: pointer; font-family: inherit; }
  .theme-toggle button.active { background: var(--text); color: var(--bg); }

  .controls { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 20px; }
  .ctrl { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 7px 14px; font-size: 13px; color: var(--text); display: flex; align-items: center; gap: 6px; }
  .ctrl select, .ctrl input[type=number] { border: none; font-size: 13px; color: var(--text); background: transparent; outline: none; width: 64px; font-family: inherit; }
  .ctrl.checkbox { cursor: pointer; }
  .ctrl input[type=checkbox] { accent-color: var(--text); }

  .table-card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: auto; }
  table { border-collapse: collapse; width: 100%; font-size: 13px; }
  th, td { padding: 9px 10px; text-align: right; }
  th:first-child, td:first-child { text-align: left; }
  td { border-bottom: 1px solid var(--border-soft); color: var(--text); }
  tbody tr:last-child td { border-bottom: none; }
  tbody tr:hover td { background: var(--border-soft); }

  thead th { cursor: pointer; background: var(--surface); position: sticky; user-select: none; color: var(--text-muted); font-weight: 500; font-size: 11px; text-transform: uppercase; letter-spacing: 0.03em; }
  tr.group-row th { top: 0; border-bottom: none; padding-bottom: 4px; font-size: 10.5px; }
  tr.group-row th.grp { text-align: center; font-weight: 700; letter-spacing: 0.04em; }
  tr.group-row th.monthly-grp { color: var(--monthly-accent); }
  tr.group-row th.weekly-grp { color: var(--weekly-accent); }
  tr.subhead th { top: 27px; border-bottom: 1px solid var(--border); }

  th.sorted::after { content: " \25BC"; }
  th.sorted-asc::after { content: " \25B2"; }

  td.monthly-col { background: var(--monthly-tint); }
  td.weekly-col { background: var(--weekly-tint); }

  .ticker { font-weight: 600; }
  .sec { color: var(--text-faint); font-size: 12px; }
  tr.failed td { color: var(--excluded-text); }
  tr.failed .ticker { color: var(--excluded-text); }
  .excl-reason { font-size: 11px; font-weight: 400; }

  .pill { display: inline-block; padding: 2px 9px; border-radius: 999px; font-weight: 600; font-size: 12px; }
  .pill-pos-hi { background: var(--pill-pos-hi-bg); color: var(--pill-pos-hi-text); }
  .pill-pos-lo { background: var(--pill-pos-lo-bg); color: var(--pill-pos-lo-text); }
  .pill-neg-lo { background: var(--pill-neg-lo-bg); color: var(--pill-neg-lo-text); }
  .pill-neg-hi { background: var(--pill-neg-hi-bg); color: var(--pill-neg-hi-text); }
</style>
</head>
<body>
<div class="top-row">
  <div class="title-block">
    <h1>Wheel Strategy Screener</h1>
    <div class="meta" id="metaLine"></div>
  </div>
  <div class="theme-toggle" id="themeToggle">
    <button data-theme-choice="light">Light</button>
    <button data-theme-choice="dark">Dark</button>
  </div>
</div>
<div id="banner"></div>
<div class="controls">
  <div class="ctrl">Sector <select id="sectorFilter"><option value="">All</option></select></div>
  <div class="ctrl">Min price <input id="minPrice" type="number"></div>
  <div class="ctrl">Max price <input id="maxPrice" type="number"></div>
  <div class="ctrl checkbox"><label><input id="showExcluded" type="checkbox"> Show excluded</label></div>
  <div class="ctrl checkbox"><label><input id="hasValidation" type="checkbox"> Has validation data</label></div>
</div>
<div class="table-card">
<table id="resultsTable">
  <thead>
    <tr class="group-row">
      <th></th><th></th><th></th><th></th>
      <th class="grp monthly-grp" colspan="5">MONTHLY</th>
      <th class="grp weekly-grp" colspan="5">WEEKLY</th>
      <th></th>
    </tr>
    <tr class="subhead">
      <th data-key="ticker">Ticker</th>
      <th data-key="sector">Sector</th>
      <th data-key="price">Price</th>
      <th data-key="hv_annualized">HV%</th>
      <th data-key="monthly_return">Return%</th>
      <th data-key="monthly_win">Win%</th>
      <th data-key="monthly_assignment">Assign%</th>
      <th data-key="monthly_maxdd">MaxDD%</th>
      <th data-key="monthly_cycles">Cycles</th>
      <th data-key="weekly_return">Return%</th>
      <th data-key="weekly_win">Win%</th>
      <th data-key="weekly_assignment">Assign%</th>
      <th data-key="weekly_maxdd">MaxDD%</th>
      <th data-key="weekly_cycles">Cycles</th>
      <th data-key="validation">Est vs Actual</th>
    </tr>
  </thead>
  <tbody></tbody>
</table>
</div>
```

Note: the group-row's 4 empty leading `<th>` + `colspan="5"` MONTHLY + `colspan="5"` WEEKLY + 1 empty trailing `<th>` = 15 cells spanned, matching the subhead row's 15 real `<th data-key="...">` cells and `render()`'s (still-unmodified at this point) 15 `<td>` per row — column counts stay aligned even before Task 2 runs.

- [ ] **Step 2: Verify the file is still well-formed and serves correctly**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -c "
import re
html = open('wheel_screener_dashboard.html').read()
opens = re.findall(r'<(html|head|body|style|table|thead|tbody|tr|script)[ >]', html)
closes = re.findall(r'</(html|head|body|style|table|thead|tbody|tr|script)>', html)
from collections import Counter
o, c = Counter(opens), Counter(closes)
mismatches = {k: (o[k], c[k]) for k in set(o) | set(c) if o[k] != c[k]}
print('Tag mismatches:', mismatches if mismatches else 'none')
"
./venv/bin/python3 -m http.server 8090 &
SERVER_PID=$!
sleep 1
curl -s -o /dev/null -w "dashboard: %{http_code}\n" http://localhost:8090/wheel_screener_dashboard.html
kill $SERVER_PID
```

Expected: `Tag mismatches: none`, `dashboard: 200`.

- [ ] **Step 3: Commit**

```bash
git add wheel_screener_dashboard.html
git commit -m "feat(dashboard): Apple.com-inspired CSS design system and grouped two-row header"
```

---

### Task 2: Restructure render() to match the new markup (no color logic yet)

**Files:**
- Modify: `wheel_screener_dashboard.html` (the `render()` function inside `<script>`)

**Interfaces:**
- Consumes: `.ticker`, `.sec`, `.excl-reason`, `.monthly-col`, `.weekly-col` CSS classes from Task 1.
- Produces: `render()` now emits the new classes on generated `<td>` elements — Task 3 further edits the two Return% cells to add pill wrapping.

- [ ] **Step 1: Replace `render()`**

Find this exact function in the `<script>` block:

```javascript
function render() {
  const rows = flattenAndFilter();
  const tbody = document.querySelector("#resultsTable tbody");
  tbody.innerHTML = "";
  for (const r of rows) {
    const tr = document.createElement("tr");
    if (!r.screen_passed) tr.className = "failed";
    const tickerLabel = r.screen_passed
      ? r.ticker
      : `${r.ticker} (excluded: ${r.screen_fail_reason || "unknown"})`;
    tr.innerHTML = `
      <td class="ticker">${tickerLabel}</td>
      <td>${r.sector}</td>
      <td>${fmt(r.price)}</td>
      <td>${fmt(r.hv_annualized)}</td>
      <td>${fmt(r.monthly_return)}</td>
      <td>${fmt(r.monthly_win)}</td>
      <td>${fmt(r.monthly_assignment)}</td>
      <td>${fmt(r.monthly_maxdd)}</td>
      <td>${fmt(r.monthly_cycles)}</td>
      <td>${fmt(r.weekly_return)}</td>
      <td>${fmt(r.weekly_win)}</td>
      <td>${fmt(r.weekly_assignment)}</td>
      <td>${fmt(r.weekly_maxdd)}</td>
      <td>${fmt(r.weekly_cycles)}</td>
      <td>${fmt(r.validation)}</td>`;
    tbody.appendChild(tr);
  }
}
```

Replace it with:

```javascript
function render() {
  const rows = flattenAndFilter();
  const tbody = document.querySelector("#resultsTable tbody");
  tbody.innerHTML = "";
  for (const r of rows) {
    const tr = document.createElement("tr");
    if (!r.screen_passed) tr.className = "failed";
    const tickerLabel = r.screen_passed
      ? r.ticker
      : `${r.ticker} <span class="excl-reason">(excluded: ${r.screen_fail_reason || "unknown"})</span>`;
    tr.innerHTML = `
      <td class="ticker">${tickerLabel}</td>
      <td class="sec">${r.sector}</td>
      <td>${fmt(r.price)}</td>
      <td>${fmt(r.hv_annualized)}</td>
      <td class="monthly-col">${fmt(r.monthly_return)}</td>
      <td class="monthly-col">${fmt(r.monthly_win)}</td>
      <td class="monthly-col">${fmt(r.monthly_assignment)}</td>
      <td class="monthly-col">${fmt(r.monthly_maxdd)}</td>
      <td class="monthly-col">${fmt(r.monthly_cycles)}</td>
      <td class="weekly-col">${fmt(r.weekly_return)}</td>
      <td class="weekly-col">${fmt(r.weekly_win)}</td>
      <td class="weekly-col">${fmt(r.weekly_assignment)}</td>
      <td class="weekly-col">${fmt(r.weekly_maxdd)}</td>
      <td class="weekly-col">${fmt(r.weekly_cycles)}</td>
      <td>${fmt(r.validation)}</td>`;
    tbody.appendChild(tr);
  }
}
```

- [ ] **Step 2: Verify JS syntax is still valid**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -c "
import re
html = open('wheel_screener_dashboard.html').read()
script = re.search(r'<script>(.*)</script>', html, re.S).group(1)
open('/tmp/dashboard_script_check.js', 'w').write(script)
"
node --check /tmp/dashboard_script_check.js 2>&1 && echo "JS syntax OK" || echo "JS syntax ERROR (see above)"
```

Expected: `JS syntax OK`. If `node` isn't installed, skip this check and instead re-read the diff carefully for balanced backticks/braces.

- [ ] **Step 3: Commit**

```bash
git add wheel_screener_dashboard.html
git commit -m "feat(dashboard): restructure render() for grouped-column markup"
```

---

### Task 3: Color-coded pills for Monthly/Weekly Return%

**Files:**
- Modify: `wheel_screener_dashboard.html` (`<script>` block: add two functions, edit two lines in `render()`)

**Interfaces:**
- Consumes: `.pill`, `.pill-pos-hi`, `.pill-pos-lo`, `.pill-neg-lo`, `.pill-neg-hi` CSS classes from Task 1; `fmt()` (already defined earlier in the file).
- Produces: `pillClass(value: number|null) -> string|null` and `pillOrPlain(value: number|null) -> string` (returns an HTML string — either `fmt(value)` unchanged, or a `<span class="pill ...">...</span>`).

- [ ] **Step 1: Insert `pillClass` and `pillOrPlain` before `render()`**

Find this exact text (the end of `fmt()` immediately followed by the start of `render()`):

```javascript
function fmt(v) {
  if (v === null || v === undefined) return "—";
  return typeof v === "number" ? v.toFixed(2) : v;
}

function render() {
```

Replace it with:

```javascript
function fmt(v) {
  if (v === null || v === undefined) return "—";
  return typeof v === "number" ? v.toFixed(2) : v;
}

function pillClass(value) {
  if (value === null || value === undefined) return null;
  if (value >= 25) return "pill-pos-hi";
  if (value >= 0) return "pill-pos-lo";
  if (value > -25) return "pill-neg-lo";
  return "pill-neg-hi";
}

function pillOrPlain(value) {
  const cls = pillClass(value);
  if (!cls) return fmt(value);
  return `<span class="pill ${cls}">${fmt(value)}</span>`;
}

function render() {
```

- [ ] **Step 2: Wire `pillOrPlain` into the two Return% cells**

In the same `render()` function, find this line:

```javascript
      <td class="monthly-col">${fmt(r.monthly_return)}</td>
```

Replace with:

```javascript
      <td class="monthly-col">${pillOrPlain(r.monthly_return)}</td>
```

Then find this line:

```javascript
      <td class="weekly-col">${fmt(r.weekly_return)}</td>
```

Replace with:

```javascript
      <td class="weekly-col">${pillOrPlain(r.weekly_return)}</td>
```

- [ ] **Step 3: Verify JS syntax is still valid**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -c "
import re
html = open('wheel_screener_dashboard.html').read()
script = re.search(r'<script>(.*)</script>', html, re.S).group(1)
open('/tmp/dashboard_script_check.js', 'w').write(script)
"
node --check /tmp/dashboard_script_check.js 2>&1 && echo "JS syntax OK" || echo "JS syntax ERROR (see above)"
```

Expected: `JS syntax OK`.

- [ ] **Step 4: Sanity-check the threshold logic against real data**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -c "
import json
data = json.load(open('results.json'))
passed = [d for d in data if d.get('screen_passed')]
def cls(v):
    if v is None: return None
    if v >= 25: return 'pill-pos-hi'
    if v >= 0: return 'pill-pos-lo'
    if v > -25: return 'pill-neg-lo'
    return 'pill-neg-hi'
from collections import Counter
counts = Counter(cls(d['profiles']['monthly']['annualized_return_pct']) for d in passed)
print('Monthly return pill distribution:', dict(counts))
"
```

Expected: a plausible non-degenerate distribution across at least 2-3 of the four buckets (not everything landing in one bucket) — confirms the ±25% thresholds actually differentiate the real data rather than being effectively dead code. If one bucket dominates heavily (e.g. >90% in a single class), that's worth noting in the report, not silently ignoring — the thresholds may need adjusting, but do not change them without flagging it first (they're a plan-specified value from the spec).

- [ ] **Step 5: Commit**

```bash
git add wheel_screener_dashboard.html
git commit -m "feat(dashboard): color-coded pills for Monthly/Weekly Return%"
```

---

### Task 4: Light/dark theme toggle

**Files:**
- Modify: `wheel_screener_dashboard.html` (`<script>` block: insert new code after the existing filter-input listener block)

**Interfaces:**
- Consumes: `:root[data-theme="dark"]` CSS variables and `#themeToggle button[data-theme-choice]` elements from Task 1.
- Produces: `applyTheme(theme: "light"|"dark") -> void`, `initTheme() -> void`. Sets `localStorage["wheelScreenerTheme"]`.

- [ ] **Step 1: Insert the theme toggle code**

Find this exact text (the filter-input listener block immediately followed by `checkStaleness`):

```javascript
["sectorFilter", "minPrice", "maxPrice", "showExcluded", "hasValidation"].forEach(id => {
  document.getElementById(id).addEventListener("input", render);
});

async function checkStaleness() {
```

Replace it with:

```javascript
["sectorFilter", "minPrice", "maxPrice", "showExcluded", "hasValidation"].forEach(id => {
  document.getElementById(id).addEventListener("input", render);
});

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  document.querySelectorAll("#themeToggle button").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.themeChoice === theme);
  });
}

function initTheme() {
  const saved = localStorage.getItem("wheelScreenerTheme");
  const theme = saved || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  applyTheme(theme);
}

document.querySelectorAll("#themeToggle button").forEach(btn => {
  btn.addEventListener("click", () => {
    const theme = btn.dataset.themeChoice;
    localStorage.setItem("wheelScreenerTheme", theme);
    applyTheme(theme);
  });
});

initTheme();

async function checkStaleness() {
```

`initTheme()` runs at top-level script execution (not inside `main()`), so the theme applies immediately on page load before the `results.json` fetch even resolves — including on the "No results yet" fallback path, since that only replaces `document.body.innerHTML`, not the `<html data-theme="...">` attribute the CSS variables key off.

- [ ] **Step 2: Verify JS syntax is still valid**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -c "
import re
html = open('wheel_screener_dashboard.html').read()
script = re.search(r'<script>(.*)</script>', html, re.S).group(1)
open('/tmp/dashboard_script_check.js', 'w').write(script)
"
node --check /tmp/dashboard_script_check.js 2>&1 && echo "JS syntax OK" || echo "JS syntax ERROR (see above)"
```

Expected: `JS syntax OK`.

- [ ] **Step 3: Commit**

```bash
git add wheel_screener_dashboard.html
git commit -m "feat(dashboard): light/dark theme toggle with localStorage persistence"
```

---

### Task 5: Meta line (pass count + last screening run date)

**Files:**
- Modify: `wheel_screener_dashboard.html` (`<script>` block: replace `checkStaleness()`)

**Interfaces:**
- Consumes: `#metaLine` element from Task 1; module-level `rawResults` array (already populated by `main()` before `checkStaleness()` is called).
- Produces: `lastScreenRun(log: array) -> object|null` (filters `run_log.json` entries to `stage === "screen_and_backtest"` specifically — `run_log.json` also contains `validate_finalists` entries from Stage 3, and using the literal last entry regardless of stage would show the wrong "last run" date for the screening data this table actually reflects). `formatMetaLine(results: array, log: array) -> string`.

- [ ] **Step 1: Replace `checkStaleness()`**

Find this exact function:

```javascript
async function checkStaleness() {
  try {
    const res = await fetch("run_log.json");
    if (!res.ok) return;
    const log = await res.json();
    if (!log.length) return;
    const last = log[log.length - 1];
    const ageDays = (Date.now() - new Date(last.timestamp).getTime()) / (1000 * 60 * 60 * 24);
    const banner = document.getElementById("banner");
    if (ageDays > 10) {
      banner.textContent = `Warning: last run was ${ageDays.toFixed(1)} days ago (${last.timestamp}).`;
      banner.classList.add("stale");
    }
  } catch (e) {
    // run_log.json not present yet - nothing to warn about.
  }
}
```

Replace it with:

```javascript
function lastScreenRun(log) {
  const screenRuns = (log || []).filter(entry => entry.stage === "screen_and_backtest");
  return screenRuns.length ? screenRuns[screenRuns.length - 1] : null;
}

function formatMetaLine(results, log) {
  const passed = results.filter(r => r.screen_passed).length;
  const total = results.length;
  let text = `${passed} of ${total} S&P 500 tickers passed screening`;
  const last = lastScreenRun(log);
  if (last && last.timestamp) {
    const d = new Date(last.timestamp);
    text += ` · last run ${d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" })}`;
  }
  return text;
}

async function checkStaleness() {
  try {
    const res = await fetch("run_log.json");
    if (!res.ok) return;
    const log = await res.json();
    document.getElementById("metaLine").textContent = formatMetaLine(rawResults, log);
    const last = lastScreenRun(log);
    if (!last) return;
    const ageDays = (Date.now() - new Date(last.timestamp).getTime()) / (1000 * 60 * 60 * 24);
    const banner = document.getElementById("banner");
    if (ageDays > 10) {
      banner.textContent = `Warning: last screening run was ${ageDays.toFixed(1)} days ago (${last.timestamp}).`;
      banner.classList.add("stale");
    }
  } catch (e) {
    // run_log.json not present yet - nothing to warn about.
  }
}
```

Note: if `run_log.json` fetch fails entirely (network error, not just a 404), `#metaLine` stays empty — same silent-failure behavior as the original, unchanged per the Global Constraints.

- [ ] **Step 2: Verify JS syntax is still valid**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -c "
import re
html = open('wheel_screener_dashboard.html').read()
script = re.search(r'<script>(.*)</script>', html, re.S).group(1)
open('/tmp/dashboard_script_check.js', 'w').write(script)
"
node --check /tmp/dashboard_script_check.js 2>&1 && echo "JS syntax OK" || echo "JS syntax ERROR (see above)"
```

Expected: `JS syntax OK`.

- [ ] **Step 3: Commit**

```bash
git add wheel_screener_dashboard.html
git commit -m "feat(dashboard): meta line showing pass count and last screening run date"
```

---

### Task 6: End-to-end verification (mechanical + real browser)

**Files:** none changed — verification only.

**Interfaces:** none.

- [ ] **Step 1: Mechanical checks**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -c "
import re
html = open('wheel_screener_dashboard.html').read()
opens = re.findall(r'<(html|head|body|style|table|thead|tbody|tr|script)[ >]', html)
closes = re.findall(r'</(html|head|body|style|table|thead|tbody|tr|script)>', html)
from collections import Counter
o, c = Counter(opens), Counter(closes)
mismatches = {k: (o[k], c[k]) for k in set(o) | set(c) if o[k] != c[k]}
print('Tag mismatches:', mismatches if mismatches else 'none')
"
./venv/bin/python3 -c "
import re
html = open('wheel_screener_dashboard.html').read()
script = re.search(r'<script>(.*)</script>', html, re.S).group(1)
open('/tmp/dashboard_script_check.js', 'w').write(script)
"
node --check /tmp/dashboard_script_check.js 2>&1 && echo "JS syntax OK" || echo "JS syntax ERROR"
```

Expected: `Tag mismatches: none`, `JS syntax OK`.

- [ ] **Step 2: Serve and confirm real data loads**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -m http.server 8090 > /tmp/wheel_http_server.log 2>&1 &
disown
sleep 1
curl -s -o /dev/null -w "dashboard: %{http_code}\n" http://localhost:8090/wheel_screener_dashboard.html
curl -s -o /dev/null -w "results.json: %{http_code}\n" http://localhost:8090/results.json
curl -s -o /dev/null -w "run_log.json: %{http_code}\n" http://localhost:8090/run_log.json
```

Expected: all three return `200`.

- [ ] **Step 3: Real browser verification**

Open `http://localhost:8090/wheel_screener_dashboard.html` in an actual browser (on this WSL setup, the Windows browser reaches it directly via WSL2's automatic `localhost` forwarding — no extra networking config needed). Confirm all of the following, since this is the first task in this plan with real interactive verification rather than only mechanical checks:

- The meta line under the title shows a real pass count and a real last-run date (not blank, not "NaN" or "Invalid Date").
- Monthly Return% and Weekly Return% show colored pills; other columns (Win%, Assign%, MaxDD%, Cycles, HV%, Price) are plain text, matching the spec's pill scope.
- The MONTHLY/WEEKLY grouped header row is visible above the column sub-headers, with distinct accent colors, and both header rows stay pinned while scrolling the table vertically.
- Clicking a column header still sorts (ascending/descending toggle on repeat clicks) exactly as before.
- The Sector/Min price/Max price/Show excluded/Has validation data controls still filter correctly.
- An excluded row (e.g. search for one with "Show excluded" checked) shows its exclusion reason inline and reads as visually de-emphasized.
- Clicking the Light/Dark toggle switches the whole page's palette (background, text, pills, grouped-header tint) and the active button highlights correctly.
- Reloading the page after toggling to Dark keeps Dark active (localStorage persistence) rather than reverting to Light.
- If the sticky-header offset (`top: 27px` on `tr.subhead th`, set in Task 1) looks visually off — a gap or overlap between the two sticky header rows when scrolled — adjust that one pixel value to match the actual rendered height of `tr.group-row` in this browser/font environment, and re-verify. This is the one value in the plan that's a reasonable starting estimate rather than a value already confirmed against a live render.

- [ ] **Step 4: Stop the server**

```bash
kill %1 2>/dev/null || true
```

(Or find and kill the `http.server` process another way if the job-control shorthand doesn't match the shell session it was started in.)

## Self-Review Notes

- **Spec coverage:** Visual System (pills: Task 3; grouped header + tints: Task 1; light/dark palettes: Task 1; theme toggle: Task 4; toolbar restyle: Task 1) — covered. Structural Changes (two-row sticky thead: Task 1; column tinting: Task 1/2; excluded-row restyle: Task 1/2) — covered. Data Flow/JS Changes (`pillClass`/`pillOrPlain`: Task 3; `initTheme`/`applyTheme`: Task 4; meta line via `checkStaleness` refactor: Task 5) — covered. Testing (mechanical checks every task; real browser check: Task 6) — covered.
- **Placeholder scan:** every step has complete, exact code (no TBD/TODO); the one intentionally-approximate value (sticky header offset `27px`) is explicitly flagged as such in Task 6, not silently presented as exact.
- **Type/interface consistency:** `pillClass`/`pillOrPlain` signatures match between their Task 3 definition and Task 3's own call sites (no other task calls them). `lastScreenRun`/`formatMetaLine` are both defined and consumed within Task 5 only. CSS classes produced in Task 1 (`.monthly-col`, `.weekly-col`, `.ticker`, `.sec`, `.excl-reason`, `.pill*`, `#metaLine`, `#themeToggle button[data-theme-choice]`) are each consumed by name-exact match in Tasks 2-5 — verified no naming drift (e.g. `monthly-col` used consistently, never `monthlyCol` or `col-monthly`).
