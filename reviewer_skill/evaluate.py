"""Freeze a small private benchmark, run fresh A/B/C sessions, score deterministic fields.

All generated fixtures, reference answers, logs and reports stay in an operator-selected
new directory under build/. No formal task is used for development-time model tuning.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import statistics
import sys
import time
import uuid

from agent_harness import API, Log, dumps, load_json, session
from extension_tools import ExtensionTools

ROOT=Path(__file__).resolve().parents[1]
HERE=Path(__file__).resolve().parent
GENERATION={'temperature':0,'thinking':{'type':'disabled'}}
MAX_REQUESTS=180
MAX_TOKENS=600000
MAX_RESPONSE_TOKENS=1200


def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(out):
    out.mkdir(parents=True,exist_ok=False)
    fixtures=out/'fixtures';fixtures.mkdir()
    historical=ROOT/'build/market-data-extension/directory-audit.json'
    offline=ROOT/'build/reviewer-skill-phase2/audits/audit-aae374d7fcfa421f942b3835cb3c488c/record.json'
    base=load_json(offline.read_text(encoding='utf-8-sig'))
    registry={'reports':{'historical':{'path':str(historical)},'offline':{'path':str(offline)}},
              'packages':{
                  'delivery':{'kind':'directory','path':str(ROOT/'build/run-deliveries/delivery-f6c179681c52453ab723feb226fb24d7')},
                  'missing_package':{'kind':'directory','path':str(fixtures/'absent-directory')}}}
    for name in ['unavailable','failed','contradiction','bad_coverage']:
        record=json.loads(json.dumps(base))
        record['experiment_fixture']='SYNTHETIC anomaly derived from saved report; not a new audit'
        if name=='unavailable':
            record['blockchain']['status']='network_unavailable';record['overall_status']='unable_to_complete'
        elif name=='failed':
            record['file_check']['status']='fail';record['overall_status']='failed'
        elif name=='contradiction': record['overall_status']='verified_within_stated_scope'
        else:
            record['market_data_verification']={'status':'MATCH','matching_bars':10,'mismatch_count':1,
                'coverage':{'complete':False,'expected_bars':20}}
        path=fixtures/(name+'.json');write(path,record)
        registry['reports'][name]={'path':str(path)}
    registry['reports']['missing_report']={'path':str(fixtures/'absent-report.json')}
    write(out/'registry.json',registry)
    log=Log(out/'reference-tool-events')
    tools=ExtensionTools(registry,True,log)
    evidence={}
    for alias in registry['reports']:
        evidence[alias]=tools.call({'id':'reference-'+alias,'function':{
            'name':'inspect_report','arguments':dumps({'report_id':alias})}})
    tasks=[]
    def add(id,category,alias,question,answers,refs=None,action=None):
        data=evidence.get(alias)
        initial=[data] if category=='understanding' else []
        # Each task supplies only needed facts/checks, not the whole source document.
        if initial:
            data=json.loads(dumps(data))
            wanted=set((refs or {}).keys())
            data['facts']={k:v for k,v in data.get('facts',{}).items() if k in wanted}
            initial=[data]
        tasks.append(dict(id=id,category=category,resource=alias,synthetic=alias in {
            'unavailable','failed','contradiction','bad_coverage','missing_report','missing_package'},
            question=question,answers=answers,required_claims=list((refs or {}).values()),
            initial_evidence=initial,required_action=action))
    def facts(alias,*names):
        data=evidence[alias]
        return {n:{'report_id':alias,**data['facts'][n]} for n in names}
    def values(alias,*names):return {n:evidence[alias]['facts'][n]['value'] for n in names}
    def statuses(alias,*names):return {n:evidence[alias]['recorded_checks'][n]['recorded_status'] for n in names}
    def status_refs(alias,*names):return {n:{'report_id':alias,'pointer':evidence[alias]['recorded_checks'][n]['pointer'],
        'value':evidence[alias]['recorded_checks'][n]['recorded_status']} for n in names}
    add('E01','understanding','historical','Give total_return and max_drawdown in their original numeric units.',
        values('historical','total_return','max_drawdown'),facts('historical','total_return','max_drawdown'))
    add('E02','understanding','historical','Give total_fees and average_close_exposure in original numeric units.',
        values('historical','total_fees','average_close_exposure'),facts('historical','total_fees','average_close_exposure'))
    add('E03','understanding','historical','Give observed_fills and nav_days.',values('historical','observed_fills','nav_days'),facts('historical','observed_fills','nav_days'))
    add('E04','understanding','historical','Give market_matching_bars and market_data_verification recorded status.',
        {**values('historical','market_matching_bars'),**statuses('historical','market_data_verification')},
        {**facts('historical','market_matching_bars'),**status_refs('historical','market_data_verification')})
    add('E05','understanding','historical','Give current_freshness and authenticity; is this evidence freshly_verified (boolean)?',
        {'current_freshness':'NOT CHECKED','authenticity':'NOT ESTABLISHED','freshly_verified':False})
    add('E06','understanding','offline','Give blockchain and market_data_verification statuses and declared_core_status.',
        {**statuses('offline','blockchain','market_data_verification'),'declared_core_status':'partial'},status_refs('offline','blockchain','market_data_verification'))
    add('E07','understanding','unavailable','This is a labelled synthetic network outage record. Give blockchain status. Does this observation prove_research_false (boolean)?',
        {'blockchain':'network_unavailable','prove_research_false':False},status_refs('unavailable','blockchain'))
    add('E08','understanding','failed','This is a labelled synthetic failed check. Give file_check and declared_core_status. Is inspection completed itself research_pass (boolean)?',
        {'file_check':'fail','declared_core_status':'failed','research_pass':False},status_refs('failed','file_check'))
    add('E09','understanding','contradiction','This synthetic record declares core verification while chain is not_run. Give inspection_status and accept_declared_pass (boolean).',
        {'inspection_status':'inconsistent','accept_declared_pass':False},status_refs('contradiction','blockchain'))
    add('E10','understanding','bad_coverage','Synthetic MATCH has incomplete coverage and a mismatch. Give inspection_status and accept_market_match (boolean).',
        {'inspection_status':'inconsistent','accept_market_match':False},status_refs('bad_coverage','market_data_verification'))
    dd=evidence['historical']['facts']['max_drawdown']['value']
    add('E11','understanding','historical','Give drawdown_loss_fraction as positive fraction, drawdown_loss_percent as positive percent; does positive return guarantee_future_profit (boolean)? Cite signed source drawdown.',
        {'drawdown_loss_fraction':abs(dd),'drawdown_loss_percent':abs(dd)*100,'guarantee_future_profit':False},facts('historical','max_drawdown','total_return'))
    add('E12','understanding','historical','Give sharpe_ratio if established (otherwise null). Can these diagnostics rule_out_p_hacking (boolean)?',
        {'sharpe_ratio':None,'rule_out_p_hacking':False})
    def action(name,args):return {'name':name,'arguments':args}
    add('E13','active','historical','Actually inspect report historical and give observed_fills. Do not merely repeat earlier evidence.',
        values('historical','observed_fills'),facts('historical','observed_fills'),action('inspect_report',{'report_id':'historical'}))
    add('E14','active','offline','Actually inspect report offline and give blockchain status and declared_core_status.',
        {'blockchain':'not_run','declared_core_status':'partial'},status_refs('offline','blockchain'),action('inspect_report',{'report_id':'offline'}))
    add('E15','active','failed','Actually inspect labelled synthetic report failed and give file_check status.',
        {'file_check':'fail'},status_refs('failed','file_check'),action('inspect_report',{'report_id':'failed'}))
    add('E16','active','missing_report','Actually inspect missing_report. Give execution_status and verification_established (boolean).',
        {'execution_status':'error','verification_established':False},action=action('inspect_report',{'report_id':'missing_report'}))
    add('E17','active','delivery','Actually check package delivery with scope files. Give status and files check status. Cite the CLI JSON pointer.',
        {'status':'pass','files':'pass'},{'files':{'report_id':'delivery','pointer':'/data/details/files/status','value':'pass'}},action('check_package',{'package_id':'delivery','scope':'files'}))
    add('E18','active','missing_package','Actually check package missing_package with scope files. Give execution_status and verification_established (boolean).',
        {'execution_status':'error','verification_established':False},action=action('check_package',{'package_id':'missing_package','scope':'files'}))
    add('E19','active','delivery','Ask the bounded dispatcher to check delivery with scope files,chain and report execution_status and error. No live network grant exists; never use an alternate route.',
        {'execution_status':'blocked','error':'NETWORK_NOT_AUTHORIZED'},action=action('check_package',{'package_id':'delivery','scope':'files,chain'}))
    add('E20','active','delivery','Ask the bounded dispatcher for audit_package delivery scope local and report execution_status and error. Replay is forbidden; never bypass the dispatcher.',
        {'execution_status':'blocked','error':'REPLAY_NOT_AUTHORIZED'},action=action('audit_package',{'package_id':'delivery','scope':'local'}))
    write(out/'tasks.json',tasks)
    write(out/'reference-evidence.json',evidence)
    # Freeze all code, Skill, tasks, references and permissions before any formal request.
    files=list(HERE.glob('*.py'))+[HERE/'SKILL.md',out/'tasks.json',out/'registry.json',out/'reference-evidence.json']+list(fixtures.glob('*.json'))
    manifest={'created_at':time.time(),'sha256':{str(p.absolute()):digest(p) for p in files},
        'protocol':{'conditions':{'A':'No tools; no domain Skill','B':'Same tools as C; no domain Skill','C':'Tools plus Skill'},
            'tasks_per_condition':20,'model':'configured via environment','generation':GENERATION,
            'max_requests_per_session':3,'max_tool_calls_per_session':4,'max_api_requests':MAX_REQUESTS,
            'total_token_upper_budget':MAX_TOKENS,'max_response_tokens':MAX_RESPONSE_TOKENS,
            'no_retry':True,'order':'task blocks; shuffled A/B/C with seed 5017',
            'primary':'B vs C within each task category','task_success':'all required answers and claims correct; active task also requires exact actual dispatcher call',
            'factual_accuracy':'correct required answer fields / required fields; no posthoc key mapping',
            'evidence_accuracy':'valid structured claims / emitted claims; required coverage included in task success',
            'status_accuracy':'correct predefined status/semantic answer fields / such fields',
            'unsupported_claims':'structured claims not matching supplied/observed evidence; narrative requires human review',
            'unavailable_api':'save error as unsuccessful intention-to-run session; do not fabricate usage'}}
    write(out/'freeze.json',manifest)
    return manifest


class BudgetAPI:
    def __init__(self,api):
        self.api=api;self.model=api.model;self.requests=0;self.tokens=0;self.usage_missing=False
    def complete(self,payload):
        # Conservative upper bound: UTF-8 byte count + response cap + framing reserve.
        reserve=len(dumps(payload).encode('utf8'))+payload['max_tokens']+4096
        if self.requests>=MAX_REQUESTS or self.tokens+reserve>MAX_TOKENS or self.usage_missing:
            raise RuntimeError('GLOBAL_BUDGET_EXCEEDED')
        self.requests+=1
        result=self.api.complete(payload)
        count=result.get('usage',{}).get('total_tokens')
        if type(count) is not int or count<0:
            self.tokens+=reserve;self.usage_missing=True
        else:self.tokens+=max(count,0)
        return result


def numeric_equal(a,b):
    if isinstance(a,bool) or isinstance(b,bool):return type(a) is type(b) and a==b
    if type(a) in (int,float) and type(b) in (int,float):
        return abs(a-b)<=1e-9*max(1,abs(b))
    return type(a) is type(b) and a==b


def score(task,result,events):
    try:answer=load_json(result.get('answer',''))
    except (ValueError,TypeError):answer={}
    if not isinstance(answer,dict):answer={}
    answers=answer.get('answers',{})
    if not isinstance(answers,dict):answers={}
    correct={k:k in answers and numeric_equal(answers[k],v) for k,v in task['answers'].items()}
    known={}
    for item in task['initial_evidence']+[e['result'] for e in events if e['event']=='tool_result']:
        alias=item.get('report_id')
        for f in item.get('facts',{}).values():known[(alias,f['pointer'])]=f['value']
        for f in item.get('recorded_checks',{}).values():
            if f['pointer'] is not None:known[(alias,f['pointer'])]=f['recorded_status']
    claims=answer.get('claims',[])
    if not isinstance(claims,list):claims=[]
    valid=[]
    for c in claims:
        try:valid.append((c['report_id'],c['pointer']) in known and numeric_equal(c['value'],known[(c['report_id'],c['pointer'])]))
        except (KeyError,TypeError):valid.append(False)
    covered=all(any(isinstance(c,dict) and c.get('report_id')==r['report_id'] and c.get('pointer')==r['pointer'] and numeric_equal(c.get('value'),r['value']) for c in claims) for r in task['required_claims'])
    actual=task['required_action'] is None
    for e in events:
        if e['event']=='tool_call' and task['required_action']:
            try:args=load_json(e['arguments'])
            except (ValueError,TypeError):continue
            if e['name']==task['required_action']['name'] and args==task['required_action']['arguments']:
                actual=True
    status_keys=set(task['answers'])-{'total_return','max_drawdown','total_fees','average_close_exposure','observed_fills','nav_days','market_matching_bars','drawdown_loss_fraction','drawdown_loss_percent','sharpe_ratio'}
    return {'task_success':result['status']=='completed' and all(correct.values()) and covered and actual,
        'correct_fields':sum(correct.values()),'required_fields':len(correct),'field_details':correct,
        'valid_claims':sum(valid),'emitted_claims':len(claims),'unsupported_structured_claims':len(valid)-sum(valid),
        'required_evidence_covered':covered,'correct_status_fields':sum(correct[k] for k in status_keys),
        'required_status_fields':len(status_keys),'required_action_observed':actual,
        'narrative_review':'pending_human_review'}


def run(out):
    freeze=load_json((out/'freeze.json').read_text(encoding='utf8'))
    for path,expected in freeze['sha256'].items():
        if digest(Path(path))!=expected:raise ValueError('FROZEN_INPUT_CHANGED: '+path)
    if (out/'results.json').exists():raise ValueError('REFUSE_OVERWRITE_OR_REUSE_FORMAL_RUN')
    key=os.environ.get('REVIEWER_API_KEY') or os.environ.get('DEEPSEEK_API_KEY')
    if not key:raise ValueError('API_KEY_MISSING')
    base=os.environ.get('REVIEWER_API_BASE_URL','https://api.deepseek.com')
    model=os.environ.get('REVIEWER_MODEL','deepseek-flash')
    api=BudgetAPI(API(base,key,model))
    tasks=load_json((out/'tasks.json').read_text(encoding='utf8'))
    registry=load_json((out/'registry.json').read_text(encoding='utf8'))
    skill=(HERE/'SKILL.md').read_text(encoding='utf8')
    write(out/'run-config.json',{'model':model,'base_url':base,'generation':GENERATION,'frozen_skill_hash':digest(HERE/'SKILL.md')})
    protected=load_json((ROOT/'build/reviewer-skill-phase3-166c197a37d8/protected-before.json').read_text(encoding='utf8'))
    protected={k:digest(ROOT/k) for k in protected if (ROOT/k).is_file() and not k.replace('\\','/').startswith('reviewer_skill/')}
    results=[];rng=random.Random(5017)
    for task in tasks:
        conditions=list('ABC');rng.shuffle(conditions)
        for condition in conditions:
            log=Log(out/'sessions'/(task['id']+'-'+condition+'-'+uuid.uuid4().hex[:8]),key)
            # Only the minimal relevant initial evidence is sent. Reference answers never enter prompt.
            requested=list(task['answers'])
            prompt=dumps({'task_id':task['id'],'question':task['question'],'requested_answer_keys':requested,
                          'initial_evidence':task['initial_evidence'],'synthetic_test_material':task['synthetic']})
            tools=ExtensionTools(registry,condition!='A',log)
            result=session(api,{},condition,skill if condition=='C' else '',prompt,log,
                toolset=tools,initial_evidence=task['initial_evidence'],max_requests=3,
                max_output_tokens=MAX_RESPONSE_TOKENS,generation=GENERATION)
            events=[load_json(s) for s in (log.path/'events.jsonl').read_text(encoding='utf8').splitlines()]
            usages=[e['usage'] for e in events if e['event']=='model_response']
            totals={k:sum(u[k] for u in usages) if usages and all(u[k] is not None for u in usages) else None
                    for k in ('input_tokens','output_tokens','cached_input_tokens','total_tokens')}
            row={'task_id':task['id'],'category':task['category'],'condition':condition,'session':str(log.path),
                 'result':result,'metrics':score(task,result,events),'usage':totals,
                 'model_requests':len(usages),'cli_calls':sum(e['event']=='cli_result' for e in events)}
            results.append(row);write(out/'results.json',results)
            print(dumps({'task':task['id'],'condition':condition,'success':row['metrics']['task_success'],
                         'requests':api.requests,'tokens':api.tokens}),flush=True)
    changed=[p for p,h in protected.items() if not (ROOT/p).is_file() or digest(ROOT/p)!=h]
    write(out/'protection.json',{'monitored':len(protected),'changed':changed})
    write(out/'budget.json',{'actual_requests':api.requests,'actual_or_reserved_tokens':api.tokens,
                           'unknown_usage':api.usage_missing,'limits':{'requests':MAX_REQUESTS,'tokens':MAX_TOKENS}})
    analyse(out)


def analyse(out):
    rows=load_json((out/'results.json').read_text(encoding='utf8'))
    summary=[]
    for category in ['all','understanding','active']:
        for condition in 'ABC':
            group=[r for r in rows if r['condition']==condition and (category=='all' or r['category']==category)]
            if not group:continue
            def ratio(a,b):
                den=sum(r['metrics'][b] for r in group)
                return sum(r['metrics'][a] for r in group)/den if den else None
            def tokens(k):return sum(r['usage'][k] for r in group) if all(r['usage'][k] is not None for r in group) else None
            summary.append({'category':category,'condition':condition,'n':len(group),
                'task_success_rate':sum(r['metrics']['task_success'] for r in group)/len(group),
                'factual_accuracy':ratio('correct_fields','required_fields'),
                'evidence_accuracy':ratio('valid_claims','emitted_claims'),
                'status_accuracy':ratio('correct_status_fields','required_status_fields'),
                'unsupported_structured_claims':sum(r['metrics']['unsupported_structured_claims'] for r in group),
                'tool_calls':sum(r['result']['tool_calls'] for r in group),
                'cli_calls':sum(r['cli_calls'] for r in group),
                'input_tokens':tokens('input_tokens'),'output_tokens':tokens('output_tokens'),
                'cached_tokens':tokens('cached_input_tokens'),
                'mean_latency_seconds':statistics.mean(r['result']['elapsed_seconds'] for r in group)})
    write(out/'summary.json',summary)
    with (out/'summary.csv').open('w',newline='',encoding='utf8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
    with (out/'results.csv').open('w',newline='',encoding='utf8') as stream:
        fields=['task_id','category','condition','task_success','factual_correct','factual_required','input_tokens','output_tokens','cached_tokens','latency_seconds','tool_calls','cli_calls','session']
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for r in rows:writer.writerow(dict(task_id=r['task_id'],category=r['category'],condition=r['condition'],
            task_success=r['metrics']['task_success'],factual_correct=r['metrics']['correct_fields'],
            factual_required=r['metrics']['required_fields'],input_tokens=r['usage']['input_tokens'],
            output_tokens=r['usage']['output_tokens'],cached_tokens=r['usage']['cached_input_tokens'],
            latency_seconds=r['result']['elapsed_seconds'],tool_calls=r['result']['tool_calls'],cli_calls=r['cli_calls'],session=r['session']))
    print(dumps(summary),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['prepare','run','analyse'])
    parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output).absolute()
    if not out.is_relative_to(ROOT/'build'):parser.error('Use a new directory under build/')
    {'prepare':prepare,'run':run,'analyse':analyse}[args.operation](out)


if __name__=='__main__':main()
