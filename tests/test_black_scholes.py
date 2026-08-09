import math
import pytest

from black_scholes import (
    BlackScholesError,
    call_price,
    put_price,
    call_delta,
    put_delta,
    find_strike_for_delta,
)

# Reference case: S=100, K=100, T=1y, r=5%, sigma=20%.
# Textbook Black-Scholes values: call ~= 10.45, put ~= 5.57.
S, K, T, r, sigma = 100.0, 100.0, 1.0, 0.05, 0.20


def test_call_price_matches_reference():
    assert call_price(S, K, T, r, sigma) == pytest.approx(10.4506, abs=0.01)


def test_put_price_matches_reference():
    assert put_price(S, K, T, r, sigma) == pytest.approx(5.5735, abs=0.01)


def test_put_call_parity_holds():
    c = call_price(S, K, T, r, sigma)
    p = put_price(S, K, T, r, sigma)
    assert (c - p) == pytest.approx(S - K * math.exp(-r * T), abs=0.01)


def test_call_delta_is_between_0_and_1():
    assert 0.0 < call_delta(S, K, T, r, sigma) < 1.0


def test_put_delta_is_between_minus_1_and_0():
    assert -1.0 < put_delta(S, K, T, r, sigma) < 0.0


def test_deep_itm_call_delta_near_1():
    assert call_delta(100.0, 40.0, T, r, sigma) > 0.95


def test_deep_otm_call_delta_near_0():
    assert call_delta(100.0, 300.0, T, r, sigma) < 0.05


def test_find_strike_for_put_delta_recovers_target():
    target = -0.25
    strike = find_strike_for_delta(S, T, r, sigma, target, "put")
    assert put_delta(S, strike, T, r, sigma) == pytest.approx(target, abs=1e-3)


def test_find_strike_for_call_delta_recovers_target():
    target = 0.25
    strike = find_strike_for_delta(S, T, r, sigma, target, "call")
    assert call_delta(S, strike, T, r, sigma) == pytest.approx(target, abs=1e-3)


def test_find_strike_for_delta_rejects_bad_option_type():
    with pytest.raises(BlackScholesError):
        find_strike_for_delta(S, T, r, sigma, -0.25, "straddle")


def test_zero_volatility_raises():
    with pytest.raises(BlackScholesError):
        call_price(S, K, T, r, 0.0)


def test_zero_time_raises():
    with pytest.raises(BlackScholesError):
        call_price(S, K, 0.0, r, sigma)
