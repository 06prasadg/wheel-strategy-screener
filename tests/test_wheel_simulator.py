import math
from datetime import date, timedelta

from wheel_simulator import simulate_wheel


def _dates(n, start=date(2023, 1, 1)):
    return [start + timedelta(days=i) for i in range(n)]


def test_always_up_market_never_gets_assigned():
    n = 400
    dates = _dates(n)
    closes = [100.0 * (1.001 ** i) for i in range(n)]  # steady, gentle uptrend

    result = simulate_wheel(dates, closes, dte_days=30, delta_range=(0.20, 0.30))

    assert result.cycles_completed > 0
    assert all(leg.kind == "put" for leg in result.legs)
    assert result.win_rate_pct == 100.0
    assert result.assignment_rate_pct == 0.0


def test_crash_then_recovery_gets_assigned_then_called_away():
    n = 400
    dates = _dates(n)
    # Mild deterministic (sin-based) noise during warmup so the trailing-HV
    # window is never exactly zero (a truly flat series never sells anything -
    # simulate_wheel skips days where volatility can't be computed), then a
    # sharp ~35% crash, then a strong sustained rally. Verified numerically
    # against the actual simulate_wheel() implementation, not hand-derived.
    warmup_noise = [math.sin(i * 1.3) for i in range(30)]
    closes = [100.0]
    for i in range(25):
        closes.append(closes[-1] * (1 + 0.006 * warmup_noise[i]))
    for i in range(8):
        closes.append(closes[-1] * (0.65 ** (1 / 8)))  # ~35% drop over 8 days
    for i in range(35):
        closes.append(closes[-1] * 1.025)  # strong recovery rally
    closes += [closes[-1]] * (n - len(closes))

    result = simulate_wheel(dates, closes, dte_days=30, delta_range=(0.20, 0.30))

    put_legs = [leg for leg in result.legs if leg.kind == "put"]
    call_legs = [leg for leg in result.legs if leg.kind == "call"]
    assert any(leg.assigned for leg in put_legs), "expected at least one put assignment during the crash"
    assert any(leg.assigned for leg in call_legs), "expected at least one call exercised during the rally"
    assert any(leg.capital_gain > 0 for leg in call_legs)


def test_crash_and_stay_down_holds_shares_without_call_away():
    n = 200
    dates = _dates(n)
    # Same warmup + crash as the recovery test, but the post-crash period uses
    # small oscillating noise (not a flat line, and not a rally) so the
    # simulator can still compute volatility and keeps selling covered calls,
    # while price never climbs enough to get them exercised. Verified
    # numerically against the actual simulate_wheel() implementation.
    warmup_noise = [math.sin(i * 1.3) for i in range(30)]
    closes = [100.0]
    for i in range(25):
        closes.append(closes[-1] * (1 + 0.006 * warmup_noise[i]))
    for i in range(8):
        closes.append(closes[-1] * (0.65 ** (1 / 8)))  # ~35% drop over 8 days
    post_noise = [math.sin(i * 0.9) for i in range(n)]
    for i in range(n - len(closes)):
        closes.append(closes[-1] * (1 + 0.006 * post_noise[i]))
    closes = closes[:n]

    result = simulate_wheel(dates, closes, dte_days=30, delta_range=(0.20, 0.30))

    put_legs = [leg for leg in result.legs if leg.kind == "put"]
    call_legs = [leg for leg in result.legs if leg.kind == "call"]
    assert any(leg.assigned for leg in put_legs)
    assert len(call_legs) > 0
    assert all(not leg.assigned for leg in call_legs), "flat/low price with mild noise should never get shares called away"


def test_annualized_return_none_without_legs():
    result = simulate_wheel(_dates(5), [100.0] * 5, dte_days=30, delta_range=(0.20, 0.30))
    assert result.legs == []
    assert result.annualized_return_pct(years_elapsed=3.0, avg_collateral=10000.0) is None


def test_win_rate_none_without_put_legs():
    result = simulate_wheel(_dates(5), [100.0] * 5, dte_days=30, delta_range=(0.20, 0.30))
    assert result.win_rate_pct is None


def test_max_drawdown_pct_never_below_negative_100():
    n = 400
    dates = _dates(n)
    warmup_noise = [math.sin(i * 1.3) for i in range(30)]
    closes = [100.0]
    for i in range(25):
        closes.append(closes[-1] * (1 + 0.006 * warmup_noise[i]))
    for i in range(8):
        closes.append(closes[-1] * (0.65 ** (1 / 8)))
    for i in range(35):
        closes.append(closes[-1] * 1.025)
    closes += [closes[-1]] * (n - len(closes))

    result = simulate_wheel(dates, closes, dte_days=30, delta_range=(0.20, 0.30))
    avg_collateral = sum(leg.strike for leg in result.put_legs) / len(result.put_legs) * 100
    dd = result.max_drawdown_pct(avg_collateral)
    assert dd >= -100.0, f"drawdown {dd} is impossible (below -100%)"


def test_max_drawdown_pct_zero_without_collateral():
    result = simulate_wheel(_dates(5), [100.0] * 5, dte_days=30, delta_range=(0.20, 0.30))
    assert result.max_drawdown_pct(avg_collateral=None) == 0.0
    assert result.max_drawdown_pct(avg_collateral=0) == 0.0
