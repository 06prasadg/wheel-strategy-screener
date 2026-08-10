"""Stage 2: full wheel-cycle state-machine simulation over historical prices.

Walks a daily close-price series forward. While holding cash, sells a
cash-secured put at the profile's target delta/DTE; if it expires above the
strike the premium is kept and a new put is sold, if it expires below the
strike the position is "assigned" and the simulator switches to selling
covered calls against the resulting shares until they are called away, then
resumes selling puts. Premiums and strikes are estimated with Black-Scholes
using trailing historical volatility — see black_scholes.py docstring for the
approximations involved.
"""
import math
import statistics
from dataclasses import dataclass, field
from datetime import timedelta

from black_scholes import BlackScholesError, call_price, find_strike_for_delta, put_price

RISK_FREE_RATE = 0.04
HV_WINDOW_DAYS = 20


@dataclass
class Leg:
    kind: str  # "put" or "call"
    open_date: object
    close_date: object
    strike: float
    premium: float
    underlying_at_open: float
    underlying_at_close: float
    assigned: bool
    capital_gain: float = 0.0


@dataclass
class SimulationResult:
    legs: list = field(default_factory=list)
    account_value_history: list = field(default_factory=list)

    @property
    def total_premium(self):
        return sum(leg.premium for leg in self.legs) * 100

    @property
    def put_legs(self):
        return [leg for leg in self.legs if leg.kind == "put"]

    @property
    def win_rate_pct(self):
        puts = self.put_legs
        if not puts:
            return None
        wins = sum(1 for leg in puts if not leg.assigned)
        return 100 * wins / len(puts)

    @property
    def assignment_rate_pct(self):
        wr = self.win_rate_pct
        return None if wr is None else 100 - wr

    @property
    def cycles_completed(self):
        return len(self.legs)

    def max_drawdown_pct(self, avg_collateral):
        if not self.account_value_history or not avg_collateral:
            return 0.0
        peak = avg_collateral
        max_dd = 0.0
        for _, cumulative_pnl in self.account_value_history:
            value = avg_collateral + cumulative_pnl
            peak = max(peak, value)
            if peak > 0:
                max_dd = min(max_dd, (value - peak) / peak * 100)
        return max_dd

    def annualized_return_pct(self, years_elapsed, avg_collateral):
        if not self.legs or years_elapsed <= 0 or not avg_collateral:
            return None
        total_return_dollars = sum(leg.premium + leg.capital_gain for leg in self.legs) * 100
        return total_return_dollars / avg_collateral / years_elapsed * 100


def _compute_trailing_hv(closes, idx, window=HV_WINDOW_DAYS):
    if idx < window:
        return None
    window_closes = closes[idx - window: idx + 1]
    log_returns = [
        math.log(window_closes[i] / window_closes[i - 1])
        for i in range(1, len(window_closes))
        if window_closes[i - 1] > 0 and window_closes[i] > 0
    ]
    if len(log_returns) < 2:
        return None
    daily_vol = statistics.stdev(log_returns)
    return daily_vol * math.sqrt(252)


def _find_expiry_index(dates, start_idx, dte_days):
    target_date = dates[start_idx] + timedelta(days=dte_days)
    for i in range(start_idx + 1, len(dates)):
        if dates[i] >= target_date:
            return i
    return None


def simulate_wheel(dates, closes, dte_days, delta_range, risk_free_rate=RISK_FREE_RATE, hv_window=HV_WINDOW_DAYS):
    result = SimulationResult()
    target_delta_mag = statistics.mean(delta_range)
    i = hv_window
    holding_shares = False
    cost_basis = None

    while i < len(dates) - 1:
        sigma = _compute_trailing_hv(closes, i, hv_window)
        if sigma is None or sigma <= 0:
            i += 1
            continue

        S = closes[i]
        T = dte_days / 365
        expiry_idx = _find_expiry_index(dates, i, dte_days)
        if expiry_idx is None:
            break  # not enough remaining data to complete this cycle

        try:
            if not holding_shares:
                strike = find_strike_for_delta(S, T, risk_free_rate, sigma, -target_delta_mag, "put")
                premium = put_price(S, strike, T, risk_free_rate, sigma)
            else:
                strike = find_strike_for_delta(S, T, risk_free_rate, sigma, target_delta_mag, "call")
                premium = call_price(S, strike, T, risk_free_rate, sigma)
        except BlackScholesError:
            i += 1
            continue

        expiry_price = closes[expiry_idx]

        if not holding_shares:
            assigned = expiry_price < strike
            result.legs.append(Leg("put", dates[i], dates[expiry_idx], strike, premium, S, expiry_price, assigned))
            if assigned:
                holding_shares = True
                cost_basis = strike
        else:
            exercised = expiry_price >= strike
            capital_gain = (strike - cost_basis) if exercised else 0.0
            result.legs.append(
                Leg("call", dates[i], dates[expiry_idx], strike, premium, S, expiry_price, exercised, capital_gain)
            )
            if exercised:
                holding_shares = False
                cost_basis = None

        account_value = sum(leg.premium + leg.capital_gain for leg in result.legs) * 100
        if holding_shares:
            account_value += (expiry_price - cost_basis) * 100
        result.account_value_history.append((dates[expiry_idx], account_value))

        i = expiry_idx + 1

    return result
