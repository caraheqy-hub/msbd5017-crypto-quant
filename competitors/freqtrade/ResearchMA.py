"""Small native Freqtrade examples for workflow comparison, not Argo parity."""
from pandas import DataFrame
from freqtrade.strategy import IStrategy
import talib.abstract as ta


class ResearchMA60(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = '1d'
    can_short = False
    period = 60
    startup_candle_count = 60
    minimal_roi = {}
    stoploss = -0.99
    trailing_stop = False
    use_exit_signal = True
    process_only_new_candles = True
    order_types = {'entry': 'market', 'exit': 'market', 'stoploss': 'market', 'stoploss_on_exchange': False}
    order_time_in_force = {'entry': 'GTC', 'exit': 'GTC'}

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe['ma'] = dataframe['close'].rolling(self.period, min_periods=self.period).mean()
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[(dataframe['close'] > dataframe['ma']) & (dataframe['volume'] > 0),
                      ['enter_long', 'enter_tag']] = (1, 'close_above_ma')
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[(dataframe['close'] < dataframe['ma']) & (dataframe['volume'] > 0),
                      ['exit_long', 'exit_tag']] = (1, 'close_below_ma')
        return dataframe

    def custom_stake_amount(self, pair, current_time, current_rate, proposed_stake,
                            min_stake, max_stake, leverage, entry_tag, side, **kwargs):
        return min(max_stake, self.wallets.get_available_stake_amount() * 0.45)


class ResearchMA20(ResearchMA60):
    period = 20
    # Keep the same evaluation start for the two native examples.
    startup_candle_count = 60


class ResearchEMA20(ResearchMA20):
    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # Native TA-Lib EMA, deliberately not Argo's bounded-window fallback.
        dataframe['ma'] = ta.EMA(dataframe, timeperiod=20)
        return dataframe
