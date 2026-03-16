"""策略注册表。"""

from __future__ import annotations

from backend.strategies.aroon import AroonStrategy
from backend.strategies.atr_channel import AtrChannelStrategy
from backend.strategies.bias import BiasStrategy
from backend.strategies.bollinger import BollingerStrategy
from backend.strategies.cci import CciStrategy
from backend.strategies.dmi import DmiStrategy
from backend.strategies.dual_thrust import DualThrustStrategy
from backend.strategies.ema_cross import EmaCrossStrategy
from backend.strategies.grid import GridStrategy
from backend.strategies.ichimoku import IchimokuStrategy
from backend.strategies.kdj import KdjStrategy
from backend.strategies.keltner import KeltnerStrategy
from backend.strategies.macd import MacdStrategy
from backend.strategies.macd_boll import MacdBollStrategy
from backend.strategies.mean_reversion import MeanReversionStrategy
from backend.strategies.mfi import MfiStrategy
from backend.strategies.momentum import MomentumStrategy
from backend.strategies.obv import ObvStrategy
from backend.strategies.parabolic_sar import ParabolicSarStrategy
from backend.strategies.rsi import RsiStrategy
from backend.strategies.rsi_macd import RsiMacdStrategy
from backend.strategies.roc import RocStrategy
from backend.strategies.sma_cross import SmaCrossStrategy
from backend.strategies.supertrend import SupertrendStrategy
from backend.strategies.triple_confirm import TripleConfirmStrategy
from backend.strategies.trix import TrixStrategy
from backend.strategies.turtle import TurtleStrategy
from backend.strategies.volume_price import VolumePriceStrategy
from backend.strategies.vwap import VwapStrategy
from backend.strategies.williams import WilliamsStrategy


def build_strategy_registry() -> list[object]:
    """构建全部策略实例。

    返回实例而不是类，是为了把参数空间在启动时就固定下来。
    这样比较器拿到的是“具体可运行对象”，而不是还要再做一层实例化。
    """

    strategies: list[object] = []

    strategies.extend(
        [
            SmaCrossStrategy("SMA(5, 20)", {"short_window": 5, "long_window": 20}),
            SmaCrossStrategy("SMA(10, 30)", {"short_window": 10, "long_window": 30}),
            SmaCrossStrategy("SMA(20, 60)", {"short_window": 20, "long_window": 60}),
            EmaCrossStrategy("EMA(8, 21)", {"short_window": 8, "long_window": 21}),
            EmaCrossStrategy("EMA(12, 26)", {"short_window": 12, "long_window": 26}),
            EmaCrossStrategy("EMA(20, 50)", {"short_window": 20, "long_window": 50}),
            MacdStrategy("MACD(8, 21, 5)", {"fast": 8, "slow": 21, "signal": 5}),
            MacdStrategy("MACD(12, 26, 9)", {"fast": 12, "slow": 26, "signal": 9}),
            MacdStrategy("MACD(19, 39, 9)", {"fast": 19, "slow": 39, "signal": 9}),
            DmiStrategy("DMI(14, 20)", {"window": 14, "threshold": 20}),
            DmiStrategy("DMI(14, 25)", {"window": 14, "threshold": 25}),
            DmiStrategy("DMI(21, 25)", {"window": 21, "threshold": 25}),
            TurtleStrategy("Turtle(20, 10)", {"entry_window": 20, "exit_window": 10}),
            TurtleStrategy("Turtle(30, 15)", {"entry_window": 30, "exit_window": 15}),
            TurtleStrategy("Turtle(55, 20)", {"entry_window": 55, "exit_window": 20}),
            ParabolicSarStrategy("ParabolicSAR(0.02, 0.2)", {"step": 0.02, "max_step": 0.2}),
            ParabolicSarStrategy("ParabolicSAR(0.03, 0.3)", {"step": 0.03, "max_step": 0.3}),
            ParabolicSarStrategy("ParabolicSAR(0.04, 0.4)", {"step": 0.04, "max_step": 0.4}),
            IchimokuStrategy(
                "Ichimoku(9, 26, 52)",
                {"conversion_window": 9, "base_window": 26, "span_b_window": 52},
            ),
            IchimokuStrategy(
                "Ichimoku(7, 22, 44)",
                {"conversion_window": 7, "base_window": 22, "span_b_window": 44},
            ),
            IchimokuStrategy(
                "Ichimoku(12, 30, 60)",
                {"conversion_window": 12, "base_window": 30, "span_b_window": 60},
            ),
            SupertrendStrategy("Supertrend(10, 2.0)", {"window": 10, "multiplier": 2.0}),
            SupertrendStrategy("Supertrend(10, 3.0)", {"window": 10, "multiplier": 3.0}),
            SupertrendStrategy("Supertrend(14, 3.0)", {"window": 14, "multiplier": 3.0}),
            AroonStrategy("Aroon(14, 70)", {"window": 14, "threshold": 70}),
            AroonStrategy("Aroon(20, 70)", {"window": 20, "threshold": 70}),
            AroonStrategy("Aroon(25, 80)", {"window": 25, "threshold": 80}),
            TrixStrategy("TRIX(9, 5)", {"window": 9, "signal_window": 5}),
            TrixStrategy("TRIX(12, 9)", {"window": 12, "signal_window": 9}),
            TrixStrategy("TRIX(15, 9)", {"window": 15, "signal_window": 9}),
        ]
    )

    strategies.extend(
        [
            RsiStrategy("RSI(6, 20, 80)", {"window": 6, "lower": 20, "upper": 80}),
            RsiStrategy("RSI(9, 30, 70)", {"window": 9, "lower": 30, "upper": 70}),
            RsiStrategy("RSI(14, 30, 70)", {"window": 14, "lower": 30, "upper": 70}),
            CciStrategy("CCI(14, -100, 100)", {"window": 14, "lower": -100, "upper": 100}),
            CciStrategy("CCI(20, -100, 100)", {"window": 20, "lower": -100, "upper": 100}),
            CciStrategy("CCI(20, -150, 150)", {"window": 20, "lower": -150, "upper": 150}),
            WilliamsStrategy("WilliamsR(14, -80, -20)", {"window": 14, "lower": -80, "upper": -20}),
            WilliamsStrategy("WilliamsR(10, -85, -15)", {"window": 10, "lower": -85, "upper": -15}),
            WilliamsStrategy("WilliamsR(20, -80, -20)", {"window": 20, "lower": -80, "upper": -20}),
            KdjStrategy("KDJ(9, 3, 20, 80)", {"window": 9, "smooth": 3, "lower": 20, "upper": 80}),
            KdjStrategy("KDJ(14, 3, 20, 80)", {"window": 14, "smooth": 3, "lower": 20, "upper": 80}),
            KdjStrategy("KDJ(18, 3, 15, 85)", {"window": 18, "smooth": 3, "lower": 15, "upper": 85}),
            MfiStrategy("MFI(10, 20, 80)", {"window": 10, "lower": 20, "upper": 80}),
            MfiStrategy("MFI(14, 20, 80)", {"window": 14, "lower": 20, "upper": 80}),
            MfiStrategy("MFI(20, 25, 75)", {"window": 20, "lower": 25, "upper": 75}),
        ]
    )

    strategies.extend(
        [
            BollingerStrategy("BOLL(20, 2.0)", {"window": 20, "std_factor": 2.0}),
            BollingerStrategy("BOLL(20, 2.5)", {"window": 20, "std_factor": 2.5}),
            BollingerStrategy("BOLL(30, 2.0)", {"window": 30, "std_factor": 2.0}),
            AtrChannelStrategy("ATRChannel(10, 10, 1.5)", {"ma_window": 10, "atr_window": 10, "multiplier": 1.5}),
            AtrChannelStrategy("ATRChannel(20, 14, 2.0)", {"ma_window": 20, "atr_window": 14, "multiplier": 2.0}),
            AtrChannelStrategy("ATRChannel(20, 20, 2.5)", {"ma_window": 20, "atr_window": 20, "multiplier": 2.5}),
            KeltnerStrategy("Keltner(20, 10, 1.5)", {"ema_window": 20, "atr_window": 10, "atr_factor": 1.5}),
            KeltnerStrategy("Keltner(20, 14, 2.0)", {"ema_window": 20, "atr_window": 14, "atr_factor": 2.0}),
            KeltnerStrategy("Keltner(30, 14, 2.0)", {"ema_window": 30, "atr_window": 14, "atr_factor": 2.0}),
        ]
    )

    strategies.extend(
        [
            ObvStrategy("OBV(10)", {"window": 10}),
            ObvStrategy("OBV(20)", {"window": 20}),
            ObvStrategy("OBV(30)", {"window": 30}),
            VolumePriceStrategy(
                "VolumePrice(20, 10, 1.5, 10)",
                {"breakout_window": 20, "volume_window": 10, "volume_multiplier": 1.5, "exit_window": 10},
            ),
            VolumePriceStrategy(
                "VolumePrice(30, 20, 2.0, 10)",
                {"breakout_window": 30, "volume_window": 20, "volume_multiplier": 2.0, "exit_window": 10},
            ),
            VolumePriceStrategy(
                "VolumePrice(55, 20, 1.8, 20)",
                {"breakout_window": 55, "volume_window": 20, "volume_multiplier": 1.8, "exit_window": 20},
            ),
            VwapStrategy("VWAP(10)", {"window": 10}),
            VwapStrategy("VWAP(20)", {"window": 20}),
            VwapStrategy("VWAP(30)", {"window": 30}),
        ]
    )

    strategies.extend(
        [
            MomentumStrategy("Momentum(5, 2.0, 10)", {"window": 5, "threshold": 2.0, "ma_window": 10}),
            MomentumStrategy("Momentum(10, 3.0, 20)", {"window": 10, "threshold": 3.0, "ma_window": 20}),
            MomentumStrategy("Momentum(20, 5.0, 30)", {"window": 20, "threshold": 5.0, "ma_window": 30}),
            MeanReversionStrategy("MeanReversion(10, 1.5)", {"window": 10, "z_threshold": 1.5}),
            MeanReversionStrategy("MeanReversion(20, 2.0)", {"window": 20, "z_threshold": 2.0}),
            MeanReversionStrategy("MeanReversion(30, 2.2)", {"window": 30, "z_threshold": 2.2}),
            BiasStrategy("BIAS(6, -3, 3)", {"window": 6, "lower": -3.0, "upper": 3.0}),
            BiasStrategy("BIAS(12, -5, 5)", {"window": 12, "lower": -5.0, "upper": 5.0}),
            BiasStrategy("BIAS(24, -8, 8)", {"window": 24, "lower": -8.0, "upper": 8.0}),
            RocStrategy("ROC(6, 1, -1)", {"window": 6, "buy_threshold": 1.0, "sell_threshold": -1.0}),
            RocStrategy("ROC(12, 2, -2)", {"window": 12, "buy_threshold": 2.0, "sell_threshold": -2.0}),
            RocStrategy("ROC(20, 3, -3)", {"window": 20, "buy_threshold": 3.0, "sell_threshold": -3.0}),
        ]
    )

    strategies.extend(
        [
            MacdBollStrategy(
                "MACD+BOLL(12, 26, 9, 20, 2.0)",
                {"fast": 12, "slow": 26, "signal": 9, "boll_window": 20, "boll_std": 2.0},
            ),
            MacdBollStrategy(
                "MACD+BOLL(8, 21, 5, 20, 2.0)",
                {"fast": 8, "slow": 21, "signal": 5, "boll_window": 20, "boll_std": 2.0},
            ),
            MacdBollStrategy(
                "MACD+BOLL(12, 26, 9, 30, 2.5)",
                {"fast": 12, "slow": 26, "signal": 9, "boll_window": 30, "boll_std": 2.5},
            ),
            RsiMacdStrategy(
                "RSI+MACD(14, 30, 70, 12, 26, 9)",
                {"rsi_window": 14, "lower": 30, "upper": 70, "fast": 12, "slow": 26, "signal": 9},
            ),
            RsiMacdStrategy(
                "RSI+MACD(9, 20, 80, 8, 21, 5)",
                {"rsi_window": 9, "lower": 20, "upper": 80, "fast": 8, "slow": 21, "signal": 5},
            ),
            RsiMacdStrategy(
                "RSI+MACD(14, 25, 75, 19, 39, 9)",
                {"rsi_window": 14, "lower": 25, "upper": 75, "fast": 19, "slow": 39, "signal": 9},
            ),
            TripleConfirmStrategy(
                "TripleConfirm(8, 21, 14, 50, 14, 20)",
                {
                    "short_window": 8,
                    "long_window": 21,
                    "rsi_window": 14,
                    "rsi_threshold": 50,
                    "adx_window": 14,
                    "adx_threshold": 20,
                },
            ),
            TripleConfirmStrategy(
                "TripleConfirm(12, 26, 14, 55, 14, 25)",
                {
                    "short_window": 12,
                    "long_window": 26,
                    "rsi_window": 14,
                    "rsi_threshold": 55,
                    "adx_window": 14,
                    "adx_threshold": 25,
                },
            ),
            TripleConfirmStrategy(
                "TripleConfirm(20, 50, 21, 55, 21, 25)",
                {
                    "short_window": 20,
                    "long_window": 50,
                    "rsi_window": 21,
                    "rsi_threshold": 55,
                    "adx_window": 21,
                    "adx_threshold": 25,
                },
            ),
        ]
    )

    strategies.extend(
        [
            DualThrustStrategy("DualThrust(4, 0.5, 0.5)", {"window": 4, "k1": 0.5, "k2": 0.5}),
            DualThrustStrategy("DualThrust(4, 0.7, 0.7)", {"window": 4, "k1": 0.7, "k2": 0.7}),
            DualThrustStrategy("DualThrust(5, 0.5, 0.3)", {"window": 5, "k1": 0.5, "k2": 0.3}),
            DualThrustStrategy("DualThrust(5, 0.8, 0.4)", {"window": 5, "k1": 0.8, "k2": 0.4}),
            GridStrategy("Grid(20, 0.03, 2)", {"window": 20, "grid_pct": 0.03, "levels": 2}),
            GridStrategy("Grid(20, 0.05, 3)", {"window": 20, "grid_pct": 0.05, "levels": 3}),
            GridStrategy("Grid(30, 0.06, 3)", {"window": 30, "grid_pct": 0.06, "levels": 3}),
        ]
    )

    return strategies

