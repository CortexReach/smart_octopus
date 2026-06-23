import json, pytest
import scripts.astock.paper as pp


def _run(args, capsys):
    with pytest.raises(SystemExit) as ei:
        pp.main(args)
    return json.loads(capsys.readouterr().out), ei.value.code


def test_buy_sell_cycle(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    out, code = _run(["buy", "--code", "600519", "--price", "1700", "--qty", "100", "--account-file", acc], capsys)
    assert out["ok"] and out["data"]["position"]["qty"] == 100 and code == 0
    out, _ = _run(["positions", "--account-file", acc], capsys)
    assert out["data"]["cash"] == 1_000_000.0 - 170000.0
    out, _ = _run(["sell", "--code", "600519", "--price", "1750", "--qty", "100", "--account-file", acc], capsys)
    assert out["ok"] and out["data"]["realized_pnl"] == 5000.0
    out, _ = _run(["positions", "--account-file", acc], capsys)
    assert out["data"]["positions"] == {}
    out, _ = _run(["history", "--account-file", acc], capsys)
    assert len(out["data"]["trades"]) == 2


def test_buy_rejects_non_ashare(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    out, code = _run(["buy", "--code", "AAPL", "--price", "1", "--qty", "1", "--account-file", acc], capsys)
    assert out["ok"] is False and out["error"].startswith("not_ashare")


def test_sell_without_position(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    out, _ = _run(["sell", "--code", "600519", "--price", "10", "--qty", "100", "--account-file", acc], capsys)
    assert out["ok"] is False and out["error"] == "insufficient_position"


def _read_ledger(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def test_buy_rejects_zero_and_negative_qty(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    # qty=0 之前会触发未捕获 ZeroDivisionError；现应走统一失败信封。
    out, code = _run(["buy", "--code", "600519", "--price", "10", "--qty", "0", "--account-file", acc], capsys)
    assert out["ok"] is False and out["error"] == "invalid_qty" and code == 1
    out, _ = _run(["buy", "--code", "600519", "--price", "10", "--qty", "-100", "--account-file", acc], capsys)
    assert out["ok"] is False and out["error"] == "invalid_qty"
    # 失败不得写出账本（保持「失败时账本不变」语义）。
    import os
    assert not os.path.exists(acc)


def test_buy_rejects_non_positive_price(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    out, _ = _run(["buy", "--code", "600519", "--price", "0", "--qty", "100", "--account-file", acc], capsys)
    assert out["ok"] is False and out["error"] == "invalid_price"
    out, _ = _run(["buy", "--code", "600519", "--price", "-5", "--qty", "100", "--account-file", acc], capsys)
    assert out["ok"] is False and out["error"] == "invalid_price"


def test_sell_rejects_non_positive_qty_without_polluting_ledger(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    _run(["buy", "--code", "600519", "--price", "10", "--qty", "100", "--account-file", acc], capsys)
    before = _read_ledger(acc)
    # 负 qty 之前会绕过 insufficient_position 反向增持；现应被拒。
    out, _ = _run(["sell", "--code", "600519", "--price", "10", "--qty", "-100", "--account-file", acc], capsys)
    assert out["ok"] is False and out["error"] == "invalid_qty"
    assert _read_ledger(acc) == before  # 账本未被污染


def test_sell_full_close_keeps_strategy_attribution(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    _run(["buy", "--code", "600519", "--price", "10", "--qty", "100", "--reason", "建仓", "--strategy", "dragon_head", "--account-file", acc], capsys)
    # 整仓卖出（清仓）时该笔成交不应丢失策略标签。
    _run(["sell", "--code", "600519", "--price", "11", "--qty", "100", "--reason", "止盈", "--account-file", acc], capsys)
    ledger = _read_ledger(acc)
    sell_trade = ledger["trades"][-1]
    assert sell_trade["action"] == "sell"
    assert sell_trade["strategy"] == "dragon_head"


def test_sell_explicit_strategy_overrides(tmp_path, capsys):
    acc = str(tmp_path / "acc.json")
    _run(["buy", "--code", "600519", "--price", "10", "--qty", "100", "--strategy", "dragon_head", "--account-file", acc], capsys)
    _run(["sell", "--code", "600519", "--price", "11", "--qty", "100", "--strategy", "event_driven", "--account-file", acc], capsys)
    ledger = _read_ledger(acc)
    assert ledger["trades"][-1]["strategy"] == "event_driven"


def test_mark_clears_stale_when_quote_missing(tmp_path, capsys, monkeypatch):
    """二次 mark 时某持仓取不到报价：其 last_mark/unrealized 应被显式置空，
    保证逐仓 unrealized 之和与 total_unrealized 一致。"""
    acc = str(tmp_path / "acc.json")
    _run(["buy", "--code", "601975", "--price", "4.0", "--qty", "10000", "--account-file", acc], capsys)
    _run(["buy", "--code", "600519", "--price", "10.0", "--qty", "100", "--account-file", acc], capsys)

    class _Q:
        def __init__(self, price):
            self.price = price

    class _MgrAll:
        def get_realtime_quote(self, code):
            return _Q(4.5) if code == "601975" else _Q(11.0)

    monkeypatch.setattr("data_provider.base.DataFetcherManager", _MgrAll)
    _run(["mark", "--account-file", acc], capsys)
    ledger = _read_ledger(acc)
    assert ledger["positions"]["600519"]["last_mark"] == pytest.approx(11.0)

    # 第二次 mark：600519 报价缺失。
    class _MgrPartial:
        def get_realtime_quote(self, code):
            return _Q(4.6) if code == "601975" else _Q(None)

    monkeypatch.setattr("data_provider.base.DataFetcherManager", _MgrPartial)
    out, _ = _run(["mark", "--account-file", acc], capsys)
    ledger = _read_ledger(acc)
    # 缺报价持仓不保留上一轮旧值。
    assert ledger["positions"]["600519"]["last_mark"] is None
    assert ledger["positions"]["600519"]["unrealized"] is None
    # 逐仓 unrealized 之和（忽略 None）== total_unrealized。
    per_pos_sum = sum(
        p["unrealized"] for p in ledger["positions"].values() if p.get("unrealized") is not None
    )
    assert per_pos_sum == pytest.approx(ledger["total_unrealized"])


def test_mark_persists_into_ledger(tmp_path, capsys, monkeypatch):
    acc = str(tmp_path / "acc.json")
    _run(["buy", "--code", "601975", "--price", "4.18", "--qty", "10000", "--account-file", acc], capsys)

    class _FakeQuote:
        price = 4.51

    class _FakeMgr:
        def get_realtime_quote(self, code):
            return _FakeQuote()

    monkeypatch.setattr("data_provider.base.DataFetcherManager", _FakeMgr)
    out, code = _run(["mark", "--account-file", acc], capsys)
    assert out["ok"] and code == 0
    assert out["data"]["total_unrealized"] == pytest.approx(3300.0)
    assert out["data"]["marked_at"]

    # 标记结果必须回写账本，供只读接口直接读取。
    with open(acc, encoding="utf-8") as fh:
        ledger = json.load(fh)
    pos = ledger["positions"]["601975"]
    assert pos["last_mark"] == pytest.approx(4.51)
    assert pos["unrealized"] == pytest.approx(3300.0)
    assert ledger["total_unrealized"] == pytest.approx(3300.0)
    assert ledger["marked_at"]
