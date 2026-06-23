"""末端反转信号 (量价双缩双平) — large-timeframe terminal-form detection.

Ported from liuqiyi ``analysis/terminal_forms`` + ``analysis/terminal_signal`` (the
deterministic "tr" route; the放量异动反转 "av" route is intentionally omitted to keep the
package self-contained). Detects quiet, shrunk, flat platforms after a steep anomaly run-up —
a pre-breakout terminal state, never an already-launched rebound. Recall only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Form thresholds (match liuqiyi terminal_forms)
BODY_MAX = 0.025
SMALL_BODY_RATIO_MIN = 0.7
SMALL_BODY_SINGLE = 0.03
CLOSE_RANGE_MAX_DOUBLE_SHRINK = 0.03
SHRINK_MAX = 0.55
SHRINK_WEAK = 0.70
SHRINK_DOUBLE = 0.50
VOLCV_MAX = 0.35
NEWLOW_TOL = 0.03
LAST_BODY_MAX_DOUBLE_SHRINK = 0.01

# Signal thresholds
QUIET_WEEK, ACTIVE_WEEK = 4, 40
QUIET_MONTH, ACTIVE_MONTH = 3, 24
CLOSE_RANGE_MAX_WEEK = 0.04
CLOSE_RANGE_MAX_MONTH = 0.05
QUIET_VOL_PCT = 0.30
AMP_MIN = 0.45
RISE_MIN = 0.60
SLOPE_MAX_WEEK = 0.01
SLOPE_MAX_MONTH = 0.015
KEY_LEVEL_TOL = 0.08
SPIKE_FRAC = 1.0 / 3.0
SPIKE_SHARE_MIN = 0.6


def detect_terminal_forms(tail: pd.DataFrame, prior: pd.DataFrame, *,
                          close_range_max: float, slope_max: float,
                          body_max: float = BODY_MAX, shrink_max: float = SHRINK_MAX,
                          volcv_max: float = VOLCV_MAX,
                          small_body_single: float = SMALL_BODY_SINGLE) -> dict | None:
    closes = tail["close"].to_numpy(dtype=float)
    opens = tail["open"].to_numpy(dtype=float)
    quiet = len(tail)
    close_mean = float(closes.mean())
    if close_mean <= 0:
        return None

    body = float((tail["close"] - tail["open"]).abs().mean()) / close_mean
    with np.errstate(divide="ignore", invalid="ignore"):
        small_ratio = float(np.mean(
            np.abs(closes - opens) / np.where(opens != 0, opens, np.nan) <= small_body_single))
    if not (body <= body_max and small_ratio >= SMALL_BODY_RATIO_MIN):
        return None

    c_min, c_max = float(closes.min()), float(closes.max())
    close_range = (c_max - c_min) / close_mean

    vol_tail = float(tail["volume"].mean())
    vol_prior = float(prior["volume"].mean())
    # NaN volume (e.g. all-NaN tail) slips past `<= 0`; reject it so vol_cv/vol_shrink stay finite.
    if vol_prior <= 0 or vol_tail <= 0 or np.isnan(vol_prior) or np.isnan(vol_tail):
        return None
    vol_shrink = vol_tail / vol_prior
    vol_cv = float(tail["volume"].std()) / vol_tail
    vol_peak = float(prior["volume"].max())
    shrink_vs_peak = vol_tail / vol_peak if vol_peak > 0 else 1.0
    prev_bar_vol = float(prior["volume"].iloc[-1])
    shrink_vs_prev = vol_tail / prev_bar_vol if prev_bar_vol > 0 else 1.0

    prior_low = float(prior["low"].min())
    x = np.arange(quiet, dtype=float)
    slope = float(np.polyfit(x, closes, 1)[0]) if quiet >= 2 else 0.0
    flat_slope = abs(slope) / close_mean <= slope_max
    drifting_down = (slope < 0) and (not flat_slope)
    monotone_down = bool(np.all(np.diff(closes) <= 1e-9))
    makes_newlow = c_min < prior_low * (1 - NEWLOW_TOL)
    last_body = abs(closes[-1] - opens[-1]) / opens[-1] if opens[-1] != 0 else 1.0

    price_flat = close_range <= close_range_max
    vol_flat = vol_cv <= volcv_max
    shrunk = vol_shrink <= shrink_max
    shrink_weak = shrink_max < vol_shrink <= SHRINK_WEAK
    shrink_ok = shrunk or shrink_weak

    form = None
    tradable = True
    if price_flat and flat_slope and not makes_newlow:
        if vol_flat and shrunk:
            double_basis_ok = (shrink_vs_peak <= SHRINK_DOUBLE) or (shrink_vs_prev <= SHRINK_DOUBLE)
            if (double_basis_ok and close_range <= CLOSE_RANGE_MAX_DOUBLE_SHRINK
                    and last_body <= LAST_BODY_MAX_DOUBLE_SHRINK):
                form = "double_shrink"
            else:
                form = "double_flat"
        elif vol_flat and shrink_weak:
            form = "double_flat_weak"
        elif (not vol_flat) and shrink_ok:
            form = "price_flat_vol_unstable"
            tradable = False
        else:
            return None
    elif makes_newlow:
        if price_flat and vol_flat and shrunk and flat_slope and not monotone_down:
            form = "breakout_washout_terminal"
            tradable = False
        else:
            return None
    elif (drifting_down or monotone_down) and not makes_newlow:
        if vol_flat and shrink_ok and monotone_down:
            form = "vol_flat_price_drift"
            tradable = False
        else:
            return None
    else:
        return None

    return {
        "form": form, "tradable": tradable,
        "body": round(body, 4), "small_body_ratio": round(small_ratio, 3),
        "close_range": round(close_range, 4), "vol_shrink": round(vol_shrink, 3),
        "shrink_vs_peak": round(shrink_vs_peak, 3), "vol_cv": round(vol_cv, 3),
        "slope_norm": round(abs(slope) / close_mean, 4),
        "flat_not_shrink": form == "double_flat_weak",
    }


def _period_params(period: str) -> dict:
    if period == "1M":
        return {"quiet": QUIET_MONTH, "active": ACTIVE_MONTH,
                "close_range_max": CLOSE_RANGE_MAX_MONTH, "slope_max": SLOPE_MAX_MONTH, "long_n": 48}
    return {"quiet": QUIET_WEEK, "active": ACTIVE_WEEK,
            "close_range_max": CLOSE_RANGE_MAX_WEEK, "slope_max": SLOPE_MAX_WEEK, "long_n": 200}


def detect_terminal_signal(df: pd.DataFrame, *, period: str = "1w", quiet: int | None = None,
                           active: int | None = None, body_max: float = BODY_MAX,
                           close_range_max: float | None = None, shrink_max: float = SHRINK_MAX,
                           volcv_max: float = VOLCV_MAX, amp_min: float = AMP_MIN,
                           rise_min: float = RISE_MIN, slope_max: float | None = None) -> dict | None:
    pp = _period_params(period)
    quiet = pp["quiet"] if quiet is None else quiet
    active = pp["active"] if active is None else active
    close_range_max = pp["close_range_max"] if close_range_max is None else close_range_max
    slope_max = pp["slope_max"] if slope_max is None else slope_max
    long_n = pp["long_n"]

    if len(df) < quiet + active:
        return None

    tail = df.iloc[-quiet:]
    prior = df.iloc[-(quiet + active):-quiet]

    closes = tail["close"].to_numpy(dtype=float)
    close_mean = float(closes.mean())
    if close_mean <= 0:
        return None
    vol_tail = float(tail["volume"].mean())

    prior_low = float(prior["low"].min())
    prior_high = float(prior["high"].max())
    if prior_low <= 0:
        return None
    prior_amp = (prior_high - prior_low) / prior_low

    p_low = prior["low"].to_numpy(dtype=float)
    p_high = prior["high"].to_numpy(dtype=float)
    cummin_low = np.minimum.accumulate(p_low)
    runup = p_high / cummin_low - 1.0
    max_runup = float(runup.max())

    win = max(int(active * SPIKE_FRAC), 2)
    if win > active:  # window wider than the prior segment -> can't measure a sub-window spike
        return None
    best_sub = 0.0
    for i in range(active - win + 1):
        seg_low = float(p_low[i:i + win].min())
        seg_high = float(p_high[i:i + win].max())
        if seg_low > 0:
            best_sub = max(best_sub, seg_high / seg_low - 1.0)
    spike_share = best_sub / max_runup if max_runup > 0 else 0.0
    is_spike = (max_runup >= rise_min) and (spike_share >= SPIKE_SHARE_MIN)

    win_df = df.iloc[-min(long_n, len(df)):]
    lo_lng = float(win_df["low"].min())
    hi_lng = float(win_df["high"].max())
    long_pos = (close_mean - lo_lng) / (hi_lng - lo_lng) if hi_lng > lo_lng else 0.5
    high_risk = long_pos > 0.70
    pos = (close_mean - prior_low) / (prior_high - prior_low) if prior_high > prior_low else 0.5

    taper_seq = np.concatenate([prior["volume"].to_numpy(dtype=float)[-win:],
                                tail["volume"].to_numpy(dtype=float)])
    diffs = np.diff(taper_seq)
    taper_score = float(np.mean(diffs <= 0)) if len(diffs) else 0.0
    all_vol = df["volume"].to_numpy(dtype=float)[-(quiet + active):]
    tail_min_vol = float(tail["volume"].min())
    rank = int(np.sum(all_vol <= tail_min_vol + 1e-9))
    near_trough = rank <= 2
    q_low_thr = float(np.quantile(prior["volume"].to_numpy(dtype=float), QUIET_VOL_PCT))
    is_floor_vol = vol_tail <= q_low_thr
    start_price = float(cummin_low[int(np.argmax(runup))])
    at_key_level = abs(close_mean - start_price) / close_mean <= KEY_LEVEL_TOL if close_mean > 0 else False

    if not (prior_amp >= amp_min and is_spike):
        return None

    fm = detect_terminal_forms(tail, prior, close_range_max=close_range_max, slope_max=slope_max,
                               body_max=body_max, shrink_max=shrink_max, volcv_max=volcv_max)
    if fm is None:
        return None
    form = fm["form"]

    base = ((1 - fm["close_range"] / close_range_max)
            + (1 - fm["body"] / body_max)
            + (1 - min(fm["vol_shrink"], 1.0))
            + (1 - fm["vol_cv"] / volcv_max)
            + min(prior_amp, 2.0) / 2.0)
    bonus = (taper_score + (0.5 if near_trough else 0.0)
             + (0.3 if is_floor_vol else 0.0) + (0.3 if at_key_level else 0.0))
    form_w = {"double_shrink": 1.0, "double_flat": 0.0, "double_flat_weak": -0.3,
              "breakout_washout_terminal": -1.0, "price_flat_vol_unstable": -1.5,
              "vol_flat_price_drift": -1.5}.get(form, 0.0)
    score = base + bonus + form_w - (0.5 if high_risk else 0.0)

    last = df.iloc[-1]
    return {
        "symbol": str(last.get("symbol", "")), "period": period, "form": form,
        "tradable": fm["tradable"],
        "last_date": (df.index[-1].date().isoformat() if hasattr(df.index[-1], "date") else str(df.index[-1])),
        "last_close": round(float(last["close"]), 3),
        "close_range": fm["close_range"], "vol_shrink": fm["vol_shrink"], "vol_cv": fm["vol_cv"],
        "prior_amp": round(prior_amp, 3), "max_runup": round(max_runup, 3),
        "long_pos_in_range": round(long_pos, 3), "high_risk": bool(high_risk),
        "near_trough": bool(near_trough), "taper_score": round(taper_score, 3),
        "pos_in_range": round(pos, 3), "score": round(float(score), 3),
    }


__all__ = ["detect_terminal_forms", "detect_terminal_signal"]
