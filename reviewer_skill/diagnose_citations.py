"""POST-HOC diagnostic, not a replacement of frozen scores.

Distinguish original-record citations from truthful tool-envelope citations.
The frozen scorer only whitelisted source fact/check pointers; its unmatched
count is not a reliable measure of unsupported factual claims.
"""
import argparse
import hashlib
import json
from pathlib import Path


def resolve(value,pointer):
    if not isinstance(pointer,str) or (pointer and not pointer.startswith('/')):
        raise ValueError('Invalid pointer')
    if not pointer:return value
    for token in pointer.split('/')[1:]:
        token=token.replace('~1','/').replace('~0','~')
        value=value[int(token)] if isinstance(value,list) else value[token]
    return value


def classify(claim,evidence):
    try:
        alias,pointer,value=claim['report_id'],claim['pointer'],claim['value']
        for item in evidence:
            if item.get('report_id')!=alias:continue
            for fact in item.get('facts',{}).values():
                if fact['pointer']==pointer and fact['value']==value:return 'canonical_source'
            for check in item.get('recorded_checks',{}).values():
                if check['pointer']==pointer and check['recorded_status']==value:return 'canonical_source'
        for item in evidence:
            if item.get('report_id')==alias:
                try:
                    actual=resolve(item,pointer)
                    if type(actual) is type(value) and actual==value:return 'tool_envelope'
                except (ValueError,KeyError,TypeError,IndexError):pass
    except (KeyError,TypeError):pass
    return 'unverified_or_wrong'


def main(out):
    rows=json.loads((out/'results.json').read_text(encoding='utf8'))
    tasks={t['id']:t for t in json.loads((out/'tasks.json').read_text(encoding='utf8'))}
    details=[]
    for row in rows:
        evidence=list(tasks[row['task_id']]['initial_evidence'])
        aliases={}
        for event in map(json.loads,(Path(row['session'])/'events.jsonl').read_text(encoding='utf8').splitlines()):
            if event['event']=='tool_call':
                args=json.loads(event['arguments']);aliases[event['call_id']]=args.get('report_id',args.get('package_id'))
            if event['event']=='tool_result':
                item=dict(event['result']);item.setdefault('report_id',aliases.get(event['call_id']))
                evidence.append(item)
        try:claims=json.loads(row['result'].get('answer',''))['claims']
        except (ValueError,KeyError,TypeError):claims=[]
        for claim in claims:
            details.append({'task':row['task_id'],'category':row['category'],'arm':row['condition'],
                            'classification':classify(claim,evidence),'claim':claim})
    summary=[]
    for arm in 'ABC':
        group=[d for d in details if d['arm']==arm]
        counts={kind:sum(d['classification']==kind for d in group)
                for kind in ['canonical_source','tool_envelope','unverified_or_wrong']}
        summary.append({'arm':arm,'claims':len(group),**counts,
            'evidence_supported_fraction':(counts['canonical_source']+counts['tool_envelope'])/len(group) if group else None})
    result={'posthoc':True,'does_not_replace_frozen_primary_metrics':True,
        'narrative_unsupported_claims':None,'narrative_review':'pending human review',
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'summary':summary,'details':details}
    (out/'citation-diagnostic-posthoc.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(summary))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output');args=parser.parse_args();main(Path(args.output))
