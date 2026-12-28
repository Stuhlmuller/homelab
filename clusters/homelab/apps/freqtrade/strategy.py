"""Daily trend and momentum signals for spot paper trading."""

from math import isfinite
from typing import ClassVar

from freqtrade.strategy import IStrategy
from pandas import DataFrame


class AdaptiveSizing(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1d"
    startup_candle_count = 201
    minimal_roi: ClassVar[dict[str, float]] = {}
    stoploss = -0.12

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["trend"] = dataframe["close"].rolling(200).mean()
        dataframe["momentum_90"] = dataframe["close"].pct_change(90)
        dataframe["momentum_30"] = dataframe["close"].pct_change(30)
        dataframe["volatility"] = (
            dataframe["close"].pct_change(1, fill_method=None).rolling(30).std()
        )
        return dataframe

    def custom_stake_amount(
        self,
        pair,
        current_time,
        current_rate,
        proposed_stake,
        min_stake,
        max_stake,
        leverage,
        entry_tag,
        side,
        **kwargs,
    ) -> float:
        history, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if history.empty:
            return 0.0
        volatility = history["volatility"].iat[-1]
        if not isfinite(volatility):
            return 0.0
        target = 0.02
        return proposed_stake * target / max(target, volatility)

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        uptrend = dataframe["close"].gt(dataframe["trend"])
        momentum = dataframe["momentum_90"].gt(0)
        dataframe.loc[uptrend & momentum & dataframe["volume"].gt(0), "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        downtrend = dataframe["close"].lt(dataframe["trend"])
        momentum = dataframe["momentum_30"].lt(0)
        dataframe.loc[
            (downtrend | momentum) & dataframe["volume"].gt(0), "exit_long"
        ] = 1
        return dataframe
