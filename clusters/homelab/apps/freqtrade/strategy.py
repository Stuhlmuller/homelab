"""Daily Donchian breakout for spot paper trading."""

from typing import ClassVar

from freqtrade.strategy import IStrategy
from pandas import DataFrame


class DailyBreakout(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1d"
    startup_candle_count = 101
    minimal_roi: ClassVar[dict[str, float]] = {}
    stoploss = -0.12

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # Use completed candles before the signal candle to set each channel.
        dataframe["entry_channel"] = dataframe["high"].shift(1).rolling(20).max()
        dataframe["exit_channel"] = dataframe["low"].shift(1).rolling(10).min()
        dataframe["trend_average"] = dataframe["close"].rolling(100).mean()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        breakout = dataframe["close"].gt(dataframe["entry_channel"])
        uptrend = dataframe["close"].gt(dataframe["trend_average"])
        dataframe.loc[breakout & uptrend & dataframe["volume"].gt(0), "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        breakdown = dataframe["close"].lt(dataframe["exit_channel"])
        dataframe.loc[breakdown & dataframe["volume"].gt(0), "exit_long"] = 1
        return dataframe
