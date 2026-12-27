"""Daily trend and momentum signals for spot paper trading."""

from typing import ClassVar

from freqtrade.strategy import IStrategy
from pandas import DataFrame


class DualMomentum(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1d"
    startup_candle_count = 201
    minimal_roi: ClassVar[dict[str, float]] = {}
    stoploss = -0.12

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["trend"] = dataframe["close"].rolling(200).mean()
        dataframe["momentum_90"] = dataframe["close"].pct_change(90)
        dataframe["momentum_30"] = dataframe["close"].pct_change(30)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        uptrend = dataframe["close"].gt(dataframe["trend"])
        momentum = dataframe["momentum_90"].gt(0)
        dataframe.loc[uptrend & momentum & dataframe["volume"].gt(0), "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        downtrend = dataframe["close"].lt(dataframe["trend"])
        momentum = dataframe["momentum_30"].lt(0)
        dataframe.loc[(downtrend | momentum) & dataframe["volume"].gt(0), "exit_long"] = 1
        return dataframe
