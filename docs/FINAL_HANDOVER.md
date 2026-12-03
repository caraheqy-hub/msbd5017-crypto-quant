# Group 27 精简交接

这是两人的共同开发交接说明，不是课程最终报告。交接候选分支为 `codex/handover-clean-20261203`，基于 Qiyuan 最新 `master`（daa4cf1），选择性带入完整本地整合版本 ab794d8 的代码。没有改写原分支历史，没有 push 或合并 master。

## 1．我们完成了什么

Argo 运行回测；我们的工具围绕一次已有回测，完成研究解释、独立复算、版本交付及接收审核。系统是 run-based，不要求同时运行三个策略。

MA60、EMA20、Williams14 是验证案例：分别核对 168、390、172 笔成交，共 730 笔；各 1765 日组合 NAV，共 5295 次比较。这些是计算核对覆盖量，不认证投资业绩或未来收益。

已完成本地研究员/审核员双模式、英文/中文切换、运行导入、来源检查、诊断与独立复算、独立 ZIP、可选登记及 Proof-only 审核。公网网站负责研究展示及浏览器核验；完整 Python 工作台只在本机运行。

## 2．完整操作流程

研究员：Argo 先完成一次回测 → 导入直接含 stats.yaml 的结果目录 → 关联行情/源码等材料 → 查看参数与来源 → 独立分析和复算 → 明确选择 Run 和 Analysis → 冻结独立交付 ZIP → 重要版本可显式登记 → 将 ZIP 与对应 Proof 一起交给审核员。

审核员：从独立认可来源取得审核工具 → 解压授权的 ZIP → 选择交付目录与 Proof → 手动可信摘要可留空 → 重新检查文件、元数据、计算及链上登记 → 保存独立审核记录。

审核员不需要 Argo、研究员私钥或测试币，但需要 Python 依赖；真实查链还需 Node、项目 Hardhat 依赖及本地编译 artifact。启动方法见根目录中文 README。空安装没有运行历史是正常的，完整示例通过另行受控传送获得。

## 3．代码关系

| 模块 | 责任 |
| --- | --- |
| final_project/review_server.py | 正式入口，默认 127.0.0.1:8765，保留本地 Host/Origin 和固定路由限制 |
| final_project/workbench_api.py | 原生选择授权、固定 worker、并发/超时、任务与下载接口；无签名接口 |
| final_project/workbench.html/css/js、workbench-i18n.js | 双角色、历史管理、研究展示和语言切换；不改变底层审核数据 |
| final_project/run_import.py | 单次原生运行快照、配置和导入时文件指纹；无法证明的历史身份保持未知 |
| final_project/run_analysis.py | 选中 Run 的分析与重放适配，保存独立 Analysis 和新鲜度 |
| independent_replay.py、build_cases.py | Qiyuan 的既有独立计算和账户重建函数，继续复用 |
| return_diagnostics.py、regime_analysis.py | 年度、市场状态、基准、仓位、成本及利润集中诊断 |
| final_project/run_delivery.py | 显式 Run/Analysis 绑定、冻结清单、ZIP、严格相对路径和文件核验 |
| final_project/run_receiver.py | 仅使用收到材料及可信本地工具，重新导入/复算/查链，生成新接收记录 |
| scripts/run-chain-tools.ts、verify-run-delivery.ts | 单次交付与只读链核验适配；Python 由可信后端明确传入 |
| scripts/anchor-run-delivery.ts | 用户显式确认后的终端登记入口；网页不处理私钥或密码 |
| scripts/audit-tools.ts、chainlab-tools.ts | 复用链、创世块、合约、发布账户、事件和交易等核验 |
| scripts/chainlab-manifest.json | 审核工具自身的可信配置，不接受 ZIP 自报的信任对象 |
| contracts/BacktestRegistry.sol | 原有登记合约，本次不改、不部署 |
| review_workflow.py、unified_audit.py、research_delivery.py 等 | 旧三案例联合准备、审核与交付，保留兼容 |
| web/argo-research-audit/ | 已部署网站的源码；重建需要授权的本地冻结材料，不是安装工作台的前提 |
| vendor/argo-fixes/ | Argo 原有补丁及独立 Windows 修复；完整 Go 工程仍是单独 checkout |

## 4．存证和双层完整性

第一层：逐个文件对 Manifest 的哈希及内部绑定，发现“文件变了，清单没变”。

第二层：整个 Manifest 的原字节 SHA-256 对认可的历史链上承诺，发现“文件和清单一起变了”。Proof 只提供查询线索，不能凭其自报信息认定登记真实存在；还要使用可信网络/创世块、合约、发布账户和交易证据核验。

独立复算是另一项证据：用收到的材料重新算信号、成交和共享资金组合 NAV。不能直接采信发送者 replay.json 的通过结论，也不能把单资产统计余额当组合 NAV。

历史包为 Records 9–11；联合交付为 #12；单次 MA60 交付为 #13：

```text
Delivery ID: delivery-e4fefeb784984cd9962924a90386280f
Manifest SHA-256: 2293f5f084dc7f930393d13994bbfa338ad28d54d57ffdb17627125e63994edb
Record: 13   Block: 168
```

Proof 在 proofs/ 的对应目录。原 ZIP 不在源码交接中，必须另行传送；Proof 放在解压目录之外，不写回冻结包。新交付不能继承旧 Proof。不要为演示重复登记已有 #13。

文件匹配不证明计算正确；链匹配不认证历史来源或未来收益；账户匹配不等于现实身份认证。current 仅说明输入与记录对应，历史链 PASS 不是当前网络可用性的保证。工具版本变化可以使旧审核 stale，但不修改旧结论。

## 5．实验、测试与本地档案

完整本地历史包括：三案例 Argo 重跑/730 笔核对、Windows Go 测试、单次导入/分析/交付、Record #13 真实登记与只读审核、篡改及缺失实验、双语和历史管理验证。

已实际演示：原 ZIP＋Proof、不提供手动摘要，168 笔/1765 日与链上核验通过；无 Proof 显示未登记；只改成交文件则文件失败/复算阻断；同步更新文件和清单后文件自洽但复算和原 Proof 绑定失败；错配 Proof 失败。前置失败未查询 RPC，不能称为 RPC 查询失败。

原始截图和日志继续保存在本地 `codex/final-handover-20261203`（ab794d8）及更早完整分支，未删除。精简分支不合入这些分支的提交历史，而是选择文件生成新提交，避免删除日志后仍把其历史推上 GitHub。需要复查原始证据时，双方受控交接，不默认公开全部档案。

[测试说明](TESTING.md) 给出可运行命令及本次精简检查结果。少量真正需要的测试数据作为 test/fixtures 下的夹具保留，不包含完整研究包。单元测试自己生成隔离数据，不把模拟链测试写成 Chainlab 验证。

## 6．本地与公网、演示和维护

- 本地：完整研究和接收审核，默认 loopback；不要将 Python 开发服务直接开放公网。
- 公网：https://argo-research-audit.bcxyz.workers.dev/ ，只承担批准公开的展示和浏览器核验，不在线运行完整 Python 复算。
- 演示：先展示一次已有 Run 的来源与分析，再切换审核员，用授权的 #13 ZIP＋Proof 显示三项分开判断；网络不可用就如实说明，并明确标注备份证据的历史时间。
- 更新后停止旧服务再启动，Ctrl+F5 刷新。保留所有已交付版本及原始凭据，不在普通安装时运行历史生成器覆盖材料。
- 5 个旧程序/依赖文本需按 .gitattributes 的特定 CRLF 规则检出才能匹配既有严格来源基线；没有归一化后再验哈希，也没有放宽验证。详见 TESTING.md。

## 7．合作仓库和最终汇报

Qiyuan 的 LEAN、竞品及终期要求均从 master 保留，不在本轮改动。README 以他的中文版本为基础，当前工作台说明作为补充；后续报告和 PPT 按双方确认的课程要求准备，不凭代码量判断贡献。

汇报主线：老师提出的 Argo 工作流集成与自动来源检查 → 真实单次运行到交付 → 文件/链/复算三种证据 → 三案例及失败实验 → 支持范围和局限。属于外部工作流集成，不宣称重做了 Argo 原生界面或全面优于成熟竞品。

仍需双方确认：另一台 Windows 电脑的安装和真实接收审核、研究材料公开范围、许可证、个人贡献和课程时间/格式。Qiyuan 既有的终期要求和竞品入口仍在 README。

## 8．精简范围与公开边界

新增交接仅包含运行代码、测试、两份中文交接/测试文档、README/依赖配置、公开登记凭据和修复材料。没有新增整套日志/截图、完整 ZIP、原始行情/成交或个人配置。

本次新增文档不包含个人电脑路径；原 master 中早已存在的历史参考脚本、研究材料及文档不擅自删除或改写，严格哈希的历史来源也不随意脱敏。尤其原 reference_v2.py 的旧路径不是工作台运行依赖；不要把它当安装入口。

已跟踪数据和根项目许可证仍需团队确认；ignore 不移除历史。本机完整分支和研究材料不因这次精简丢失。没有 push 或合并 master，也不代表研究材料获得公开许可。


## Step 8A / 8C 增补

以上交接内容和主分支的公开 Record #0 门户保留。最新本地工作台增加完整审核包 ZIP 下载与安全接收、研究员本地发布账户配置、审核员独立预期发布者以及回执 Gas Fee；历史冻结材料和 Proof 不回写。

操作与验收范围见 [Step 8 基线](STEP8_BASELINE.md)、[Step 8A](STEP8A_REVIEW_PACKAGE.md)、[Step 8C](STEP8C_LOCAL_PUBLISHER.md)。普通审核可直接选择完整 Review Package ZIP，无需手动解压或另选 Proof；原目录＋Proof 入口保留。

用户已验收 Williams14 Record #1、172 笔成交与 1,765 日 NAV，以及错误地址 FAIL、清空恢复 PASS 和费用显示。第二个真实钱包尚未人工登记；两个模拟账户测试通过。升级后须重启本地 Python 服务。
