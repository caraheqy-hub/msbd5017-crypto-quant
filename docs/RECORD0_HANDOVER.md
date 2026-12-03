# Group 26 网站与新网络 Record #0 精简交接

本说明针对上一轮精简交接 PR #3 之后的增量，不是重新交付整套项目。代码仍以单次 Run 为基本单位，研究包、计算规则和旧登记材料保持不变。

## 本轮完成了什么

1. 英文静态公网网站六页面完成更新与简化，展示组别更正为 Group 26；Overview 为三项成果和五步流程，Research 保留原有真实三案例，Delivery 解释交付机制，Verification 提供真实哈希与只读核验，Comparison 保留有证据的实测和 Not Tested，Help 为两种角色流程及本地安装入口。
2. 三类公网实验：原文件匹配；只改文件时文件失败；同时改文件和清单时，两者自洽但无法匹配原登记承诺，明确 RPC NOT QUERIED。公开样本只覆盖 1/14 文件，不能声称完整研究包通过。
3. 流程图采用本地 Lucide SVG，附原许可证；两张经过检查的英文工作台截图用于使用指南，不上传整套开发截图。
4. 原 Chainlab RPC 的创世块身份变化、旧合约及交易无法从当前端点查到。用户在新网重新部署同一合约并登记同一 MA60 清单；没有改 ZIP 或 Manifest。旧 Record #13 Proof 和旧配置保持原始字节。
5. 本地工作台增加可信启动模式，支持新配置、新 Proof 的匹配/下载和接收方审核，不重新开发算法，不执行收到的代码，不接收网页或 ZIP 指定的网络信任配置。

公网地址：https://argo-research-audit.bcxyz.workers.dev/ 。用户已手动更新原 Cloudflare 项目，并确认公网登记、Proof 下载及三种核验场景结果符合预期。本次整理只保存源码，不再次部署或登记。

## 新旧登记如何区分

| 项目 | 旧登记 | 新登记 |
|---|---|---|
| Record ID | 13 | 0 |
| 合约 | 0x35887245652F53eA72c8D6a9FD595c9bE78Cb284 | 0x790039662c43307e40c09e504a2801c2C219031c |
| 创世块 | 0x02f0e710b8cd892a4c07c37a9692f3fe855d4fd6e23163f3ab6e40aa3895df24 | 0x907608192725d82e3d1a67b10a9d947cbf6a175369c0c8dfd240db9963ef26cc |
| Proof 目录 | proofs/run-deliveries/ | proofs/run-deliveries/recovery-20261203/ |

Chain ID 都是 31337，因此不能仅靠 Chain ID 或编号认定是同一网络。旧 Proof 仍是历史凭据，但当前端点不能核验原网，不能称其已恢复。旧材料未删除，新 Proof 也没有冒充旧 #13。

新登记交易：`0xd8fe6266d9a800aafeaafef23be7e4ef3b2350bec49a72bcc61661fc167e74be`，区块 7。

共同交付版本：`delivery-e4fefeb784984cd9962924a90386280f`；共同清单 SHA-256：`2293f5f084dc7f930393d13994bbfa338ad28d54d57ffdb17627125e63994edb`。

## 如何启动和演示

按根 README 安装 Python 3.11 和 Node/Bun 依赖、编译已有合约后，在 Windows PowerShell 的仓库根目录运行：

```powershell
$env:ARGO_CHAINLAB_PROFILE = 'recovery-20261203'
.\.venv\Scripts\python.exe -u final_project/review_server.py
```

打开 http://127.0.0.1:8765/ ，保持终端运行。先关闭占用 8765 的旧服务，更新后 Ctrl+F5。未设置模式仍为 legacy，保留历史兼容；当前网络演示必须显式选择 recovery-20261203。

新电脑没有私有 Run/Analysis/交付库是正常的，不要求存在示例按钮。接收审核只需另行取得授权的原 MA60 ZIP，完整解压，再选择新 Proof：

`proofs/run-deliveries/recovery-20261203/delivery-e4fefeb784984cd9962924a90386280f.proof.json`

Reviewer Workspace → 选择交付根目录 → 选择 Proof → 手工摘要留空 → Start Independent Review。完整审核应核对 168 笔成交和 1765 日组合 NAV。源码克隆本身不含完整 ZIP；不要为得到它而重新生成或覆盖正式研究材料。审核者不需要 Argo 引擎、发布者私钥或测试币。

研究员仍可导入一次已有 Argo 回测，诊断和复算后创建独立交付。当前恢复专用登记脚本只针对这份明确批准的 MA60 交付；不要把它当成任意交付的新登记入口。本轮不增加通用登记功能，未登记运行仍可做文件检查与适用复算。

## 核心文件与边界

| 文件 | 用途 |
|---|---|
| final_project/chainlab_profile.py | 只允许可信终端选择 legacy 或 recovery-20261203，解析固定配置/凭据路径，拒绝任意路径 |
| final_project/run_receiver.py | 接收方实际重算，记录模式/工具/配置指纹；恢复模式强制只读子进程，不能继承登记批准和密钥 |
| final_project/workbench_api.py | 示例、Proof 下载、匹配、登记准备使用当前可信模式；保留目录授权与请求安全边界 |
| final_project/test_chainlab_profile.py | 新旧配置隔离、错配 Proof、路径边界和只读环境测试 |
| scripts/chainlab-recovery-20261203.json | 已确认的新网身份、合约、发布账户及受控目标摘要，无私钥 |
| scripts/recover-run-delivery-20261203.ts | 复用现有策略；默认只读 prepare，显式批准才 anchor，verify 可核验接收方快照；新 Proof 外置且禁止覆盖 |
| web/argo-research-audit/ | 静态六页面、构建过滤、真实核验及浏览器测试；不运行 Python，原始成交不公开 |

独立复算通过不认证历史构建身份；unknown/unverified 保持不变。现有新旧审核均为有时间范围的证据，不代表 RPC 永久可用。原研究图表继续从旧冻结三案例材料提取和校验，不能错误归到新 MA60 存证。Group 26 仅更正展示，旧 schema/登记字节保留原标识。

## 本次上传与不上传

上传必要源码、测试、当前配置、新公共 Proof、Lucide 图标及许可证、使用指南所需的两张截图、README 和本说明。不新增第四个研究案例，不修改合约或策略规则。

不上传：build/dist、整套截图/日志、虚拟环境、keystore/密码/.env、原始行情/成交/源码快照、完整研究 ZIP、本机历史 Run/Analysis/Audit 数据。它们在本机保留，完整 ZIP 只通过授权渠道提供。原 master 已跟踪的历史材料不擅自删除或改写。

完整测试日志与本次真实审核证据保留在本地忽略目录；下方记录测试摘要，不将历史成功冒充本次运行。

## 本次精简分支验证

- 独立精简目录安装 Bun 锁定依赖、编译和 TypeScript 类型检查通过。
- Python 共 107 项通过。初次执行继承了不完整的 Git 临时配置环境，清理仅测试进程的 GIT_CONFIG 环境变量后完整重测通过，未修改 Git 配置文件或业务规则。
- 合约/TypeScript 实际 20 项通过（8 Solidity＋12 Mocha）、1 项因未带入私有原 ZIP 明确跳过；Hardhat 汇总数字 21 含跳过项，不能写成 21 全通过。模拟链不是 Chainlab 交易。
- 网站 15 项既有低层检查、13 组当前交付规则检查通过；23 组真实 Chrome 检查通过，新网实际只读查询 MATCH，注入故障和 mock RPC 明确区分。三种场景、下载、六页面与移动端均检查。
- 精简目录实际接收审核 audit-8bc3afbbaa33422e8dcb6588e66c7617：仅从授权 ZIP 解压材料与新 Proof 输入，重新导入/复算；文件、元数据、诊断、复算及链均 pass，168 成交/1765 日 NAV，freshness=current、errors=[]、来源仍 unknown/unverified。没有发送者 Run/Analysis 库，也不执行包内程序。
- 上述完整 ZIP 只用于本地授权测试，未加入本分支。原旧 #13 和新 #0 Proof、两份可信配置、原 ZIP 和 Manifest 哈希与先前保护快照一致。旧三案例包和 #12 冻结来源在网站导出时逐字节校验通过。
- 本轮无真实上链交易、无再次公网部署。真实 RPC 成功只代表检查当时的观察，不保证未来端点不会重置。

没有另一台电脑安装验收；Python 使用本机已有数值环境，Node 依赖在精简目录独立安装。本机隔离检查不等于跨电脑验收。

## GitHub 交接顺序

独立分支基于最新 master，选择文件生成一个本地提交；不合入旧完整开发分支的截图/日志历史。先由用户推送这个分支，再创建 base=master 的 PR 给 Qiyuan 审阅，暂不合并。原工作区未确认的研究图表、所有本地历史分支与正式材料继续保留。
