# 加密策略研究工具：回测、分析与可验证记录

MSBD5017 · Group 26 · HE Qiyuan、ZHANG Xinyue

我们基于 Argo 做一个策略研究工具原型。研究者不仅要得到收益曲线，还要检查信号为何产生、交易如何执行、不同实验为什么有差异，并保存能交给别人核查的记录。

**回测记录上链与链上核验是我们项目的功能之一，由 ZHANG Xinyue 主导。** Hardhat 工程及本地验证已接入；三份审计包已在 chainlab 存证，文件指纹、网络、合约和交易凭据已核对，原包通过、修改副本失败、原包再次通过。实际记录与证据见 [测试网结果](docs/chainlab-results.md)。

MA60、EMA20、Williams14 是三个演示案例，用来检验同一研究流程能否支持不同规则。历史收益是案例输出，项目的目标是完善研究流程，并非推荐收益最高的策略。

## Reviewer AI 扩展与分发版

交互式审核Agent见 [reviewer_skill/README.md](reviewer_skill/README.md)：复制资源清单示例，填写自己的授权路径，再启动终端；无需使用开发者的私有实验注册表。
供其他Agent加载的轻量Skill见 [argo-reviewer/README.md](argo-reviewer/README.md)：历史报告读取可独立运行，文件检查仍依赖主项目；尚未验证WorkBuddy原生适配。
日常检查自己的材料不需要原实验数据；完整A/B/C复现的私有夹具与环境要求见 [复现前提](reviewer_skill/REPRODUCIBILITY.md)。

## 终期报告材料

[小组报告协作稿与章节分工](reports/group27/Group27_终期技术报告_协作稿_20261204.md) · [LaTeX源码](reports/group27/latex/main.tex) · [PDF预览](output/pdf/Group27_终期技术报告_协作稿_20261204.pdf)

报告已加入研究demo、竞品实测配图和成员分工。技术章节标为Xinyue初稿，修改入口见[协作说明](reports/group27/README.md)及报告附录B。LaTeX使用XeLaTeX和TeX Live自带字体。

## 从这里开始

本仓库是两人的**共同开发与研究交接仓库**。本轮网站与新网络恢复交接优先阅读 [Record #0 交接说明](docs/RECORD0_HANDOVER.md)。当前建议先阅读[最终工程交接](docs/FINAL_HANDOVER.md)，再启动本地工作台体验完整流程；不需要先重新运行三案例或再次上链。

目前已实现：单次 Argo 回测导入、研究诊断、独立复算、来源与文件检查、独立研究交付 ZIP、可选区块链存证，以及接收方只读审核。系统以某次回测 Run 为单位；三个策略是实验案例，不是要求每次一起运行的固定组成部分。

- 本地工作台：<http://127.0.0.1:8765/>，分为研究员和审核员模式；界面支持中英文切换，默认英文，可保存语言偏好。
- 公网展示与核验网站：<https://argo-research-audit.bcxyz.workers.dev/>。它用于研究展示和浏览器文件核验，不在公网运行完整 Python 复算。
- 终期汇报及报告准备：[提交要求与执行清单](docs/终期提交要求与执行清单_20261202.md)。课程时间和分组的待确认事项仍需按官方要求核对。

下面保留 Qiyuan 整理的研究与协作入口。早期文档反映各自记录日期的进度，当前运行方法以本页及最终工程交接为准。

| 想了解什么 | 阅读入口 |
|---|---|
| 竞品实际跑起来怎样、哪些能力已很成熟 | [Freqtrade、vectorbt与QuantConnect/LEAN实测](competitors/README.md) |
| 终期做什么、修改后引擎在哪、怎么交接 | [终期收口与源码交接（11月30日）](docs/终期收口与源码交接_20261130.md) |
| Argo 已有、需要修改、我们新增了什么（统一功能入口） | [项目功能清单](docs/项目功能清单.md) |
| 策略库、实验管理、AI 功能是否重复开发 | [专项源码核查](docs/策略库与实验管理_Argo重复功能核查.md) |
| 项目解决什么问题，当前做到了哪里 | [项目说明](项目说明.md) |
| Argo 提供什么、我们做了什么、还计划做什么 | [功能范围与开发计划](docs/功能范围与开发计划.md) |
| 官方 Argo 已有什么、修复依据与体验路线 | [Argo 功能盘点与体验指南](docs/Argo功能盘点与体验指南.md) |
| 两人的职责与 PR | [分工与验收](docs/分工与验收.md) |
| 同学可以接着做什么 | [给同学的任务说明](docs/给同学的任务说明.md) |
| 平台计算有哪些改进 | [平台改进说明](docs/平台改进说明.md) |
| 三案例的规则和结果 | [实验说明](final_project/README.md)、[结果表](final_project/cases/three_cases.md) |
| 中期两分钟 PPT 和讲稿 | [汇报材料](presentations/interim/README.md) |
| 审计包与历史记录 | [审计说明](audit/README.md)、[归档](archive/README.md) |

## 现在可以运行什么

### 安装并启动本地工作台

在 Windows PowerShell 中进入仓库根目录。当前本机验证基线为 Python 3.11.5（含 Tk 8.6）、Node.js 24.21.0、Bun 1.4.2；其他电脑的独立安装仍待 Qiyuan 验收。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-workbench.txt
.\.venv\Scripts\python.exe -c "import tkinter, yaml, numpy, pandas, pyarrow; print('Python dependencies ready')"
```

需要只读区块链核验时，还需安装项目 JavaScript 依赖、编译现有合约以生成本地 artifact：

```powershell
bun install --frozen-lockfile
bun run build
```

这里是**本地编译，不是部署，不发送交易**。首次安装与编译需要联网下载依赖，Git 也应可用。普通 Python 分析与文件检查不要求钱包；接收方查链同样不需要私钥或测试币。

当前 Chainlab 网络恢复后，正式启动入口如下。该模式读取独立的新网络配置及 Record #0 Proof，不覆盖旧 Record #13：

```powershell
$env:ARGO_CHAINLAB_PROFILE = 'recovery-20261203'
.\.venv\Scripts\python.exe -u final_project/review_server.py
```

浏览器打开 <http://127.0.0.1:8765/>，保持终端运行；Ctrl+C 停止。更新代码后应先停止旧服务再启动，并 Ctrl+F5 刷新页面。不要在已占用的端口重复启动服务。

没有新增一键安装脚本。当前工作台使用 `requirements-workbench.txt`；旧 `requirements.txt` 与 `requirements-demo.txt` 保留给历史研究流程，避免改动历史来源基线。Python 后端会将自己的解释器传给可信核验子进程，终端适配器也支持项目 `.venv`。

### 研究员如何使用

1. 在 Argo 完成回测，或准备一份已经存在的原始结果。
2. 在“研究员工作台”选择/导入直接包含 `stats.yaml` 的目录，关联已取得的行情和策略等来源。
3. 检查参数与材料，开始研究分析及独立复算，查看明确选定的分析记录与新鲜度。
4. 为该次 Run 和 Analysis 创建独立交付 ZIP；也可复用已有版本，不覆盖历史。
5. 重要版本可选择登记。网页只生成供本地终端执行的命令，登记成功后刷新、分别下载 ZIP 和对应 Proof，一起发送给审核员。

导入已有结果不是重新跑回测。未知的历史源码/构建身份不能事后补造；复算通过也不自动认证它们。

### 审核员如何使用

1. 从认可渠道取得审核工具，以及授权的 ZIP 和对应 Proof。当前新网络应使用 `proofs/run-deliveries/recovery-20261203/` 中的 Record #0 凭据；旧 #13 不适用于新网络。
2. 解压 ZIP，Proof 放在解压目录外。
3. 进入“审核员工作台”，选择交付目录和 Proof，无需选择发送者的 Run/Analysis。
4. 使用 Proof 流程时，手动可信 SHA-256 可以留空；点击开始独立审核。
5. 分别查看文件完整性、区块链版本核验和独立复算。完整 JSON 和历史记录可以展开或下载。

接收方不安装完整 Argo，也不需要发布者私钥。新电脑没有本机历史记录是正常情况；Record #13 完整交付 ZIP 位于被忽略的本地 build 中，不会随 Git 克隆取得，需要另行受控交接。

恢复模式由可信本地终端选择，网页或收到的 ZIP 不能决定网络。未设置 `ARGO_CHAINLAB_PROFILE` 时仍使用 legacy 模式，保留历史兼容性；新网络演示请显式设置上述值。

### 保留的研究脚本与验证结果

`build_cases.py`、`independent_replay.py`、`return_diagnostics.py`、`regime_analysis.py` 等原有计算与诊断仍被复用；`inspect_case.py`、`run_record.py` 和三案例联合流程继续保留。历史重建命令应在隔离副本中执行，**不要为普通安装重新生成或覆盖已登记审计包**。

三案例独立核对共 **730 笔成交、5295 个每日 NAV**（每例 1765 日）：MA60 168 笔，EMA20 390 笔，Williams14 172 笔。研究口径及收益限制见[结果表](final_project/cases/three_cases.md)，不将这些统计解释为投资业绩认证。

完整本地版本曾通过 104 项 Python、21 项合约/Mocha 和真实 Record #13 审核。本次精简分支的测试方法、实际结果和所需夹具见[测试说明](docs/TESTING.md)。原始日志和截图保留在本机完整分支，不随精简交接新增上传；历史结果不等于跨电脑安装已完成。

## 同学从这里开始

Qiyuan 可以先按本页启动工作台，再用另行提供的原 MA60 ZIP＋新网络 Record #0 Proof 做接收审核：预期核对 168 笔成交、1765 日净值，并进行真实只读链上查询。网络不可用与版本不匹配必须分开，不沿用历史 PASS 冒充实时结果。

研究、收益诊断、独立复算和竞品材料与工程集成、存证及审核工作台是同一项目的互补部分；个人贡献由两人结合实际文件、提交和实验共同确认。[最终工程交接](docs/FINAL_HANDOVER.md) 解释核心文件关系、操作顺序、实验依据及尚需确认的问题。

Qiyuan 新增的 [QuantConnect/LEAN 本地实测](competitors/quantconnect/README.md) 已保留，连同 Freqtrade、vectorbt 研究一起作为最终汇报依据。LEAN 本地引擎不等于已体验其云端 IDE；这些实验没有完全统一执行规则，不做收益或速度排行榜。

后续优先完成跨电脑复查、课程报告和演示准备，不再增加正式策略或重做核心算法。早期[任务说明](docs/给同学的任务说明.md) 与[原型接入准备](docs/原型接入与验收准备.md) 仍可追溯，但不应将旧计划中的“尚未开发”直接当成当前状态。

## 目录

```text
docs/                   研究、分工、终期要求、交接与测试证据
final_project/          本地工作台、单次运行流程、复算、诊断及历史案例
scripts/                受控登记与只读核验的 TypeScript 工具
contracts/、test/       现有合约及模拟链测试
config/、proofs/        来源/可信网络相关配置与历史登记凭据
vendor/argo-fixes/      Argo 源码交接补丁；完整 Go 工程在独立 checkout
competitors/            Qiyuan 的 Freqtrade、vectorbt、QuantConnect/LEAN 实测
web/argo-research-audit/ 独立公开研究展示网站源码
audit/                  原 MA60 v1 审计包与历史生成脚本
presentations/interim/  中期 PPT 和讲稿；终期要求见 docs
archive/                早期实验与讨论，不代表当前结论
build/、.venv/          本机生成目录，不作为源码上传
```

已完成：三案例研究与计算对照、单次运行导入、来源检查、统一审核、独立研究交付、区块链存证及接收方审核、本地双语工作台和公网展示。当前是 Argo 外部工作流集成，不声称已开发 Argo 原生 macOS 界面或通用策略平台。

待共同确认：跨电脑安装、完整研究材料的公开权限、许可证与最终贡献归属。公开批准目前只覆盖聚合曲线和诊断；原始行情、成交、源码快照及完整 ZIP 不因此自动获准公开。仓库中已跟踪的数据也需要复核，`.gitignore` 不会移除历史。旧交接 PR #3 已合并；本轮改动使用独立分支及新 PR 审阅，不直接合并 master。

## 文件格式与历史复现

[格式规则与版本说明](docs/reproducibility.md) 保留历史 v1 例外与 v2 指纹口径。`scripts/check-reproducibility.py` 会重建结果，复现应在隔离副本执行，不覆盖正式材料。

## 合约集成与测试

```powershell
bun run build
bun run typecheck
bun run test
```

合约测试使用本地模拟链；`demo:local` 也只是模拟演示，不是 Chainlab 凭据。更多说明见[本地合约集成与来源](docs/chain-integration.md)及[历史验证记录](docs/evidence/2026-11-20-chain-integration.json)。

## Chainlab 存证与核验

历史三个审计包的登记见[测试网结果](docs/chainlab-results.md)；Record #12 对应早期联合交付清单，Record #13 对应旧网络的独立 MA60 交付；旧网络身份变化后，同一清单已在新合约重新登记为 Record #0，旧 Proof 和材料保留不动。当前网站及工作台新网络模式使用 Record #0。旧网络配置见 `scripts/chainlab-manifest.json`；当前恢复模式使用 `scripts/chainlab-recovery-20261203.json`，两者独立保留。

[历史 Chainlab 命令说明](docs/chainlab-commands.md) 保留供追溯。当前单次交付的日常核验优先使用审核员工作台。不要重复登记现成的 #13，也不要把其他交付的 Proof 用于新版本。

三项证据分别回答：研究文件是否匹配清单、清单是否匹配认可的链上历史版本、收到的结果是否匹配独立复算。链上匹配不证明计算正确、历史来源已认证、现实身份或未来收益。

## 演示与协作交接

当前交接入口：[FINAL_HANDOVER.md](docs/FINAL_HANDOVER.md)。历史的[演示与交接说明](docs/演示与交接说明.md)和[文件改动及来源清单](docs/文件改动清单.md)继续保留。存证集成的早期 [PR #1](https://github.com/caraheqy-hub/msbd5017-crypto-quant/pull/1) 已合入共同仓库；上一轮精简交接 PR #3 已合并；本轮 Record #0 分支由双方审阅后决定合并。


## Step 8A / 8C：交付体验与本地发布账户

保留上面的共同报告、中文项目说明和公开门户入口。新增功能在本地研究/审核工作台使用，公开门户继续使用已验收的 Record #0 版本。

- **Step 8A**：研究员一键下载含原始 Delivery ZIP 与独立 Proof 的完整 Review Package；审核员直接选择 ZIP，安全解压并复用独立审核。原目录＋Proof 入口仍可使用。
- **Step 8C**：研究员通过本机 Keystore 的 PRIVATE_KEY 和公开地址配置 ARGO_PUBLISHER_ADDRESS 使用自己的钱包；登记前核对实际签名地址。审核员独立指定预期可信发布者，留空沿用工具默认账户。
- 新旧 Proof 均可只读核验；Gas Fee 从成功回执计算。登记命令适配 Windows 项目路径与启动工作台的 Python 环境。网页不接收私钥或密码，不发送交易。
- 用户已验收 Williams14 Record #1 的完整包、172 笔成交和 1,765 日 NAV、错误发布者拒绝及费用显示。第二个真实钱包尚未人工登记；双账户逻辑已通过模拟链测试。

具体使用和限制见 [稳定基线](docs/STEP8_BASELINE.md)、[完整审核包](docs/STEP8A_REVIEW_PACKAGE.md) 与 [本地钱包及独立发布者](docs/STEP8C_LOCAL_PUBLISHER.md)。

升级工作台须重启 Python 服务并在浏览器强制刷新；只刷新网页可能混用旧后端与新页面。
