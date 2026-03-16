"""策略常用技术指标函数。"""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, window: int) -> pd.Series:
    """简单移动平均线。"""

    return series.rolling(window=window, min_periods=window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    """指数移动平均线。"""

    return series.ewm(span=span, adjust=False).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    """真实波幅。

    ATR、DMI、Supertrend 等指标都依赖 TR。
    这里抽成公共函数，避免各策略重复计算且口径不一致。
    """

    prev_close = df["adj_close"].shift(1)
    ranges = pd.concat(
        [
            df["adj_high"] - df["adj_low"],
            (df["adj_high"] - prev_close).abs(),
            (df["adj_low"] - prev_close).abs(),
        ],
        axis=1,
    )
    return ranges.max(axis=1)


def atr(df: pd.DataFrame, window: int) -> pd.Series:
    """平均真实波幅。"""

    return true_range(df).rolling(window=window, min_periods=window).mean()


def macd(series: pd.Series, fast: int, slow: int, signal: int) -> tuple[pd.Series, pd.Series, pd.Series]:
    """MACD 指标三元组。"""

    dif = ema(series, fast) - ema(series, slow)
    dea = ema(dif, signal)
    hist = dif - dea
    return dif, dea, hist


def rsi(series: pd.Series, window: int) -> pd.Series:
    """RSI 指标。"""

    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / window, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / window, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def bollinger_bands(series: pd.Series, window: int, std_factor: float) -> tuple[pd.Series, pd.Series, pd.Series]:
    """布林带中轨、上轨、下轨。"""

    middle = sma(series, window)
    std = series.rolling(window=window, min_periods=window).std()
    upper = middle + std_factor * std
    lower = middle - std_factor * std
    return middle, upper, lower


def stochastic_kdj(df: pd.DataFrame, window: int, smooth: int) -> tuple[pd.Series, pd.Series, pd.Series]:
    """KDJ 指标。"""

    lowest_low = df["adj_low"].rolling(window=window, min_periods=window).min()
    highest_high = df["adj_high"].rolling(window=window, min_periods=window).max()
    rsv = (df["adj_close"] - lowest_low) / (highest_high - lowest_low).replace(0, np.nan) * 100
    k = rsv.ewm(alpha=1 / smooth, adjust=False).mean()
    d = k.ewm(alpha=1 / smooth, adjust=False).mean()
    j = 3 * k - 2 * d
    return k, d, j


def cci(df: pd.DataFrame, window: int) -> pd.Series:
    """CCI 指标。"""

    typical = (df["adj_high"] + df["adj_low"] + df["adj_close"]) / 3
    moving = typical.rolling(window=window, min_periods=window).mean()
    mad = (typical - moving).abs().rolling(window=window, min_periods=window).mean()
    return (typical - moving) / (0.015 * mad.replace(0, np.nan))


def williams_r(df: pd.DataFrame, window: int) -> pd.Series:
    """威廉指标。"""

    highest_high = df["adj_high"].rolling(window=window, min_periods=window).max()
    lowest_low = df["adj_low"].rolling(window=window, min_periods=window).min()
    return -100 * (highest_high - df["adj_close"]) / (highest_high - lowest_low).replace(0, np.nan)


def obv(df: pd.DataFrame) -> pd.Series:
    """OBV 指标。"""

    direction = np.sign(df["adj_close"].diff().fillna(0))
    return (direction * df["vol"]).cumsum()


def mfi(df: pd.DataFrame, window: int) -> pd.Series:
    """MFI 资金流量指标。"""

    typical_price = (df["adj_high"] + df["adj_low"] + df["adj_close"]) / 3
    money_flow = typical_price * df["vol"]
    positive = money_flow.where(typical_price.diff() > 0, 0.0)
    negative = money_flow.where(typical_price.diff() < 0, 0.0).abs()
    pos_sum = positive.rolling(window=window, min_periods=window).sum()
    neg_sum = negative.rolling(window=window, min_periods=window).sum()
    ratio = pos_sum / neg_sum.replace(0, np.nan)
    return 100 - (100 / (1 + ratio))


def adx(df: pd.DataFrame, window: int) -> tuple[pd.Series, pd.Series, pd.Series]:
    """DMI / ADX 指标。"""

    up_move = df["adj_high"].diff()
    down_move = -df["adj_low"].diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
    tr = true_range(df)
    atr_value = tr.rolling(window=window, min_periods=window).mean()
    plus_di = 100 * plus_dm.rolling(window=window, min_periods=window).sum() / atr_value.replace(0, np.nan)
    minus_di = 100 * minus_dm.rolling(window=window, min_periods=window).sum() / atr_value.replace(0, np.nan)
    dx = ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)) * 100
    adx_value = dx.rolling(window=window, min_periods=window).mean()
    return plus_di, minus_di, adx_value


def aroon(df: pd.DataFrame, window: int) -> tuple[pd.Series, pd.Series]:
    """Aroon 上升线和下降线。"""

    def _days_since_high(values: np.ndarray) -> float:
        return float(window - 1 - np.argmax(values))

    def _days_since_low(values: np.ndarray) -> float:
        return float(window - 1 - np.argmin(values))

    up = 100 * (
        window - df["adj_high"].rolling(window=window, min_periods=window).apply(_days_since_high, raw=True)
    ) / window
    down = 100 * (
        window - df["adj_low"].rolling(window=window, min_periods=window).apply(_days_since_low, raw=True)
    ) / window
    return up, down


def trix(series: pd.Series, window: int) -> pd.Series:
    """TRIX 指标。"""

    ema1 = ema(series, window)
    ema2 = ema(ema1, window)
    ema3 = ema(ema2, window)
    return ema3.pct_change() * 100


def keltner_channel(df: pd.DataFrame, ema_window: int, atr_window: int, atr_factor: float) -> tuple[pd.Series, pd.Series, pd.Series]:
    """肯特纳通道。"""

    middle = ema(df["adj_close"], ema_window)
    atr_value = atr(df, atr_window)
    upper = middle + atr_factor * atr_value
    lower = middle - atr_factor * atr_value
    return middle, upper, lower


def vwap(df: pd.DataFrame, window: int) -> pd.Series:
    """滚动 VWAP。"""

    typical_price = (df["adj_high"] + df["adj_low"] + df["adj_close"]) / 3
    price_volume = typical_price * df["vol"]
    return price_volume.rolling(window=window, min_periods=window).sum() / df["vol"].rolling(
        window=window,
        min_periods=window,
    ).sum().replace(0, np.nan)


def roc(series: pd.Series, window: int) -> pd.Series:
    """ROC 指标。"""

    return series.pct_change(periods=window) * 100


def bias(series: pd.Series, window: int) -> pd.Series:
    """BIAS 指标。"""

    mean_value = sma(series, window)
    return (series - mean_value) / mean_value.replace(0, np.nan) * 100

