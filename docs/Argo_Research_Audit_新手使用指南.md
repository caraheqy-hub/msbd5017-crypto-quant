# Argo Research & Audit 新手使用指南

适用版本：Step 3B，2026 年 12 月 2 日。本文供第一次接触网站的研究材料接收者使用。

## 1. 先知道这个网站用来做什么

你可以把它理解为“研究报告 + 交付文件核对工具”。

研究员先用 Argo 做历史回测，整理研究结果和交付材料；接收者通过网站查看结果，
并检查收到的文件是否属于已经登记的那一版。

网站展示的是**历史模拟回测，不是基金实际赚到的钱**。文件核验通过，也不代表未来能盈利。

你不需要钱包、私钥、测试币，也不需要会写代码。浏览器中的文件核验不收费、不发送交易，
选中的文件在本机读取，不上传到服务器。

网站不会替你重新运行 Argo 或独立 Python 复算。完整来源检查和复算使用另一个本地审核工具；
网站中的历史审核记录，是以前实际执行后留下的证据。

## 2. 怎样打开网站

### 已经有人给你网站链接

用较新的 Edge、Chrome 等浏览器打开链接即可。普通查看研究不需要安装 Python、Go、
Argo、Node 或 Hardhat。实时链上核验需要能访问 Chainlab 网络。

当前项目尚未发布公网；`http://127.0.0.1:8780` 只指向你自己的电脑。
把这个地址发给别人，不能让别人打开你电脑上的网站。

### 在当前开发电脑上启动

这部分只供持有完整项目和既有依赖的维护者操作，不是普通接收者的必做步骤。

在 VS Code 终端进入项目目录：

```powershell
cd E:\2026fall\5017\msbd5017-crypto-quant
python -X utf8 web/argo-research-audit/build_site.py
python -m http.server 8780 --bind 127.0.0.1 --directory web/argo-research-audit/dist/preview
```

然后打开 `http://127.0.0.1:8780`。服务运行时终端不返回输入提示是正常现象；不要关闭它。
使用完毕后，在该终端按 `Ctrl+C` 停止服务。

若页面已经打开并正常显示，不必重复启动。

### 本地预览和公开版本有什么区别

| 顶部标记 | 含义 |
|---|---|
| LOCAL REVIEW · TRADE PUBLICATION PENDING | 本地预览，含待确认公开许可的成交明细，不应直接发布 |
| PUBLIC BUILD · AGGREGATE DATA | 公开构建，保留获准的聚合曲线与诊断，不包含成交明细 |

维护者预览公开构建可运行下面命令，再访问 `http://127.0.0.1:8781`：

```powershell
python -m http.server 8781 --bind 127.0.0.1 --directory web/argo-research-audit/dist/public
```

公开版本不提供完整研究 ZIP、原始行情、源码或完整账本。

## 3. 第一次使用，按什么顺序看

左侧菜单是五个页面。建议第一次按下面顺序操作：

| 页面 | 中文理解 | 要做的事 |
|---|---|---|
| Overview | 项目总览 | 看工具用途和已有成果 |
| Research | 研究报告 | 选择策略，查看模拟表现和风险 |
| Delivery | 交付说明 | 确认版本，下载清单 |
| Verification | 文件与登记核验 | 选择文件，实际计算哈希及查询链上记录 |
| Comparison | 工具比较 | 查看已有实验观察和待补充项目 |

只想快速体验核验，可以直接进入 Verification，按照第 7 节操作。

## 4. Overview：先看懂项目

这个页面不需要上传文件或点击执行按钮。

四个核心数字的意思：

- **3 research cases**：MA60、EMA20、Williams14 三个研究案例。
- **730 matched trades**：历史独立复算匹配的成交共 730 笔，不是 730 次完整买卖。
- **5,295 daily NAV comparisons**：每案例 1,765 天，三个案例共 5,295 个每日账户净值比较。
- **#12 Chainlab delivery record**：最终交付清单在 Chainlab 上的登记编号。

页面下方 **Saved full audit: passed** 表示以前保存的审核通过；
**HISTORICAL · NOT A LIVE CHECK** 提醒你这不是刚刚执行的新审核。
`Download public audit summary` 可以下载该历史审核的公开摘要。

看完点击左侧 Research。

## 5. Research：怎样查看研究结果

### 第一步：选择一个案例

点击 **MA60**、**EMA20** 或 **Williams14**。这只是切换已有结果，不会运行新策略。

最上面四个数字分别是：

| 英文 | 意思 |
|---|---|
| simulated total return | 整段历史模拟的累计收益率 |
| maximum daily NAV drawdown | 每日账户净值相对此前最高点的最大跌幅 |
| matched fills | 与历史独立复算匹配的买入或卖出成交数 |
| total simulated fees | 回测期间累计模拟手续费 |

例如 MA60 的 +114.28% 表示模拟初始 10,000 USDT 最后约为 21,428 USDT；
−31.48% 表示账户曾从此前高点回落约 31.48%。一笔买入和一笔卖出算两笔成交。

### 第二步：查看净值图

**Portfolio NAV** 是模拟账户总价值，包括现金和持仓。

- 横轴是日期，纵轴是模拟 USDT。
- 策略线显示按所选策略买卖后的账户价值。
- **Buy & hold benchmark** 是买入后持有的比较对象，资产权重和仓位与策略不同。
- 将鼠标移到图上并左右移动，图下会显示对应日期、策略 NAV、基准和收盘仓位比例。

**Drawdown from prior portfolio peak** 是回撤图：越接近 0，离此前高点越近；
越负，离此前高点越远。不要把图上坐标刻度误认成策略实际最大回撤，实际指标看顶部。

### 第三步：按需查看下方解释

| 区域 | 看什么 |
|---|---|
| Execution assumptions | 参数和成交假设：初始资金、单次预算、手续费、信号与成交时间 |
| Return concentration & exposure | 收益是否依赖少数盈利交易、平均仓位、空仓天数等 |
| Annual return attribution | 按年份查看策略和基准表现；2026 年只到 10 月 31 日 |
| Market-state diagnosis | 按已定义的市场状态观察表现，是描述性分析，不证明因果 |
| Source version fingerprints | 对应来源版本的文件指纹，便于追踪，不是收益认证 |

年度收益不能直接相加成为总收益；`pp` 是百分点，`bp` 是基点，100 bp = 1 个百分点。
45% 单次买入预算不等于账户始终持有 45% 仓位。

### 第四步：本地预览中查看成交

在 **Basic trade trace**：

1. **Symbol** 选 All 表示全部；选 BTCUSDT 或 ETHUSDT 只看该币种。
2. **Side** 选 Both 表示买卖都看；BUY 是买入，SELL 是卖出。
3. **Next** 是下一页，**Previous** 是上一页。

表格中的 Quantity 是数量、Price 是价格、Fee 是手续费、Cash after 是成交后的现金，
不是含持仓的账户总价值。

公开构建没有这张成交表，会显示明细未公开的说明，这是预期行为。

## 6. Delivery：确定拿到的是哪一版

这页相当于研究材料的交付单。

本次版本的 **Delivery ID** 是：

```text
delivery-d24b67fe36434118a2043a4196665fa3
```

**Record #12** 是链上登记编号，不是策略编号。**Argo Run ID** 是引擎实际运行的编号；
一个交付版本包含三个案例运行，不能把这些编号混为一谈。

**Committed file** 为 `delivery-manifest.json`，即交付清单。Record #12 直接登记这份清单
原始字节的 SHA-256；清单再通过各文件的哈希关联研究材料。

SHA-256 可以理解为根据文件内容计算出的“指纹”。即使只增加一个空格，指纹也会不同。
它不是密码，可以公开。它也不检查文件里的计算是否合理。

### 下载清单

点击 **Registered delivery manifest**。保存下载的 JSON 文件，不要编辑或重新保存。
等会在 Verification 中选择它。

其他下载项：

- **Record #12 blockchain proof**：登记凭据；仍需实时查询网络核对。
- **Public run summary**：脱敏运行摘要，不是完整原始运行清单。
- **Historical audit summary**：历史审核摘要，不是一次新审核。

完整 ZIP 等显示 **Controlled access · not published** 表示没有公开下载，不是按钮坏了。

## 7. Verification：一步步做真实核验

这页把三件事分开显示：**清单是否匹配、清单内文件是否匹配、链上登记是否匹配**。
一个地方的 MATCH 不代表其他两项已经检查。

### 第一步：检查原始清单

在 **Registered manifest** 区域：

1. 点击 **Choose manifest file**。
2. 选择 Delivery 页面下载的 `delivery-manifest.json`，点击打开。
3. 等待浏览器计算，预期显示绿色 **MATCH**。

没有下载文件也可点击 **Use registered sample** 体验。它检查网站提供的原始样例，
不能替代检查你另外收到的那份文件。

### 第二步：体验修改检测

1. 点击 **Use marked altered copy**，加载明确标记的修改副本。
2. 预期显示 **MISMATCH**。
3. 点击 **Use registered sample**，恢复绿色 MATCH，才能继续后续检查。

这个操作不会修改正式清单。测试副本仅供演示。

### 第三步：查询当前链上登记

向下找到 **Read-only Chainlab check**，点击 **Check Chainlab now**，等待结果。

它核对固定的网络、合约、Record #12 摘要、发布账户和交易凭据等，不要求连接钱包。
预期结果是 MATCH，下方规则表显示分项结果及这次查询时间。

若出现 NETWORK_UNAVAILABLE，表示这次网络查询无法完成；不要据此判定文件被改。
可以检查网络后重试。不要更换为陌生人提供的合约或 RPC 来“凑出通过”。

### 第四步：只检查一个公开样例

回到 **Declared source bytes**：

1. 点击 **Check original count sample**。
2. 样例会加载并触发检查。若页面仍提示已选择但尚未检查，确认上方清单为 MATCH，
   再点击绿色 **Check selected bytes**。
3. 预期看到 **1 / 48 declared files match**，整体为 **MISSING_FILES**。

含义是：提供的这份文件匹配，其余 47 份没有提供。不是已经检查全部材料，也不表示
这 47 份被篡改。展开 **Per-file verification** 可看每项状态。

再点击 **Check altered count sample**；必要时点击 Check selected bytes。
预期整体 MISMATCH，说明实际检测到了被修改的样例。

### 第五步：检查自己收到的完整交付目录

只有持有获准完整材料时才能做这步。若只收到公开材料，停留在“部分文件已核验”即可。

1. 若收到 ZIP，先在本机解压；不要把 ZIP 当作一个文件提交给逐文件检查。
2. 点击 **Choose delivery folder**。
3. 选择直接包含 `delivery-manifest.json`、`run-manifest.json` 及子目录的交付根文件夹。
4. 浏览器可能询问是否允许读取文件，核对文件夹后确认。浏览器通用提示中的“上传”字样
   不代表本网站会发送文件；这里的代码只在本机读取和计算。
5. 点击 **Check selected bytes**，等待计算。
6. 完整原版预期为 **MATCH · 48 / 48 declared files match**。

当前开发电脑的该文件夹为：

```text
E:\2026fall\5017\msbd5017-crypto-quant\build\research-runs\delivery-d24b67fe36434118a2043a4196665fa3\delivery
```

其他接收者选择自己解压后的目录，不需要拥有这个绝对路径。文件选择器还可能读到清单本身，
选择文件数不一定是 48；结果中的 48 指清单声明需要核对的文件数。

也可用 **Choose individual files** 选择部分文件，再点 Check selected bytes；
不足的材料会显示 MISSING_FILES，同名文件无法唯一对应时也不能宣称匹配。

### 怎样理解结果

| 状态 | 中文含义 | 下一步 |
|---|---|---|
| MATCH | 当前这一项检查匹配 | 看清覆盖范围和检查时间 |
| MISMATCH | 内容或登记信息与预期不一致 | 查看分项；核对版本，联系提供方；不要改可信摘要来使其通过 |
| MISSING_FILES | 清单所需材料未全部提供或无法对应 | 补充材料；不能宣称完整核验 |
| NOT_CHECKED | 尚未检查或检查未完成 | 先选择有效输入，再执行检查 |
| NETWORK_UNAVAILABLE | 无法完成网络查询 | 检查网络后重试，不等同篡改 |
| NOT_REGISTERED | 目标登记未找到或尚未登记 | 确认交付版本及凭据，不等同文件被改 |

当前网站固定展示 Record #12，不是任意新交付版本的通用登记入口。
如果收到不同版本，应向提供者索取该版本认可的核验说明和可信配置。

### 什么时候必须重新检查

重新收到材料、编辑文件、换了版本、刷新页面或想确认当前网络状态时，重新选择并核验。
网页不会持续监控你硬盘上的全部变化。旧 MATCH 只描述检查当时读取到的字节。

历史 **Saved full audit: passed** 也不能替代以上实时操作，更不等于网页重新做过 Python 复算。

## 8. Comparison：怎样阅读比较表

这一页不用执行操作。表格比较 Argo 项目工作流、Freqtrade、vectorbt 在实际实验中
观察到的回测、诊断、交付、来源、复算及审核能力。

- **Observed**：已有保存的实验或实现依据，但要读清比较范围。
- **Pending**：尚未通过这次研究建立对应证据，不代表该产品没有这个功能。
- 按导出订单重建账户，与从行情独立重算信号和成交，验证范围不同。

目前不同引擎的起始时间、预热和执行细节未完全对齐，不用这张表断言谁收益最高、速度最快。

## 9. 使用中常见问题

| 问题 | 处理方式 |
|---|---|
| 127.0.0.1 打不开 | 确认维护者已启动服务且终端未关闭；该地址只能访问本机 |
| 文件选择后没检查 | 确认清单 MATCH，再点击 Check selected bytes |
| 文件按钮灰色 | 先回到 Registered manifest，选择正确原清单并等待 MATCH |
| 下载清单后 MISMATCH | 确认选了正确版本；编辑器重新保存、换行或空格变化也会改变哈希 |
| 只有 1/48 匹配 | 只提供了一份样例；完整检查需要完整目录 |
| 完整目录仍缺材料 | 选错目录层级、解压不完整或确实缺文件；查看逐项列表 |
| 大文件无法检查 | 页面有限额：清单 256 KiB、单文件 96 MiB、总量 256 MiB；不要通过删改正式材料规避 |
| 浏览器提示不支持安全计算 | 使用较新浏览器及 localhost 或 HTTPS 地址，不要直接双击 HTML 使用 file:// |
| 找不到成交表或完整 ZIP | 公开构建有意限制公开材料，需联系研究提供方申请授权 |
| 需要输入私钥吗 | 不需要；本网站不连接钱包、不签名、不执行登记交易 |

## 10. 怎样向别人说明核验结论

可以这样表达：

> 我在某个时间核对了交付清单和所提供的文件，48 项声明文件的摘要均匹配，
> 并只读查询了 Chainlab Record #12，登记信息匹配。这说明所检查的材料与该登记版本一致。

如果只检查了公开样例，应写“已检查清单及一份样例，其余材料未提供”，不能写完整审核通过。

不要把上述结论说成“区块链证明策略正确”“平台认证未来收益”或“发布账户已经完成现实身份认证”。

## 附录：本次人工验收进度

截至本次对话，用户已实际确认：

- Overview 内容显示；Research 案例切换、图表悬停、成交筛选和翻页。
- Delivery 版本编号及清单下载。
- 原始清单 MATCH、修改清单 MISMATCH。
- 实时 Chainlab 核验 MATCH。
- 单样例 1/48 与 MISSING_FILES、修改样例 MISMATCH。
- 完整目录 MATCH、48/48。

主要交互路径已验收。Comparison 内容逐项核对、移动端目视验收和公开构建人工复核
尚未在本轮对话逐项确认；开发阶段已有相关自动测试及截图，详见 Step 3B 交付报告。
公网发布、未来公网来源的 RPC CORS 和跨电脑完整审核不属于本次已完成的人工验收。
