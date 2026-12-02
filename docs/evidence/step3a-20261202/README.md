# Step 3A 证据

registration-preparation.json：实际目标摘要、网络、单笔交易准备及范围；状态为 awaiting_explicit_user_approval。
raw-byte-profiles.json：四项明确的 LF/CRLF 原始摘要。
trusted-source-check.json、source-integrity.json：严格字节白名单和旧案例来源检查。
simulated.log：17 项内存 EVM 测试，交易哈希不是 Chainlab 交易。
python-tests.log、registration-tests.log：56 项全量 Python及5项登记专项测试。
build.log、typecheck.log：编译和类型检查。
pre-registration-cli.json：缺失凭据时只读入口在 RPC 连接前返回 not_registered。
anchor-approval-guard.json：真实登记入口没有批准摘要时被阻断，未连接或发交易。
delivery-pre-registration-audits.json：实际三案例独立复算，外部 manifest proof 仍缺失；无 RPC。
delivery-integrity.json、protected-files.json：冻结材料和 ZIP 未变，57 个文件摘要保护。

模拟链、mock RPC、实际离线复算已分开标注。本阶段没有真实 Chainlab 新登记或新只读 RPC 结果。详细命令和范围见 ../../Step3A_最终交付存证整合与登记准备_20261202.md。
