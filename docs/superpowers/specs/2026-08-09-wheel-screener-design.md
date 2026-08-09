# Wheel Strategy Screener & Backtester — Design

**Date:** 2026-08-09
**Status:** Approved, pending spec review sign-off

## Purpose

Find and rank S&P 500 stocks best suited to the wheel strategy (cash-secured put →
assignment → covered call → repeat), using a combination of historical price-behavior
screening and a full historical simulation of wheel cycles. This is new work — no
existing tool in this workspace does screening or backtesting today:

- `Dashboard_for_wheel_strategy/` is a trade *journal* — it tracks real trades the
  user has already placed. It has no screening or backtesting logic.
- `Stock finder/Stock Finder/Wheel_Strategy_Research_Report_June2026.html` is a
  one-off, manually-generated report with LLM-estimated (not backtested) fundamentals.
  It established useful criteria (P/E, div yield, D/E, premium %, risk rating) but
  is not a repeatable tool.

## Non-Goals

- Not a live trading system — no order placement, no broker integration.
- Not a real-time options quoting tool — premiums are estimated/historical, not live.
- Does not replace `Dashboard_for_wheel_strategy` — that remains the trade journal;
  this is a separate, read-only research tool.

## Scope Parameters (user-specified)

| Parameter | Value |
|---|---|
| Stock universe | S&P 500 |
| Capital envelope | $1,000–$25,000 per position (1 CSP contract = 100 shares) |
| Backtest lookback | 3 years of daily price history |
| Profile A ("monthly") | 30 DTE, 0.20–0.30 delta |
| Profile B ("weekly") | 7 DTE, 0.30–0.50 delta |
| Backtest simulates | Full wheel state machine (CSP → assignment → CC → repeat), not just rolling premium yield |
| Default ranking | None fixed — dashboard columns are all user-sortable |
| Refresh cadence | Both manual (on-demand script run) and scheduled (cron/Task Scheduler) supported |

## Architecture

Three-stage pipeline writes results to a single JSON file; a static HTML dashboard
reads it. No backend server, no database — matches the vanilla HTML/JS pattern
already used by `Dashboard_for_wheel_strategy/wheel_dashboard.html`.

```
Stage 1: SCREEN          Stage 2: BACKTEST              Stage 3: VALIDATE
S&P 500 tickers    →     Survivors only            →    Top ~20-25 finalists
(yfinance prices)        (yfinance + Black-Scholes      (Alpha Vantage real
Filter: price range,     premium estimates)             historical options,
liquidity, volatility,   Simulate wheel cycles for       rate-limited 25/day —
crash history             2 profiles x 3 years           spend budget only here)
        |                        |                              |
                    results.json (one file, all stages' output)
                                  |
                    wheel_screener_dashboard.html
                    (sortable/filterable table, reads results.json)
```

Two runnable, non-interactive, idempotent Python scripts:

- `screen_and_backtest.py` — runs Stages 1+2 across the full S&P 500 universe.
  Free data sources only (yfinance), no rate limits, safe to run as often as
  desired (manually or via scheduler).
- `validate_finalists.py` — runs Stage 3 against whichever tickers currently
  have the best backtest results in `results.json`. Uses Alpha Vantage's free
  `HISTORICAL_OPTIONS` endpoint, rate-limited to 25 requests/day, so intended
  to run less often (e.g. weekly) than the main screen.

## Components

### Stage 1 — Screen (`screen_and_backtest.py`, phase 1)

For each S&P 500 ticker, pull ~3 years of daily OHLCV from yfinance and compute:

- **Price range filter**: current price between $10–$250 (so 100 shares cost
  $1,000–$25,000, matching the stated capital envelope).
- **Liquidity filter**: average daily dollar volume above a floor (e.g. $10M/day)
  — thin stocks produce unreliable premium estimates.
- **Volatility band**: annualized historical volatility (HV) between roughly
  20%–60%. Below that, premiums are too thin to matter; above it, assignment/crash
  risk dominates.
- **Crash filter**: exclude stocks with a peak-to-trough drawdown beyond a
  threshold (e.g. -50%) in the lookback window — a cheap proxy against single-stock
  disasters.

Stocks that fail Stage 1 remain in `results.json` with `screen_passed: false` (so
the dashboard can show why something was excluded, not just omit it). Survivors
move to Stage 2.

### Stage 2 — Backtest (`screen_and_backtest.py`, phase 2)

For each survivor, for each of the 2 profiles (monthly and weekly, see Scope
Parameters), run a full state-machine simulation across the 3-year window:

1. Estimate the strike at the target delta using Black-Scholes, with trailing
   20-day historical volatility as the volatility input.
2. Sell a CSP at that strike/DTE. Walk forward:
   - If price stays above strike at expiry: pocket the premium, roll into a new CSP.
   - If assigned: switch to holding 100 shares, sell covered calls the same way
     (target delta/DTE per profile) until called away, then resume selling CSPs.
3. Record per stock/profile: annualized return on collateral, win rate, assignment
   rate, max drawdown, number of cycles completed.

Premiums are estimated via Black-Scholes rather than sourced from real historical
chains — free and unlimited, consistent methodology across all 500 stocks, good
for *relative* ranking. It will not match real historical market prices exactly
(real premiums typically run richer than Black-Scholes due to volatility skew).
Stage 3 exists specifically to quantify that gap for the top candidates.

### Stage 3 — Validate (`validate_finalists.py`)

Takes the top ~20–25 stocks currently in `results.json` and, for each, pulls real
historical option chain data from Alpha Vantage for a handful of sample dates.
Adds an `actual_vs_estimated_premium` comparison so the user can see how far the
Black-Scholes estimate was from reality for that name. Given the 25 requests/day
free-tier limit, this only covers a curated subset, not the full universe.

### Dashboard (`wheel_screener_dashboard.html`)

Static HTML/JS, vanilla (no build step, no framework), following the same pattern
as the existing `wheel_dashboard.html`. Loads `results.json` via `fetch`, served
over `localhost` (not opened as `file://`, consistent with the existing project's
documented reasons for using a local server). One row per stock, columns for both
profiles' metrics displayed side-by-side, every column sortable client-side, plus
filters (sector, price range, screen-passed/failed, has-validation-data). No
backend — purely a read-only viewer over the JSON file.

## Data Flow

`results.json` — one array of per-ticker objects, written fresh by
`screen_and_backtest.py` on each run:

```json
{
  "ticker": "KO",
  "sector": "Consumer Staples",
  "price": 70.00,
  "avg_dollar_volume": 450000000,
  "hv_annualized": 0.18,
  "screen_passed": true,
  "profiles": {
    "monthly": { "dte": 30, "delta_range": [0.20, 0.30], "annualized_return_pct": 14.2,
                 "win_rate_pct": 91, "assignment_rate_pct": 22, "max_drawdown_pct": -8.1,
                 "cycles_completed": 34 },
    "weekly":  { "dte": 7, "delta_range": [0.30, 0.50], "annualized_return_pct": 19.5,
                 "win_rate_pct": 84, "assignment_rate_pct": 38, "max_drawdown_pct": -11.4,
                 "cycles_completed": 148 }
  },
  "validation": null,
  "last_updated": "2026-08-09T04:00:00Z"
}
```

- `screen_and_backtest.py` writes the full file fresh each run (all 500 tickers,
  pass or fail).
- `validate_finalists.py` reads the existing file and only *adds* the `validation`
  field for currently top-ranked tickers; it never touches `screen_passed` or
  `profiles`. Safe to run in either order relative to the main script.
- A `run_log.json` records each run's timestamp, ticker counts, and any tickers
  that errored out, so scheduled-run failures aren't silent.

## Error Handling

- **yfinance failures** (delisted ticker, no data): log and skip that ticker with
  `screen_passed: false, error: "..."` rather than crashing the whole run.
- **Alpha Vantage rate limit hit**: `validate_finalists.py` stops after the daily
  budget is used, writes whatever it completed, and logs the remainder for next run.
- **Black-Scholes edge cases** (near-zero volatility, same-day expiry): skip that
  cycle in the simulation rather than producing NaN/infinite results.
- **Dashboard load failure** (`results.json` missing/malformed): show a clear
  on-page message instead of a blank page.
- **Silent scheduled-run failures**: `run_log.json` retains the last N run
  statuses; the dashboard shows a banner flagging `last_updated` age if it's
  unexpectedly old (e.g. >10 days).

## Testing

Personal analysis tool — testing focuses on catching logic errors in the
simulation, not exhaustive coverage:

- Unit tests for the Black-Scholes premium estimator against known
  inputs/outputs from a reference calculator.
- Unit tests for the wheel state machine using hand-constructed price paths
  (always up / dips below strike then recovers / crashes and stays down) with
  known expected outcomes (assigned or not, correct P&L).
- Smoke test on a small ticker subset (~5 known stocks) end-to-end before
  trusting a full 500-ticker run.
- No automated tests for the dashboard beyond manual browser verification — it's
  a thin read-only viewer.

## Open Items For Implementation Planning

- Exact library choices (e.g. `scipy` or a hand-rolled Black-Scholes; `pandas`
  for data handling) — left to the implementation plan.
- Scheduling mechanism (cron on WSL vs Windows Task Scheduler): **both manual and
  automatic scheduled runs are in scope for this project** — the implementation
  plan must include actually configuring a working scheduled task (not just
  confirming the scripts are schedule-safe), in addition to documenting the
  manual command. Which OS-level mechanism to use is left to the plan, since it
  depends on where the user runs this from (Windows Task Scheduler vs WSL cron).
