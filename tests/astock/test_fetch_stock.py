import json, pytest, pandas as pd
import scripts.astock.fetch_stock as fs

def _fake_df():
    return pd.DataFrame({
        "date": pd.date_range("2026-05-01", periods=30),
        "open":1.0,"high":1.1,"low":0.9,"close":[1.0+0.01*i for i in range(30)],
        "volume":100,"amount":100,"pct_chg":1.0,"ma5":1.05,"ma10":1.03,"ma20":1.0,"volume_ratio":1.2,
    })

class _M:
    def get_daily_data(self, code, days=30): return (_fake_df(), "akshare")

def test_analyze_trend(monkeypatch, capsys):
    monkeypatch.setattr(fs, "DataFetcherManager", lambda: _M())
    with pytest.raises(SystemExit) as ei:
        fs.main(["analyze_trend", "--code", "600519", "--days", "30"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["code"] == "600519"
    assert out["data"]["ma_alignment"] == "bull"
    assert "macd" in out["data"] and "hist" in out["data"]["macd"]
    assert ei.value.code == 0

def test_daily_history(monkeypatch, capsys):
    monkeypatch.setattr(fs, "DataFetcherManager", lambda: _M())
    with pytest.raises(SystemExit):
        fs.main(["get_daily_history", "--code", "600519", "--days", "30"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and len(out["data"]["rows"]) == 30 and out["source"] == "akshare"

def test_rejects_non_ashare(capsys):
    with pytest.raises(SystemExit):
        fs.main(["get_daily_history", "--code", "AAPL"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["error"].startswith("not_ashare")
