# 日常使用与正式实验复现

## 日常使用：不需要开发者的私有数据

复制 `resources.example.json` 为 `resources.local.json`，将示例路径改为自己的
已授权报告/交付目录，或者启动时用 `--resources` 指定自己的清单。相对路径按
启动时的工作目录解释；输入必须符合现有审核JSON或交付格式。示例不是研究数据，
不会自动创建报告、下载材料或授予额外文件权限。

`resources.local.json` 被Git忽略，不应把个人路径、Key或研究原文放进示例文件。
本地工具不需要模型Key；交互Agent需要使用者自己的模型服务环境变量。

## 原始20题/60会话实验：需要授权夹具

`evaluate.py` 保留正式实验的冻结实现，不是接受任意数据集的通用评测器。
干净克隆不含 `build/`，**不能直接完整重跑原实验**。除了代码和Python依赖，
prepare/run还需要以下原始本地材料按原目录恢复：

| 材料 | 用途 |
|---|---|
| `build/market-data-extension/directory-audit.json` | 已验收的Williams14历史报告 |
| `build/reviewer-skill-phase2/audits/audit-aae374d7fcfa421f942b3835cb3c488c/record.json` | 已有离线报告及异常测试材料的基础 |
| `build/run-deliveries/delivery-f6c179681c52453ab723feb226fb24d7/` | 原研究交付目录，用于本地完整性检查 |
| `build/reviewer-skill-phase3-166c197a37d8/protected-before.json` | 旧保护清单，run会读取；其中引用的原始文件/版本也影响保护验证 |

这些材料和原始日志未默认获准公开。需从项目所有者通过授权渠道取得，先核对其
版本及原冻结哈希。不要编造替代文件、重新回测覆盖原材料或上传整个build来补齐。
拿不到材料时只能查看获准提供的结果，不能声称已完整复现。

正式运行还需相同工作台依赖、`REVIEWER_MODEL`、HTTPS
`REVIEWER_API_BASE_URL`和用户自己的环境Key（`REVIEWER_API_KEY`或
`DEEPSEEK_API_KEY`），并接受模型API费用。模型别名、服务及缓存可能变化，
相同温度不保证逐字一致。代码、Skill、题目、参考和评分规则原快照应保留不动。

材料齐备且明确准备付费重跑时，从仓库根目录使用一个**新**输出目录：

```powershell
python -B reviewer_skill/evaluate.py prepare --output build/my-new-reviewer-evaluation
python -B reviewer_skill/evaluate.py run --output build/my-new-reviewer-evaluation
python -B reviewer_skill/report_results.py build/my-new-reviewer-evaluation
python -B reviewer_skill/diagnose_citations.py build/my-new-reviewer-evaluation
```

新prepare生成的路径/冻结记录属于新运行，不等于原始运行的字节级副本。
`diagnose_citations.py`是单独标记的post-hoc诊断，不能覆盖主评分。
现有CLI日志离线回归脚本还依赖对应的授权交互日志，不是无夹具的通用CI测试。

English: Normal use requires only your authorised report/package and resource
registry. Exact reproduction of the original benchmark additionally requires the
private Williams14 fixtures and protection baseline listed above, their approved
versions, dependencies, and your own model credentials. Source code alone is not
a complete reproducibility dataset. Do not substitute fabricated fixtures or claim
reproduction when inputs are missing. Use a new output directory and retain both
frozen primary results and separately labelled post-hoc analysis.
