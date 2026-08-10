"""Alpha Vantage HISTORICAL_OPTIONS client with a persisted daily request budget.

The free tier caps requests at 25/day. This client tracks usage in a small
JSON file keyed by calendar date so the budget survives across separate
process runs (each validate_finalists.py invocation reads the same file).
"""
import json
from datetime import date
from pathlib import Path

import requests

API_BASE = "https://www.alphavantage.co/query"
DAILY_LIMIT = 25


class RateLimitExceeded(Exception):
    """Raised when the day's Alpha Vantage request budget is already spent."""


class AlphaVantageClient:
    def __init__(self, api_key, usage_log_path, daily_limit=DAILY_LIMIT):
        self.api_key = api_key
        self.usage_log_path = Path(usage_log_path)
        self.daily_limit = daily_limit

    def _today_usage(self):
        if not self.usage_log_path.exists():
            return 0
        log = json.loads(self.usage_log_path.read_text())
        return log.get(str(date.today()), 0)

    def _record_usage(self):
        log = {}
        if self.usage_log_path.exists():
            log = json.loads(self.usage_log_path.read_text())
        key = str(date.today())
        log[key] = log.get(key, 0) + 1
        self.usage_log_path.write_text(json.dumps(log))

    def remaining_requests_today(self):
        return max(0, self.daily_limit - self._today_usage())

    def fetch_historical_options(self, symbol, trade_date):
        if self.remaining_requests_today() <= 0:
            raise RateLimitExceeded(f"Daily Alpha Vantage limit ({self.daily_limit}) reached")
        params = {
            "function": "HISTORICAL_OPTIONS",
            "symbol": symbol,
            "date": trade_date.isoformat(),
            "apikey": self.api_key,
        }
        response = requests.get(API_BASE, params=params, timeout=30)
        try:
            response.raise_for_status()
        except requests.HTTPError:
            raise RuntimeError(f"Alpha Vantage HTTP {response.status_code} for {symbol}") from None
        self._record_usage()
        return response.json()
