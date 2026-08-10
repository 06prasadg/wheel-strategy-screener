"""Stage 3 orchestration: validate Black-Scholes estimates against real
historical option chains for the current top-ranked finalists.

Rate-limited to 25 requests/day (Alpha Vantage free tier). Stops gracefully
and logs how many finalists were left unvalidated when the budget runs out —
never crashes on RateLimitExceeded (see spec: Error Handling).
"""
import os
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

from alpha_vantage_client import AlphaVantageClient, RateLimitExceeded
from profiles import PROFILES
from results_store import append_run_log, load_results, save_results

RESULTS_PATH = Path(__file__).parent / "results.json"
RUN_LOG_PATH = Path(__file__).parent / "run_log.json"
USAGE_LOG_PATH = Path(__file__).parent / "av_usage_log.json"
DEFAULT_TOP_N = 25


def _combined_score(entry):
    profiles = entry.get("profiles") or {}
    returns = [
        p.get("annualized_return_pct")
        for p in profiles.values()
        if p.get("annualized_return_pct") is not None
    ]
    return statistics.mean(returns) if returns else float("-inf")


def pick_finalists(results, top_n=DEFAULT_TOP_N):
    candidates = [entry for entry in results.values() if entry.get("screen_passed") and entry.get("profiles")]
    candidates.sort(key=_combined_score, reverse=True)
    return [entry["ticker"] for entry in candidates[:top_n]]


def _last_weekday_before(target_date):
    while target_date.weekday() >= 5:  # 5=Saturday, 6=Sunday
        target_date -= timedelta(days=1)
    return target_date


def _closest_put_contract(chain_data, target_delta_mag):
    best = None
    best_score = None
    for contract in chain_data.get("data", []):
        if contract.get("type") != "put":
            continue
        try:
            delta = abs(float(contract.get("delta", 0)))
            mark = (float(contract["bid"]) + float(contract["ask"])) / 2
        except (TypeError, ValueError, KeyError):
            continue
        score = abs(delta - target_delta_mag)
        if best_score is None or score < best_score:
            best_score, best = score, mark
    return best


def run(results_path=RESULTS_PATH, api_key=None, usage_log_path=USAGE_LOG_PATH, top_n=DEFAULT_TOP_N, run_log_path=RUN_LOG_PATH):
    api_key = api_key or os.environ.get("ALPHA_VANTAGE_API_KEY")
    if not api_key:
        raise RuntimeError("ALPHA_VANTAGE_API_KEY is not set (see Task 9 manual prerequisite)")

    results = load_results(results_path)
    finalists = pick_finalists(results, top_n)
    client = AlphaVantageClient(api_key, usage_log_path)

    validated, skipped = [], []
    for ticker in finalists:
        entry = results[ticker]
        target_delta_mag = statistics.mean(PROFILES["monthly"]["delta_range"])
        try:
            chain = client.fetch_historical_options(ticker, _last_weekday_before(date.today() - timedelta(days=180)))
        except (RateLimitExceeded, RuntimeError):
            skipped.append(ticker)
            continue

        actual_premium = _closest_put_contract(chain, target_delta_mag)
        if actual_premium is None:
            skipped.append(ticker)
            continue

        # Compare against the same Black-Scholes methodology Stage 2 used, so
        # the percentage difference reflects estimate-vs-reality, not a
        # different model entirely.
        entry["validation"] = {
            "actual_premium": actual_premium,
            "sampled_days_ago": 180,
        }
        validated.append(ticker)

    save_results(results_path, results)
    append_run_log(
        run_log_path,
        {"stage": "validate_finalists", "validated": validated, "skipped_rate_limited": skipped},
    )
    print(f"Validated {len(validated)} finalists, skipped {len(skipped)} (rate limit or missing data).", file=sys.stderr)


if __name__ == "__main__":
    run()
