# Wheel Strategy Screener & Backtester

A free, local screener and backtester that ranks S&P 500 stocks for the
options wheel strategy (cash-secured put -> assignment -> covered call ->
repeat). Combines a price-behavior screen with a full historical wheel-cycle
simulation (Black-Scholes-estimated premiums) and a lightweight HTML dashboard
to browse the results. See
`docs/superpowers/specs/2026-08-09-wheel-screener-design.md` for the full
design.

## One-time setup

    python3 -m venv venv
    ./venv/bin/pip install -r requirements.txt
    export ALPHA_VANTAGE_API_KEY="your-key-here"   # free key from alphavantage.co, add to ~/.profile

Note: add the export line to `~/.profile`, not `~/.bashrc`. `run_validate.bat`
invokes `wsl.exe -e bash -lc "..."`, a non-interactive login shell — the
standard Ubuntu `~/.bashrc` has an interactive-shell guard at the top that
returns early in that mode, so it is never sourced there and the scheduled
Stage 3 task would fail every week with "ALPHA_VANTAGE_API_KEY is not set".
`~/.profile` is sourced by login shells regardless of interactivity.

## Manual run

    ./venv/bin/python3 screen_and_backtest.py   # Stage 1+2, free, unlimited, ~few minutes
    ./venv/bin/python3 validate_finalists.py    # Stage 3, rate-limited to 25 Alpha Vantage requests/day

## View results

    ./venv/bin/python3 -m http.server 8090

Open http://localhost:8090/wheel_screener_dashboard.html

## Automatic (scheduled) runs

Both scripts are also registered as Windows Scheduled Tasks
(`WheelScreener_ScreenAndBacktest`, `WheelScreener_ValidateFinalists`), running
weekly on Sundays. Manage them with `schtasks /query`, `/run`, `/delete` — see
Task 11 of the implementation plan for the exact registration commands and
their `.bat` wrappers (`run_weekly.bat`, `run_validate.bat`).

If you're setting this up fresh (e.g. after cloning this repo), register the
scheduled tasks with the two `schtasks /create` commands from Task 11 of the
implementation plan (`docs/superpowers/plans/2026-08-09-wheel-screener-implementation.md`),
substituting your own local path for the `.bat` wrappers' `C:\...` path.

## Methodology note: covered-call strikes and cost basis

Covered calls are sold at a target delta off the *current* price at the time
of sale, not relative to the cost basis from the put assignment that produced
the shares (this matches the design spec's Stage 2 description literally, and
is a deliberate simplification rather than a bug). This means that after a
crash followed by only a partial recovery, the backtest can sell — and have
exercised — a covered call struck below the original assignment price,
realizing a capital loss on those shares even though the strategy overall
collected premium. Keep this in mind when interpreting `capital_gain` and
`annualized_return_pct` for any stock that got assigned during a drawdown.

## Refreshing the ticker universe

The S&P 500 constituent list (`data/sp500_constituents.csv`) is a point-in-time
snapshot. Re-fetch periodically (e.g. quarterly):

    curl -s -m 20 "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv" -o data/sp500_constituents.csv
