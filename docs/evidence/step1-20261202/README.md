# Step 1 验收证据

- baseline.json：Step 0 提交和明确文件清单。
- test-results.json、python-baseline.log：40 项 Python 测试及全部命令退出码。
- hardhat-build.log、typecheck.log、simulated-tests.log：构建、类型检查、15 项内存链测试。
- source-integrity.log：三案例来源核查。
- real-audit-example.json：最终真实快照审核与 Chainlab 只读成功；外层 freshness 为当次观察。
- page-checks.json、audit-page.png：真实 Chrome 交互，POST 失败/重复点击场景标注 mock。
- protected-files.json：六份真实包/proof 前后 SHA-256 不变。

本次证据不是上链记录。完整本地审核快照仍在被忽略的 build/audit-records，不提交该目录。样例内部相对证据引用对应本机审核目录，本文件仅复制完整 JSON 供审阅；不把缺失原始快照的复制样例当作完整可重跑交付包。详细设计、限制和启动方式见 ../../Step1_统一审核工作流_20261202.md。
