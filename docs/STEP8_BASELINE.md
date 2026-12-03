# Step 8 前已验收基线

当前稳定功能包括可信网络选择、新网任意单次交付命令准备、外置 Proof 下载及接收方独立审核。原网络配置和 Records 9–13 保留；新网络 MA60 为 Record #0，Williams14 为 Record #1。未公开完整研究 ZIP、行情、成交及本机运行库。

## Williams14 用户人工验收

- Run：`run-21bd4336154a46b396f9bbccbacd2ae7`。
- Analysis：`analysis-6b678585cd8846c1b75e8afee7fd716b`。
- Delivery：`delivery-f6c179681c52453ab723feb226fb24d7`。
- Manifest 原字节 SHA-256：`8fc2597dc928b4898a4433d4f72441bd15eb75a09b2edd9fd009cbb3772c1fd4`。
- 用户自行发送登记交易，Record #1、区块 48；交易与新网络身份见 `proofs/run-deliveries/recovery-20261203/` 中对应 Proof。
- 用户从下载的 ZIP 解压材料，手动选择对应 Proof，不填手动可信摘要，实际执行接收方审核。
- Audit：`audit-bc1457023e3c485cad2c15829e833070`，北京时间 2026-12-04 00:29:38 完成。
- 文件、元数据、诊断、复算、链上登记及预期发布账户检查通过；172 笔成交、1765 日组合 NAV 一致。
- 总体 `verified_within_stated_scope`，输入稳定、freshness=current、errors=[]；历史来源未认证、构建身份未知。只完成本机双角色验收，没有跨电脑安装验收。

## 使用方式

Windows PowerShell 仓库根目录，按 README 安装后设置 `ARGO_CHAINLAB_PROFILE=recovery-20261203`，使用已安装依赖的 Python 启动 `final_project/review_server.py`，打开 `http://127.0.0.1:8765/`。本机旧环境为 `build/diagnostics-venv`，新安装通常使用 `.venv`。

登记准备只显示命令；只有用户在终端明确执行才签名。审核员使用目录与 Proof，私钥和 Keystore 密码不进入网页。`docs/RUN_ANCHORING_FIX.md` 是修复时的历史测试记录，其中“尚未正式登记”描述的是当时状态；本页记录之后已完成的用户验收，不改写原历史证据。

## 保护与后续边界

保护配置、全部已有正式 Proof、冻结清单/ZIP、MA60 和 Williams14 交付目录、历史审核记录及未归属研究修改的原字节摘要，详细本机清单保存在忽略目录 `build/step8a/protected-before.json`。新审核另建记录，不覆盖原 Audit。工具变化可能让历史记录显示 stale，应生成新审核，不修改旧记录。

检查点不包含研究诊断修改、个人配置、完整运行材料、开发日志截图或演示 PPT。公开 Proof 只有网络、账户和摘要等公开登记信息，不含密钥。保存检查点不发送交易、不重新部署、不重新回测、不 push。
