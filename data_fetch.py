"""yfinance-backed historical price fetching for a single ticker."""
from dataclasses import dataclass, field

import yfinance as yf


@dataclass
class PriceHistory:
    ticker: str
    dates: list = field(default_factory=list)
    closes: list = field(default_factory=list)
    volumes: list = field(default_factory=list)


def fetch_price_history(ticker, lookback_years=3):
    """Fetch daily OHLCV history. Returns None on any failure — callers must
    treat None as "skip this ticker", per the spec's error-handling rule that
    one bad ticker must not crash the whole screening run.
    """
    try:
        data = yf.Ticker(ticker).history(period=f"{lookback_years}y")
    except Exception:
        return None
    if data is None or data.empty:
        return None
    return PriceHistory(
        ticker=ticker,
        dates=[ts.date() for ts in data.index],
        closes=data["Close"].tolist(),
        volumes=data["Volume"].tolist(),
    )
