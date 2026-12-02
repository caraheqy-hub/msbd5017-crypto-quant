# Step 5C 实际证据

- `browser-tests.json`：11 项真实浏览器/后端流程检查，0 未捕获错误、0 新交易。
- `actual-ui-receiver-audit.json`：实际通过工作台执行的 Record #13 接收方只读审核。
- `actual-registration-preparation.json`：新未登记交付只生成明确命令，transactions_sent=0。
- `experiment-desktop.png`、`diagnostics-desktop.png`、`audit-desktop.png`：三页真实桌面截图。
- 对应 `*-mobile.png`：390px 移动布局。
- `blocked-missing-inputs.png` / `stale-analysis.png`：实际缺材料与隔离副本过期界面。
- `api-tests.log`：工作台 6 项边界检查；并发/超时/选择取消使用明确 mock。
- `all-tests.log`：95 项 Python 全量回归通过；负例日志的 failed 属预期场景。
- `protected-files.json`：2708 个原始文件及公开网站原字节不变。

浏览器测试的材料路径由本机 QA 进程预授权成令牌，未自动操作 Tk 原生选择窗口。
随后调用的计算/交付/审核均为真实后端，不是 mock 成功；Tk 8.6 已实际初始化验证。
不存在新链上登记，不把保存的历史 proof 当作实时查询；本次实时查询另有真实审核记录。
