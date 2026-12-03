# 新网络单次交付登记入口修复

## 问题与修复

原恢复模式仅允许已有 MA60 恢复凭据的交付准备登记说明；通用登记/核验脚本仍固定读取旧网络配置。因此新 Williams14 虽能回测、分析和创建 ZIP，却不能从网页取得正确的新网登记命令。

本次增加 `scripts/run-chain-profile.ts`，只允许本地可信终端选择 `legacy` 或 `recovery-20261203`。通用单次交付登记与只读核验使用同一选择：旧模式保留旧配置，新模式读取已保存的新网配置。新网配置中的原 MA60 目标只是恢复历史上下文，不用于限制通用交付身份。旧 `chainlab-tools.ts`、恢复专用脚本及两份 JSON 配置没有改动。

网页在验证冻结文件及清单后，为明确选中的 Delivery 生成 PowerShell 命令，包含网络模式、Delivery ID 和清单原字节 SHA-256。网页不运行该命令、不处理密码；终端脚本仍要求精确摘要批准，并拒绝已存在的 Proof、待处理登记和链上重复摘要。命令通过 `finally` 清除本次批准值。

Proof 保存在冻结 ZIP 之外；新模式目录为 `proofs/run-deliveries/recovery-20261203/`。下载仍须通过受管交付和凭据绑定检查。接收方改用通用只读核验脚本，显式传递可信模式，不受 MA60 专用恢复目标限制，不继承签名秘密或登记批准值，连接的账户列表为空。

## 用户操作

1. 停止旧工作台服务，使用原 Python 环境重新启动，启动前设置 `$env:ARGO_CHAINLAB_PROFILE='recovery-20261203'`。
2. 浏览器 Ctrl+F5；选择本次 Run、分析及已创建 Delivery，无需重新运行、导入或打包。
3. Audit & Delivery → Prepare Anchoring Command；核对当前交付、清单摘要、新合约和发布账户。
4. 用户决定后，在仓库根目录 PowerShell 手工执行整段命令，仅在本机 Keystore 提示输入密码。失败时先检查结果及 pending，不盲目重试。
5. 成功后刷新保存凭据，下载原 ZIP 与该交付的独立 Proof。
6. 审核员独立解压 ZIP，选择目录和 Proof，手工摘要可留空，执行独立审核。保持可信新网络模式。历史来源未认证的限制仍然保留。

本次修复没有执行第 4 步；新 Williams14 还没有真实 Chainlab Proof。模拟链产生的凭据明确标为测试，不可作为正式 Proof。

## 实际验证

- 合约编译和 TypeScript 类型检查通过；没有修改合约或计算算法。
- Python 回归 109 项通过。首次运行因继承不完整 `GIT_CONFIG_*` 环境发生 2 个测试环境错误；仅在重测进程中去除这些变量后完整重测通过，未修改用户 Git 配置。
- Hardhat 实际 24 项通过（8 Solidity、16 Mocha），仅在内存模拟链执行交易；包括本次真实 Williams14 冻结交付的模拟登记与交易/事件/摘要核验。
- Chrome + 8766 临时本地服务实测：新 Williams14 正确命令显示、对应新合约、ZIP 下载字节一致、无正式 Proof 时不提供下载、已有 MA60 不生成重复命令、已有新网 MA60 Proof 下载字节一致。此临时服务与用户正在使用的 8765 分开；正式入口重启后由用户验收。
- 独立目录解压 Williams14 ZIP 后重新接收审核：文件/诊断/复算 pass，172 笔成交、1765 日 NAV，freshness=current、errors=[]；未提供 Proof，链状态 not_registered，总体 partial。
- 独立目录解压 MA60 原 ZIP，仅提供新网 Record #0 Proof，通过通用核验入口实际只读查链：文件/诊断/复算/链均 pass，168 笔成交、1765 日 NAV，发布账户匹配，freshness=current、errors=[]。
- 两份可信配置、原恢复脚本、已有 Proof、冻结交付清单及 ZIP 做原字节 SHA-256 保护检查。

测试证据保存在本机忽略目录 `build/new-run-anchor-fix/`：浏览器截图和结果、模拟链证据、两份隔离审核记录、回归日志及保护摘要。未向公网部署、未 push、未发送真实交易。
