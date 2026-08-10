"""Real-network end-to-end sanity check against 5 known, liquid tickers.

Not part of the pytest suite (it hits the real yfinance API) — run manually
before trusting a full 500-ticker run, per the spec's testing section.
"""
import json
import tempfile
from pathlib import Path

from screen_and_backtest import run

SMOKE_TICKERS = [
    ("AAPL", "Information Technology"),
    ("KO", "Consumer Staples"),
    ("JPM", "Financials"),
    ("XOM", "Energy"),
    ("PFE", "Health Care"),
]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        results_path = Path(tmp) / "results.json"
        run_log_path = Path(tmp) / "run_log.json"
        results = run(SMOKE_TICKERS, results_path, run_log_path)

        assert results_path.exists(), "results.json was not written"
        raw = json.loads(results_path.read_text())
        assert len(raw) == 5, f"expected 5 results, got {len(raw)}"

        for entry in raw:
            assert "ticker" in entry
            assert "screen_passed" in entry
            if entry["screen_passed"]:
                assert "profiles" in entry
                assert "monthly" in entry["profiles"]
                assert "weekly" in entry["profiles"]
                print(f"{entry['ticker']}: monthly={entry['profiles']['monthly']['annualized_return_pct']}, "
                      f"weekly={entry['profiles']['weekly']['annualized_return_pct']}")
            else:
                print(f"{entry['ticker']}: did not pass screen ({entry.get('screen_fail_reason') or entry.get('error')})")

        print("Smoke test passed.")


if __name__ == "__main__":
    main()
