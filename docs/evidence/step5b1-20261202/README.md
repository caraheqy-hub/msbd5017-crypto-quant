# Step 5B.1 本次执行证据

- `summary.json`：三真实 Run 的计算结果、Analysis ID、负例与保护范围摘要。
- `run-*.json`：最终程序版本对各 Run 实际执行的完整结果及输入/工具指纹。
- `missing-market-data.json`：用户实际缺行情导入记录，blocked。
- `unsupported-strategy.json`：隔离 RSI 配置，unsupported；未改原始记录。
- `all-tests.log`：75 项全量 Python 回归通过。
- `new-tests.log`：新增 8 项测试初次执行记录，之后随全量套件再次通过。
- `protected-files.json`：2346 个已有材料原字节 SHA-256 未变。

没有真实链调用、登记或 ZIP 生成。命令的计算通过不升级历史来源身份。
个别测试内部输出 failed 是预期负例；日志中个人临时目录已替换为占位符。
