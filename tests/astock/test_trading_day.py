import json
from datetime import date

import pytest

import scripts.astock.trading_day as td


def test_trading_day_true(monkeypatch, capsys):
    monkeypatch.setattr(td, "is_market_open", lambda market, d: True)
    with pytest.raises(SystemExit) as ei:
        td.main([])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["data"]["trading_day"] is True and out["data"]["market"] == "cn"
    assert ei.value.code == 0


def test_non_trading_day_exit1(monkeypatch, capsys):
    monkeypatch.setattr(td, "is_market_open", lambda market, d: False)
    with pytest.raises(SystemExit) as ei:
        td.main([])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["data"]["trading_day"] is False
    # 非交易日：进程退出码 1，便于 cron 用 `&&` 门控
    assert ei.value.code == 1


def test_accepts_explicit_date(monkeypatch, capsys):
    captured = {}

    def fake(market, d):
        captured["market"] = market
        captured["date"] = d
        return True

    monkeypatch.setattr(td, "is_market_open", fake)
    with pytest.raises(SystemExit):
        td.main(["--date", "2026-06-22"])
    assert captured["date"] == date(2026, 6, 22) and captured["market"] == "cn"
