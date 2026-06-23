import json, pytest
from scripts.astock import _common as C

def test_normalize_and_ashare_guard():
    assert C.is_ashare("600519") is True
    assert C.is_ashare("sh600519") is True
    assert C.is_ashare("000001") is True
    assert C.is_ashare("AAPL") is False
    assert C.is_ashare("hk00700") is False

def test_envelope_ok_shape():
    env = C.envelope(ok=True, tool="t", code="600519", data={"a": 1}, source="akshare")
    assert env["ok"] and env["tool"] == "t" and env["code"] == "600519"
    assert env["data"] == {"a": 1} and env["source"] == "akshare"
    assert env["error"] is None and "generated_at" in env

def test_assert_ashare_rejects(capsys):
    with pytest.raises(SystemExit) as ei:
        C.assert_ashare("AAPL", tool="get_daily_history")
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["error"].startswith("not_ashare")
    assert ei.value.code == 1

def test_df_records_nan_becomes_none_and_serializes():
    import pandas as pd
    df = pd.DataFrame({"a": [1.0, float("nan")], "b": ["x", None]})
    recs = C.df_records(df)
    assert recs[1]["a"] is None and recs[1]["b"] is None
    # 必须能序列化成合法 JSON（不含 NaN 字面量）
    text = json.dumps(recs, default=C._json_default)
    assert "NaN" not in text
    assert json.loads(text)[1]["a"] is None
