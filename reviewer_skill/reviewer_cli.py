"""Interactive presentation wrapper for the existing bounded Reviewer Harness."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import uuid
from urllib.parse import urlsplit

from agent_harness import API, Log, load_json, session
from extension_tools import ExtensionTools
from diagnose_citations import classify

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT/'reviewer_skill/resources.local.json'
INTERACTIVE_MAX_OUTPUT_TOKENS = 2400
# Only the exact closing trailer observed in saved DeepSeek replies is accepted.
# Never strip arbitrary XML/DSML, opening tags, executable content or another JSON.
DSML_CLOSING_TRAILER = re.compile(
    r'</｜｜DSML｜｜ parameter>(?:\s|\\n)*'
    r'</｜｜DSML｜｜ invoke>(?:\s|\\n)*</｜｜DSML｜｜ calls>')


def text(value):
    value = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', str(value))
    return ''.join(c for c in value if c.isprintable() or c in '\n\t')


def value_label(value, chinese):
    if value is None:
        return '未确定' if chinese else 'Not established'
    if isinstance(value, bool):
        return ('是' if value else '否') if chinese else str(value).lower()
    if isinstance(value, (dict, list)):
        return '结构化详情见日志' if chinese else 'Structured details in log'
    return text(value)


def parse_answer(raw):
    """Never close/repair truncated JSON. Recover only fully decoded top-level values."""
    if not isinstance(raw, str):
        return {}, 'nonstandard'
    candidate = raw.strip()
    fence = re.fullmatch(r'```(?:json)?\s*\n?(.*?)\n?```', candidate, re.S | re.I)
    if fence:
        candidate = fence.group(1).strip()
    try:
        answer = load_json(candidate)
        if isinstance(answer, dict):
            return answer, 'fenced' if fence else 'json'
    except (ValueError, TypeError):
        pass
    try:
        _, end = json.JSONDecoder().raw_decode(candidate)
        answer = load_json(candidate[:end])
        if isinstance(answer, dict) and DSML_CLOSING_TRAILER.fullmatch(candidate[end:].strip()):
            return answer, 'dsml_trailer'
    except (ValueError, TypeError, RecursionError):
        pass
    prefix = {}
    decoder = json.JSONDecoder()
    if candidate.startswith('{'):
        pos = 1
        while pos < len(candidate):
            try:
                pos += len(candidate[pos:]) - len(candidate[pos:].lstrip())
                key, end = decoder.raw_decode(candidate, pos)
                if not isinstance(key, str) or key in prefix:
                    return {}, 'nonstandard'
                pos = end + len(candidate[end:]) - len(candidate[end:].lstrip())
                if candidate[pos:pos+1] != ':':
                    break
                pos += 1
                pos += len(candidate[pos:]) - len(candidate[pos:].lstrip())
                _, end = decoder.raw_decode(candidate, pos)
                value = load_json(candidate[pos:end])
                tail = end + len(candidate[end:]) - len(candidate[end:].lstrip())
                if candidate[tail:tail+1] not in ('', ',', '}'):
                    return {}, 'nonstandard'
                prefix[key] = value
                if candidate[tail:tail+1] != ',':
                    break
                pos = tail + 1
            except (ValueError, TypeError, RecursionError):
                break
    return prefix, 'partial' if prefix else 'nonstandard'


def show_fields(log, values):
    remaining = [40]
    def visit(value, label, depth):
        if remaining[0] <= 0:
            return
        if isinstance(value, (dict, list)) and depth < 3 and value:
            entries = value.items() if isinstance(value, dict) else enumerate(value)
            for key, child in entries:
                if remaining[0] <= 0:
                    break
                visit(child, f'{label}.{key}' if label else str(key), depth+1)
        else:
            rendered = value_label(value, log.chinese)
            log.show(f'  {label}: ' + (rendered[:400]+'… [见日志 / see log]' if len(rendered)>400 else rendered))
            remaining[0] -= 1
    visit(values, '', 0)
    if remaining[0] <= 0:
        log.show('  更多结构化内容见日志 / More structured details in log.')


class TerminalLog(Log):
    """Persist the original events; display only actual events, not predicted actions."""
    def __init__(self, directory, secret, chinese, emit=print):
        super().__init__(directory, secret)
        self.chinese, self.emit, self.usages = chinese, emit, []
        self.finish_reason, self.model_seconds, self.tool_seconds = None, 0, 0
        self.evidence, self.call_aliases = [], {}

    def show(self, message):
        self.emit(text(message).replace(self.secret, '[REDACTED]') if self.secret else text(message))

    def event(self, kind, **data):
        super().event(kind, **data)
        if kind == 'tool_call':
            try:
                args = load_json(data.get('arguments', ''))
                resource = args.get('report_id', args.get('package_id', '?'))
                scope = args.get('scope')
                self.call_aliases[data.get('call_id')] = resource
            except (ValueError, TypeError, AttributeError):
                resource, scope = '?', None
            self.show(f"[工具请求 / tool request] {data.get('name')} · {resource}" +
                      (f' · scope={scope}' if scope else ''))
        elif kind == 'cli_result':
            self.show(f"[CLI 已执行 / executed] exit={data.get('exit_code')}")
        elif kind == 'tool_result':
            result = data.get('result', {})
            item = dict(result)
            item.setdefault('report_id', self.call_aliases.get(data.get('call_id')))
            self.evidence.append(item)
            self.tool_seconds += data.get('elapsed_seconds', 0)
            status = result.get('execution_status', 'unknown')
            if result.get('status'):
                status += f" · status={result['status']}"
            if result.get('inspection_status'):
                status += f" · inspection={result['inspection_status']}"
            self.show(f"[工具返回 / tool result] {status}" +
                      (f" · {result['error']}" if result.get('error') else '') +
                      f" · {data.get('elapsed_seconds', 0):.2f}s")
        elif kind == 'model_response':
            self.usages.append(data.get('usage', {}))
            self.model_seconds += data.get('elapsed_seconds', 0)
            choices = data.get('response', {}).get('choices', [])
            if choices:
                self.finish_reason = choices[0].get('finish_reason')

    def totals(self):
        fields = ('input_tokens', 'output_tokens', 'cached_input_tokens')
        return {k: sum(u[k] for u in self.usages) if self.usages and
                all(type(u.get(k)) is int for u in self.usages) else None for k in fields}


def render(result, log):
    zh = log.chinese
    if result['status'] != 'completed':
        log.show(('请求未完成 / Request failed: ') + result.get('error', 'UNKNOWN_ERROR'))
    else:
        raw = result.get('answer', '')
        answer, parse_status = parse_answer(raw)
        incomplete = parse_status in ('partial', 'nonstandard') or log.finish_reason == 'length'
        if incomplete:
            reason = '输出达到 Token 上限 / output token limit reached' if log.finish_reason == 'length' else '非标准或不完整格式 / nonstandard or incomplete format'
            log.show(f'警告 / Warning: {reason}。仅展示完整收到的字段，不补写缺失结论。 / Missing conclusions are not reconstructed.')
        elif parse_status == 'fenced':
            log.show('已解析代码围栏中的 JSON / Parsed JSON inside code fence.')
        elif parse_status == 'dsml_trailer':
            log.show('已识别完整 JSON 后的已知 DSML 关闭标记，仅展示 JSON 正文；原始回答保留在日志。 / '
                     'Recognized known closing DSML trailer after complete JSON; raw reply retained in log.')
        log.show('\n回答 / Answer — 模型解读，不是独立审核认证 / Model interpretation, not certification')
        if isinstance(answer.get('summary'), str) and answer['summary']:
            log.show(answer['summary'])
        elif not incomplete:
            log.show('模型未返回 summary；仅展示已收到字段。 / No summary field; showing received fields only.')
            if 'summary' in answer:
                show_fields(log, {'summary': answer['summary']})
        answers = answer.get('answers')
        if isinstance(answers, dict) and answers:
            log.show('\n结论与数值 / Conclusions and values')
            show_fields(log, answers)
        claims = answer.get('claims')
        if isinstance(claims, list) and claims:
            log.show('\n证据引用 / Evidence references')
            for claim in claims:
                if isinstance(claim, dict):
                    log.show(f"  {claim.get('report_id', '?')}:{claim.get('pointer', '?')} = " +
                             value_label(claim.get('value'), zh))
        limitations = answer.get('limitations')
        if isinstance(limitations, list) and limitations:
            log.show('\n能力限制 / Limitations')
            for item in limitations:
                log.show('  - ' + text(item))
        extra = {k:v for k,v in answer.items() if k not in ('summary','answers','claims','limitations')}
        if extra:
            log.show('\n其他已收到字段 / Other received fields')
            show_fields(log, extra)
        if isinstance(claims, list) and claims:
            categories = [classify(c, log.evidence) for c in claims]
            canonical = categories.count('canonical_source')
            envelope = categories.count('tool_envelope')
            invalid = categories.count('unverified_or_wrong')
            log.show(f'引用核验 / Citation check: source={canonical} · tool-summary={envelope} · unverified={invalid}')
            for claim, category in zip(claims, categories):
                if category == 'unverified_or_wrong':
                    location = f"{claim.get('report_id', '?')}:{claim.get('pointer', '?')}" if isinstance(claim, dict) else '(invalid claim)'
                    log.show(f'警告 / Warning: 引用来源、路径或值不匹配 / source, pointer or value mismatch: {location}')
            log.show('摘要引用通过不等于原始报告指针；未认证报告真实性。 / Summary citations are not original-record pointers or authenticity proof.')
        if incomplete:
            log.show('\n原始回答（可能截断；不可视作完整结论） / Raw answer (possibly truncated; not a complete conclusion)')
            log.show(raw)
    totals = log.totals()
    count = lambda k: str(totals[k]) if totals[k] is not None else 'unknown'
    log.show(f"\n用量 / Usage: input={count('input_tokens')} · output={count('output_tokens')} · "
             f"cached input={count('cached_input_tokens')} (included in input) · "
             f"{result.get('elapsed_seconds', 0):.2f}s · tool requests={result.get('tool_calls', 0)}")
    log.show(f'耗时分解 / Timing: model/API={log.model_seconds:.2f}s · tools={log.tool_seconds:.2f}s')
    log.show(f'日志 / Log: {log.path / "events.jsonl"}\n')


def ask(api, registry, skill, question, output_root, secret, emit=print):
    chinese = bool(re.search(r'[\u3400-\u9fff]', question))
    language = 'Chinese' if chinese else 'English'
    prompt = question + (f'\nPresentation instruction: Unless the user explicitly requests another language, '
        f'write summary and limitations in {language}. Keep JSON keys, resource aliases and '
        'evidence pointers unchanged. Answer using the existing JSON response format. '
        'Keep summary concise; avoid repeating long analysis in both answers and summary; cite only relevant evidence.')
    log = TerminalLog(Path(output_root)/uuid.uuid4().hex, secret, chinese, emit)
    # Interactive-only budget/configuration. Never change frozen Harness/evaluation defaults.
    generation = {'thinking': {'type': 'disabled'}} if (
        urlsplit(getattr(api, 'url', '')).hostname == 'api.deepseek.com' and api.model == 'deepseek-flash') else None
    log.event('interactive_config', max_output_tokens=INTERACTIVE_MAX_OUTPUT_TOKENS,
              generation=generation or {})
    result = session(api, {}, 'C', skill, prompt, log,
                     toolset=ExtensionTools(registry, True, log),
                     max_output_tokens=INTERACTIVE_MAX_OUTPUT_TOKENS, generation=generation)
    render(result, log)
    return result, log


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resources', type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument('--output-root', type=Path, default=ROOT/'build/reviewer-interactive')
    parser.add_argument('--key-env', help='Explicit key variable; otherwise REVIEWER_API_KEY then DEEPSEEK_API_KEY')
    args = parser.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf8', errors='replace')
    if not args.resources.is_file():
        parser.error('未找到资源清单 / Resource registry missing. Copy reviewer_skill/resources.example.json '
                     'to reviewer_skill/resources.local.json, edit your authorised paths, or pass --resources <registry.json>.')
    key = os.environ.get(args.key_env, '') if args.key_env else (
        os.environ.get('REVIEWER_API_KEY') or os.environ.get('DEEPSEEK_API_KEY', ''))
    if not key:
        parser.error('请先设置 REVIEWER_API_KEY 或 DEEPSEEK_API_KEY；不接收命令行密钥值。')
    try:
        registry = load_json(args.resources.read_text(encoding='utf-8-sig'))
        # Operator configuration only. No resource discovery or path registration from user questions.
        if not isinstance(registry, dict) or not set(registry) <= {'reports', 'packages'}:
            raise ValueError()
        for group in ('reports', 'packages'):
            resources = registry.get(group, {})
            if not isinstance(resources, dict):
                raise ValueError()
            for alias, item in resources.items():
                if (not isinstance(alias, str) or not alias.isascii() or len(alias)>64 or
                    not alias.replace('_', '').isalnum() or not isinstance(item, dict) or
                    not isinstance(item.get('path'), str) or
                    (group == 'packages' and item.get('kind') not in ('directory', 'zip'))):
                    raise ValueError()
        if not registry.get('reports') and not registry.get('packages'):
            raise ValueError()
        skill = Path(__file__).with_name('SKILL.md').read_text(encoding='utf8')
        api = API(os.environ.get('REVIEWER_API_BASE_URL', 'https://api.deepseek.com'), key,
                  os.environ.get('REVIEWER_MODEL', 'deepseek-flash'))
    except (OSError, ValueError, KeyError, TypeError):
        parser.error('配置不可用：请检查资源注册表、SKILL.md 和 HTTPS API Base URL；不显示敏感配置。')
    print('Reviewer Agent · 输入中英文问题；输入 /quit 或 退出 结束。')
    print('每题独立会话，无上下文继承 / Each question starts a fresh session.')
    print('Reports: ' + ', '.join(registry.get('reports', {})))
    print('Packages: ' + ', '.join(registry.get('packages', {})))
    print('仅使用当前清单中的资源 / Only resources in the selected registry are available.')
    print('仅允许 inspect / files check；网络核验和 audit/replay 会被拒绝。每题最多3次模型请求。')
    while True:
        try:
            question = input('\n你 / You > ').strip()
            if question.lower() in ('/quit', 'quit', 'exit', '退出'):
                break
            if not question:
                continue
            if len(question)>16000:
                print('问题过长 / Question too long (max 16000 characters).')
                continue
            ask(api, registry, skill, question, args.output_root, key)
        except (EOFError, KeyboardInterrupt):
            print('\n已结束 / Stopped. 已产生的日志保留；已发送的API请求可能计费。')
            break
        except OSError:
            print('本地日志写入失败 / Local log write failed. Stopped; no automatic retry.')
            return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
