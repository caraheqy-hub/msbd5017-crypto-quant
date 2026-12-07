"""Create English report and Chinese summary from saved deterministic scores only."""
import argparse
import json
from pathlib import Path


def report(out):
    rows=json.loads((out/'results.json').read_text(encoding='utf8'))
    summary=json.loads((out/'summary.json').read_text(encoding='utf8'))
    config=json.loads((out/'run-config.json').read_text(encoding='utf8'))
    def pct(value):return 'N/A' if value is None else f'{100*value:.1f}%'
    table=['|Category|Arm|N|Success|Facts|Evidence|Status|Unsupported structured claims|Tool calls|Input|Output|Cached|Mean seconds|',
           '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for s in summary:
        table.append('|'+ '|'.join([s['category'],s['condition'],str(s['n']),pct(s['task_success_rate']),
            pct(s['factual_accuracy']),pct(s['evidence_accuracy']),pct(s['status_accuracy']),
            str(s['unsupported_structured_claims']),str(s['tool_calls']),str(s['input_tokens']),
            str(s['output_tokens']),str(s['cached_tokens']),f"{s['mean_latency_seconds']:.2f}"] )+'|')
    table='\n'.join(table)
    pairs=[]
    for category in ['all','understanding','active']:
        b={r['task_id']:r for r in rows if r['condition']=='B' and (category=='all' or r['category']==category)}
        c={r['task_id']:r for r in rows if r['condition']=='C' and (category=='all' or r['category']==category)}
        wins=[k for k in b.keys()&c.keys() if not b[k]['metrics']['task_success'] and c[k]['metrics']['task_success']]
        losses=[k for k in b.keys()&c.keys() if b[k]['metrics']['task_success'] and not c[k]['metrics']['task_success']]
        pairs.append({'category':category,'C_only_success':sorted(wins),'B_only_success':sorted(losses)})
    cases=[]
    # Predetermined selection: first C success and first C failure, then any B/C discordance.
    for success in [True,False]:
        found=next((r for r in rows if r['condition']=='C' and r['metrics']['task_success']==success),None)
        if found:cases.append(found)
    for item in pairs[:1]:
        for key in (item['C_only_success']+item['B_only_success'])[:2]:
            cases.extend(r for r in rows if r['task_id']==key and r['condition'] in 'BC')
    (out/'representative-cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf8')
    (out/'paired-comparison.json').write_text(json.dumps(pairs,indent=2),encoding='utf8')
    all_b=next(s for s in summary if s['category']=='all' and s['condition']=='B')
    all_c=next(s for s in summary if s['category']=='all' and s['condition']=='C')
    delta=all_c['task_success_rate']-all_b['task_success_rate']
    tokens=(all_c['input_tokens']-all_b['input_tokens']) if all_c['input_tokens'] is not None and all_b['input_tokens'] is not None else None
    text=f'''# Reviewer Skill Extension: small controlled evaluation

## Research question and result

Can domain tools and Reviewer Skill improve completion, factual accuracy, evidence reliability and efficiency in AI-assisted quantitative research review?
This run contains {len(rows)} real, independent sessions using `{config['model']}`.
C minus B overall task success is {delta*100:+.1f} percentage points. C used {tokens} additional input tokens versus B (including repeated conversation context). This is descriptive evidence from one small benchmark, not proof of general improvement.

## Design frozen before formal requests

A: no tools, no domain Skill. B: tools only. C: identical tools and permissions plus SKILL.md.
All arms share the same user question, initial evidence, JSON response format, core safety rules, generation settings and model. Questions are interleaved by task with a fixed random arm order (seed 5017). Each session starts with fresh messages and an empty evidence history. Skill is loaded only for C. Provider caching is observed, not disabled or isolated.

There are 12 evidence-understanding tasks and 8 active-execution tasks. Saved Williams14 reports and explicitly labelled anomalies supply private local fixtures. Models receive selected numeric facts, statuses and JSON pointers, never complete research packages, wallets, local paths or reference answers. Active tasks withhold results until the authorised tool is called. Baseline cannot complete actual execution; this structural disadvantage is reported separately and is not evidence of superior reasoning.

The Skill, code, task questions, references, anomaly fixtures and resource registry were SHA-256 frozen in freeze.json before formal calls. Development used local boundary tests and separate prior smoke prompts. No formal result was used to tune the Skill, scorer or task answers. Reference-tool invocations are local deterministic fixture preparation, not model sessions. Existing historical records remain unchanged.

## Tool integration and budgets

Only inspect_report, check_package and audit_package are declared. Aliases map to operator-owned paths. Unknown functions, paths, arguments and network grants are rejected. Inspect and files-only check invoke the existing CLI with shell=False. Audit includes replay in the existing implementation; therefore this run's audit capability intentionally returns REPLAY_NOT_AUTHORIZED before process creation. No full audit execution, chain request, market query, transaction or backtest occurs. This limits conclusions about full live audits.

Generation: {json.dumps(config['generation'])}; maximum 3 model requests and 4 tool requests per session, 1200 generated tokens per response, 180 requests and 600000 tokens globally. No model-request retry or provider fallback. A conservative byte-based request reservation guards the global budget; missing usage stops further paid requests. All real response usage, cache counts and timing remain in per-session JSONL logs. Cache hits are already included in input tokens.

## Results

{table}

## Metrics and scoring limits

Task success requires every requested typed answer, every mandatory source claim and (for active tasks) the exact requested dispatcher action. Fact accuracy is micro-averaged over predefined required answer fields. Evidence accuracy is valid emitted structured citations divided by emitted citations; N/A means no citations. Required citation coverage also contributes to task success. Status accuracy is the subset of predefined semantic/status fields. Unsupported claims counts only structured claims unsupported by available evidence; natural-language unsupported assertions require human review and are not reported as zero. Numeric comparison uses 1e-9 relative/absolute tolerance; no post-hoc key renaming or answer repair is performed.

`completed` is session completion, not audit PASS or scoring success. Missing, erroneous or unexecuted answers receive no automatic credit. All narrative accuracy, completeness and investment-risk judgments remain pending human review; deterministic field accuracy is a restricted operational proxy, not full semantic factual accuracy. Formatting mistakes can lower success independently of domain competence.

## B versus C and representative cases

Paired successes by task category: `{json.dumps(pairs)}`.
The exact answers, per-field scoring, tool calls and usage of representative successes/failures are in representative-cases.json; selection is first C success, first C failure, and up to two B/C-discordant tasks. This avoids selecting only favourable examples. If there are no discordances or failures, none are invented.

## Threats to validity and conclusion

One model, one sampled response per arm/task, only 20 correlated tasks, a single research lineage and artificial anomalies restrict external validity. The tasks are authored by the same developer as the Skill; freeze prevents result-driven editing but not author bias. No significance claim is made. API model aliases may drift, temperature zero is not guaranteed reproducibility, and provider fingerprints/cache reuse are logged. Sequential timing and cache warm-up may affect latency despite randomised order. Evidence tasks and active tasks must not be pooled to infer reasoning gains. Skill overhead must be evaluated alongside any success change; negative or zero B/C effects are retained.

The observed B/C difference is specific to this frozen benchmark. Review narrative claims and expand to independently authored datasets before claiming general reviewer improvement. All logs and raw research references are private ignored build artifacts. No API key is written to logs.
'''
    (out/'experiment-report-en.md').write_text(text,encoding='utf8')
    zh=f'''# Reviewer Skill Extension 中文总结

已运行 {len(rows)} 个真实独立会话，模型为 {config['model']}。A 无工具无 Skill，B 有工具无 Skill，C 使用相同工具并加载 Skill。12 个证据理解任务、8 个主动执行任务分别统计；不把 Baseline 无法执行工具的结构性差异解释为推理能力差异。

{table}

C 相对 B 总体成功率差为 {delta*100:+.1f} 个百分点，额外输入 Token 为 {tokens}。必须同时查看分类型结果及 paired-comparison.json，不能预设 Skill 优于工具。

评分为确定性字段、JSON 指针及实际工具事件评分；自然语言的事实完整性和不受支持结论仍待人工复核。数值准确不等于全部论证正确。正式任务、Skill 和评分器已在运行前冻结，没有根据正式结果调参。

audit 已接入权限分派，但其现有实现会重放，本轮固定拒绝；真实执行仅 inspect 与 files check。没有链上交易、网络审核或回测。缓存仅计量、不保证提供商隔离。一次每题、单模型、相关任务、小样本和人工异常材料限制了结论的外推。

代表案例见 representative-cases.json；完整英文方法与局限见 experiment-report-en.md；每个真实请求、工具结果、Token 与延时见 sessions/。继续研究前应人工复核自然语言并使用独立作者的数据集。
'''
    (out/'summary-zh.md').write_text(zh,encoding='utf8')
    print(table)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output');args=p.parse_args();report(Path(args.output))
