"""Multi-factor adaptive trading strategies per asset class (v205-enhanced)."""
import numpy as np
import pandas as pd
from typing import Dict, List, Any

def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def _macd_hist(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.Series:
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd = ema_fast - ema_slow
    return macd - macd.ewm(span=signal, adjust=False).mean()

def _bb_percent_b(series: pd.Series, period: int = 20, std: float = 2.0) -> pd.Series:
    sma = series.rolling(period).mean()
    std_dev = series.rolling(period).std()
    upper = sma + std * std_dev
    lower = sma - std * std_dev
    return (series - lower) / (upper - lower).replace(0, np.nan)

def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
    return tr.rolling(period).mean()

def _adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    up = high.diff()
    down = -low.diff()
    plus_dm = np.where((up > down) & (up > 0), up, 0.0)
    minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    tr = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(period).mean()
    plus_di = 100 * pd.Series(plus_dm).rolling(period).mean() / atr
    minus_di = 100 * pd.Series(minus_dm).rolling(period).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.rolling(period).mean()

def _keltner_proxy(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 20, mult: float = 2.0) -> Dict[str, float]:
    ema = close.ewm(span=period, adjust=False).mean()
    atr = _atr(high, low, close, period)
    upper = ema + mult * atr
    lower = ema - mult * atr
    pos = (close.iloc[-1] - lower.iloc[-1]) / (upper.iloc[-1] - lower.iloc[-1]) if (upper.iloc[-1] - lower.iloc[-1]) else 0.5
    return {"position": float(pos), "width": float((upper.iloc[-1] - lower.iloc[-1]) / close.iloc[-1]) if close.iloc[-1] else 0}

def _williams_r(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    hh = high.rolling(period).max()
    ll = low.rolling(period).min()
    return -100 * (hh - close) / (hh - ll).replace(0, np.nan)

def _cci(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 20) -> pd.Series:
    tp = (high + low + close) / 3
    sma = tp.rolling(period).mean()
    mad = tp.rolling(period).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
    return (tp - sma) / (0.015 * mad.replace(0, np.nan))

def _ichimoku_proxy(high: pd.Series, low: pd.Series, close: pd.Series, tenkan: int = 9, kijun: int = 26) -> Dict[str, float]:
    tenkan_sen = (high.rolling(tenkan).max() + low.rolling(tenkan).min()) / 2
    kijun_sen = (high.rolling(kijun).max() + low.rolling(kijun).min()) / 2
    cloud_pos = (close.iloc[-1] - kijun_sen.iloc[-1]) / kijun_sen.iloc[-1] if kijun_sen.iloc[-1] else 0
    tenkan_kijun = (tenkan_sen.iloc[-1] - kijun_sen.iloc[-1]) / close.iloc[-1] if close.iloc[-1] else 0
    return {"cloud_pos": float(cloud_pos), "tenkan_kijun": float(tenkan_kijun)}

def _psar_proxy(high: pd.Series, low: pd.Series, close: pd.Series) -> float:
    if len(close) < 10:
        return 0.0
    direction = 1 if close.iloc[-1] > close.iloc[-10] else -1
    return float(direction * 0.5)

def _tsi(close: pd.Series, r: int = 25, s: int = 13) -> pd.Series:
    diff = close.diff()
    abs_diff = diff.abs()
    ema_diff = diff.ewm(span=r, adjust=False).mean().ewm(span=s, adjust=False).mean()
    ema_abs = abs_diff.ewm(span=r, adjust=False).mean().ewm(span=s, adjust=False).mean()
    return 100 * ema_diff / ema_abs.replace(0, np.nan)

def _supertrend_proxy(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 10, mult: float = 3.0) -> Dict[str, float]:
    atr = _atr(high, low, close, period)
    hl2 = (high + low) / 2
    upper = hl2 + mult * atr
    lower = hl2 - mult * atr
    direction = 1 if close.iloc[-1] > upper.iloc[-1] else (-1 if close.iloc[-1] < lower.iloc[-1] else 0)
    pos = (close.iloc[-1] - lower.iloc[-1]) / (upper.iloc[-1] - lower.iloc[-1]) if (upper.iloc[-1] - lower.iloc[-1]) else 0.5
    return {"direction": float(direction), "position": float(pos)}

def _donchian_proxy(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 20) -> Dict[str, float]:
    upper = high.rolling(period).max().iloc[-1]
    lower = low.rolling(period).min().iloc[-1]
    pos = (close.iloc[-1] - lower) / (upper - lower) if (upper - lower) else 0.5
    return {"position": float(pos), "width": float((upper - lower) / close.iloc[-1]) if close.iloc[-1] else 0}

def _stoch(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    hh = high.rolling(period).max()
    ll = low.rolling(period).min()
    return 100 * (close - ll) / (hh - ll).replace(0, np.nan)

def _mfi_proxy(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, period: int = 14) -> float:
    """Money Flow Index proxy."""
    if len(close) < period + 1:
        return 50.0
    tp = (high + low + close) / 3
    mf = tp * volume
    pos_mf = mf.where(tp > tp.shift(1), 0).rolling(period).sum()
    neg_mf = mf.where(tp < tp.shift(1), 0).rolling(period).sum()
    mfr = pos_mf / neg_mf.replace(0, np.nan)
    mfi = 100 - (100 / (1 + mfr))
    return float(mfi.iloc[-1]) if not np.isnan(mfi.iloc[-1]) else 50.0

def _obv_proxy(close: pd.Series, volume: pd.Series) -> float:
    """On-Balance Volume proxy normalized."""
    if len(close) < 2:
        return 0.0
    direction = np.sign(close.diff()).fillna(0)
    obv = (direction * volume).cumsum()
    recent = obv.iloc[-1] - obv.iloc[-20] if len(obv) > 20 else obv.iloc[-1]
    return float(np.tanh(recent / volume.mean() / 10)) if volume.mean() else 0.0

def _ha_direction_proxy(open_p: pd.Series, high: pd.Series, low: pd.Series, close: pd.Series) -> float:
    """Heikin-Ashi direction proxy."""
    if len(close) < 2:
        return 0.0
    ha_close = (open_p + high + low + close) / 4
    ha_open = (open_p.shift(1) + close.shift(1)) / 2
    direction = 1 if ha_close.iloc[-1] > ha_open.iloc[-1] else -1
    return float(direction * 0.6)

def _multi_horizon_trend(close: pd.Series, regime: str, asset_class: str) -> Dict[str, float]:
    periods = [5, 10, 20, 50, 100, 200]
    trends = {}
    base_weight = 1.0
    if regime == "trending":
        base_weight = 1.35
    elif regime == "high_vol":
        base_weight = 0.65
    elif asset_class in ("high_vol", "meme"):
        base_weight = 0.8
    for p in periods:
        if len(close) > p:
            sma = close.rolling(p).mean().iloc[-1]
            ema = close.ewm(span=p).mean().iloc[-1]
            trends[f"sma_{p}"] = (close.iloc[-1] - sma) / sma * base_weight if sma != 0 else 0
            trends[f"ema_{p}"] = (close.iloc[-1] - ema) / ema * base_weight if ema != 0 else 0
        else:
            trends[f"sma_{p}"] = 0
            trends[f"ema_{p}"] = 0
    return trends

def _regime(df: pd.DataFrame) -> str:
    atr = _atr(df["high"], df["low"], df["close"]).iloc[-1]
    atr_pct = atr / df["close"].iloc[-1] if df["close"].iloc[-1] != 0 else 0
    ret_vol = df["close"].pct_change().std()
    adx_val = _adx(df["high"], df["low"], df["close"]).iloc[-1]
    if atr_pct > 0.04 or ret_vol > 0.03:
        return "high_vol"
    if adx_val > 25 and atr_pct > 0.015:
        return "volatile_trending"
    if adx_val > 20:
        return "trending"
    return "ranging"

def generate_signals(df: pd.DataFrame, asset_class: str = "major") -> List[Dict[str, Any]]:
    """Generate multi-factor adaptive signals for the given asset class."""
    if len(df) < 50:
        return []
    close = df["close"]
    high = df["high"]
    low = df["low"]
    volume = df["volume"]
    open_p = df["open"]

    rsi = _rsi(close).iloc[-1]
    macd_h = _macd_hist(close).iloc[-1]
    bb_b = _bb_percent_b(close).iloc[-1]
    atr = _atr(high, low, close).iloc[-1]
    adx = _adx(high, low, close).iloc[-1]
    kelt = _keltner_proxy(high, low, close)
    will_r = _williams_r(high, low, close).iloc[-1]
    cci_val = _cci(high, low, close).iloc[-1]
    ichi = _ichimoku_proxy(high, low, close)
    psar = _psar_proxy(high, low, close)
    tsi_val = _tsi(close).iloc[-1]
    st = _supertrend_proxy(high, low, close)
    don = _donchian_proxy(high, low, close)
    stoch_val = _stoch(high, low, close).iloc[-1]
    mfi = _mfi_proxy(high, low, close, volume)
    obv = _obv_proxy(close, volume)
    ha_dir = _ha_direction_proxy(open_p, high, low, close)

    regime = _regime(df)
    mh = _multi_horizon_trend(close, regime, asset_class)

    weights = {
        "major": {"trend": 0.34, "mom": 0.20, "vol": 0.13, "mean": 0.15, "volume": 0.18},
        "high_vol": {"trend": 0.12, "mom": 0.42, "vol": 0.18, "mean": 0.10, "volume": 0.18},
        "meme": {"trend": 0.09, "mom": 0.45, "vol": 0.18, "mean": 0.10, "volume": 0.18},
        "stable": {"trend": 0.08, "mom": 0.08, "vol": 0.10, "mean": 0.48, "volume": 0.26},
        "perp": {"trend": 0.30, "mom": 0.20, "vol": 0.18, "mean": 0.14, "volume": 0.18},
        "defi": {"trend": 0.25, "mom": 0.25, "vol": 0.16, "mean": 0.15, "volume": 0.19},
        "layer2": {"trend": 0.27, "mom": 0.23, "vol": 0.16, "mean": 0.16, "volume": 0.18},
    }.get(asset_class, {"trend": 0.23, "mom": 0.23, "vol": 0.18, "mean": 0.18, "volume": 0.18})

    score = 0.0
    score += weights["trend"] * np.tanh(mh.get("sma_20", 0) * 10 + mh.get("ema_20", 0) * 8 + (adx - 25) / 20 + ichi["cloud_pos"] * 5 + psar * 0.3 + (kelt["position"] - 0.5) * 2 + st["direction"] * 0.4 + (don["position"] - 0.5) * 1.5 + ha_dir * 0.5)
    score += weights["mom"] * np.tanh((rsi - 50) / 20 + macd_h * 5 + (will_r + 50) / 50 + cci_val / 100 + tsi_val / 50 + (stoch_val - 50) / 50 + (mfi - 50) / 50)
    score += weights["vol"] * np.tanh((0.02 - atr / close.iloc[-1]) * 20 if close.iloc[-1] else 0 - kelt["width"] * 5 - don["width"] * 3)
    score += weights["mean"] * np.tanh((0.5 - bb_b) * 2 - (kelt["position"] - 0.5) * 1.5 - (don["position"] - 0.5) * 1.2)
    vol_z = (volume.iloc[-1] - volume.mean()) / volume.std() if volume.std() else 0
    score += weights["volume"] * np.tanh(vol_z + obv * 0.8)

    z_ret = (close.pct_change().iloc[-1] - close.pct_change().mean()) / close.pct_change().std() if close.pct_change().std() else 0
    if abs(z_ret) > 2.5 or abs(kelt["position"] - 0.5) > 0.4 or abs(will_r) > 80 or abs(cci_val) > 150 or abs(ichi["cloud_pos"]) > 0.08 or abs(tsi_val) > 40 or abs(st["direction"]) > 0 or abs(don["position"] - 0.5) > 0.4 or abs(stoch_val - 50) > 40 or abs(mfi - 50) > 30 or abs(obv) > 0.7:
        score *= 0.40

    thresh = 0.15
    if regime == "high_vol":
        thresh = 0.25
    elif regime == "trending":
        thresh = 0.10
    if asset_class in ("high_vol", "meme"):
        thresh += 0.05

    signal = "hold"
    if score > thresh:
        signal = "buy"
    elif score < -thresh:
        signal = "sell"

    reason = f"regime={regime}, score={score:.3f}, adx={adx:.1f}, kelt_pos={kelt['position']:.2f}, st_dir={st['direction']:.1f}, don_pos={don['position']:.2f}, stoch={stoch_val:.1f}, mfi={mfi:.1f}, obv={obv:.2f}, ha={ha_dir:.1f}"

    return [{
        "timestamp": str(df["timestamp"].iloc[-1]),
        "asset_class": asset_class,
        "signal": signal,
        "score": float(score),
        "regime": regime,
        "indicators": {
            "rsi": float(rsi) if not np.isnan(rsi) else 0,
            "macd_hist": float(macd_h) if not np.isnan(macd_h) else 0,
            "bb_percent_b": float(bb_b) if not np.isnan(bb_b) else 0.5,
            "adx": float(adx) if not np.isnan(adx) else 0,
            "keltner_pos": float(kelt["position"]),
            "williams_r": float(will_r) if not np.isnan(will_r) else 0,
            "cci": float(cci_val) if not np.isnan(cci_val) else 0,
            "ichi_cloud": float(ichi["cloud_pos"]),
            "psar": float(psar),
            "tsi": float(tsi_val) if not np.isnan(tsi_val) else 0,
            "supertrend_dir": float(st["direction"]),
            "donchian_pos": float(don["position"]),
            "stoch": float(stoch_val) if not np.isnan(stoch_val) else 50,
            "mfi": float(mfi),
            "obv_proxy": float(obv),
            "ha_dir": float(ha_dir),
        },
        "reason": reason,
        "version": "205-enhanced"
    }]
