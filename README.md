# Wheel Strategy Screener & Backtester

Ranks S&P 500 stocks for the wheel strategy (CSP -> assignment -> covered call
-> repeat) using a price-behavior screen plus a full historical wheel-cycle
backtest. See `docs/superpowers/specs/2026-08-09-wheel-screener-design.md` for
the full design.

## One-time setup

    python3 -m venv venv
    ./venv/bin/pip install -r requirements.txt
    export ALPHA_VANTAGE_API_KEY="your-key-here"   # free key from alphavantage.co, add to ~/.bashrc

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

Note: registering the scheduled tasks is a manual one-time setup step,
completed after this code is merged into the main branch (the `.bat` wrappers
reference the final project path, which only exists there). Run the two
`schtasks /create` commands from Task 11 of the implementation plan
(`docs/superpowers/plans/2026-08-09-wheel-screener-implementation.md`) at that
point.

## Refreshing the ticker universe

The S&P 500 constituent list (`data/sp500_constituents.csv`) is a point-in-time
snapshot. Re-fetch periodically (e.g. quarterly):

    curl -s -m 20 "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv" -o data/sp500_constituents.csv
