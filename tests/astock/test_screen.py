import json, pytest
import scripts.astock.screen as sc
import scripts.astock.search_news as sn

class _M:
    def get_limit_up_pool(self, date=None, n=20): return [{"code":"600519","name":"贵州茅台"}]
    def get_sector_rankings(self, n=5): return ([{"name":"半导体"}], [{"name":"银行"}])

def test_limit_up(monkeypatch, capsys):
    monkeypatch.setattr(sc, "DataFetcherManager", lambda: _M())
    with pytest.raises(SystemExit) as ei:
        sc.main(["limit_up", "--n", "5"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["data"][0]["code"] == "600519" and ei.value.code == 0

def test_sector_leaders(monkeypatch, capsys):
    monkeypatch.setattr(sc, "DataFetcherManager", lambda: _M())
    with pytest.raises(SystemExit):
        sc.main(["sector_leaders", "--n", "1"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["data"][0]["name"] == "半导体"

def test_sector_leaders_unavailable_on_all_sources_failed(monkeypatch, capsys):
    # 真实数据层全源失败返回 ([], [])，并非 None；空领涨即应判 unavailable。
    class _Empty(_M):
        def get_sector_rankings(self, n=5):
            return ([], [])
    monkeypatch.setattr(sc, "DataFetcherManager", lambda: _Empty())
    with pytest.raises(SystemExit):
        sc.main(["sector_leaders", "--n", "5"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["data"] == [] and out["error"] == "unavailable"


def test_concept_leaders_unavailable_on_all_sources_failed(monkeypatch, capsys):
    class _Empty(_M):
        def get_concept_rankings(self, n=5):
            return ([], [])
    monkeypatch.setattr(sc, "DataFetcherManager", lambda: _Empty())
    with pytest.raises(SystemExit):
        sc.main(["concept_leaders", "--n", "5"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["data"] == [] and out["error"] == "unavailable"


def test_news_degrades_gracefully(capsys):
    with pytest.raises(SystemExit) as ei:
        sn.main(["search_stock_news", "--code", "600519"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True and out["data"]["articles"] == []
    assert ei.value.code == 0

def test_news_rejects_non_ashare(capsys):
    with pytest.raises(SystemExit):
        sn.main(["search_stock_news", "--code", "AAPL"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["error"].startswith("not_ashare")
