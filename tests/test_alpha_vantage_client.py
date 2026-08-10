from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from alpha_vantage_client import AlphaVantageClient, RateLimitExceeded


def test_remaining_requests_today_starts_at_daily_limit(tmp_path):
    client = AlphaVantageClient("fake-key", tmp_path / "usage.json", daily_limit=25)
    assert client.remaining_requests_today() == 25


@patch("alpha_vantage_client.requests.get")
def test_fetch_historical_options_records_usage(mock_get, tmp_path):
    mock_response = MagicMock()
    mock_response.json.return_value = {"data": []}
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    client = AlphaVantageClient("fake-key", tmp_path / "usage.json", daily_limit=25)
    result = client.fetch_historical_options("KO", date(2025, 6, 1))

    assert result == {"data": []}
    assert client.remaining_requests_today() == 24
    mock_get.assert_called_once()


@patch("alpha_vantage_client.requests.get")
def test_fetch_raises_when_daily_limit_reached(mock_get, tmp_path):
    usage_path = tmp_path / "usage.json"
    client = AlphaVantageClient("fake-key", usage_path, daily_limit=1)
    mock_response = MagicMock()
    mock_response.json.return_value = {"data": []}
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    client.fetch_historical_options("KO", date(2025, 6, 1))  # uses the only slot
    mock_get.reset_mock()

    with pytest.raises(RateLimitExceeded):
        client.fetch_historical_options("SOFI", date(2025, 6, 1))
    mock_get.assert_not_called()
