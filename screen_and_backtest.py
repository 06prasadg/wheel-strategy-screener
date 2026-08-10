"""Stage 1+2 orchestration: screen the full ticker universe, backtest survivors.

Non-interactive and idempotent — safe to run manually or from a scheduled task.
Never raises on a single bad ticker; failures are recorded per-ticker so a
network hiccup on one name doesn't abort the whole run (see spec: Error Handling).
"""
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from data_fetch import fetch_price_history
from profiles import PROFILES
from results_store import append_run_log, save_results
from screen import screen_stock
from wheel_simulator import simulate_wheel

RESULTS_PATH = Path(__file__).parent / "results.json"
RUN_LOG_PATH = Path(__file__).parent / "run_log.json"
TICKERS_CSV = Path(__file__).parent / "data" / "sp500_constituents.csv"


def load_tickers(csv_path=TICKERS_CSV):
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        return [(row["Symbol"], row["GICS Sector"]) for row in reader]


def run(tickers_with_sector, results_path=RESULTS_PATH, run_log_path=RUN_LOG_PATH):
    results = {}
    errors = []

    for ticker, sector in tickers_with_sector:
        history = fetch_price_history(ticker)
        if history is None:
            results[ticker] = {
                "ticker": ticker,
                "sector": sector,
                "screen_passed": False,
                "error": "fetch_failed",
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }
            errors.append(ticker)
            continue

        passed, reason, metrics = screen_stock(ticker, history.closes, history.volumes)
        entry = {
            "ticker": ticker,
            "sector": sector,
            "screen_passed": passed,
            **metrics,
            "last_updated": datetime.now(timezone.utc).isoformat(),
        }
        if not passed:
            entry["screen_fail_reason"] = reason
            results[ticker] = entry
            continue

        years_elapsed = (history.dates[-1] - history.dates[0]).days / 365.25
        profile_results = {}
        for profile_name, profile_cfg in PROFILES.items():
            sim = simulate_wheel(history.dates, history.closes, profile_cfg["dte"], profile_cfg["delta_range"])
            avg_collateral = None
            if sim.put_legs:
                avg_collateral = sum(leg.strike for leg in sim.put_legs) / len(sim.put_legs) * 100
            profile_results[profile_name] = {
                "dte": profile_cfg["dte"],
                "delta_range": list(profile_cfg["delta_range"]),
                "annualized_return_pct": sim.annualized_return_pct(years_elapsed, avg_collateral),
                "win_rate_pct": sim.win_rate_pct,
                "assignment_rate_pct": sim.assignment_rate_pct,
                "max_drawdown_pct": sim.max_drawdown_pct(avg_collateral),
                "cycles_completed": sim.cycles_completed,
            }

        entry["profiles"] = profile_results
        entry["validation"] = None
        results[ticker] = entry

    save_results(results_path, results)
    append_run_log(
        run_log_path,
        {"stage": "screen_and_backtest", "tickers_processed": len(tickers_with_sector), "errors": errors},
    )
    return results


if __name__ == "__main__":
    tickers_with_sector = load_tickers()
    print(f"Screening and backtesting {len(tickers_with_sector)} tickers...", file=sys.stderr)
    results = run(tickers_with_sector)
    passed_count = sum(1 for r in results.values() if r.get("screen_passed"))
    print(f"Done. {passed_count}/{len(results)} passed the Stage 1 screen.", file=sys.stderr)
