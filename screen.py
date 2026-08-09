"""Stage 1: price-behavior screening filters for wheel-strategy candidacy."""
import math
import statistics

PRICE_MIN = 10.0
PRICE_MAX = 250.0
MIN_AVG_DOLLAR_VOLUME = 10_000_000
HV_MIN = 0.20
HV_MAX = 0.60
MAX_DRAWDOWN_THRESHOLD = -0.50
MIN_HISTORY_DAYS = 40


def annualized_hv(closes, window=252):
    sample = closes[-window:] if len(closes) > window else closes
    log_returns = [
        math.log(sample[i] / sample[i - 1])
        for i in range(1, len(sample))
        if sample[i - 1] > 0 and sample[i] > 0
    ]
    if len(log_returns) < 2:
        return None
    return statistics.stdev(log_returns) * math.sqrt(252)


def avg_dollar_volume(closes, volumes, window=20):
    c = closes[-window:]
    v = volumes[-window:]
    if not c or not v:
        return None
    return statistics.mean(p * vol for p, vol in zip(c, v))


def max_drawdown(closes):
    peak = closes[0]
    worst = 0.0
    for price in closes:
        peak = max(peak, price)
        if peak > 0:
            dd = (price - peak) / peak
            worst = min(worst, dd)
    return worst


def screen_stock(ticker, closes, volumes):
    """Return (passed, reason, metrics). reason is None iff passed is True."""
    if len(closes) < MIN_HISTORY_DAYS:
        return False, "insufficient_history", {}

    price = closes[-1]
    hv = annualized_hv(closes)
    adv = avg_dollar_volume(closes, volumes)
    dd = max_drawdown(closes)

    metrics = {
        "price": price,
        "hv_annualized": hv,
        "avg_dollar_volume": adv,
        "max_drawdown_pct": dd * 100,
    }

    if not (PRICE_MIN <= price <= PRICE_MAX):
        return False, "price_out_of_range", metrics
    if adv is None or adv < MIN_AVG_DOLLAR_VOLUME:
        return False, "insufficient_liquidity", metrics
    if hv is None or not (HV_MIN <= hv <= HV_MAX):
        return False, "volatility_out_of_band", metrics
    if dd < MAX_DRAWDOWN_THRESHOLD:
        return False, "excessive_drawdown", metrics

    return True, None, metrics
