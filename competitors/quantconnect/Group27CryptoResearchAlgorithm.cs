// Group27's small C# example for the public LEAN engine, not an Argo replay.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using Newtonsoft.Json;
using QuantConnect.Data;
using QuantConnect.Indicators;
using QuantConnect.Orders;
using QuantConnect.Securities;

namespace QuantConnect.Algorithm.CSharp
{
    public class Group27CryptoResearchAlgorithm : QCAlgorithm
    {
        private readonly List<Symbol> _symbols = new();
        private readonly Dictionary<Symbol, SimpleMovingAverage> _averages = new();
        private readonly Dictionary<Symbol, decimal> _benchmarkUnits = new();
        private readonly List<object> _daily = new();
        private readonly List<object> _fills = new();
        private readonly List<object> _signals = new();
        private readonly List<object> _rejected = new();
        private string _output;
        private int _period;

        public override void Initialize()
        {
            _period = int.Parse(GetParameter("period") ?? "60", CultureInfo.InvariantCulture);
            _output = GetParameter("output");
            SetTimeZone(TimeZones.Utc);
            SetStartDate(2022, 3, 17);
            SetEndDate(2026, 11, 1); // Last supplied Oct-31 daily bar becomes available on Nov-1.
            SetAccountCurrency("USDT");
            SetCash(10000);
            Settings.TradingDaysPerYear = 365;
            SetRiskFreeInterestRateModel(new ConstantRiskFreeRateInterestRateModel(0m));
            SetAvailableDataTypes(new Dictionary<SecurityType, List<TickType>>
                { { SecurityType.Crypto, new List<TickType> { TickType.Trade } } });
            SetBrokerageModel(QuantConnect.Brokerages.BrokerageName.Binance, AccountType.Cash);
            foreach (var ticker in new[] { "BTCUSDT", "ETHUSDT" })
            {
                var symbol = AddCrypto(ticker, Resolution.Daily, Market.Binance, fillForward: false).Symbol;
                _symbols.Add(symbol);
                _averages[symbol] = SMA(symbol, _period, Resolution.Daily);
            }
            SetWarmUp(75, Resolution.Daily);
            SetBenchmark(time => _benchmarkUnits.Count != 2 ? 10000m :
                _symbols.Sum(s => _benchmarkUnits[s] * Securities[s].Price));
        }

        public override void OnData(Slice slice)
        {
            if (IsWarmingUp || _symbols.Any(s => !slice.Bars.ContainsKey(s) || !_averages[s].IsReady)) return;
            if (_benchmarkUnits.Count == 0)
            {
                foreach (var s in _symbols) _benchmarkUnits[s] = 5000m / Securities[s].Price * 0.999m;
            }
            foreach (var symbol in _symbols)
            {
                var security = Securities[symbol];
                var bar = slice.Bars[symbol];
                var baseCurrency = symbol.Value.Replace("USDT", "");
                var amount = Portfolio.CashBook[baseCurrency].Amount;
                var lot = security.SymbolProperties.LotSize;
                var average = _averages[symbol].Current.Value;
                string action = "hold";
                if (bar.Close > average && amount < lot)
                {
                    var quantity = Math.Floor(Portfolio.CashBook["USDT"].Amount * 0.45m / security.Price / lot) * lot;
                    if (quantity > 0) { action = "buy"; MarketOrder(symbol, quantity, tag: "close_above_ma"); }
                }
                else if (bar.Close < average && amount >= lot)
                {
                    var quantity = Math.Floor(amount / lot) * lot;
                    if (quantity > 0) { action = "sell"; MarketOrder(symbol, -quantity, tag: "close_below_ma"); }
                }
                _signals.Add(new { time = Time.ToString("o"), bar_time = bar.Time.ToString("o"),
                    bar_end_time = bar.EndTime.ToString("o"), symbol = symbol.Value, close = bar.Close,
                    ma = average, action, native_fill_model = security.FillModel.GetType().FullName,
                    native_fee_model = security.FeeModel.GetType().FullName, lot_size = lot });
            }
            var cash = Portfolio.CashBook["USDT"].Amount;
            var nav = Portfolio.TotalPortfolioValue;
            var invested = _symbols.Sum(s => Portfolio.CashBook[s.Value.Replace("USDT", "")].Amount * Securities[s].Price);
            _daily.Add(new { time = Time.ToString("o"), nav, cash, invested, exposure = invested / nav,
                btc_amount = Portfolio.CashBook["BTC"].Amount, eth_amount = Portfolio.CashBook["ETH"].Amount,
                btc_close = Securities[_symbols[0]].Price, eth_close = Securities[_symbols[1]].Price,
                benchmark = _symbols.Sum(s => _benchmarkUnits[s] * Securities[s].Price) });
            Plot("Research", "Cash USDT", cash);
            Plot("Research", "Invested value USDT", invested);
            Plot("Research", "Exposure percent", invested / nav * 100);
        }

        public override void OnOrderEvent(OrderEvent orderEvent)
        {
            if (orderEvent.Status == OrderStatus.Invalid)
                _rejected.Add(new { order_id = orderEvent.OrderId, message = orderEvent.Message });
            if (orderEvent.FillQuantity == 0) return;
            var request = Transactions.GetOrderById(orderEvent.OrderId);
            _fills.Add(new { order_id = orderEvent.OrderId, time = orderEvent.UtcTime.ToString("o"),
                symbol = orderEvent.Symbol.Value, request_quantity = request.Quantity,
                fill_quantity = orderEvent.FillQuantity, price = orderEvent.FillPrice,
                fee_amount = orderEvent.OrderFee.Value.Amount, fee_currency = orderEvent.OrderFee.Value.Currency,
                status = orderEvent.Status.ToString(), cash_after = Portfolio.CashBook["USDT"].Amount,
                btc_after = Portfolio.CashBook["BTC"].Amount, eth_after = Portfolio.CashBook["ETH"].Amount });
        }

        public override void OnEndOfAlgorithm()
        {
            Directory.CreateDirectory(_output);
            var payload = JsonConvert.SerializeObject(new { period = _period, account_currency = "USDT",
                timezone = "UTC", native_account_nav = Portfolio.TotalPortfolioValue,
                daily = _daily, fills = _fills, signals = _signals, rejected = _rejected }, Formatting.Indented);
            File.WriteAllText(Path.Combine(_output, "algorithm-evidence.json"), payload);
            var key = "group27-" + GetParameter("run_id");
            var saved = ObjectStore.Save(key, payload);
            var restored = saved && ObjectStore.Read(key) == payload;
            File.WriteAllText(Path.Combine(_output, "object-store-check.json"),
                JsonConvert.SerializeObject(new { key, saved, restored }, Formatting.Indented));
            Log($"GROUP27 period={_period}; daily={_daily.Count}; fills={_fills.Count}; rejected={_rejected.Count}; NAV={Portfolio.TotalPortfolioValue}; object_store={restored}");
        }
    }
}
