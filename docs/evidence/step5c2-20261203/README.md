# Step 5C.2 验收证据

## 测试与边界

- Python 全回归：**103 tests，112.148 秒，全部通过**，见 `python-tests.log`。
- 最后小调整后再次执行 Receiver 回归：**8 tests 通过**；API/Proof 专项：**13 tests 通过**。
- 正式 `8765` 浏览器新流程：**4 组检查通过**；原有研究员/审核员完整浏览器回归：**14 组通过**，无未捕获 JS 异常。
- 正式服务版本由页面与 bootstrap 同时断言为 **Step 5C.2**，见 `service-version.json`。
- **3260 个既有文件原字节 SHA-256 不变**，见 `protected-check.json` 和 `protected-files.json`。
- 真实链证据：A 场景及正式页面示例为真实 Chainlab 只读查询；B/C/D/E 没有 RPC 查询。未发送交易，未部署合约。

浏览器测试实际点击 ZIP 和 Proof 下载，文件分别与受管原文件逐字节一致。原 ZIP SHA-256：`27b5738bb735abac6e56c878c053398eddd04b5575ef70ecc8bd895909277e59`；原 Proof：`36c3fa32b820666ce4ba50bb24f928378b4fd0086c66180db94979090dc6bf47`。两者的 SHA 不等于 Manifest 登记摘要，这是不同文件。

正式已登记 Manifest 摘要保持 `2293f5f084dc7f930393d13994bbfa338ad28d54d57ffdb17627125e63994edb`，Record #13，历史原材料不变。

## A–E

`isolated-acceptance.json` 记录五个实际接收实验。`A-proof-only-audit.json` 至 `E-wrong-delivery-proof-audit.json` 保存完整记录。

| 实验 | 文件 / 复算 / 区块链 |
| --- | --- |
| A：下载、独立解压，仅 Proof | pass / pass（168、1765）/ 真实链 pass，来源未认证 |
| B：无 Proof 的未登记版本 | pass / pass / not_registered，no RPC |
| C：改成交数量，不改清单 | fail / blocked / blocked，file_integrity，no RPC |
| D：成交及关联文件指纹、清单同步替换 | pass / fail / version_mismatch，local_proof_binding，no RPC |
| E：另一交付配 #13 Proof | pass / pass / verification_failed，local_proof_binding，no RPC |

所有场景手动摘要均为空。D 特别同步了运行与分析的内部哈希绑定，使文件层真正自洽后再测试原历史凭据的作用。没有把未执行的 RPC 描述为链上查询失败。接收方计算访问全部受守卫约束到自身隔离 Store；该守卫不模拟计算成功或链上结果。

`formal-browser-proof-only-audit.json` 为正式页面实际示例审核；`browser-tests.json` 包含具体记录 ID。`regression/` 是本阶段重新执行旧交互流程产生的新证据，没有覆盖 Step 5C.1 历史证据。

## 截图

- [研究员整体](researcher-anchored-delivery.png) / [登记状态及 ZIP、Proof 双下载](researcher-proof-downloads.png)
- [未登记版本与命令准备](researcher-unregistered-preparation.png)
- [审核员 Proof 优先](reviewer-proof-only.png) / [三项真实审核结果](reviewer-three-check-results.png)
- [研究员移动尺寸](researcher-mobile.png) / [审核员移动尺寸](reviewer-mobile.png)

## 复现

在项目根目录启动正式服务后：

```powershell
node final_project/test_anchored_workbench_browser.mjs
.\build\diagnostics-venv\Scripts\python.exe final_project/validate_anchored_delivery.py
.\build\diagnostics-venv\Scripts\python.exe -m unittest discover -s final_project -p 'test_*.py'
```

前两个脚本是针对本机现有 Record #13 的显式验收脚本，后者从浏览器下载目录取材料，并生成新的唯一隔离目录；不是通用安装器，不执行导入包中的程序。

限制：本机 UI Automation helper 启动失败，无法自动驱动 Windows 原生目录/文件选择框。正式页面的真实示例及下载已测，下载文件的独立目录审核另测；**用户仍须亲自在正式页面选择新解压目录和下载的 Proof 完成最后人工交互验收**。Chrome 390px 模拟不等同真实手机或跨电脑验收。
