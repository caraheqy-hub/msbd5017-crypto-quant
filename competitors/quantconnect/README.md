# QuantConnect / LEAN 实测：事件驱动回测与账户模型

2026年11月30日，我们直接编译并运行了QuantConnect官方开源LEAN引擎，使用C#算法和本地历史行情。**这份报告测试的是底层引擎，不是QuantConnect云端IDE**；没有登录云端、使用付费服务或启动实盘。源码固定在 [`c1c7ef32`](https://github.com/QuantConnect/Lean/tree/c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb)，使用.NET SDK 10.0.401。

## 实际完成了什么

| 任务 | 实际结果 |
|---|---|
| 编译官方引擎与示例 | 完成；引擎逻辑未修改，只加入我们的算法文件 |
| 读取本地BTC/ETH日线 | 转成原生crypto ZIP格式，订阅真实Crypto类型，不用股票或自定义资产代替 |
| 运行MA60、MA20 | 两次原生回测均为Completed，162/370笔成交，均0拒单 |
| 检查成交和账户 | 根据原生成交重算现金、币数量与每日账户价值，最大净值差小于3e-11 |
| 结果与图表数据 | 原生输出统计、成交事件、滚动统计和图表数据，包含净值、回撤、敞口、基准等 |
| 参数与运行编号 | 通过原生parameters传入周期；我们的运行器提供唯一algorithm-id，输出按编号保存 |
| Object Store | 使用原生接口保存实验记录，再读取并比较，两个案例均一致 |
| 自动结果诊断 | 引擎确实运行并输出建议，但部分诊断需要额外SPY数据，本轮不采信其显著性结论 |

账户检查是“给定原生成交后核对账目”，没有另外写一个独立LEAN信号模拟器。不能把它称为Argo三案例那种独立信号重放。

## 数据与规则

仍使用项目原有行情，原文件SHA-256为 `cbea5398f8947a3b4718029e44819828c7ac30e5919ae8373ebb2524cee1c610`。每币1765根日线，价格不缩放；使用LEAN原生Binance Crypto订阅与内置现金账户、成交、费用和数量精度模型。

每次实验BTC、ETH共享10000 USDT，固定先处理BTC。买入使用当时可用USDT的45%，按原生数量刻度向下取整；使用75根日线预热，年化天数显式设为365，无风险利率显式设为0。期末不强制平仓，无法按最小数量刻度卖出的少量余币仍计入账户价值。

我们的算法另设了50/50 BTC/ETH买入持有基准：在首个可交易时点等额买入，按内置模型的0.1%币本位买入费用计算净到账数量。它是我们配置的基准，不是外部加密指数。

只提供成交日线，没有提供盘口、买卖报价或历史交易规则变更。因此不主张已经模拟真实滑点、流动性或可交易容量；内置容量、alpha等数字未独立验证。

## 结果：确认能运行，不作平台收益排名

| 案例 | 累计收益 | 成交笔数 | 原生报告Drawdown | 我们在下单后记录的净值回撤 | 原生累计费用 |
|---|---:|---:|---:|---:|---:|
| MA60 | +134.75% | 162 | 29.1% | −29.18% | 818.49 USDT等值 |
| MA20 | +46.89% | 370 | 26.8% | −26.84% | 1520.74 USDT等值 |

日频记录按**数据可知时间UTC**标注，从2022-03-17到2026-11-01，共1691个快照。最后一个对应10月31日K线结束，不能误写成有11月1日行情。

这里的起止时点、成交价格、数量精度和费用数量处理没有与Argo或Freqtrade逐项统一，不能按收益高低给平台打分。即使MA60总收益与另一工具十分接近，也不能因此宣称逐笔完全对齐。

## 三个最有用的发现

### 1. 日线的日期与收到数据的时间不同

第一条信号记录包含：

- K线开始：2022-03-16 00:00 UTC。
- K线结束、算法收到数据：2022-03-17 00:00 UTC。
- 收盘价：41114.00；MA60约39988.39。
- 原生ImmediateFillModel在这个时点按41114.00成交。

这是使用已经结束的K线，在当时最新的已知价格上模拟立即成交。它与“拿整天收盘信息，再按这一天较早的高低价中点成交”是不同的时间关系。这里也没有声称现实中一定能在收到信号后成交到最后一笔价格；这是零滑点、无延迟的成交假设。

所以不能笼统说“同一根成交都错”或“只有下一根开盘才正确”。应该先核对K线覆盖时间、信号可知时间、订单时间及价格来源。

### 2. 买入数量和净到账数量不是同一字段

首笔BTC买入：

| 字段 | 原生记录 |
|---|---:|
| 请求买入 | 0.10945 BTC |
| 手续费 | 0.00010945 BTC |
| 回调中的净成交数量 | 0.10934055 BTC |
| 成交价 | 41114.00 USDT |

该版本的Binance模型买入时以收到的币扣费，交易处理器相应调整成交数量。卖出费用以USDT计。若把这笔买入手续费再次从BTC数量扣掉，就会重复扣费；若把它直接当成USDT，也会记错账。

我们按该约定重放成交后的现金与币数量，并核对原生回调快照和每日净值，两个案例通过。原生记录、费币种与数量约定一起交付，才方便外部复核。

### 3. 原生曲线与下单后快照有采样差别

本次默认净值曲线在同一时点的订单费用扣除前采样，而我们的算法记录在下单后。例如：首个时点原生曲线为10000，我们记录为9995.5000727，差额就是首笔买入手续费的USDT等值。

把每个时点的费用加回后，两种快照最大剩余差小于0.00005 USDT，与原生曲线保留四位小数一致。原生曲线精确回撤约29.1476%，统计文本再取整为29.1%；下单后曲线约29.1795%。因此表中保留各自口径，不把细小差异说成平台算错。

## 自动诊断也需要核对输入

该版本原生输出了资金使用率、日收益显著性等提示，说明成熟平台已经在做“解释结果与诊断”，不只是显示一串统计指标。

但我们也发现：结果分析器另外固定请求SPY历史。算法里设置的BTC/ETH基准，并没有替换这项诊断使用的SPY；本地未提供SPY，所以日志报文件缺失。该路径在空样本下返回p=0.5，随后仍生成“不显著”的提示。

**本轮只记录这项现象，不采信这个p值，也不据此判断策略好坏。** 它不代表云端也缺SPY数据，更不等于QuantConnect所有诊断都失效。

核查入口：[结果分析器](https://github.com/QuantConnect/Lean/blob/c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb/Engine/Results/Analysis/ResultsAnalyzer.cs)、[显著性分析](https://github.com/QuantConnect/Lean/blob/c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb/Engine/Results/Analysis/Analyses/StatisticalSignificanceOfDailyReturnsAnalysis.cs)。具体输出见[evidence/summary.json](evidence/summary.json)，状态明确写为 `not_validated_missing_SPY`。

资金使用率低也不自动等于问题。如果空仓本来就是策略设计，不能直接照自动建议提高仓位。对我们产品的启发是：诊断要带上适用条件、数据覆盖和口径，缺数据时应显示不可判断。

## 对我们项目有什么帮助

- 成熟平台已有参数入口、标准统计、敞口、记录和对象存储，不宜将这些概念写成我们的独有创新。
- 用户真正需要知道的是：输入是什么，信号何时可知，订单如何执行，费用和账户如何记，分析依赖哪些额外数据。
- 我们可以在Argo流程中把这些条件与独立重放、文件版本及交付核验关联起来。
- 链上哈希匹配仍只证明交付版本相符，不能替代这里的计算与分析检查。

## 怎么重跑

需要Python环境中的本项目依赖、Git和.NET 10 SDK。以下均在本仓库根目录执行：

```powershell
git clone --depth 1 https://github.com/QuantConnect/Lean.git build/quantconnect-src
git -C build/quantconnect-src fetch --depth 1 origin c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb
git -C build/quantconnect-src checkout --detach c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb
python competitors/quantconnect/prepare.py
python competitors/quantconnect/build_lean.py
python competitors/quantconnect/run_study.py
python competitors/quantconnect/collect_evidence.py
```

已有源码目录时跳过clone，不覆盖自己的修改。脚本只向源码目录加入我们的独立算法文件，不修改引擎逻辑。依赖和缓存留在build目录；构建需要NuGet网络，本地回测只用本地文件。我们的运行器会创建新目录，不覆盖旧回测。

源码编译通过，但存在依赖安全及过时API警告，本轮没有修复或安全审计。没有跑LEAN整套单元测试，也未测Docker、LEAN CLI、云端协作、Python算法或实盘。

源码搭建所需的步骤属于本次本机路径，不能据此评价云端IDE的易用性。[构建日志](evidence/build.log)保留了警告与退出结果，路径已脱敏。

## 看哪些文件

- [实测摘要与检查状态](evidence/summary.json)
- [MA60原生统计摘要（仅去除机器字段和本机路径）](evidence/ma60-native-summary-redacted.json)
- [MA60原生成交回调导出](evidence/ma60-fills.csv)、[下单后日频账户快照](evidence/ma60-daily.csv)
- [MA20原生统计摘要](evidence/ma20-native-summary-redacted.json)
- [MA60日志](evidence/ma60-console.log)、[MA20日志](evidence/ma20-console.log)

CSV来自我们的算法回调记录；统计摘要和控制台日志来自原生引擎。机器字段、本机路径做了脱敏，不能把这些脱敏文件称为原始字节。原始完整JSON、图表和配置保留在本机build目录。

官方依据：[源码与构建方法](https://github.com/QuantConnect/Lean)、[时间建模](https://www.quantconnect.com/docs/v2/writing-algorithms/key-concepts/time-modeling/periods)、[Crypto数据格式](https://www.quantconnect.com/docs/v2/lean-engine/data-format/crypto)。LEAN采用Apache 2.0许可证；官方源码和二进制未复制进本协作仓库。
