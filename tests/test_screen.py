import pytest

from screen import screen_stock, annualized_hv, avg_dollar_volume, max_drawdown


def _flat_series(price, n, vol=20_000_000):
    return [price] * n, [vol] * n


def test_insufficient_history_fails_before_other_checks():
    closes, volumes = _flat_series(50.0, 10)
    passed, reason, metrics = screen_stock("X", closes, volumes)
    assert not passed
    assert reason == "insufficient_history"
    assert metrics == {}


def test_price_too_high_fails():
    closes, volumes = _flat_series(500.0, 300)
    passed, reason, _ = screen_stock("X", closes, volumes)
    assert not passed
    assert reason == "price_out_of_range"


def test_price_too_low_fails():
    closes, volumes = _flat_series(5.0, 300)
    passed, reason, _ = screen_stock("X", closes, volumes)
    assert not passed
    assert reason == "price_out_of_range"


def test_insufficient_liquidity_fails():
    closes, volumes = _flat_series(50.0, 300, vol=1000)
    passed, reason, _ = screen_stock("X", closes, volumes)
    assert not passed
    assert reason == "insufficient_liquidity"


def test_excessive_drawdown_fails():
    import math
    # Gradual decline with enough day-to-day oscillation to keep annualized HV
    # inside the 0.20-0.60 band (so the volatility check doesn't fire first),
    # while still producing a >50% peak-to-trough drawdown. Deterministic
    # (sin-based) noise, not random, so the test is reproducible.
    noise = [math.sin(i * 1.7) for i in range(150)]
    closes = [100.0] * 30
    for i in range(150):
        step = -0.012 + 0.025 * noise[i]
        closes.append(closes[-1] * (1 + step))
    closes += [closes[-1]] * (300 - len(closes))
    volumes = [20_000_000] * len(closes)
    passed, reason, _ = screen_stock("X", closes, volumes)
    assert not passed
    assert reason == "excessive_drawdown"


def test_low_volatility_fails_volatility_band():
    closes, volumes = _flat_series(50.0, 300)  # zero variance -> HV ~ 0
    passed, reason, _ = screen_stock("X", closes, volumes)
    assert not passed
    assert reason == "volatility_out_of_band"


def test_reasonable_stock_passes():
    import math
    # Gentle oscillating walk with moderate daily moves, price in range, ample
    # volume. Amplitude 0.028 keeps annualized HV around ~0.32, inside the
    # 0.20-0.60 band (0.015 was tried and undershoots to ~0.17 - too low).
    closes = [100.0]
    for i in range(300):
        closes.append(closes[-1] * (1 + 0.028 * math.sin(i / 3.0) + 0.002))
    volumes = [20_000_000] * len(closes)
    passed, reason, metrics = screen_stock("X", closes, volumes)
    assert passed
    assert reason is None
    assert 10.0 <= metrics["price"] <= 250.0


def test_annualized_hv_zero_for_flat_series():
    closes, _ = _flat_series(50.0, 300)
    assert annualized_hv(closes) == 0.0


def test_avg_dollar_volume_computes_price_times_volume():
    closes = [10.0] * 20
    volumes = [1000.0] * 20
    assert avg_dollar_volume(closes, volumes) == pytest.approx(10_000.0)


def test_max_drawdown_on_known_series():
    closes = [100.0, 120.0, 60.0, 90.0]
    # peak 120 -> trough 60 => -50%
    assert max_drawdown(closes) == pytest.approx(-0.5)
