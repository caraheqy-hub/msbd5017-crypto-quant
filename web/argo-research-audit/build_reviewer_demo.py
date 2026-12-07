"""Export allowlisted historical receiver aggregates. Never copy a research package."""
import hashlib
import json
import os
from pathlib import Path
import sys

AUDIT_ID = 'audit-8ba532410f0646df81587a507310c970'
AUDIT_SHA256 = '5946078e92a46ac4615735b857563106bd147712ab1f21812d2aeb539284d4bc'


def select(value, fields):
    return {field:value[field] for field in fields}


def public_report(record, visual):
    """Positive field allowlist: no raw report, paths, fills or OHLCV are exported."""
    market=record['market_data_verification'];metrics=record['diagnostic']['metrics']
    if (record['audit_id']!=AUDIT_ID or record['overall_status']!='verified_within_stated_scope' or
            any(record[k]['status']!='pass' for k in ['file_check','blockchain','replay','diagnostic','metadata_check']) or
            market['status']!='MATCH' or not market['coverage']['complete'] or
            visual['status']!='available' or visual['source']!='Receiver-recomputed diagnostics'):
        raise ValueError('Only the accepted, complete receiver observation can be exported')
    series=[select(row,['day','nav','benchmark','drawdown']) for row in visual['charts']]
    if len(series)!=1765 or record['replay']['observed_fills']!=172 or market['matching_bars']!=3530:
        raise ValueError('Unexpected accepted Williams14 coverage')
    # Expose monthly portfolio aggregates, not daily trade timing/fee traces.
    months={}
    for row in visual['charts']:
        month=months.setdefault(row['day'][:7],dict(days=0,exposure=0.,cost=0.))
        month['days']+=1;month['exposure']+=row['exposure'];month['cost']+=row['cost']
    monthly=[dict(day=day,exposure=x['exposure']/x['days'],cost=x['cost']) for day,x in sorted(months.items())]
    return dict(schema='argo.public-reviewer-demo.v1',historical_replay=True,live_checks_performed=False,
                title='Williams14 · Receiver-recomputed diagnostics',
                audit_id=AUDIT_ID,source_record_sha256=AUDIT_SHA256,
                historical_audit_completed_at=record['completed_at'],
                scope='Historical results replay. This page does not upload files, run replay, query a blockchain or fetch Binance market data.',
                limitations=['Descriptive simulation diagnostics, not strategy reliability certification or a guarantee of future profit.',
                             'Historical source/build identity and actual historical engine inputs remain unauthenticated; p-hacking is not eliminated.',
                             'Only allowlisted portfolio aggregates are published; original research materials and trade details are withheld.'],
                checks=dict(file_integrity=dict(status=record['file_check']['status'],manifest_sha256=record['file_check']['manifest_sha256']),
                            blockchain=dict(status=record['blockchain']['status'],record_id='1',network_profile='recovery-20261203',observation='Saved read-only observation; not queried by this page'),
                            independent_replay=select(record['replay'],['status','observed_fills','nav_days','max_daily_nav_error','tolerance']),
                            market_data=dict(status=market['status'],provider=market['reviewer_selected_source'],observed_at=market['completed_at'],
                                             matching_bars=market['matching_bars'],compared_bars=market['compared_bars'],mismatch_count=market['mismatch_count'],
                                             coverage=select(market['coverage'],['start','end','symbols','expected_bars','official_bars','complete']),
                                             precision_policy=market['precision_policy'])),
                diagnostics=dict(metrics=select(metrics,['total_return','max_drawdown','total_fees','benchmark_return','average_close_exposure',
                                                        'flat_close_days','total_days','closed_round_trips','win_rate','open_position_pnl']),
                                 final_nav=record['account']['final_nav'],
                                 annual=[select(x,['year','partial_year','strategy','benchmark','difference_pp']) for x in metrics['annual']],
                                 concentration=[select(x,['n','net_pnl','share_of_closed_net_profit']) for x in metrics['top_winners']],
                                 regimes=[select(x,['regime','days','strategy_mean_daily_bps','benchmark_mean_daily_bps','strategy_mean_close_exposure','strategy_mean_fee_daily_bps']) for x in record['diagnostic']['market_states']['regimes']],
                                 series=series,monthly=monthly,
                                 monthly_scope='Exposure is monthly mean close exposure; cost is the sum of saved daily fee-return contributions, not a compounded return.'))


def export(root, output):
    root=Path(root);output=Path(output)
    store=root/'build/market-data-extension/receiver-audits'
    source=store/AUDIT_ID/'record.json'
    if hashlib.sha256(source.read_bytes()).hexdigest()!=AUDIT_SHA256:
        raise ValueError('Accepted audit changed; publication blocked')
    sys.path.insert(0,str(root/'final_project'))
    import workbench_api as wb
    previous=os.environ.get('ARGO_CHAINLAB_PROFILE')
    try:
        os.environ['ARGO_CHAINLAB_PROFILE']='recovery-20261203'
        value=wb.audit_info(AUDIT_ID,store)
        if value['freshness']!='current':raise ValueError('Receiver evidence is stale; publication blocked')
        report=public_report(value['record'],value['return_diagnostics'])
    finally:
        if previous is None:os.environ.pop('ARGO_CHAINLAB_PROFILE',None)
        else:os.environ['ARGO_CHAINLAB_PROFILE']=previous
    if hashlib.sha256(source.read_bytes()).hexdigest()!=AUDIT_SHA256:
        raise ValueError('Accepted audit changed during export')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(report,ensure_ascii=True,separators=(',',':'),allow_nan=False)+'\n',encoding='utf8')
    return report
