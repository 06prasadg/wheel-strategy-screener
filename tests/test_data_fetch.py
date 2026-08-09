from datetime import datetime
from unittest.mock import MagicMock, patch

import pandas as pd

from data_fetch import fetch_price_history, PriceHistory


def _fake_history_df():
    idx = pd.DatetimeIndex([datetime(2026, 1, 1), datetime(2026, 1, 2), datetime(2026, 1, 3)])
    return pd.DataFrame(
        {"Close": [100.0, 101.0, 99.5], "Volume": [1_000_000, 1_200_000, 900_000]},
        index=idx,
    )


@patch("data_fetch.yf.Ticker")
def test_fetch_price_history_returns_populated_object(mock_ticker_cls):
    mock_ticker = MagicMock()
    mock_ticker.history.return_value = _fake_history_df()
    mock_ticker_cls.return_value = mock_ticker

    result = fetch_price_history("KO", lookback_years=3)

    assert isinstance(result, PriceHistory)
    assert result.ticker == "KO"
    assert result.closes == [100.0, 101.0, 99.5]
    assert result.volumes == [1_000_000, 1_200_000, 900_000]
    assert len(result.dates) == 3
    mock_ticker.history.assert_called_once_with(period="3y")


@patch("data_fetch.yf.Ticker")
def test_fetch_price_history_returns_none_on_empty_data(mock_ticker_cls):
    mock_ticker = MagicMock()
    mock_ticker.history.return_value = pd.DataFrame()
    mock_ticker_cls.return_value = mock_ticker

    assert fetch_price_history("BADTICKER") is None


@patch("data_fetch.yf.Ticker")
def test_fetch_price_history_returns_none_on_exception(mock_ticker_cls):
    mock_ticker = MagicMock()
    mock_ticker.history.side_effect = RuntimeError("network error")
    mock_ticker_cls.return_value = mock_ticker

    assert fetch_price_history("KO") is None
