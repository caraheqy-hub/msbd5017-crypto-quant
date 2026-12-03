# 新网络本地审核入口（2026-12-03）

旧网络配置及 Record #13 Proof 保留原字节。新合约已有 Record #0，使用独立 recovery-20261203 Proof。启动时由本地可信终端选择模式，交付包或 HTTP 请求不能指定网络配置或任意路径。

当前机器启动方法（项目根目录，先关闭旧 8765 服务）：

```powershell
$env:ARGO_CHAINLAB_PROFILE='recovery-20261203'
.\build\diagnostics-venv\Scripts\python.exe -u final_project/review_server.py
```

这是本机已有 Python 环境。独立安装应按 README 创建 .venv，再使用其解释器。默认未指定模式仍为 legacy，不自动改写历史配置。

打开 http://127.0.0.1:8765/ ，Ctrl+F5。Reviewer Workspace → Use Registered Example · Record #0 → Start Independent Review。也可以自行选择原 ZIP 解压目录与新的 recovery Proof，手工摘要留空。

适配包括可信启动配置辅助模块、工作台匹配/下载凭据路径，以及接收方只读子进程。恢复脚本的 verify 模式可检查接收快照，不依赖发送方运行库；始终强制 verify，不转发登记批准或密钥。新审核记录绑定实际配置、工具和模式指纹。当前恢复配置仅用于这份明确批准的 MA60 交付；其他交付的登记应另行准备，不提供误导命令。未改变回测与复算算法。

验证：104 项原 Python 回归通过；3 项新增模式隔离/错配 Proof/只读环境测试通过；编译和类型检查通过。隔离解压原 ZIP＋新 Proof 实际审核通过，168 笔成交及 1765 日 NAV 一致。正式 8765 浏览器入口已实际执行同样的接收审核，下载的凭据为新网络 Record #0，无浏览器异常。新旧 Proof、配置、原 ZIP/清单保持不变；没有发送交易。

证据在忽略的 build/local-recovery，含 actual-audit.json、regression.log、browser/checks.json 和截图。公网网站尚未切换，不部署、不 push。历史来源身份仍 unknown/unverified。

本次浏览器审核 ID：audit-570b40157675475592c8779d20c438fa
