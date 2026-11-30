"""Render verified diagnostic JSON as screenshots and a three-case demo."""
from pathlib import Path
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE/'diagnostics'
data = json.loads((OUT/'return_diagnostics.json').read_text(encoding='utf-8'))
names = {'ma60':'MA60','ema20':'EMA20','williams14':'Williams14'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'text.color':'#262923',
                     'axes.labelcolor':'#62675e','xtick.color':'#62675e','ytick.color':'#62675e'})
for r in data['cases']:
    name=names[r['case']]
    fig=plt.figure(figsize=(16,10),dpi=150,facecolor='#faf9f5')
    fig.text(.055,.94,f"Where did the {r['total_return']:+.1%} come from?",fontsize=26,weight='bold')
    fig.text(.055,.9,f"{name}  /  BTC + ETH  /  {r['start']} to {r['end']}  /  10,000 USDT initial capital",fontsize=12,color='#62675e')
    fig.text(.945,.95,'GROUP 27 · RETURN DIAGNOSTICS',fontsize=10,ha='right',color='#62675e')
    fig.add_artist(plt.Line2D([.055,.945],[.875,.875],transform=fig.transFigure,color='#d6d7cf',lw=1))
    metrics=[('Buy-and-hold return',f"{r['benchmark_return']:+.1%}"),
             ('Average closing exposure',f"{r['average_close_exposure']:.1%}"),
             ('Days with no closing position',f"{r['flat_close_days']} / {r['total_days']}"),
             ('Winning closed round trips',f"{r['winning_round_trips']} / {r['closed_round_trips']}")]
    for i,(label,value) in enumerate(metrics):
        x=.055+i*.23
        fig.text(x,.84,label,fontsize=10,color='#62675e')
        fig.text(x,.795,value,fontsize=23,weight='bold')
    fig.text(.055,.735,'01  Does it outperform every year?',fontsize=16,weight='bold')
    ax=fig.add_axes([.075,.46,.495,.225],facecolor='#faf9f5')
    years=[str(x['year'])+('*' if x['partial_year'] else '') for x in r['annual']]
    x=np.arange(len(years)); sr=np.array([v['strategy'] for v in r['annual']]); br=np.array([v['benchmark'] for v in r['annual']])
    ax.bar(x-.17,sr,width=.32,color='#9a4332',label=name)
    ax.bar(x+.17,br,width=.32,color='#9a9f94',label='Buy & hold')
    ax.axhline(0,color='#797f74',lw=.8)
    ax.set_xticks(x,years);ax.yaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    ax.set_ylim(min(sr.min(),br.min())-.28,max(sr.max(),br.max())+.30)
    for i,(a,b) in enumerate(zip(sr,br)):
        for xx,v in [(i-.17,a),(i+.17,b)]:
            ax.text(xx,v+(.035 if v>=0 else -.035),f'{v:+.0%}',ha='center',va='bottom' if v>=0 else 'top',fontsize=10)
    for sp in ax.spines.values():sp.set_visible(False)
    ax.grid(axis='y',color='#e1e3dc',lw=.6);ax.set_axisbelow(True)
    ax.legend(frameon=False,fontsize=10,loc='upper left',ncol=2)
    fig.text(.055,.39,'Calendar-year returns; *2026 ends Oct 31. First-day returns included.\nReturn differences across years cannot be added together.',fontsize=10,color='#62675e',linespacing=1.5)

    t=r['top_winners'][2]
    fig.text(.625,.735,'02  How concentrated is the profit?',fontsize=16,weight='bold')
    fig.text(.625,.678,'Top 5 winning round trips',fontsize=12,color='#62675e')
    fig.text(.625,.637,f"{t['net_pnl']:+,.0f} USDT",fontsize=24,weight='bold',color='#9a4332')
    fig.text(.625,.595,f"{t['share_of_closed_net_profit']:.1%} of closed net profit",fontsize=15)
    fig.text(.625,.56,f"{t['share_of_gross_winning_profit']:.1%} of all winning-trade profit",fontsize=12,color='#62675e')
    fig.text(.625,.508,f"Other {r['closed_round_trips']-min(5,r['winning_round_trips'])} closed round trips",fontsize=12,color='#62675e')
    fig.text(.625,.468,f"{t['other_closed_trade_pnl']:+,.0f} USDT combined",fontsize=20,weight='bold')
    fig.text(.625,.414,'Fees included. Open positions are excluded from\nclosed-trade concentration.',fontsize=10,color='#62675e',linespacing=1.5)
    fig.add_artist(plt.Line2D([.055,.945],[.35,.35],transform=fig.transFigure,color='#d6d7cf',lw=1))

    fig.text(.055,.308,'03  Reconcile the account, then interpret',fontsize=16,weight='bold')
    entries=[('Winning closed trades',r['gross_winning_profit']),('Losing closed trades',r['gross_losing_pnl']),
             ('Open-position P&L',r['open_position_pnl']),('Total account profit',r['total_return']*10000)]
    for i,(label,v) in enumerate(entries):
        y=.26-i*.04
        fig.text(.055,y,label,fontsize=12)
        fig.text(.475,y,f'{v:+,.2f} USDT',fontsize=12,ha='right',weight='bold' if i==3 else 'normal')
    fig.text(.055,.08,f"Trading fees: {r['total_fees']:,.2f} USDT, already deducted above.",fontsize=10,color='#62675e')
    slice_=r['post2022_wealth_slice']
    fig.text(.625,.305,'Same path, viewed from end-2022',fontsize=14,weight='bold')
    fig.text(.625,.265,f"{name}: {slice_['strategy']:+.1%}    Buy & hold: {slice_['benchmark']:+.1%}",fontsize=14)
    fig.text(.625,.222,'A different start date changes the comparison.\nThis is a rebased NAV slice, not a fresh backtest.',fontsize=11,color='#62675e',linespacing=1.5)
    fig.text(.625,.145,'Profit concentration is an accounting diagnostic.\nIt does not prove the strategy is worthless, and it is\nnot the return from deleting those trades.',fontsize=11,color='#62675e',linespacing=1.5)
    fig.text(.055,.035,'Historical diagnostics · no out-of-sample or risk-adjusted alpha claim · buy-and-hold: initial BTC/ETH 50/50, buy fee included',fontsize=9,color='#62675e')
    fig.text(.945,.016,'WORKING ANALYSIS DEMO · NOT YET INTEGRATED INTO ARGO',fontsize=8,color='#62675e',ha='right')
    fig.savefig(OUT/f"{r['case']}_diagnostic_demo.png",facecolor=fig.get_facecolor(),dpi=150)
    plt.close(fig)

html='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Group 27 · Return diagnostics</title>
<style>body{margin:0;background:#faf9f5;color:#262923;font:16px Arial,sans-serif}header{max-width:1400px;margin:auto;padding:22px 24px 0;display:flex;align-items:center;gap:12px}header strong{margin-right:auto}button{font:inherit;padding:9px 18px;background:transparent;border:1px solid #aaa;cursor:pointer}button[aria-pressed=true]{background:#262923;color:white}img{display:block;width:100%;max-width:1600px;height:auto;margin:auto}p{max-width:1400px;margin:12px auto;padding:0 24px;font-size:13px;color:#62675e}</style>
<header><strong>Return diagnostics · saved backtests</strong><button onclick="selectCase('ma60')" id="ma60">MA60</button><button onclick="selectCase('ema20')" id="ema20">EMA20</button><button onclick="selectCase('williams14')" id="williams14">Williams14</button></header>
<p>Select a case to view computed results. This viewer does not run a new backtest. <a href="return_diagnostics.json">Computed data and methods</a></p>
<img id="report" alt="Strategy return diagnostics"><script>function selectCase(k){document.getElementById('report').src=k+'_diagnostic_demo.png';for(const b of document.querySelectorAll('button'))b.setAttribute('aria-pressed',b.id===k?'true':'false')}selectCase('ma60')</script></html>'''
(OUT/'index.html').write_text(html,encoding='utf-8')
print(OUT/'index.html')
