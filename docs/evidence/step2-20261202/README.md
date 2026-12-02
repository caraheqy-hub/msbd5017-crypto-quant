# Step 2 实际执行证据

- run-manifest.json / delivery-manifest.json：最终真实运行和交付清单；配套 schema 在 config/。
- historical-comparison.json：三案例 730 笔成交、每日 NAV 与历史语义一致。
- diagnostics.json：基于本次新包生成的收益诊断。
- argo-logs/：模块验证、构建及三次真实回测日志。
- receiver-final-audits.json：三案例实际接收方审核，全部 partial/current，链上为 not_registered。
- clean-receiver-results.json / clean-audit.json：同机独立可信工具目录、无 Go/Argo PATH 的接收及审核；不是跨电脑证明。
- historical-chain-readonly.json：旧三包真实 Chainlab 只读 pass；没有发交易。
- python-tests.log / delivery-tests.log / regression-results.json：50 项 Python 回归及接收测试。
- hardhat-build.log / typecheck.log / simulated-tests.log：构建、类型、15 项模拟链测试。
- protected-files.json：旧六份包/proof、旧 builder、竞品共 38 文件指纹保护。
- page-checks.json / delivery-page.png：真实 Chrome 交付交互与截图。
- blocked-attempts.json：早期实际阻断，单独标注，不伪装成成功运行。

材料是本次执行证据，不是新的链上登记。审核记录内相对证据引用对应本机 build 审核目录，docs 中的 JSON 是审阅样例，不含完整快照。完整交付及 ZIP 在 build/research-runs/delivery-d24b67fe36434118a2043a4196665fa3/，没有提交大二进制。
