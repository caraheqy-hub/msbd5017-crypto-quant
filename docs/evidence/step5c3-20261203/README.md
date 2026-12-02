# Step 5C.3 本地验收证据

正式入口 **http://127.0.0.1:8765/**，服务已重启为 Step 5C.3；不是 QA 端口。

- `python-tests.log`：103 项 Python 回归全部通过，112.130 秒。
- `browser-tests.json`：9 组正式 Chrome 实际浏览器检查。默认英文、Native Run 分组、真实研究分析及复算、交付创建与重复创建确认、中文真实接收方审核、英文真实 Record #13 审核、无 POST 的语言切换、原始审核 JSON 保持、历史 stale 和筛选不替换当前选择。中文亦实际完成分析、复算与新交付创建。
- `untranslated.json`：测试截图时遍历英文模式非技术文本节点的残留中文清单；语言按钮不计，原始 `pre` 技术证据不翻译。最终应为空。此检查覆盖实际测试的页面状态，不声称穷尽所有外部报错字符串。
- `protected-check.json`：3260 个受保护基线文件原始字节 SHA-256 不变。
- `display-smoke.json`：最后标签调整后的正式页面复核；390px 中英文均无整页横向溢出，无 JS 错误。[英文移动](mobile-en.png) / [中文移动](mobile-zh.png)。

## 三个区域的中英文截图

| 区域 | English | 中文 |
| --- | --- | --- |
| 回测及导入历史 | [runs-en](runs-en.png) | [runs-zh](runs-zh.png) |
| 交付版本及下载 | [deliveries-en](deliveries-en.png) | [deliveries-zh](deliveries-zh.png) |
| 真实审核 PASS | [audit-en](audit-en.png) | [audit-zh](audit-zh.png) |
| 历史篡改证据 FAIL / BLOCKED | [failed-en](failed-en.png) | [failed-zh](failed-zh.png) |

[收益诊断](diagnostics-en.png)、[历史分析过期](stale-en.png)、[中文实际创建交付](created-delivery-zh.png)。

FAIL/BLOCKED 图使用 Step 5C.2 保存的真实隔离篡改实验 JSON，在页面展示历史结果；不是本次实时重查链。真实 Record #13 审核调用现有接收核心及 Chainlab 只读脚本，不模拟成功。

复现（先启动正式服务）：

```powershell
node final_project/test_polished_workbench_browser.mjs
.\build\diagnostics-venv\Scripts\python.exe -m unittest discover -s final_project -p 'test_*.py'
```

脚本依赖本机已有 Runs/Record #13 及已保存的隔离实验。每次实际分析、交付与审核产生新的唯一记录，不覆盖旧记录。原生目录选择框沿用原有机制，未由自动化驱动；本机真实浏览器不等同跨电脑验收。没有发送链上交易、修改公网或删除历史材料。
