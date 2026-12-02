# Step 5C.1 实际验证证据

全部针对本地工作台；没有发送交易，也未更新公开网站。

| 检查 | 实际结果 |
| --- | --- |
| Python 回归 | **99 tests，全部通过，105.418 秒** |
| 实际 Chrome 浏览器 | **14 项检查通过**；正式 `http://127.0.0.1:8765/`，无 QA 服务/预注入路径 token，无计算成功 mock |
| 三次独立真实分析 | MA：168；EMA：390；Williams：172 笔成交；各 1765 日 NAV，均 pass |
| 接收方实际审核 | `audit-9153e7333628440c8204cbd6e7b1e19d`；168 笔 / 1765 日，复算 pass，Record #13 实时只读查链 pass |
| 新交付与下载 | `delivery-a333ad39714741a2a0c25a3c48c192b8`；实际点击下载并检查 ZIP 字节，未继承旧 Proof |
| 异常与交互 | 缺材料 blocked、隔离输入变化 stale/禁用交付、重复点击、历史选择保留、延迟旧响应隔离、更换可信依据清除旧屏幕结果 |
| 保护检查 | **2,947 文件逐字节 SHA-256 不变**；包括历史材料、Proof、冻结交付和公开网站 |
| 移动布局 | Chrome 390×844 模拟，三个研究步骤及审核员视图无整页水平溢出 |

`test-summary.json` 是摘要；`browser-tests.json` 记录实际 API 操作和产生的新记录 ID；`actual-receiver-audit.json` 是真实接收方结果；`python-tests.log` 是最终回归输出；`protected-files.json` 是检查前指纹，`protected-check.json` 是检查后比较结果。

可复现测试（项目根目录）：

```powershell
.\build\diagnostics-venv\Scripts\python.exe -m unittest discover -s final_project -p 'test_*.py'
# 先启动正式 8765 服务，再运行实际浏览器验收：
node final_project/test_workbench_ux_browser.mjs
```

浏览器脚本使用本机现有记录及 `build/step5c1/isolated-run.json` 指定的本次新导入隔离运行。它不是通用跨机器测试安装器；该隔离记录不存在时应先准备一份独立导入快照。过期实验只改这份新快照并在 finally 中恢复原字节。OS 原生文件选择器保留人工检查项，未由 headless 浏览器自动驱动。

截图：

- [研究员：选择回测](experiment-desktop.png)
- [研究员：分析概要](diagnostics-desktop.png)
- [研究员：实际净值、仓位与费用图](research-charts-desktop.png)
- [研究员：独立交付](delivery-desktop.png)
- [审核员：直接接收](reviewer-ready-desktop.png)
- [审核员：分项实际结果](reviewer-findings-desktop.png)
- [缺材料](blocked-missing-inputs.png) / [旧分析过期](stale-analysis.png)
- [移动：选回测](experiment-mobile.png) / [研究结果](diagnostics-mobile.png) / [交付](audit-mobile.png) / [审核员](reviewer-mobile.png)

浏览器未出现未捕获 JavaScript 异常。Chainlab 结果为本次查询时观察；下次网络不可用应如实显示，不沿用历史链上 pass。这里只是本机及设备尺寸模拟验收，不等同于跨电脑或真实手机验收。
