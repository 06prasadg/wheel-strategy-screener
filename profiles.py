"""Shared wheel-profile configuration used by both the backtest and validation stages."""

PROFILES = {
    "monthly": {"dte": 30, "delta_range": (0.20, 0.30)},
    "weekly": {"dte": 7, "delta_range": (0.30, 0.50)},
}
