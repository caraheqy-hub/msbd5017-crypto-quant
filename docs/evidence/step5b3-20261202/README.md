# Step 5B.3 证据

- `isolated-receiver-audit.json`：真实用户 MA60 单运行交付的接收方独立计算记录。
- `isolation-guard.json`：真实执行期间禁止发送者运行库、分析库、原研究目录及旧案例输入访问，违规 0 次。
- `receiver-tests.log`：新增 7 项接收方隔离正负例通过。
- `python-tests.log`：89 项全量 Python 回归通过；负例日志中的 failed 属预期测试。
- `hardhat-build.log` / `typecheck.log`：构建和类型检查成功。
- `simulated.log`：20 项测试通过（8 Solidity + 12 Mocha）。
- `simulated-real-proof.json`：用户真实交付清单的模拟 EVM 登记及核验，明确不是 Chainlab proof。
- `registration-preparation.json`：待用户决定的真实登记摘要、网络/账户、外部 proof 路径及预计 1 笔交易。
- `protected-files.json`：2560 个既有材料原字节不变。

没有发送真实交易。网络故障/发布账户分支包含明确 mock 测试，不冒充真实网络故障实测。
个人临时目录在日志中替换为占位符；包内保存的原历史记录未修改。
