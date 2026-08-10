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
