"""Offline unit + contract tests for the vendored inksift package.

No network: pure functions + the contract surface (get_status / list_strategies / error paths)
+ screen() driven through a fully mocked Feed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import inksift
import inksift.octopus_adapter as adapter
from inksift.factors.indicators import add_indicators, limit_rate_for
from inksift.factors.terminal import detect_terminal_signal
from inksift.strategies.anomaly_pullback import post_anomaly_pullback
from inksift.catalyst.scoring import CatalystEvent, score_event
from inksift.catalyst.safety import assess_safety
from inksift.schemas import Candidate
import inksift.hotspot as hotspot


# --------------------------------------------------------------------------- contract
def test_get_status_shape():
    s = adapter.get_status()
    assert s["available"] is True
    assert s["contract_version"] == inksift.CONTRACT_VERSION
    assert s["strategy_count"] >= 4
    assert s["supported_markets"] == ["cn"]


def test_list_strategies_shape():
    strategies = adapter.list_strategies()
    ids = {s["id"] for s in strategies}
    assert {"anomaly_pullback", "terminal_reversal", "limit_up_ladder", "catalyst_event"} <= ids
    for s in strategies:
        assert set(s) >= {"id", "name", "title", "description", "category", "tags", "market_scope", "market"}
        assert s["market_scope"] == ["cn"]


def test_screen_unknown_strategy_raises_valueerror():
    with pytest.raises(ValueError):
        adapter.screen("does_not_exist", market="cn")


def test_screen_unsupported_market_raises_valueerror():
    with pytest.raises(ValueError):
        adapter.screen("anomaly_pullback", market="us")


# --------------------------------------------------------------------------- factors
def _series(closes, vols):
    idx = pd.bdate_range("2026-01-01", periods=len(closes))
    df = pd.DataFrame({"open": closes, "high": np.array(closes) * 1.01,
                       "low": np.array(closes) * 0.99, "close": closes, "volume": vols,
                       "amount": np.array(closes) * np.array(vols) * 100}, index=idx)
    df["symbol"] = "600000.SH"
    df.index.name = "datetime"
    return df


def test_limit_rate_board_aware():
    assert limit_rate_for("600000.SH") == 0.10
    assert limit_rate_for("300750.SZ") == 0.20
    assert limit_rate_for("688111.SH") == 0.20
    assert limit_rate_for("830799.BJ") == 0.30


def test_add_indicators_detects_limit_up():
    closes = [10.0, 11.0]  # +10% -> limit up
    df = _series(closes, [1e7, 2e7])
    ind = add_indicators(df, ma_period=1)
    assert bool(ind["is_zt"].iloc[-1]) is True


def test_post_anomaly_pullback_recall():
    closes = np.r_[np.linspace(8.0, 8.8, 47), [8.8 * 1.10], np.full(22, 9.5)]
    vols = np.r_[np.full(47, 1.0e7), [3.0e7], np.full(22, 7.0e6)]
    res = post_anomaly_pullback(_series(closes, vols), symbol="600000.SH")
    assert res is not None
    assert res["score"] > 0 and res["vol_ratio"] < 1.0


def test_terminal_signal_double_shrink():
    close = np.r_[np.full(20, 5.0), np.linspace(5.0, 10.0, 20), np.full(16, 9.6), np.full(4, 9.55)]
    vol = np.r_[np.full(20, 1e7), np.linspace(1e7, 5e7, 20), np.linspace(4e7, 1.2e7, 16), np.full(4, 9e6)]
    idx = pd.date_range("2024-01-07", periods=len(close), freq="W")
    df = pd.DataFrame({"open": close * 0.999, "high": close * 1.012, "low": close * 0.99,
                       "close": close, "volume": vol, "amount": close * vol * 100}, index=idx)
    df["symbol"] = "600519.SH"
    res = detect_terminal_signal(df, period="1w")
    assert res is not None
    assert res["form"] in ("double_shrink", "double_flat")


# --------------------------------------------------------------------------- catalyst
def test_score_event_type3_triggers():
    r = score_event(CatalystEvent(event_type=3, subtypes={"base_contract": True, "super_order": True}))
    assert r.triggered is True and r.score == 4 and r.grade == "普通"


def test_score_event_beat_strength_bonus():
    r = score_event(CatalystEvent(event_type=1, subtypes={"beat": 0.6}))
    assert r.score == 5 and r.pos_factor >= 1.3


def test_score_event_unknown_type_raises():
    with pytest.raises(ValueError):
        score_event(CatalystEvent(event_type=99, subtypes={"x": True}))


def test_safety_gates():
    assert assess_safety(0.10, 0.05).decision == "可买入"
    assert assess_safety(0.25, 0.05).decision == "放弃"
    assert assess_safety(0.10, 0.20).decision == "暂不推荐"
    assert assess_safety(0.10, 0.05, rumor_driven=True).decision == "暂不推荐"
    assert assess_safety(0.10, 0.05, consecutive_limit=True).decision == "观察打板"


# --------------------------------------------------------------------------- schemas
def test_candidate_to_dict_has_contract_keys():
    c = Candidate(code="600000.SH", name="X", screen_score=1.5, reason="r")
    d = c.to_dict()
    for key in ("code", "name", "score", "screen_score", "reason", "ranking_reason",
                "risk_level", "risk_flags", "factor_scores", "llm_score", "llm_thesis", "raw"):
        assert key in d
    assert d["score"] == 1.5


# --------------------------------------------------------------------------- hotspot
class _FakeProvider:
    def __init__(self, rows):
        self._rows = rows

    def hotspot_rows(self, top=12):
        return self._rows


def test_discover_hotspots_scores_and_ranks(tmp_path):
    hp = tmp_path / "hist.jsonl"
    cp = tmp_path / "cache.json"
    prov = _FakeProvider([
        {"topic": "固态电池", "change_pct": 4.5, "leaders": ["宁德时代"], "up_count": 18},
        {"topic": "AI算力", "change_pct": 3.1, "leaders": ["浪潮信息"], "up_count": 25},
    ])
    res = hotspot.discover_hotspots(provider=prov, top=5, history_path=str(hp), fallback_cache_path=str(cp))
    assert len(res) == 2
    assert res[0]["heat_score"] >= res[1]["heat_score"]
    assert res[0]["stage"] == "初次异动"
    assert res.fallback_used is False


def test_discover_hotspots_fallback_to_cache(tmp_path):
    hp = tmp_path / "hist.jsonl"
    cp = tmp_path / "cache.json"
    hotspot.discover_hotspots(provider=_FakeProvider([{"topic": "X", "change_pct": 2.0}]),
                              top=5, history_path=str(hp), fallback_cache_path=str(cp))

    class _Bad:
        def hotspot_rows(self, top=12):
            raise RuntimeError("down")

    res = hotspot.discover_hotspots(provider=_Bad(), top=5, history_path=str(hp),
                                    fallback_cache_path=str(cp))
    assert res.fallback_used is True and res.stale is True and len(res) >= 1
    assert res.source_errors
