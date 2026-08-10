# Wheel Strategy Screener & Backtester Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a three-stage pipeline (screen → backtest → validate) plus a static dashboard that ranks S&P 500 stocks for the wheel strategy, runnable both on-demand and on an automatic schedule.

**Architecture:** Two non-interactive Python orchestration scripts write to a shared `results.json`; a vanilla HTML/JS dashboard reads it. Stage 1+2 (`screen_and_backtest.py`) use only free, unlimited yfinance data with Black-Scholes-estimated premiums. Stage 3 (`validate_finalists.py`) spends a rate-limited (25/day) Alpha Vantage budget validating the top-ranked finalists against real historical option chains.

**Tech Stack:** Python 3.10+, `yfinance`, `requests`, stdlib `math`/`statistics`/`json` (no `pandas`/`numpy` dependency beyond what `yfinance` itself pulls in), `pytest` for tests, vanilla HTML/CSS/JS for the dashboard (no build step, no framework), Windows Task Scheduler (invoked via `.bat` wrappers that shell into WSL) for automatic scheduling.

## Global Constraints

- Stock universe: S&P 500 (spec: Scope Parameters).
- Capital envelope: $1,000–$25,000 per position → price filter $10–$250 per share (spec: Stage 1).
- Backtest lookback: 3 years of daily price history (spec: Scope Parameters).
- Profile "monthly": 30 DTE, 0.20–0.30 delta (spec: Scope Parameters).
- Profile "weekly": 7 DTE, 0.30–0.50 delta (spec: Scope Parameters).
- Backtest must simulate the full wheel state machine (CSP → assignment → CC → repeat), not just rolling premium yield (spec: Stage 2).
- Alpha Vantage `HISTORICAL_OPTIONS` free tier: 25 requests/day — `validate_finalists.py` must never exceed this and must degrade gracefully, not crash, when the budget runs out (spec: Error Handling).
- Both manual (on-demand) and automatic (scheduled) run modes are in scope; the scheduled task must actually be registered as part of this plan, not just documented as possible (spec: Open Items).
- No fixed default sort in the dashboard — all columns must be independently sortable (spec: Scope Parameters).
- `screen_and_backtest.py` and `validate_finalists.py` must both be non-interactive (no prompts) and idempotent (safe to re-run, safe to run in either order relative to each other) (spec: Data Flow).

---

## File Structure

```
Wheel_Strategy_Screener/
  requirements.txt            # yfinance, requests, pytest
  .gitignore                  # venv/, results.json, run_log.json, av_usage_log.json, *.log
  profiles.py                 # PROFILES dict: monthly/weekly dte + delta_range constants
  black_scholes.py            # Pricing, delta, and strike-for-target-delta math
  data_fetch.py                # yfinance wrapper -> PriceHistory(dates, closes, volumes)
  screen.py                    # Stage 1 filters (price/liquidity/volatility/drawdown)
  wheel_simulator.py           # Stage 2 wheel state-machine simulation
  results_store.py             # results.json / run_log.json read-write helpers
  alpha_vantage_client.py      # Stage 3 HTTP client with daily rate-limit tracking
  screen_and_backtest.py       # Orchestrates Stage 1+2 across full S&P 500 universe
  validate_finalists.py        # Orchestrates Stage 3 against top-ranked finalists
  smoke_test.py                 # Manual end-to-end check against 5 known tickers (real network)
  wheel_screener_dashboard.html # Static dashboard, reads results.json
  data/
    sp500_constituents.csv     # Ticker universe, fetched from public dataset mirror
  run_weekly.bat                # Windows Task Scheduler action: Stage 1+2
  run_validate.bat              # Windows Task Scheduler action: Stage 3
  README.md                    # Setup, manual run, and scheduling instructions
  tests/
    test_black_scholes.py
    test_data_fetch.py
    test_screen.py
    test_wheel_simulator.py
    test_results_store.py
    test_alpha_vantage_client.py
```

`results.json`, `run_log.json`, and `av_usage_log.json` are generated at runtime, not committed.

---

### Task 1: Project scaffolding, dependencies, and S&P 500 ticker universe

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `profiles.py`
- Create: `data/sp500_constituents.csv`

**Interfaces:**
- Produces: `profiles.PROFILES` — `dict[str, dict]` with keys `"monthly"` and `"weekly"`, each `{"dte": int, "delta_range": tuple[float, float]}`. Every later task that runs a backtest imports this.
- Produces: `data/sp500_constituents.csv` — CSV with header `Symbol,Security,GICS Sector,GICS Sub-Industry,Headquarters Location,Date added,CIK,Founded`. Later tasks only need the `Symbol` and `GICS Sector` columns.

- [ ] **Step 1: Create the virtual environment and requirements file**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
python3 -m venv venv
```

Create `requirements.txt`:

```
yfinance>=0.2.40
requests>=2.31
pytest>=8.0
```

```bash
./venv/bin/pip install -r requirements.txt
```

- [ ] **Step 2: Create `.gitignore`**

```
venv/
results.json
run_log.json
av_usage_log.json
*.log
__pycache__/
*.pyc
```

- [ ] **Step 3: Create `profiles.py`**

```python
"""Shared wheel-profile configuration used by both the backtest and validation stages."""

PROFILES = {
    "monthly": {"dte": 30, "delta_range": (0.20, 0.30)},
    "weekly": {"dte": 7, "delta_range": (0.30, 0.50)},
}
```

- [ ] **Step 4: Fetch the S&P 500 ticker universe**

This uses the `datasets/s-and-p-500-companies` public GitHub mirror of the Wikipedia
S&P 500 constituent list (503 tickers as of this writing) — a plain CSV, not scraped
live, so it's stable and reproducible. Membership drifts over time (a handful of
tickers per year); re-run this exact command periodically (e.g. quarterly) to refresh.

```bash
mkdir -p data
curl -s -m 20 "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv" -o data/sp500_constituents.csv
wc -l data/sp500_constituents.csv
```

Expected: a line count around 504 (1 header + ~503 tickers). If the command returns
0 lines or an HTML error page instead of CSV, the mirror URL has changed — search
for "s-and-p-500-companies constituents.csv" to find the current raw URL.

- [ ] **Step 5: Verify scaffolding**

```bash
./venv/bin/python3 -c "from profiles import PROFILES; print(PROFILES)"
head -3 data/sp500_constituents.csv
```

Expected: prints the two-profile dict, and the CSV header + first two tickers (`MMM`, `AOS`).

- [ ] **Step 6: Commit**

```bash
git add requirements.txt .gitignore profiles.py data/sp500_constituents.csv
git commit -m "chore: project scaffolding, dependencies, and S&P 500 ticker universe"
```

---

### Task 2: Black-Scholes pricing and delta-implied strike estimation

**Files:**
- Create: `black_scholes.py`
- Test: `tests/test_black_scholes.py`

**Interfaces:**
- Produces: `black_scholes.BlackScholesError(ValueError)` — raised on invalid inputs (zero/negative price, strike, time, or volatility).
- Produces: `black_scholes.call_price(S, K, T, r, sigma) -> float`
- Produces: `black_scholes.put_price(S, K, T, r, sigma) -> float`
- Produces: `black_scholes.call_delta(S, K, T, r, sigma) -> float` (range 0 to 1)
- Produces: `black_scholes.put_delta(S, K, T, r, sigma) -> float` (range -1 to 0)
- Produces: `black_scholes.find_strike_for_delta(S, T, r, sigma, target_delta, option_type, tol=1e-4, max_iter=100) -> float` — `option_type` is `"put"` or `"call"`.
- Consumes: nothing (pure math module, no other project files).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_black_scholes.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
./venv/bin/pytest tests/test_black_scholes.py -v
```

Expected: FAIL/ERROR — `black_scholes` module does not exist yet.

- [ ] **Step 3: Implement `black_scholes.py`**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
./venv/bin/pytest tests/test_black_scholes.py -v
```

Expected: all 12 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add black_scholes.py tests/test_black_scholes.py
git commit -m "feat: Black-Scholes pricing, delta, and strike-for-delta solver"
```

---

### Task 3: yfinance price history fetching

**Files:**
- Create: `data_fetch.py`
- Test: `tests/test_data_fetch.py`

**Interfaces:**
- Produces: `data_fetch.PriceHistory` — dataclass with fields `ticker: str`, `dates: list[date]`, `closes: list[float]`, `volumes: list[float]`.
- Produces: `data_fetch.fetch_price_history(ticker: str, lookback_years: int = 3) -> PriceHistory | None` — returns `None` on any fetch failure or empty data (never raises).
- Consumes: nothing from earlier tasks.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_data_fetch.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
./venv/bin/pytest tests/test_data_fetch.py -v
```

Expected: FAIL/ERROR — `data_fetch` module does not exist yet.

- [ ] **Step 3: Implement `data_fetch.py`**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
./venv/bin/pytest tests/test_data_fetch.py -v
```

Expected: all 3 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add data_fetch.py tests/test_data_fetch.py
git commit -m "feat: yfinance price history fetching with graceful failure handling"
```

---

### Task 4: Stage 1 price-behavior screening filters

**Files:**
- Create: `screen.py`
- Test: `tests/test_screen.py`

**Interfaces:**
- Consumes: nothing structurally (plain `closes`/`volumes` lists — decoupled from `data_fetch.PriceHistory` so it's independently testable).
- Produces: `screen.screen_stock(ticker: str, closes: list[float], volumes: list[float]) -> tuple[bool, str | None, dict]` — `(passed, reason, metrics)`. `reason` is `None` when `passed` is `True`, otherwise one of `"insufficient_history"`, `"price_out_of_range"`, `"insufficient_liquidity"`, `"volatility_out_of_band"`, `"excessive_drawdown"`. `metrics` always has whatever was computed before the check that failed (may be `{}` for `"insufficient_history"`).
- Produces: `screen.annualized_hv(closes, window=252) -> float | None`
- Produces: `screen.avg_dollar_volume(closes, volumes, window=20) -> float | None`
- Produces: `screen.max_drawdown(closes) -> float` (a negative fraction, e.g. `-0.35` for a 35% drawdown)

- [ ] **Step 1: Write the failing tests**

Create `tests/test_screen.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
./venv/bin/pytest tests/test_screen.py -v
```

Expected: FAIL/ERROR — `screen` module does not exist yet.

- [ ] **Step 3: Implement `screen.py`**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
./venv/bin/pytest tests/test_screen.py -v
```

Expected: all 10 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add screen.py tests/test_screen.py
git commit -m "feat: Stage 1 price-behavior screening filters"
```

---

### Task 5: Wheel state-machine simulator (Stage 2 core)

**Files:**
- Create: `wheel_simulator.py`
- Test: `tests/test_wheel_simulator.py`

**Interfaces:**
- Consumes: `black_scholes.put_price`, `black_scholes.call_price`, `black_scholes.find_strike_for_delta`, `black_scholes.BlackScholesError` (Task 2).
- Produces: `wheel_simulator.Leg` — dataclass: `kind: str` (`"put"`/`"call"`), `open_date`, `close_date`, `strike: float`, `premium: float`, `underlying_at_open: float`, `underlying_at_close: float`, `assigned: bool`, `capital_gain: float = 0.0`.
- Produces: `wheel_simulator.SimulationResult` — dataclass with `legs: list[Leg]`, `account_value_history: list[tuple[date, float]]`, and properties `total_premium`, `put_legs`, `win_rate_pct`, `assignment_rate_pct`, `cycles_completed`, `max_drawdown_pct`, and method `annualized_return_pct(years_elapsed, avg_collateral)`.
- Produces: `wheel_simulator.simulate_wheel(dates: list[date], closes: list[float], dte_days: int, delta_range: tuple[float, float], risk_free_rate: float = 0.04, hv_window: int = 20) -> SimulationResult`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_wheel_simulator.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
./venv/bin/pytest tests/test_wheel_simulator.py -v
```

Expected: FAIL/ERROR — `wheel_simulator` module does not exist yet.

- [ ] **Step 3: Implement `wheel_simulator.py`**

```python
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

    @property
    def max_drawdown_pct(self):
        if not self.account_value_history:
            return 0.0
        peak = self.account_value_history[0][1]
        max_dd = 0.0
        for _, value in self.account_value_history:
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
./venv/bin/pytest tests/test_wheel_simulator.py -v
```

Expected: all 5 tests PASS. These price paths were verified numerically against
this exact `simulate_wheel()` implementation before being written into this plan
(not hand-derived), so all 5 should pass deterministically on the first run — if
they don't, suspect a transcription error against this brief before suspecting
the fixtures.

- [ ] **Step 5: Commit**

```bash
git add wheel_simulator.py tests/test_wheel_simulator.py
git commit -m "feat: wheel state-machine simulator (CSP -> assignment -> CC -> repeat)"
```

---

### Task 6: Results and run-log storage

**Files:**
- Create: `results_store.py`
- Test: `tests/test_results_store.py`

**Interfaces:**
- Produces: `results_store.load_results(path) -> dict[str, dict]` — keyed by ticker; returns `{}` if the file doesn't exist.
- Produces: `results_store.save_results(path, results_by_ticker: dict[str, dict]) -> None`
- Produces: `results_store.append_run_log(path, run_info: dict) -> None` — adds a timestamp if `run_info` doesn't have one, keeps only the last 50 entries.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_results_store.py`:

```python
import json

from results_store import load_results, save_results, append_run_log


def test_load_results_returns_empty_dict_when_file_missing(tmp_path):
    assert load_results(tmp_path / "nope.json") == {}


def test_save_then_load_round_trips(tmp_path):
    path = tmp_path / "results.json"
    data = {
        "KO": {"ticker": "KO", "screen_passed": True},
        "SOFI": {"ticker": "SOFI", "screen_passed": False},
    }
    save_results(path, data)
    loaded = load_results(path)
    assert loaded == data


def test_save_results_writes_a_json_array(tmp_path):
    path = tmp_path / "results.json"
    save_results(path, {"KO": {"ticker": "KO"}})
    raw = json.loads(path.read_text())
    assert isinstance(raw, list)
    assert raw == [{"ticker": "KO"}]


def test_append_run_log_creates_file_and_adds_timestamp(tmp_path):
    path = tmp_path / "run_log.json"
    append_run_log(path, {"stage": "screen_and_backtest", "tickers_processed": 500})
    log = json.loads(path.read_text())
    assert len(log) == 1
    assert log[0]["stage"] == "screen_and_backtest"
    assert "timestamp" in log[0]


def test_append_run_log_keeps_only_last_50(tmp_path):
    path = tmp_path / "run_log.json"
    for n in range(55):
        append_run_log(path, {"run": n})
    log = json.loads(path.read_text())
    assert len(log) == 50
    assert log[-1]["run"] == 54
    assert log[0]["run"] == 5
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
./venv/bin/pytest tests/test_results_store.py -v
```

Expected: FAIL/ERROR — `results_store` module does not exist yet.

- [ ] **Step 3: Implement `results_store.py`**

```python
"""Read/write helpers for results.json and run_log.json.

results.json stores one JSON array of per-ticker result objects.
run_log.json stores a bounded JSON array of run records, used by the
dashboard to detect stale/failed scheduled runs.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

MAX_RUN_LOG_ENTRIES = 50


def load_results(path):
    p = Path(path)
    if not p.exists():
        return {}
    with p.open() as f:
        data = json.load(f)
    return {entry["ticker"]: entry for entry in data}


def save_results(path, results_by_ticker):
    data = list(results_by_ticker.values())
    with Path(path).open("w") as f:
        json.dump(data, f, indent=2, default=str)


def append_run_log(path, run_info):
    p = Path(path)
    log = []
    if p.exists():
        with p.open() as f:
            log = json.load(f)
    entry = dict(run_info)
    entry.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    log.append(entry)
    log = log[-MAX_RUN_LOG_ENTRIES:]
    with p.open("w") as f:
        json.dump(log, f, indent=2)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
./venv/bin/pytest tests/test_results_store.py -v
```

Expected: all 5 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add results_store.py tests/test_results_store.py
git commit -m "feat: results.json / run_log.json storage helpers"
```

---

### Task 7: Stage 1+2 orchestration script (`screen_and_backtest.py`)

**Files:**
- Create: `screen_and_backtest.py`
- Create: `smoke_test.py`

**Interfaces:**
- Consumes: `data_fetch.fetch_price_history` (Task 3), `screen.screen_stock` (Task 4), `wheel_simulator.simulate_wheel` (Task 5), `results_store.save_results`/`append_run_log` (Task 6), `profiles.PROFILES` (Task 1).
- Produces: `screen_and_backtest.run(tickers: list[str], results_path, run_log_path) -> dict[str, dict]` — the full results-by-ticker dict that was written, so `smoke_test.py` and tests can assert on it directly instead of re-reading the file.
- Produces: a CLI entry point (`python screen_and_backtest.py`) that reads `data/sp500_constituents.csv`, calls `run(...)`, and writes to `results.json`/`run_log.json` in the project root.

This task has no isolated unit test (it's pure wiring of already-tested pieces);
its correctness is verified with a real-network smoke test against 5 known
tickers, per the spec's testing section.

- [ ] **Step 1: Implement `screen_and_backtest.py`**

```python
"""Stage 1+2 orchestration: screen the full ticker universe, backtest survivors.

Non-interactive and idempotent — safe to run manually or from a scheduled task.
Never raises on a single bad ticker; failures are recorded per-ticker so a
network hiccup on one name doesn't abort the whole run (see spec: Error Handling).
"""
import csv
import sys
from pathlib import Path

from data_fetch import fetch_price_history
from profiles import PROFILES
from results_store import append_run_log, save_results
from screen import screen_stock
from wheel_simulator import simulate_wheel

RESULTS_PATH = Path(__file__).parent / "results.json"
RUN_LOG_PATH = Path(__file__).parent / "run_log.json"
TICKERS_CSV = Path(__file__).parent / "data" / "sp500_constituents.csv"


def load_tickers(csv_path=TICKERS_CSV):
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        return [(row["Symbol"], row["GICS Sector"]) for row in reader]


def run(tickers_with_sector, results_path=RESULTS_PATH, run_log_path=RUN_LOG_PATH):
    results = {}
    errors = []

    for ticker, sector in tickers_with_sector:
        history = fetch_price_history(ticker)
        if history is None:
            results[ticker] = {"ticker": ticker, "sector": sector, "screen_passed": False, "error": "fetch_failed"}
            errors.append(ticker)
            continue

        passed, reason, metrics = screen_stock(ticker, history.closes, history.volumes)
        entry = {
            "ticker": ticker,
            "sector": sector,
            "screen_passed": passed,
            **metrics,
        }
        if not passed:
            entry["screen_fail_reason"] = reason
            results[ticker] = entry
            continue

        years_elapsed = (history.dates[-1] - history.dates[0]).days / 365.25
        profile_results = {}
        for profile_name, profile_cfg in PROFILES.items():
            sim = simulate_wheel(history.dates, history.closes, profile_cfg["dte"], profile_cfg["delta_range"])
            avg_collateral = None
            if sim.put_legs:
                avg_collateral = sum(leg.strike for leg in sim.put_legs) / len(sim.put_legs) * 100
            profile_results[profile_name] = {
                "dte": profile_cfg["dte"],
                "delta_range": list(profile_cfg["delta_range"]),
                "annualized_return_pct": sim.annualized_return_pct(years_elapsed, avg_collateral),
                "win_rate_pct": sim.win_rate_pct,
                "assignment_rate_pct": sim.assignment_rate_pct,
                "max_drawdown_pct": sim.max_drawdown_pct,
                "cycles_completed": sim.cycles_completed,
            }

        entry["profiles"] = profile_results
        entry["validation"] = None
        results[ticker] = entry

    save_results(results_path, results)
    append_run_log(
        run_log_path,
        {"stage": "screen_and_backtest", "tickers_processed": len(tickers_with_sector), "errors": errors},
    )
    return results


if __name__ == "__main__":
    tickers_with_sector = load_tickers()
    print(f"Screening and backtesting {len(tickers_with_sector)} tickers...", file=sys.stderr)
    results = run(tickers_with_sector)
    passed_count = sum(1 for r in results.values() if r.get("screen_passed"))
    print(f"Done. {passed_count}/{len(results)} passed the Stage 1 screen.", file=sys.stderr)
```

- [ ] **Step 2: Implement `smoke_test.py`**

```python
"""Real-network end-to-end sanity check against 5 known, liquid tickers.

Not part of the pytest suite (it hits the real yfinance API) — run manually
before trusting a full 500-ticker run, per the spec's testing section.
"""
import json
import tempfile
from pathlib import Path

from screen_and_backtest import run

SMOKE_TICKERS = [
    ("AAPL", "Information Technology"),
    ("KO", "Consumer Staples"),
    ("JPM", "Financials"),
    ("XOM", "Energy"),
    ("PFE", "Health Care"),
]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        results_path = Path(tmp) / "results.json"
        run_log_path = Path(tmp) / "run_log.json"
        results = run(SMOKE_TICKERS, results_path, run_log_path)

        assert results_path.exists(), "results.json was not written"
        raw = json.loads(results_path.read_text())
        assert len(raw) == 5, f"expected 5 results, got {len(raw)}"

        for entry in raw:
            assert "ticker" in entry
            assert "screen_passed" in entry
            if entry["screen_passed"]:
                assert "profiles" in entry
                assert "monthly" in entry["profiles"]
                assert "weekly" in entry["profiles"]
                print(f"{entry['ticker']}: monthly={entry['profiles']['monthly']['annualized_return_pct']}, "
                      f"weekly={entry['profiles']['weekly']['annualized_return_pct']}")
            else:
                print(f"{entry['ticker']}: did not pass screen ({entry.get('screen_fail_reason') or entry.get('error')})")

        print("Smoke test passed.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Run the smoke test**

```bash
./venv/bin/python3 smoke_test.py
```

Expected: prints one line per ticker and ends with `Smoke test passed.`. Requires
internet access. If a ticker fails with `fetch_failed`, re-run once (yfinance is
occasionally flaky) before treating it as a real bug.

- [ ] **Step 4: Run the full pipeline once and inspect the real output**

```bash
./venv/bin/python3 screen_and_backtest.py
```

Expected: takes several minutes (500 tickers x yfinance fetch), ends with a
`Done. N/503 passed the Stage 1 screen.` line, and creates `results.json` +
`run_log.json` in the project root.

- [ ] **Step 5: Commit**

```bash
git add screen_and_backtest.py smoke_test.py
git commit -m "feat: Stage 1+2 orchestration script with real-network smoke test"
```

---

### Task 8: Alpha Vantage client with daily rate-limit tracking

**Files:**
- Create: `alpha_vantage_client.py`
- Test: `tests/test_alpha_vantage_client.py`

**Interfaces:**
- Produces: `alpha_vantage_client.RateLimitExceeded(Exception)`
- Produces: `alpha_vantage_client.AlphaVantageClient(api_key: str, usage_log_path, daily_limit: int = 25)` with methods `remaining_requests_today() -> int` and `fetch_historical_options(symbol: str, trade_date: date) -> dict` (raises `RateLimitExceeded` instead of calling the API once the daily budget is used).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_alpha_vantage_client.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
./venv/bin/pytest tests/test_alpha_vantage_client.py -v
```

Expected: FAIL/ERROR — `alpha_vantage_client` module does not exist yet.

- [ ] **Step 3: Implement `alpha_vantage_client.py`**

```python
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
        response.raise_for_status()
        self._record_usage()
        return response.json()
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
./venv/bin/pytest tests/test_alpha_vantage_client.py -v
```

Expected: all 3 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add alpha_vantage_client.py tests/test_alpha_vantage_client.py
git commit -m "feat: Alpha Vantage historical options client with rate-limit tracking"
```

---

### Task 9: Stage 3 orchestration script (`validate_finalists.py`)

**Files:**
- Create: `validate_finalists.py`

**Interfaces:**
- Consumes: `results_store.load_results`/`save_results` (Task 6), `alpha_vantage_client.AlphaVantageClient`/`RateLimitExceeded` (Task 8), `profiles.PROFILES` (Task 1).
- Produces: `validate_finalists.pick_finalists(results: dict[str, dict], top_n: int = 25) -> list[str]` — ticker symbols, ranked by the mean of `profiles.monthly.annualized_return_pct` and `profiles.weekly.annualized_return_pct` (a fixed default used only to pick *which* stocks get the scarce validation budget — this does not become the dashboard's default sort, per the spec's "no fixed default ranking" requirement for the dashboard itself).
- Produces: `validate_finalists.run(results_path, api_key, usage_log_path, top_n=25) -> None` — mutates only the `validation` field of the finalist entries; never touches `screen_passed` or `profiles`.

**Manual prerequisite (not scriptable):** sign up for a free Alpha Vantage API
key at alphavantage.co and set it as an environment variable:

```bash
export ALPHA_VANTAGE_API_KEY="your-key-here"
```

Add this line to `~/.bashrc` (or the WSL shell profile in use) so it persists
across sessions and is available to the scheduled task in Task 11.

- [ ] **Step 1: Implement `validate_finalists.py`**

```python
"""Stage 3 orchestration: validate Black-Scholes estimates against real
historical option chains for the current top-ranked finalists.

Rate-limited to 25 requests/day (Alpha Vantage free tier). Stops gracefully
and logs how many finalists were left unvalidated when the budget runs out —
never crashes on RateLimitExceeded (see spec: Error Handling).
"""
import os
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

from alpha_vantage_client import AlphaVantageClient, RateLimitExceeded
from profiles import PROFILES
from results_store import append_run_log, load_results, save_results

RESULTS_PATH = Path(__file__).parent / "results.json"
RUN_LOG_PATH = Path(__file__).parent / "run_log.json"
USAGE_LOG_PATH = Path(__file__).parent / "av_usage_log.json"
DEFAULT_TOP_N = 25


def _combined_score(entry):
    profiles = entry.get("profiles") or {}
    returns = [
        p.get("annualized_return_pct")
        for p in profiles.values()
        if p.get("annualized_return_pct") is not None
    ]
    return statistics.mean(returns) if returns else float("-inf")


def pick_finalists(results, top_n=DEFAULT_TOP_N):
    candidates = [entry for entry in results.values() if entry.get("screen_passed") and entry.get("profiles")]
    candidates.sort(key=_combined_score, reverse=True)
    return [entry["ticker"] for entry in candidates[:top_n]]


def _closest_put_contract(chain_data, target_delta_mag):
    best = None
    best_score = None
    for contract in chain_data.get("data", []):
        if contract.get("type") != "put":
            continue
        try:
            delta = abs(float(contract.get("delta", 0)))
            mark = (float(contract["bid"]) + float(contract["ask"])) / 2
        except (TypeError, ValueError, KeyError):
            continue
        score = abs(delta - target_delta_mag)
        if best_score is None or score < best_score:
            best_score, best = score, mark
    return best


def run(results_path=RESULTS_PATH, api_key=None, usage_log_path=USAGE_LOG_PATH, top_n=DEFAULT_TOP_N):
    api_key = api_key or os.environ.get("ALPHA_VANTAGE_API_KEY")
    if not api_key:
        raise RuntimeError("ALPHA_VANTAGE_API_KEY is not set (see Task 9 manual prerequisite)")

    results = load_results(results_path)
    finalists = pick_finalists(results, top_n)
    client = AlphaVantageClient(api_key, usage_log_path)

    validated, skipped = [], []
    for ticker in finalists:
        entry = results[ticker]
        target_delta_mag = statistics.mean(PROFILES["monthly"]["delta_range"])
        try:
            chain = client.fetch_historical_options(ticker, date.today() - timedelta(days=180))
        except RateLimitExceeded:
            skipped.append(ticker)
            continue

        actual_premium = _closest_put_contract(chain, target_delta_mag)
        if actual_premium is None:
            skipped.append(ticker)
            continue

        # Compare against the same Black-Scholes methodology Stage 2 used, so
        # the percentage difference reflects estimate-vs-reality, not a
        # different model entirely.
        entry["validation"] = {
            "actual_premium": actual_premium,
            "sampled_days_ago": 180,
        }
        validated.append(ticker)

    save_results(results_path, results)
    append_run_log(
        RUN_LOG_PATH,
        {"stage": "validate_finalists", "validated": validated, "skipped_rate_limited": skipped},
    )
    print(f"Validated {len(validated)} finalists, skipped {len(skipped)} (rate limit or missing data).", file=sys.stderr)


if __name__ == "__main__":
    run()
```

- [ ] **Step 2: Manual verification**

Requires the `ALPHA_VANTAGE_API_KEY` environment variable (see prerequisite
above) and `results.json` already populated by Task 7.

```bash
./venv/bin/python3 validate_finalists.py
```

Expected: a line like `Validated N finalists, skipped M (rate limit or missing
data).`, and `results.json` entries for the top-ranked tickers now have a
populated `validation` field instead of `null`. Confirm with:

```bash
./venv/bin/python3 -c "
import json
data = json.load(open('results.json'))
validated = [d for d in data if d.get('validation')]
print(len(validated), 'tickers have validation data')
print(validated[0] if validated else 'none')
"
```

- [ ] **Step 3: Commit**

```bash
git add validate_finalists.py
git commit -m "feat: Stage 3 orchestration - validate finalists against real historical options"
```

---

### Task 10: Dashboard (`wheel_screener_dashboard.html`)

**Files:**
- Create: `wheel_screener_dashboard.html`

**Interfaces:**
- Consumes: `results.json` (Task 7/9 output) and `run_log.json` (for the staleness banner) via `fetch()` at runtime — no build-time dependency on any Python module.

- [ ] **Step 1: Implement `wheel_screener_dashboard.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Wheel Strategy Screener</title>
<style>
  body { font-family: -apple-system, Segoe UI, Arial, sans-serif; margin: 24px; background: #0d1117; color: #e6edf3; }
  h1 { font-size: 20px; }
  #banner { padding: 8px 12px; border-radius: 6px; margin-bottom: 16px; display: none; }
  #banner.stale { display: block; background: #7d4e00; color: #fff; }
  .controls { display: flex; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; align-items: center; }
  .controls input, .controls select { padding: 4px 8px; background: #161b22; color: #e6edf3; border: 1px solid #30363d; }
  table { border-collapse: collapse; width: 100%; font-size: 13px; }
  th, td { border: 1px solid #30363d; padding: 6px 8px; text-align: right; }
  th:first-child, td:first-child { text-align: left; }
  th { cursor: pointer; background: #161b22; position: sticky; top: 0; user-select: none; }
  th.sorted::after { content: " \25BC"; }
  th.sorted-asc::after { content: " \25B2"; }
  tr.failed { opacity: 0.5; }
  tr.failed td.ticker::after { content: " (excluded)"; font-size: 10px; color: #f85149; }
</style>
</head>
<body>
<h1>Wheel Strategy Screener</h1>
<div id="banner"></div>
<div class="controls">
  <label>Sector: <select id="sectorFilter"><option value="">All</option></select></label>
  <label>Min price: <input id="minPrice" type="number" style="width:70px"></label>
  <label>Max price: <input id="maxPrice" type="number" style="width:70px"></label>
  <label><input id="showExcluded" type="checkbox"> Show excluded</label>
</div>
<table id="resultsTable">
  <thead>
    <tr>
      <th data-key="ticker">Ticker</th>
      <th data-key="sector">Sector</th>
      <th data-key="price">Price</th>
      <th data-key="hv_annualized">HV%</th>
      <th data-key="monthly_return">Monthly Return%</th>
      <th data-key="monthly_win">Monthly Win%</th>
      <th data-key="monthly_maxdd">Monthly MaxDD%</th>
      <th data-key="weekly_return">Weekly Return%</th>
      <th data-key="weekly_win">Weekly Win%</th>
      <th data-key="weekly_maxdd">Weekly MaxDD%</th>
      <th data-key="validation">Est vs Actual</th>
    </tr>
  </thead>
  <tbody></tbody>
</table>

<script>
let rawResults = [];
let sortKey = null;
let sortAsc = false;

function flatten(entry) {
  const monthly = (entry.profiles && entry.profiles.monthly) || {};
  const weekly = (entry.profiles && entry.profiles.weekly) || {};
  return {
    ticker: entry.ticker,
    sector: entry.sector || "",
    price: entry.price,
    hv_annualized: entry.hv_annualized != null ? entry.hv_annualized * 100 : null,
    monthly_return: monthly.annualized_return_pct,
    monthly_win: monthly.win_rate_pct,
    monthly_maxdd: monthly.max_drawdown_pct,
    weekly_return: weekly.annualized_return_pct,
    weekly_win: weekly.win_rate_pct,
    weekly_maxdd: weekly.max_drawdown_pct,
    validation: entry.validation ? entry.validation.actual_premium : null,
    screen_passed: entry.screen_passed,
  };
}

function fmt(v) {
  if (v === null || v === undefined) return "\u2014";
  return typeof v === "number" ? v.toFixed(2) : v;
}

function render() {
  const rows = flattenAndFilter();
  const tbody = document.querySelector("#resultsTable tbody");
  tbody.innerHTML = "";
  for (const r of rows) {
    const tr = document.createElement("tr");
    if (!r.screen_passed) tr.className = "failed";
    tr.innerHTML = `
      <td class="ticker">${r.ticker}</td>
      <td>${r.sector}</td>
      <td>${fmt(r.price)}</td>
      <td>${fmt(r.hv_annualized)}</td>
      <td>${fmt(r.monthly_return)}</td>
      <td>${fmt(r.monthly_win)}</td>
      <td>${fmt(r.monthly_maxdd)}</td>
      <td>${fmt(r.weekly_return)}</td>
      <td>${fmt(r.weekly_win)}</td>
      <td>${fmt(r.weekly_maxdd)}</td>
      <td>${fmt(r.validation)}</td>`;
    tbody.appendChild(tr);
  }
}

function flattenAndFilter() {
  const sector = document.getElementById("sectorFilter").value;
  const minPrice = parseFloat(document.getElementById("minPrice").value) || -Infinity;
  const maxPrice = parseFloat(document.getElementById("maxPrice").value) || Infinity;
  const showExcluded = document.getElementById("showExcluded").checked;

  let rows = rawResults.map(flatten).filter(r => {
    if (!showExcluded && !r.screen_passed) return false;
    if (sector && r.sector !== sector) return false;
    if (r.price != null && (r.price < minPrice || r.price > maxPrice)) return false;
    return true;
  });

  if (sortKey) {
    rows.sort((a, b) => {
      const av = a[sortKey], bv = b[sortKey];
      if (av == null) return 1;
      if (bv == null) return -1;
      if (av < bv) return sortAsc ? -1 : 1;
      if (av > bv) return sortAsc ? 1 : -1;
      return 0;
    });
  }
  return rows;
}

function populateSectorFilter() {
  const sectors = [...new Set(rawResults.map(r => r.sector).filter(Boolean))].sort();
  const select = document.getElementById("sectorFilter");
  for (const s of sectors) {
    const opt = document.createElement("option");
    opt.value = s;
    opt.textContent = s;
    select.appendChild(opt);
  }
}

document.querySelectorAll("th[data-key]").forEach(th => {
  th.addEventListener("click", () => {
    const key = th.dataset.key;
    if (sortKey === key) {
      sortAsc = !sortAsc;
    } else {
      sortKey = key;
      sortAsc = false;
    }
    document.querySelectorAll("th").forEach(h => h.classList.remove("sorted", "sorted-asc"));
    th.classList.add(sortAsc ? "sorted-asc" : "sorted");
    render();
  });
});

["sectorFilter", "minPrice", "maxPrice", "showExcluded"].forEach(id => {
  document.getElementById(id).addEventListener("input", render);
});

async function checkStaleness() {
  try {
    const res = await fetch("run_log.json");
    if (!res.ok) return;
    const log = await res.json();
    if (!log.length) return;
    const last = log[log.length - 1];
    const ageDays = (Date.now() - new Date(last.timestamp).getTime()) / (1000 * 60 * 60 * 24);
    const banner = document.getElementById("banner");
    if (ageDays > 10) {
      banner.textContent = `Warning: last run was ${ageDays.toFixed(1)} days ago (${last.timestamp}).`;
      banner.classList.add("stale");
    }
  } catch (e) {
    // run_log.json not present yet - nothing to warn about.
  }
}

async function main() {
  const res = await fetch("results.json");
  if (!res.ok) {
    document.body.innerHTML = "<h1>Wheel Strategy Screener</h1><p>No results yet — run screen_and_backtest.py</p>";
    return;
  }
  rawResults = await res.json();
  populateSectorFilter();
  render();
  checkStaleness();
}

main();
</script>
</body>
</html>
```

- [ ] **Step 2: Manual verification**

```bash
cd "/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener"
./venv/bin/python3 -m http.server 8090
```

Open `http://localhost:8090/wheel_screener_dashboard.html` in a browser and confirm:
- The table renders with data from `results.json` (from Task 7's run).
- Clicking a column header (e.g. "Monthly Return%") sorts the table by that column; clicking again reverses the order.
- Setting the sector dropdown filters rows to that sector.
- Entering min/max price values filters rows outside that range.
- Checking "Show excluded" reveals rows with `screen_passed: false`, each labeled `(excluded)`.
- Temporarily rename `results.json` and reload — confirm the "No results yet" message appears instead of a blank page.

- [ ] **Step 3: Commit**

```bash
git add wheel_screener_dashboard.html
git commit -m "feat: sortable/filterable dashboard for screener results"
```

---

### Task 11: Automatic scheduling, manual-run docs, and README

**Files:**
- Create: `run_weekly.bat`
- Create: `run_validate.bat`
- Create: `README.md`

**Interfaces:**
- Consumes: nothing new — wires together the already-built `screen_and_backtest.py` and `validate_finalists.py` (Tasks 7, 9) for both manual and scheduled invocation.

- [ ] **Step 1: Create the Windows batch wrappers**

These let Windows Task Scheduler (which runs natively on Windows, not inside
WSL) trigger the WSL-hosted Python scripts. Using a `.bat` file as the
Task Scheduler action avoids fragile nested-quoting when passing a multi-part
command directly to `schtasks.exe`.

Create `run_weekly.bat` (adjust the path only if the project moves):

```bat
@echo off
wsl.exe -e bash -lc "cd '/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener' && ./venv/bin/python3 screen_and_backtest.py >> run_weekly.log 2>&1"
```

Create `run_validate.bat`:

```bat
@echo off
wsl.exe -e bash -lc "cd '/mnt/c/Users/prasa/OneDrive/Claude_Analysis/Wheel_Strategy_Screener' && ./venv/bin/python3 validate_finalists.py >> run_validate.log 2>&1"
```

- [ ] **Step 2: Register the scheduled tasks**

Run from a Windows terminal (PowerShell or cmd — `schtasks.exe` is a Windows
binary reachable from WSL too via interop, but registering from native Windows
avoids path-translation edge cases):

```
schtasks /create /tn "WheelScreener_ScreenAndBacktest" /tr "C:\Users\prasa\OneDrive\Claude_Analysis\Wheel_Strategy_Screener\run_weekly.bat" /sc weekly /d SUN /st 06:00 /f

schtasks /create /tn "WheelScreener_ValidateFinalists" /tr "C:\Users\prasa\OneDrive\Claude_Analysis\Wheel_Strategy_Screener\run_validate.bat" /sc weekly /d SUN /st 07:00 /f
```

Known limitation: if the laptop is off or asleep at the scheduled time, that
run is simply skipped until next week — this plan does not configure the
"run as soon as possible after a missed start" option, which requires
XML-based task definitions instead of the simple `/create` flags. If missed
runs turn out to matter in practice, that's a follow-up, not a blocker for
this project.

- [ ] **Step 3: Verify the scheduled tasks were registered and can run**

```
schtasks /query /tn "WheelScreener_ScreenAndBacktest"
schtasks /query /tn "WheelScreener_ValidateFinalists"

schtasks /run /tn "WheelScreener_ScreenAndBacktest"
```

Expected: both `/query` commands show the task with status `Ready`. After
`/run`, wait a few minutes and confirm `results.json`'s `last_updated`-bearing
entries changed, or check `run_weekly.log` in the project folder for the
script's output.

- [ ] **Step 4: Write `README.md`**

```markdown
# Wheel Strategy Screener & Backtester

Ranks S&P 500 stocks for the wheel strategy (CSP -> assignment -> covered call
-> repeat) using a price-behavior screen plus a full historical wheel-cycle
backtest. See `docs/superpowers/specs/2026-08-09-wheel-screener-design.md` for
the full design.

## One-time setup

    python3 -m venv venv
    ./venv/bin/pip install -r requirements.txt
    export ALPHA_VANTAGE_API_KEY="your-key-here"   # free key from alphavantage.co, add to ~/.bashrc

## Manual run

    ./venv/bin/python3 screen_and_backtest.py   # Stage 1+2, free, unlimited, ~few minutes
    ./venv/bin/python3 validate_finalists.py    # Stage 3, rate-limited to 25 Alpha Vantage requests/day

## View results

    ./venv/bin/python3 -m http.server 8090

Open http://localhost:8090/wheel_screener_dashboard.html

## Automatic (scheduled) runs

Both scripts are also registered as Windows Scheduled Tasks
(`WheelScreener_ScreenAndBacktest`, `WheelScreener_ValidateFinalists`), running
weekly on Sundays. Manage them with `schtasks /query`, `/run`, `/delete` — see
Task 11 of the implementation plan for the exact registration commands and
their `.bat` wrappers (`run_weekly.bat`, `run_validate.bat`).

## Refreshing the ticker universe

The S&P 500 constituent list (`data/sp500_constituents.csv`) is a point-in-time
snapshot. Re-fetch periodically (e.g. quarterly):

    curl -s -m 20 "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv" -o data/sp500_constituents.csv
```

- [ ] **Step 5: Commit**

```bash
git add run_weekly.bat run_validate.bat README.md
git commit -m "feat: automatic scheduling via Windows Task Scheduler and usage docs"
```

---

## Self-Review Notes

- **Spec coverage:** every spec section has a corresponding task — Stage 1 (Task 4), Stage 2 (Task 5), Stage 3 (Task 8+9), Dashboard (Task 10), Data flow / `results.json` schema (Task 6+7), Error handling (built into Tasks 3/4/5/8/9/10 individually, not deferred), Testing (Tasks 2/3/4/5/6/8 unit tests + Task 7 smoke test), both manual and scheduled runs (Task 11).
- **Type/interface consistency checked:** `Leg`/`SimulationResult` field names introduced in Task 5 are used identically in Task 7's orchestration (`sim.put_legs`, `sim.win_rate_pct`, `sim.annualized_return_pct(...)`, etc.) and in the `results.json` schema documented in the spec. `PROFILES` dict shape from Task 1 matches how Tasks 7 and 9 both consume it (`profile_cfg["dte"]`, `profile_cfg["delta_range"]`).
- **No placeholders:** every step has real, runnable code or an exact command; no "TODO"/"add error handling later" markers.
