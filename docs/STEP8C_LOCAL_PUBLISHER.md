# Step 8C：研究员本地钱包与审核员独立信任

最小实现沿用 Hardhat CLI、Keystore、现有合约及接收审核。没有新增网页钱包或登录系统，网页不读取私钥和密码。默认网络配置文件与历史 Proof 均未修改。

## 研究员

每名研究员在自己的本机环境配置 Hardhat Keystore 中的 `PRIVATE_KEY`：

```powershell
bunx hardhat keystore set PRIVATE_KEY
```

只在本机交互提示中输入自己的密钥和 Keystore 密码，不把密钥写进命令、网页、项目文件或 Git。该操作应由研究员本人执行；不要替换共享开发者的现有 Keystore。已有 `hardhat.config.ts` 使用 `configVariable("PRIVATE_KEY")`，无需修改合约或提交个人配置。

在启动工作台的 PowerShell 中设置**对应的公开地址**，再启动：

```powershell
$env:ARGO_CHAINLAB_PROFILE = 'recovery-20261203'
$env:ARGO_PUBLISHER_ADDRESS = '<自己的 0x 开头的 40 位公开地址>'
.\build\diagnostics-venv\Scripts\python.exe -u final_project/review_server.py
```

使用自己已装好依赖的 Python 环境；新安装也可使用 README 中的 `.venv`。`ARGO_PUBLISHER_ADDRESS` 是公开地址，不能放私钥。不设置时沿用原可信配置的默认账户。它不会更改网络、创世块、合约或历史 Proof 的路径。

在“准备区块链登记命令”中核对显示的预期账户。生成命令包含当前项目绝对路径和工作台使用的 Python 解释器，处理 Windows 空格、中文和单引号。可从其他目录执行；结束后恢复原目录和临时环境，并清除本次摘要授权。命令仍须本人在终端明确执行才会签名。

实际签名地址必须与预期公开地址一致，否则在发交易前拒绝。已有 Proof 或待处理交易日志不会覆盖。同一发布者的同一摘要不重复登记；不同发布者可各自登记。当前仍使用一个项目副本中每份交付一个外置 Proof 的方式，已有交付不应换账户重写 Proof；新研究使用自己的新交付版本。

## 审核员

工作台新增“预期可信发布者（公开地址）”，在选择完整 ZIP **之前**填写从独立可信渠道确认的地址。留空仍使用工具原默认账户；不会从 Proof 自动填写，也不继承研究员的 `ARGO_PUBLISHER_ADDRESS`。

选择 ZIP 或原目录＋Proof 后点击独立审核。审核依旧核对可信网络身份、文件清单、链上记录、成功回执、事件、交易发送者/目标/调用数据和预期发布者，并执行已有复算。地址选错会拒绝；修改地址会清除当前审核展示，必须重新审核。新审核记录保存本次独立指定的预期地址，不改旧记录。

CLI 只读审核也可使用 `run_receiver.py audit --directory ... --proof ... --expected-publisher <公开地址>`。直接运行 TS 只读核验时对应环境变量为 `RUN_EXPECTED_PUBLISHER`；该变量独立于签名配置。审核子进程只传公开预期地址，不传 `PRIVATE_KEY` 或登记授权。

## 实际费用

新登记成功后，终端和新 Proof 记录 `gas_used`、`effective_gas_price_wei`、`fee_wei`、`fee_native`。实际费用为成功回执的 `gasUsed × gasPrice`，由签名钱包支付，不是固定报价或估算。

审核端重新读取成功回执计算费用并展示，忽略 Proof 自报费用；旧 Proof 没有费用字段也能审核，无需改写。网页里的已保存 Proof 费用仅标为未实时核验的回执信息。Chainlab 这里的金额是原生测试币；只读审核不发送交易，不产生登记 Gas Fee。

## 测试与保护

- Python 全量 126 项通过；Hardhat 编译、类型检查及 26 项模拟链测试通过。
- 两个实际模拟签名账户各自登记成功；错误签名账户、错误可信发布者、伪造发布者、替换交易及重复登记均被拒绝。Gas Fee 与成功回执及钱包扣费一致；篡改 Proof 费用不影响审核计算。
- 完整 ZIP、旧目录＋Proof 的原测试保留；Windows 命令在带空格、中文和单引号的临时路径中用假 `bunx` 函数执行验证，未调用真实签名。
- Williams14 原完整包和 Record #1 旧 Proof 实际只读审核通过：172 笔成交、1,765 日 NAV；历史回执费用可读取，不修改原 Proof。
- 用户人工验收已确认：默认地址三项 PASS；错误发布者 FAIL；清空后恢复三项 PASS；Gas Fee 显示正常。第二个真实研究员钱包尚未人工验收，未发送新交易。
- 新测试、审核及保护日志保存于忽略目录 `build/step8c/`。历史材料、Manifest、ZIP、Proof 和审核记录保持原样。未发送真实交易、重新回测、修改智能合约、部署网站或 push。

手动验收只需先保持默认配置重启工作台，检查旧 Williams14 ZIP 仍通过、费用显示正常；填写不同预期地址应显示发布者不受信任。用新钱包真实登记需研究员之后自行配置并明确执行命令，本次不执行。
