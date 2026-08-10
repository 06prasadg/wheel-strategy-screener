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
