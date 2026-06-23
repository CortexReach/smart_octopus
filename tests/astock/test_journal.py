import json, pytest
import scripts.astock.journal as jn

def _run(args, capsys):
    with pytest.raises(SystemExit) as ei:
        jn.main(args)
    return json.loads(capsys.readouterr().out), ei.value.code

def test_record_and_verify(tmp_path, capsys):
    jf = str(tmp_path / "j.jsonl")
    out, code = _run(["record","--payload",'{"code":"600519","dir":"watch","confidence":0.4}',"--journal-file",jf], capsys)
    assert out["ok"] and out["data"]["seq"] == 0 and code == 0
    out, _ = _run(["record","--payload",'{"code":"000001","dir":"eliminate","confidence":0.1}',"--journal-file",jf], capsys)
    assert out["data"]["seq"] == 1
    out, _ = _run(["verify","--journal-file",jf], capsys)
    assert out["ok"] and out["data"]["count"] == 2

def test_tamper_detected(tmp_path, capsys):
    jf = tmp_path / "j.jsonl"
    _run(["record","--payload",'{"a":1}',"--journal-file",str(jf)], capsys)
    _run(["record","--payload",'{"a":2}',"--journal-file",str(jf)], capsys)
    lines = jf.read_text(encoding="utf-8").splitlines()
    obj = json.loads(lines[0]); obj["payload"] = {"a":999}
    lines[0] = json.dumps(obj, ensure_ascii=False)
    jf.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out, _ = _run(["verify","--journal-file",str(jf)], capsys)
    assert out["ok"] is False and out["error"].startswith("chain_broken_at")


# --- _score_prediction 纯函数单测（不触网） ---

def test_score_long_hits_target():
    payload = {"view": "看多", "entry": 10.0, "target": 11.0, "stop": 9.0}
    bars = [
        {"high": 10.5, "low": 9.8, "close": 10.2},
        {"high": 11.2, "low": 10.6, "close": 11.0},  # high>=target 先命中
    ]
    assert jn._score_prediction(payload, bars) == "hit"

def test_score_long_hits_stop():
    payload = {"view": "看多", "entry": 10.0, "target": 11.0, "stop": 9.0}
    bars = [
        {"high": 10.2, "low": 8.9, "close": 9.0},  # low<=stop 先触发
        {"high": 11.5, "low": 10.0, "close": 11.2},
    ]
    assert jn._score_prediction(payload, bars) == "miss"

def test_score_short_hits_target():
    payload = {"view": "看空", "entry": 10.0, "target": 9.0, "stop": 11.0}
    bars = [
        {"high": 10.1, "low": 8.8, "close": 9.0},  # low<=target 命中
    ]
    assert jn._score_prediction(payload, bars) == "hit"

def test_score_no_target_uses_close_fallback():
    # 无 target，view 看多，走最后一根 close 兜底
    payload = {"view": "看多", "entry": 10.0, "stop": 8.0}
    bars = [
        {"high": 10.5, "low": 9.5, "close": 10.1},
        {"high": 10.8, "low": 9.9, "close": 10.7},  # close>entry → hit
    ]
    assert jn._score_prediction(payload, bars) == "hit"
    bars_miss = [
        {"high": 10.2, "low": 9.0, "close": 9.5},  # close<entry, 未触 stop → miss
    ]
    assert jn._score_prediction(payload, bars_miss) == "miss"

def test_score_empty_bars_returns_none():
    payload = {"view": "看多", "entry": 10.0, "target": 11.0}
    assert jn._score_prediction(payload, []) is None


# --- _cmd_score 真实逻辑（monkeypatch 注入合成 bars，断言不触网） ---

def test_cmd_score_writes_sidecar(tmp_path, capsys, monkeypatch):
    jf = str(tmp_path / "j.jsonl")
    # 三条预测：高置信命中、低置信未命中、plan（应跳过）
    _run(["record","--payload",
          '{"code":"600519","view":"看多","entry":10,"target":11,"stop":9,"confidence":0.7}',
          "--journal-file",jf], capsys)
    _run(["record","--payload",
          '{"code":"000001","view":"看多","entry":20,"target":22,"stop":18,"confidence":0.2}',
          "--journal-file",jf], capsys)
    _run(["record","--payload",
          '{"type":"plan","date":"2026-06-22","items":[]}',
          "--journal-file",jf], capsys)

    calls = {"n": 0}

    def fake_fetch(mgr, code, after_date, horizon):
        calls["n"] += 1
        assert horizon == 5
        if code == "600519":  # 命中 target
            return [
                {"high": 10.2, "low": 9.8, "close": 10.1},
                {"high": 10.5, "low": 10.0, "close": 10.3},
                {"high": 11.3, "low": 10.4, "close": 11.1},
                {"high": 11.5, "low": 11.0, "close": 11.4},
                {"high": 11.6, "low": 11.1, "close": 11.5},
            ]
        # 000001 触 stop
        return [
            {"high": 20.5, "low": 19.5, "close": 20.0},
            {"high": 20.2, "low": 17.5, "close": 18.0},
            {"high": 19.0, "low": 18.0, "close": 18.5},
            {"high": 19.5, "low": 18.5, "close": 19.0},
            {"high": 19.8, "low": 18.8, "close": 19.5},
        ]

    monkeypatch.setattr(jn, "_fetch_forward_bars", fake_fetch)
    # 断言不触网：DataFetcherManager 被构造但 get_daily_data 不应被调用
    # （_fetch_forward_bars 已被替换），因此只验证 fake_fetch 被调用两次。

    out, code = _run(["score","--journal-file",jf], capsys)
    assert code == 0 and out["ok"]
    data = out["data"]
    assert data["scored"] == 2
    assert data["pending"] == 0
    assert calls["n"] == 2  # plan 条目被跳过，只取了 2 次行情

    # sidecar 写出且内容正确
    sidecar = jn._scores_path(jf)
    import os, json as _json
    assert os.path.exists(sidecar)
    scores = _json.loads(open(sidecar, encoding="utf-8").read())
    assert scores["0"]["outcome"] == "hit"
    assert scores["1"]["outcome"] == "miss"
    assert scores["0"]["horizon"] == 5

    # 桶 hit_rate：高桶 1/1=1.0，低桶 0/1=0.0
    by_label = {b["label"]: b for b in data["buckets"]}
    assert by_label["高(0.6-1.0)"]["hits"] == 1
    assert by_label["高(0.6-1.0)"]["hit_rate"] == 1.0
    assert by_label["低(0-0.3)"]["hits"] == 0
    assert by_label["低(0-0.3)"]["hit_rate"] == 0.0
    assert by_label["中(0.3-0.6)"]["count"] == 0
    assert by_label["中(0.3-0.6)"]["hit_rate"] is None

def test_cmd_score_insufficient_bars_is_pending(tmp_path, capsys, monkeypatch):
    jf = str(tmp_path / "j.jsonl")
    _run(["record","--payload",
          '{"code":"600519","view":"看多","entry":10,"target":11,"stop":9,"confidence":0.7}',
          "--journal-file",jf], capsys)

    def short_fetch(mgr, code, after_date, horizon):
        return [{"high": 10.2, "low": 9.8, "close": 10.1}]  # 仅 1 根 < horizon

    monkeypatch.setattr(jn, "_fetch_forward_bars", short_fetch)
    out, code = _run(["score","--horizon","5","--journal-file",jf], capsys)
    assert out["ok"]
    assert out["data"]["scored"] == 0
    assert out["data"]["pending"] == 1
    assert out["data"]["sidecar"] is None
    # 数据不足时不写 sidecar
    import os
    assert not os.path.exists(jn._scores_path(jf))
