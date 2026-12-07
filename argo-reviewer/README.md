# Argo Reviewer / 量化研究审核 Skill

无需 DeepSeek Key，无需启动自建 Agent。将审核脚本交给用户自己的 WorkBuddy
或其他支持本地命令的 Agent 使用。此包不包含私人研究材料、实验注册表或密钥。

## 独立运行边界 / Standalone scope

| 功能 / Operation | 依赖 / Requirement |
|---|---|
| `inspect`：读取历史审核报告 | 本文件夹 + Python 3.10+，仅标准库，可独立运行 |
| `check`：本地交付文件核验 | 还需要可信主项目 checkout 及其 `requirements-workbench.txt` 依赖 |

**整个文件夹不是完整主项目的独立替代品。** 报告读取器从现有 `audit_tool.py`
原样附带；文件核验直接复用主项目 `run_delivery.verify`，不重新实现算法。
来源及 SHA-256 见 `provenance.json`。不要直接调用 `_vendor` 内的实现模块。

**This folder is standalone for report inspection, not for delivery verification.**
The inspector is an unchanged copy of the existing implementation; check delegates
to the operator-selected main project. No audit algorithm is reimplemented.

## 安装 / Install

1. 复制整个 `argo-reviewer/` 文件夹到任意目录，保留内部结构，安装 Python 3.10+。
2. 在自己的 Agent 中按宿主方式加载 `SKILL.md`；若不支持 Skill 自动加载，可明确
   要求 Agent 阅读该文件并使用本地脚本。宿主必须支持并授权本地 Python 命令。
3. 如需 `check`，另行取得主项目。在当前 Python 环境安装主项目依赖：

```text
python -m pip install -r <trusted-main-project>/requirements-workbench.txt
```

Copy this entire folder anywhere and load `SKILL.md` through your Agent's supported
Skill mechanism, or explicitly ask it to read the file. The host must support
authorised local Python execution. For check, obtain a trusted main checkout and
install its workbench requirements using the same Python interpreter.

没有实现或验证 WorkBuddy 专用安装器、原生插件或自动工具注册；不同宿主的 Skill
目录和权限方式不同。此包不是 MCP Server，也不提供通用 Shell 授权。安装 Skill
不等于授予执行或文件访问权限。

No WorkBuddy-specific installer/native integration has been implemented or tested.
Skill discovery and approvals depend on the host. This is not an MCP server or an
automatic grant of shell/file permissions. Your Agent's own model/service may have
its own configuration and charges; this package itself makes no model API calls.

## 直接使用 / Direct usage

在本文件夹内执行；换到其他目录时，用脚本的明确路径替代相对路径。
Paths below are placeholders: replace them with your own authorised inputs.

```text
python -B scripts/review.py inspect --report "/path/to/record.json"
python -B scripts/review.py check --directory "/path/to/extracted-delivery" --project-root "/path/to/trusted-main-project"
```

PowerShell 示例 / Windows examples:

```powershell
python -B .\scripts\review.py inspect --report 'D:\my-research\record.json'
python -B .\scripts\review.py check --directory 'D:\my-research\delivery' --project-root 'D:\projects\msbd5017-crypto-quant'
```

当此文件夹仍位于主项目根目录时，`check` 可以检测同仓库的主项目，省略
`--project-root`。复制到其他位置后须显式指定；不会从报告或网络寻找主项目。
Both operations optionally accept `--expected-sha256 <digest>`: it pins report bytes
for inspect and manifest bytes for check. Omit it if no independently trusted digest
exists. Relative input paths resolve against the caller's current working directory.

## 向自己的 Agent 提问 / Ask your Agent

```text
请使用 argo-reviewer Skill，读取我授权的 /path/to/record.json，报告收益与风险，
引用原始 JSON 指针，并区分历史结果与当前核验。

Use the argo-reviewer Skill to check my extracted delivery at /path/to/delivery.
Use the trusted main project at /path/to/project. Explain what a files-only PASS
does and does not establish. Do not run replay or network checks.
```

Agent 应只将明确授权的路径作为独立参数传给上述命令，不拼接不可信文本为 Shell。
脚本不是 OS 沙箱；宿主仍负责权限和本地文件访问限制。模型接收哪些报告内容由
宿主控制；未经用户授权不要向远端模型发送完整研究包或敏感数据。

## 支持格式和结果 / Supported formats and results

- `inspect` only accepts full `group27.receiver-audit.v1` JSON, raw or `{record: ...}`
  envelope. It does not parse arbitrary research PDFs, Word files or unrelated JSON.
- `check` accepts an **extracted Argo delivery directory** containing the existing
  `delivery-manifest.json` format and required records/materials. It is not a generic
  directory scanner. ZIP ingestion is not exposed by this wrapper.
- JSON is written to stdout. Exit 0 means completed consistent inspection or passing
  file verification; it is not an investment/research certification. Exit 1 means a
  completed inconsistent inspection or failed files check. Exit 2 means invalid
  input, unavailable dependencies/project, or execution error; do not infer PASS.
- Historical PASS/MATCH remains historical; current freshness is NOT CHECKED and
  authenticity NOT ESTABLISHED after inspect. `not_run` is not PASS or FAIL.
- File PASS establishes current local consistency/internal bindings, not authorship,
  replay correctness, market agreement or future profitability. No operation exposed
  here performs live chain/market queries, transactions or backtest/replay.

已有文件会只读访问，脚本不写审核记录或改动研究数据。不要传入私钥或凭证文件。
Read-only tool results still require interpretation; source authenticity and narrative
conclusions are not automatically certified. Original main-project tests and any
private research fixtures are not included in this distribution.
