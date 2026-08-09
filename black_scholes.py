"""Black-Scholes option pricing, delta, and delta-implied strike estimation.

European-style approximation used for premium *estimation* (Stage 2 backtest),
not real market pricing. American-style early exercise is ignored; this is a
known simplification appropriate for relative ranking across stocks, not for
production option pricing.
"""
import math


class BlackScholesError(ValueError):
    """Raised when inputs are invalid for Black-Scholes math (e.g. zero volatility/time)."""


def _norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _d1_d2(S, K, T, r, sigma):
    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        raise BlackScholesError(f"invalid inputs: S={S} K={K} T={T} sigma={sigma}")
    d1 = (math.log(S / K) + (r + sigma ** 2 / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return d1, d2


def call_price(S, K, T, r, sigma):
    d1, d2 = _d1_d2(S, K, T, r, sigma)
    return S * _norm_cdf(d1) - K * math.exp(-r * T) * _norm_cdf(d2)


def put_price(S, K, T, r, sigma):
    d1, d2 = _d1_d2(S, K, T, r, sigma)
    return K * math.exp(-r * T) * _norm_cdf(-d2) - S * _norm_cdf(-d1)


def call_delta(S, K, T, r, sigma):
    d1, _ = _d1_d2(S, K, T, r, sigma)
    return _norm_cdf(d1)


def put_delta(S, K, T, r, sigma):
    d1, _ = _d1_d2(S, K, T, r, sigma)
    return _norm_cdf(d1) - 1


def find_strike_for_delta(S, T, r, sigma, target_delta, option_type, tol=1e-4, max_iter=100):
    """Binary-search the strike whose delta matches target_delta.

    Both call and put delta are monotonically decreasing in strike K, so the
    same bisection direction applies to both option types.
    """
    if option_type not in ("put", "call"):
        raise BlackScholesError(f"option_type must be 'put' or 'call', got {option_type!r}")
    delta_fn = put_delta if option_type == "put" else call_delta
    lo, hi = 0.01 * S, 3 * S
    mid = S
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        d = delta_fn(S, mid, T, r, sigma)
        if abs(d - target_delta) < tol:
            return mid
        if d > target_delta:
            lo = mid
        else:
            hi = mid
    return mid
