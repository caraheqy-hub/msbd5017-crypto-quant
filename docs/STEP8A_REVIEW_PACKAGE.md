# Step 8A：完整审核包

开发前稳定检查点：`75504fa`。仅保存已验收工程代码及公开 Proof，未纳入研究诊断修改、运行材料或个人配置。

## 使用

在仓库根目录重启本地工作台（先在旧服务终端按 Ctrl+C；不要关闭链节点）：

```powershell
$env:ARGO_CHAINLAB_PROFILE = 'recovery-20261203'
.\build\diagnostics-venv\Scripts\python.exe -u final_project/review_server.py
```

本机已有环境为 `build/diagnostics-venv`；新安装请使用 README 中装好依赖的 `.venv`。打开 `http://127.0.0.1:8765/`，Ctrl+F5，确认页面底部服务版本包含 Step 8A。

1. 研究员 → 审核与交付 → 选择已有 Williams14、2026/12/03 23:27:39 的交付。无需重新创建、分析或登记。
2. 点击“下载完整审核包 ZIP（Review Package）”，将这一个文件交给审核员。
3. 审核员 → “选择完整审核包 ZIP”。直接选择下载的 `.review-package.zip`，无需自行解压；材料与 Record #1 Proof 自动识别。不需要填 SHA-256。
4. 点击“开始独立审核”。核对文件、区块链与独立复算三项结果；下载完整审核 JSON。

只有本地绑定匹配且已有 Proof 的版本提供完整包下载。未登记材料仍可使用原始 Delivery ZIP 和目录审核。原始 ZIP、单独 Proof 下载及目录＋Proof 选择入口全部保留。

## 内容与边界

完整包是运输用外层 ZIP，含 `Research-Delivery.zip` 和 `Blockchain-Proof.json`。两者保留原始字节，原 Delivery ZIP 内不加入 Proof，不修改冻结清单。外层包不会产生新的登记版本，不触发签名或交易。

接收时只处理这一明确格式，不接受任意多层压缩包。新建隔离目录 `build/review-package-receipts/received-<UUID>/`，逐项读取并校验；不执行包内源码、WASM 或引擎。原始材料和历史审核记录不覆盖。

安全限制：完整包不超过 256 MiB；两层合计最多 512 个条目、512 MiB 展开数据；读取有时间和实际字节限额。拒绝路径穿越、绝对路径、Windows 特殊路径、大小写/Unicode 重名、文件与目录冲突、链接/特殊文件、加密及不支持的压缩方式、CRC 损坏。失败只清理本次新建接收目录。

材料必须符合现有 Manifest；Proof 必须与交付及工具自身可信网络配置绑定。自动识别仅做本地检查，不等于已查链。点击审核后复用原接收方独立复算和只读链查询。来源身份、构建身份的原有限制不变。

## 验证记录（2026-12-04）

- 基线 Python 109 项、Hardhat 24 项通过；后续针对性测试 30 项通过，覆盖安全 ZIP、工作台边界与网络配置。
- 实际 Williams14 完整包与旧目录入口均完成独立审核：172 笔成交、1,765 日 NAV、Record #1 只读查询通过，输入稳定，错误为空。
- 新入口审核：`audit-f860e8153b684f94844cd0de7290f451`；旧入口审核：`audit-e9446d6bb21545239c1267990fac9f5d`。均为新记录，不修改原验收记录。
- Chrome 自动化验证真实下载、解压识别、审核按钮及真实后端；操作系统文件选择对话框使用已授权测试文件 token 替代，需用户按上面步骤手动验收原生选择框。
- 后续用户已确认 Step 8A 人工验收通过，包括完整包下载、直接选择 ZIP、自动识别 Proof 和独立审核。
- 完整包内原 ZIP / Proof 字节一致。保护清单中 246 个历史证据/研究文件 SHA-256 全部保持不变，含 MA60 Record #0 与 Williams14 Record #1。
- 本机日志、截图、新审核及保护摘要位于忽略目录 `build/step8a/`；未部署、未 push、未发送交易或重新运行 Argo。

针对性测试：在已安装依赖的 Python 下运行 `python -m unittest discover -s final_project -p test_review_package.py -v`；现有工作台回归见 `test_workbench.py`，可信配置回归见 `test_chainlab_profile.py`。
