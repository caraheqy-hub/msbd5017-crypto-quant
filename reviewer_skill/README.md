# Reviewer Skill Extension

量化研究审核的受限 Agent 扩展。保留现有审核算法，通过授权资源别名调用工具；不是交易系统，也不是网页聊天产品。

## 选择入口

| 入口 | 用途 | 启动方式 |
|---|---|---|
| 人工审核工作台 | 浏览研究材料、查看审核记录，按原有界面操作 | `python -u final_project/review_server.py` |
| 独立 Reviewer Agent | 在终端使用中英文自然语言提问，查看回答与真实工具事件 | `python -B -X utf8 reviewer_skill/reviewer_cli.py` |
| 底层 Harness / CLI | 脚本集成、机器可读 JSON 和 Function Calling | 见下文 |

以上命令均从项目根目录执行。工作台打开 <http://127.0.0.1:8765/>，使用已配置工作台依赖的 Python，保持服务器终端运行；Ctrl+C 停止。不要重复占用端口。工作台原有研究员/审核员页面没有增加聊天窗口，也没有被本次修改。

## 最简单的 Agent 启动方式

```powershell
# 首次下载；已有仓库可直接进入自己的checkout目录
git clone https://github.com/caraheqy-hub/msbd5017-crypto-quant.git
cd msbd5017-crypto-quant
# 首次配置：复制后编辑路径，不要覆盖已有的个人清单
Copy-Item reviewer_skill/resources.example.json reviewer_skill/resources.local.json
# 用文本编辑器修改 resources.local.json 中的报告和交付目录路径，再启动：
python -B -X utf8 reviewer_skill/reviewer_cli.py
```

资源示例仅提供结构，不附带研究材料。将路径改为自己的授权文件，可删除不需要的资源条目；不要填写API Key。`resources.local.json`被Git忽略，程序不会自动复制示例或加载开发者实验清单。

程序自动读取进程环境中的 `REVIEWER_API_KEY`，未设置时读取 `DEEPSEEK_API_KEY`；默认 Base URL 为 `https://api.deepseek.com`，Model 为 `deepseek-flash`。不会从文件读取密钥，也不接受命令行密钥值。若已设置环境变量，不需要再次输入。

如果当前终端还没有密钥，可用隐藏输入设置临时环境变量，不将实际 Key 写入命令历史：

```powershell
$reviewerSecret = Read-Host 'DeepSeek API Key' -AsSecureString
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new('', $reviewerSecret).Password
```

若同时设置了两个 Key，可用 `--key-env DEEPSEEK_API_KEY` 明确选择。模型配置仍由已有环境变量控制：

```powershell
$env:REVIEWER_API_BASE_URL = 'https://api.deepseek.com'
$env:REVIEWER_MODEL = 'deepseek-flash'
python -B -X utf8 reviewer_skill/reviewer_cli.py --key-env DEEPSEEK_API_KEY
```

其他 OpenAI-compatible 服务可设置自己的 HTTPS Base URL、Model 和 Key 环境变量。Function Calling 兼容性由服务决定；本轮只对 DeepSeek Flash 做真实验收，没有自动换提供商或重试。

交互包装本身只依赖 Python 标准库；文件检查复用现有工作台依赖，应该使用已有环境，无需安装新的 Agent 框架。

## 提问示例

启动后直接输入一行问题，按 Enter：

```text
请查看 my_report，告诉我累计收益、最大回撤和成交数量，并引用原始证据。
请检查 my_delivery 的本地文件完整性，scope 使用 files，并说明能力边界。
Inspect my_report and report observed_fills with its source JSON pointer.
Check my_delivery with scope files. Explain whether this establishes provenance.
```

默认用问题语言回答；中英文混合问题以中文为默认，问题中明确要求其他语言时由模型遵循该要求。只改变呈现提示，不修改冻结 Skill。每个问题都是独立会话，**不继承上一题上下文**，因此每次应写明资源别名和需求。语言遵循由模型完成，不保证任意配置模型均完全遵循。

输入 `/quit`、`quit`、`exit` 或 `退出` 结束。空行不发请求。Ctrl+C/EOF 退出并保留已产生的日志；已发送的 API 请求仍可能计费。

终端展示：

- 实际发生的工具请求、资源别名、scope、CLI 退出码及工具完成/拒绝状态；没有执行 CLI 时不会显示“已执行”。
- 模型总结、结构化结论、证据指针和值、必要限制；不直接倾倒完整 JSON。
- 该题累计输入/输出/缓存 Token、耗时及工具请求次数。缓存属于输入子集，不重复相加；缺失用量显示 unknown。
- 新建会话日志路径。默认在 `build/reviewer-interactive/<UUID>/events.jsonl`，不会写入正式实验会话。

回答是模型解读，不是独立审核认证。终端分别核验原始事实/状态指针和实际工具摘要路径；来源、路径或值不匹配仍会警告，不关闭证据校验。摘要引用通过不等于原始报告指针或真实性认证，冻结 Harness 的原有校验结果仍原样保留在日志。

有效 JSON 和整体 JSON 代码围栏可正常展示。完整 JSON 后若仅跟随已观察到的 DSML 关闭标记序列，交互层会明确提示已识别尾标记，再展示正文；原始回答不改写。其他尾随内容、非法或截断 JSON 仍警告，仅展示完整接收的顶层字段及原文，不补写缺失证据或结论，不自动重试。嵌套字段以紧凑路径展开，更多内容保留在日志。

交互模式每题最多3次模型请求、4次工具请求，每次输出上限2400 Token；仅官方 DeepSeek Flash 在交互模式关闭 thinking，避免推理与可见答案争用预算，其他模型不强加该参数。正式实验和底层 Harness 的1200上限保持不变。连续提问会逐题计费，没有新增批量任务或后台调用。模型 HTTP 与工具超时沿用原实现。

终端另列 model/API 与 tools 耗时；前者包含服务处理和网络等待，不能单凭日志进一步拆分。每题仍独立建会话，不继承上一题内容。

## 资源与权限

默认读取操作者自己的 `reviewer_skill/resources.local.json`；可从 [resources.example.json](resources.example.json) 复制并编辑。相对路径按启动时工作目录解释。

原始实验另用本地私有 `build/reviewer-extension-formal-20261207/registry.json`，不随源码分发，也不再作为默认值。下列仅是历史实验别名，使用自己的清单时不要求存在：

| 别名 | 类型与用途 |
|---|---|
| `historical` | 已有 Williams14 历史报告 |
| `offline` | 已有离线审核报告 |
| `delivery` | 已有本地研究交付目录 |
| `unavailable`, `failed`, `contradiction`, `bad_coverage` | 明确标记的合成异常测试报告 |
| `missing_report`, `missing_package` | 缺失材料错误分支测试 |

注册表或已有材料缺失时不会自动获取、生成报告或扩大权限。操作者可预先准备另一个注册表，并在启动时明确指定：

```powershell
python -B -X utf8 reviewer_skill/reviewer_cli.py `
  --resources build/my-authorised-resources.json `
  --output-root build/my-reviewer-sessions
```

注册表格式：

```json
{
  "reports": {
    "my_report": {"path": "./my-research/record.json"}
  },
  "packages": {
    "my_delivery": {"kind": "directory", "path": "./my-research/delivery"}
  }
}
```

推荐使用绝对路径；相对路径按启动程序时的工作目录解释。资源必须由操作者预先授权；自然语言问题不能注册文件、修改权限或传入任意 Shell。现有分派器也接受 `kind: zip`，使用已有安全解包逻辑；本轮交互验收使用报告读取，没有新增 ZIP 处理。

| 工具 | 当前执行边界 |
|---|---|
| `inspect_report(report_id)` | 读取已注册报告，返回筛选事实及原始 JSON 指针；不做新审核 |
| `check_package(package_id, scope)` | 仅 `files` 可执行；验证当前本地文件/manifest一致性 |
| `audit_package(package_id, scope)` | 已接入权限入口，但当前固定返回 `REPLAY_NOT_AUTHORIZED`；没有实际 Agent 审核执行验证 |

网络检查 scope 返回 `NETWORK_NOT_AUTHORIZED`；不自行开放 Chainlab/Binance 权限。无任意文件读取、Shell、链上交易、后台重试或重放计算工具。`inspect` 和 `check` 已有真实模型调用执行验证；`audit` 仅验证了拒绝分支，不能表述为完整 audit 已验证。

API Key 只供 HTTPS 客户端使用；审核 CLI 子进程不继承 Key。模型只接收筛选的必要数值、状态和指针，不接收完整研究包、源文件路径或私钥。用户问题也会发给模型服务，不应在问题中粘贴敏感材料。完整本地日志包含工具输出与本地路径，应保存在忽略的 `build/`，不应直接公开。

## 状态解释

- `completed` / exit 0 表示操作完成，不等于研究通过。
- `consistent` 仅表示未发现已支持的内部矛盾，不认证真实性。
- `not_run` / `NOT RUN` 表示未执行，既不是PASS也不是已观察到的失败。
- `blocked`、网络不可用和执行错误都不能推导出研究为假。
- 历史PASS/MATCH不等于当前核验。读取报告后 freshness仍为 `NOT CHECKED`，authenticity为 `NOT ESTABLISHED`。
- 文件完整性通过不认证来源，也不证明策略有效、未来收益或真实交易表现。
- 检查返回的零网络请求描述本次本地调用，不代表历史审核或模型API的流量。

## 底层程序化入口

保留原来的机器可读Harness，不影响实验脚本：

```powershell
python -B -X utf8 reviewer_skill/agent_harness.py --condition C `
  --key-env DEEPSEEK_API_KEY `
  --resources reviewer_skill/resources.local.json `
  --skill reviewer_skill/SKILL.md `
  --prompt 'Inspect my_report and cite the observed_fills source pointer.'
```

底层Harness需要 `REVIEWER_API_BASE_URL`、`REVIEWER_MODEL` 环境变量；交互包装额外提供DeepSeek默认值。A无工具无Skill，B有工具无Skill，C工具加Skill；A/B不传 `--skill`。底层终端输出运行元信息，完整回答见JSONL日志；普通用户优先使用交互入口。

已有确定性CLI也保持不变，例如：

```powershell
python -I -B -X utf8 reviewer_skill/audit_tool.py inspect `
  --report ./my-research/record.json
```

直接CLI存在比交互Agent更宽的能力，不应通过直接运行audit来绕过交互工具的权限限制。

## 第三方 Agent 集成：可能方式与当前限制

`SKILL.md`可以作为显式领域指导文本加载；它本身不会自动安装工具、授予权限或建立安全沙箱。可能的集成方式是由第三方宿主提供可信Function Calling适配，保留相同工具schema、资源白名单、参数校验、状态语义和日志，再加载Skill。不能只把Skill复制到有通用Shell权限的Agent后，宣称获得相同安全边界。

当前仅验证自建Harness及DeepSeek调用。尚未开发或验证第三方Agent适配、原生Codex Skill安装、MCP Server或网页聊天接口。不同宿主的工具协议、权限和会话隔离需要单独验证；本轮不实施这些适配。

## 正式实验与复现

正式实验保存在 `build/reviewer-extension-formal-20261207/`：20任务、60独立会话、79次API响应；A/B/C总体严格成功率45%/80%/95%，理解任务75%/66.7%/91.7%，主动任务0%/100%/100%。C相对B增加约104%输入Token及18%平均延时，不能推导为普遍审核能力提升。

原始指针评分会排除正确的工具摘要引用，不能将原列 `unsupported_structured_claims` 当成事实幻觉数。原始评分、单独标记的事后诊断和60份回答复核均保留。最终报告在 `build/reviewer-extension-closeout-posthoc-20261207/`。本次交互优化没有重跑或覆盖实验。

完整实验复现需要授权的Williams14报告、交付目录和旧保护清单；Git克隆不包含这些材料。具体清单和环境要求见 [REPRODUCIBILITY.md](REPRODUCIBILITY.md)。材料缺失时不应运行prepare/run或宣称完整复现。日常使用自己的报告不需要这些原实验夹具。

下列命令仅供材料齐备后、未来明确授权的新实验复现参考，**日常试用不运行这些命令**：

```powershell
python -B reviewer_skill/evaluate.py prepare --output build/my-new-reviewer-evaluation
python -B reviewer_skill/evaluate.py run --output build/my-new-reviewer-evaluation
python -B reviewer_skill/report_results.py build/my-new-reviewer-evaluation
python -B reviewer_skill/diagnose_citations.py build/my-new-reviewer-evaluation
```

复现应在根目录执行，使用新输出目录和显式模型配置；Key只从环境读取。模型别名、缓存和服务行为可能变化，不保证逐字复现。冻结源代码快照、任务、参考答案、日志和哈希清单仍保存在原实验目录。`build/`是私有本地产物，不代表已提交或异地备份。

## Interactive display language

The interactive CLI uses English labels, status messages and warnings. Model summaries and limitations default to English, including for Chinese questions; an explicit request can select another response language. Quoted evidence values and original logs are preserved. Frozen experiments and their language settings are unchanged.
