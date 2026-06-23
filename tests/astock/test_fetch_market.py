import json, pytest
import scripts.astock.fetch_market as fm

class _M:
    def get_market_stats(self): return {"up_count":3000,"down_count":1000}
    def get_sector_rankings(self, n=5): return ([{"name":"半导体","pct":3.1}], [{"name":"银行","pct":-1.0}])
    def get_main_indices(self, region="cn"): return [{"code":"000001","name":"上证","change_pct":0.5}]

def test_breadth(monkeypatch, capsys):
    monkeypatch.setattr(fm, "DataFetcherManager", lambda: _M())
    with pytest.raises(SystemExit) as ei:
        fm.main(["breadth"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["data"]["up_count"] == 3000 and ei.value.code == 0

def test_sectors_shape(monkeypatch, capsys):
    monkeypatch.setattr(fm, "DataFetcherManager", lambda: _M())
    with pytest.raises(SystemExit):
        fm.main(["sectors", "--n", "1"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and set(out["data"]) == {"leaders","laggards"}
    assert out["data"]["leaders"][0]["name"] == "半导体"

def _emit(monkeypatch, capsys, mgr, argv):
    monkeypatch.setattr(fm, "DataFetcherManager", lambda: mgr)
    with pytest.raises(SystemExit):
        fm.main(argv)
    return json.loads(capsys.readouterr().out)


def test_breadth_unavailable_on_all_sources_failed(monkeypatch, capsys):
    # 真实数据层在全源失败时返回空容器 {} 而非 None；空即应判 unavailable。
    class _Empty(_M):
        def get_market_stats(self):
            return {}
    out = _emit(monkeypatch, capsys, _Empty(), ["breadth"])
    assert out["ok"] and out["data"] is None and out["error"] == "unavailable"


def test_sectors_unavailable_on_empty_rankings(monkeypatch, capsys):
    class _Empty(_M):
        def get_sector_rankings(self, n=5):
            return ([], [])
    out = _emit(monkeypatch, capsys, _Empty(), ["sectors", "--n", "5"])
    assert out["ok"] and out["data"] is None and out["error"] == "unavailable"


def test_indices_unavailable_on_empty(monkeypatch, capsys):
    class _Empty(_M):
        def get_main_indices(self, region="cn"):
            return []
    out = _emit(monkeypatch, capsys, _Empty(), ["indices"])
    assert out["ok"] and out["data"] is None and out["error"] == "unavailable"
