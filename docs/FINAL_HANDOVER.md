# Group 27 最终工程交接

这份文档供 Xinyue、Qiyuan 准备最终演示和个人技术报告使用。它说明当前实际系统，不把历史计划、模拟测试或未完成的跨电脑验收写成已交付事实。

## 1．先理解我们完成了什么

项目定位：**基于 Argo 的回测研究审核工具**。Argo 运行历史模拟；我们的系统帮助研究员解释和交付某次结果，帮助接收者自己检查版本与计算。

核心原则是 **run-based，而非 case-based**。MA60、EMA20、Williams14 是验证系统的实验，不是系统主键，也不要求用户每次一起运行三策略。

已经贯通：选择已有 Argo 结果 → 来源材料快照 → 研究诊断和独立复算 → 单次研究交付 ZIP → 可选登记 → 对应独立 Proof → 接收方重新计算及只读核验 → 保存审核记录。

本地工作台已有研究员、审核员两个模式及英文/中文切换；默认英文。用户实际操作已通过 Record #13 的 ZIP＋Proof 审核，无需手动输入可信摘要。公开网站独立提供研究展示和浏览器核验，不把完整 Python 工作台开放公网。

本轮不新增功能或策略，只完成依赖、解释器、README、代码版本及交接整理。

## 2．两个角色怎样完成一次任务

### 研究员

1. 在 Argo 中正常完成某次回测。现有导入入口读取直接包含 stats.yaml 的结果目录，不是任意选择某个账本就自动成为完整运行。
2. 在工作台导入结果，关联已经取得的行情、策略源码及可取得的执行材料。导入创建快照，不启动新回测。
3. 查看参数、执行配置和材料状态，开始分析与独立复算。
4. 查看明确选定的 Analysis。当前有效且适用时，可冻结交付；缺材料或不支持也必须保留限制。
5. 创建独立 Delivery ZIP，每次版本独立，不覆盖历史。
6. 重要版本可以在本地终端明确执行登记命令。网页只准备命令，不接收私钥和 keystore 密码，不发交易。
7. 登记成功后刷新凭据，分别下载 ZIP 与 Proof，一起交给审核员。Proof 不能写回原冻结 ZIP，也不能从其他 Delivery 借用。

### 审核员

1. 从独立认可的来源取得审核工具及可信网络配置；从约定渠道取得授权的 ZIP 与对应 Proof。
2. 解压 ZIP，Proof 保存在解压目录外。选择交付目录及 Proof，不需要先选择发送者 Run/Analysis。
3. 手动可信 SHA-256 可以留空。Proof-only 流程重新计算实际清单摘要，再按可信配置查真实链上记录。
4. 工具重新导入收到的原始结果，在接收方隔离目录中独立复算；不会直接把发送者 replay.json 的 pass 当作自己的 pass。
5. 分别读文件完整性、区块链版本和独立复算结果。完整记录可展开/下载；历史结论不覆盖。

审核员不需要完整 Argo、Go 工具链、发布者钱包、私钥或测试币。仍需要 Python、数据依赖；查链还需要 Node、Hardhat 依赖及本地编译 artifact。

## 3．核心文件怎样配合

```text
浏览器 workbench.html/css/js + workbench-i18n.js
              ↕ loopback HTTP
review_server.py → workbench_api.py（受控任务、选择授权、状态和下载）
              ├─ run_import.py → 独立 Run 快照
              ├─ run_analysis.py → 独立 Analysis
              ├─ run_delivery.py → 冻结 ZIP、Manifest
              └─ run_receiver.py → 接收方全新审核
                        ↘ verify-run-delivery.ts → 可信 Chainlab 只读核验
```

| 文件 | 责任与边界 |
| --- | --- |
| review_server.py | 正式本地启动入口，默认 127.0.0.1:8765；Host/Origin/请求边界和固定路由 |
| workbench_api.py | 将页面动作连接已有 Python 核心；原生文件选择授权 token、固定 worker、并发锁和超时；没有签名动作 |
| workbench.html/css/js | 角色和三阶段流程、研究结果、历史选择、交付与接收审核；状态来自真实后端 |
| workbench-i18n.js | 统一显示字典及语言偏好；不改变表单输入、审核数据、原始 JSON 或 Proof |
| run_import.py | 读取 stats.yaml、原始成交等，记录 Native Run ID、参数、文件状态和导入时哈希；无法确认的历史来源保持未知 |
| run_analysis.py | 围绕一个系统 Run，适配既有计算/诊断；保存独立 Analysis，检查输入及工具/环境新鲜度 |
| independent_replay.py / build_cases.py | Qiyuan 已有重放和账户重建实现，适配层复用其函数；不在交接中重新改策略规则 |
| return_diagnostics.py / regime_analysis.py | 既有收益、年度、市场状态、基准、仓位、成本与利润集中诊断 |
| run_delivery.py | 显式 Run＋Analysis 绑定，冻结相对路径文件清单及 ZIP，原字节 SHA-256、元数据绑定、路径检查 |
| run_receiver.py | 只用收到材料和可信本地工具重新审核，隔离导入/复算、查链、不可覆盖记录和新鲜度 |
| scripts/run-chain-tools.ts | 单次交付登记/核验适配及 Python 解释器选择 |
| scripts/verify-run-delivery.ts | 只读核验实际交付和 Proof；不请求签名 |
| scripts/anchor-run-delivery.ts | 需显式批准摘要的发布者终端登记入口，不应被普通审核调用 |
| scripts/audit-tools.ts / chainlab-tools.ts | 复用登记、链/创世块、合约、摘要、事件及交易核验，预期发布账户政策 |
| contracts/BacktestRegistry.sol | 现有登记表合约，本轮不修改或部署 |
| scripts/chainlab-manifest.json | 审核工具自身的可信网络、合约和预期发布账户配置，不能由收到的包自报替代 |
| review_workflow.py / unified_audit.py / research_delivery.py 等 | 历史三案例联合准备、审核和批量交付，继续保留；不作为新用户主入口 |

完整 Argo Go 工程位于独立 checkout。主仓库的 vendor/argo-fixes 保存 Qiyuan 的 12 文件补丁和后续 Windows 修复的独立材料，不等同于完整引擎安装包。重建 Go 引擎与安装本地审核工具是两条独立流程。

## 4．区块链与“双层完整性”究竟证明什么

第一层：逐个计算文件原字节 SHA-256，与 Delivery Manifest 比较，并检查 Run/Analysis 等内部身份绑定。它能发现“文件改了、清单没改”。

第二层：计算整个 delivery-manifest.json 的原字节 SHA-256，与已认可的历史链上承诺比较。用户收到的 Proof 指向历史登记；审核工具仍自行核验可信网络、创世块、合约、发布账户和交易证据，不能只信 Proof 自报信息。

这能发现“文件和清单一起改，使本地自洽，但不再是原登记版本”。本地前置绑定失败时不会假称执行过 RPC 查询。

独立复算是第三条独立证据：按支持的信号、撮合、费用与账户规则重新算，核对原成交和每日组合 NAV。文件层自洽、链层匹配都不能代替它。

| 结论 | 不代表什么 |
| --- | --- |
| 文件与清单匹配 | 不自动代表原版本或计算正确 |
| 清单与可信历史链记录匹配 | 不认证未来收益、算法正确或运行时来源 |
| 复算通过 | 不补造历史源码/二进制构建证据 |
| 发布账户匹配 | 不等于现实个人/公司身份认证 |
| freshness=current | 表示输入对应当前记录，不等于审核全部通过，也不表示 RPC 持续可用 |

历史三个审计包登记为 Records 9–11；Record #12 是此前三案例联合交付清单；Record #13 是单次 MA60 交付：

```text
Delivery: delivery-e4fefeb784984cd9962924a90386280f
Manifest SHA-256: 2293f5f084dc7f930393d13994bbfa338ad28d54d57ffdb17627125e63994edb
Record: 13   Block: 168
Transaction: 0xe8586bd2ae6b2fba03e9ca20ad87e5626a0c422f5145b6bb3fc018c3fddf6daf
```

旧记录和冻结材料全部保留。不应为了演示再次登记现成版本，也不要编辑历史包消除路径或格式差异。

## 5．实验与证据怎么找

| 已完成验证 | 结果/证据位置 |
| --- | --- |
| 三个真实策略 | MA60 168、EMA20 390、Williams14 172 笔，共 730；各 1765 日 NAV，共 5295 次比较。见 final_project/cases/three_cases.md 与 docs/evidence/step5b1-20261202 |
| Argo 构建及运行关联 | docs/evidence/step2-20261202；历史 Windows Go 完整测试摘要在 step0-20261202/historical。历史结果与本轮运行要分开 |
| 单次导入、分析、冻结交付 | docs/Step5A_*、Step5B1_*、Step5B2_* 及对应 evidence |
| Record #13 真实登记及接收审核 | proofs/run-deliveries 中正式 Proof；docs/evidence/step5b3-20261202 |
| ZIP＋Proof，不提供手动摘要 | docs/evidence/step5c2-20261203；独立接收目录实测通过，168 笔/1765 日 |
| 篡改和异常 | step5c2 的 A–E：原材料通过；无 Proof 为未登记；只改成交文件失败并阻断；同步更新文件及清单后复算失败且原 Proof 绑定失败；错配 Proof 失败 |
| 双语、历史分组与视觉 | docs/evidence/step5c3-20261203、ui-polish-20261203；语言切换保留业务状态，不发业务 POST |
| 本轮整理及回归 | docs/evidence/final-handover-20261203/README.md；以该处实际日志为准，不沿用旧测试数量冒充本轮结果 |

收益表是历史探索后的三个研究案例，不是样本外表现，也不是基金实盘业绩。不要把 730/5295 写成“认证盈利真实性”。

已有 A–E 的 FAIL 截图有时是页面读取已保存隔离实验记录，它是历史呈现证据；真实 Record #13 核验则明确标作实际只读查询。报告中也要保留这个区别。

## 6．本地工作台与公网网站

- 本地：完整输入材料、单次导入/分析、独立复算、交付和接收审核；默认只绑定本机，不当公网生产服务使用。
- 公网：https://argo-research-audit.bcxyz.workers.dev/ 。用于批准公开的研究展示、浏览器本地文件摘要和只读核验入口，不在线运行完整 Python 重放。
- 完整交易细节和源材料不因网站已经上线而自动获得公开许可；public 构建与含内部成交的 preview 构建不能混淆。本轮未改公网代码或发布内容。

## 7．安装、维护与演示

正式命令以根目录英文 README 为准。Windows PowerShell 建立 `.venv`，安装 `requirements-workbench.txt`；查链还需 `bun install --frozen-lockfile`、`bun run build` 生成现有合约 artifact，再以 `.venv` Python 启动 `final_project/review_server.py`。

没有新增一键安装脚本。新用户不应复制旧 build 或 diagnostics-venv。新工作台依赖文件固定四个已经在本机测试的包；旧 requirements 仍保持原字节，避免破坏历史来源基线。只读子进程明确使用服务本身的 Python；终端适配器兼容 .venv 和旧环境，但不从收到包中执行程序。

普通审核不配置 PRIVATE_KEY；登记人的签名配置独立保存在本机。不要把密钥、密码或 .env 发给队友。用户正常安装只编译合约，不重新部署。

空安装支持空历史列表，但不会凭空出现受管 Record #13 示例。应通过认可渠道单独提供原 ZIP＋Proof，审核员直接选择接收目录。完整 ZIP 在忽略的 build/run-deliveries 下，不随 Git 克隆取得；不要为填充示例而公开内部研究材料。

演示建议：

1. 研究员选材料齐备的 MA60，展示参数和来源，开始分析，解释净值与基准。
2. 展示选定 Analysis 的复算结果和当前有效性，再创建/复用交付；不在课堂重复登记 #13。
3. 切换审核员，以对应 ZIP＋Proof、空手动摘要开始实际审核，展示三项 PASS 及来源限制。
4. 展示一份明确标注的隔离篡改记录：文件/清单/复算分别解决不同问题。
5. 若现场网络不可用，直接显示 network_unavailable，并使用标注时间的历史核验日志作备份，不把历史 PASS 当实时结果。

维护：每次更新工具停止并重启服务，Ctrl+F5 刷新。旧审核可能因工具指纹变化而 stale，这是正确区分版本，不删除旧结论。备份本机记录可走受控渠道，不将整个 build 上传 GitHub。

## 8．共同仓库差异与安全合并

本轮只执行了 fetch，没有 push/merge。2026-12-03 获取到 origin/master = **daa4cf1**，包含 Qiyuan 新增的 `93871c9`（QuantConnect/LEAN 实测）和 `daa4cf1`（终期要求）。本轮提交前与远端分叉为远端 2 个、当前分支 12 个独有提交；最终交接 commit 会再增加本地提交。

远端改动涉及 README、.gitattributes、竞品文档、competitors/quantconnect，以及终期提交要求文档。目前尚未合入本工作区，不能把未合并代码描述成当前工作区已验证。**不要使用我们更新的 README 直接覆盖 Qiyuan 新增的研究/课程要求入口。**

交接建议：

1. 双方先确认本轮最终稳定 commit 和需要共享的材料；审阅完整 diff，不直接整目录复制覆盖。
2. 在独立集成分支/工作树从最新 origin/master 开始，再合入开发分支的稳定版本，保留双方提交历史。
3. 重点人工处理 README 与 .gitattributes。英文启动指南保留，Qiyuan 的竞品与终期要求链接也要保留；不要更改冻结材料的字节约定。
4. 保留 competitors 下队友独立研究，不把其未提交修改混入我们的交付。
5. 合并后重新执行 Python、构建/类型/模拟链测试，以及收到原 Record #13 包的只读审核；再由双方决定 PR、push 和 merge。

建议纳入：当前工作台代码/字典、解释器修复、requirements-workbench.txt、README、FINAL_HANDOVER、必要测试、经检查的本地验收摘要和 UI 证据。

不要纳入：.vscode、个人配置、.env、私钥/keystore、.venv、node_modules、artifact/cache、大型 build 生成物、未确认的诊断图片/JSON变动及其他未确认研究文档。本轮保留它们的本地现状，不删除。

已跟踪的原始行情、账本、源码快照及 Git 历史中的内部路径仍需团队公开权限复核。ignore 不会移除历史。根项目许可和第三方代码/数据再分发说明尚待确认；本轮不新增许可证决定、不删正式材料、不改写 Git 历史。公开批准目前只覆盖聚合曲线与诊断，不能推广到完整 Record #13 ZIP。

## 9．最终报告与汇报怎样使用本交接

用“问题—流程—三种证据—实际实验—边界”讲主线，不按代码文件逐个讲。

- Argo Workflow Integration：说明是外部已有运行导入、运行身份和交付关联；不是 Argo 原生 macOS UI 已经重做。
- Automated Source Checks：自动列出实际材料/缺失项、原字节指纹和来源限制，而不是声称历史二进制身份已经认证。
- 三案例和异常实验：展示计算一致、文件变化、清单整体替换、未登记、错误凭据和网络错误的不同结论。
- 个人贡献：Qiyuan 的研究、诊断/复算和竞品，与 Xinyue 的工程复现、存证、来源/交付集成和工作台应由双方逐项确认，不凭代码量决定归属。
- 参考远端 daa4cf1 的终期执行清单：报告 I 问题与摘要、II 市场/竞品、III 技术设计、IV Tokenomics 可选、V 源码。当前不发行代币，不编造市场规模、客户或效率百分比。
- PPT 主稿可按原建议压到三分钟：问题与反馈 → 真实流程 → 核验结果 → 边界。课程截止时间及组别分类在远端文档中仍有待核对事项，应由双方按课程官方要求确认，不能以本工程文档替代。

## 10．仍需双方确认

1. Qiyuan 在另一台 Windows 电脑按 README 安装，并用独立传送的 #13 ZIP＋Proof 验收；本机回归不等于跨电脑成功。
2. 原始行情、成交、策略快照、完整 ZIP 和内部证据哪些可以公开；未经批准不新增公开分发。
3. 许可证、第三方代码/数据来源与发布范围。
4. 远端新研究、README 冲突和个人贡献归属。
5. Final Report/PPT 的课程格式、日期、分工及课堂网络失败备份。

系统当前不再扩展新策略、付费服务器、合约或其他功能。优先完成交接、跨电脑复查及最终汇报。
