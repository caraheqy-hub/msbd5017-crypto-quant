import {metrics,table,chart} from './presentation.js';
const $=id=>document.getElementById(id);
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct=x=>(100*Number(x)).toFixed(2)+'%',num=(x,n=2)=>Number(x).toLocaleString('en-US',{maximumFractionDigits:n,minimumFractionDigits:n});
const reportURL='data/williams14-reviewer-demo.json';


function render(report){
 const d=report.diagnostics,m=d.metrics,c=report.checks;
 const checks=[['File Integrity',c.file_integrity.status==='pass'?'PASS':c.file_integrity.status,'Files matched the committed manifest.'],
 ['Blockchain Verification',c.blockchain.status==='pass'?'PASS':c.blockchain.status,'Saved Record #1 read-only observation; not queried now.'],
 ['Independent Replay',c.independent_replay.status==='pass'?'PASS':c.independent_replay.status,`${c.independent_replay.observed_fills} fills / ${c.independent_replay.nav_days.toLocaleString()} daily NAV observations.`],
 ['Independent Market Data',c.market_data.status,`${c.market_data.matching_bars.toLocaleString()} Binance Spot daily bars matched at the saved observation.`]];
 const stateName=x=>({'\u4e0a\u6da8':'Rising','\u4e0b\u8dcc':'Falling','\u9707\u8361':'Sideways','\u6a2a\u76d8':'Sideways'})[x]||x;
 $('reviewerDemoResults').innerHTML=`<section class="panel"><span class="eyebrow">Historical verification observations</span><h2>Four independent checks</h2><p>All statuses below are saved outcomes, not checks performed by this browser.</p><div class="reviewer-demo-checks">${checks.map(([name,status,scope])=>`<section class="demo-check"><h3>${name}</h3><span class="status ${status==='PASS'||status==='MATCH'?'MATCH':'MISMATCH'}">Saved ${esc(status)}</span><p>${esc(scope)}</p></section>`).join('')}</div><p class="subtle">Saved audit completed: ${esc(report.historical_audit_completed_at)}. Binance observation: ${esc(c.market_data.observed_at)}. Viewing this page does not refresh either observation.</p></section>
 <details class="panel" id="demoDiagnostics" open><summary>Return Diagnostics · Receiver-recomputed diagnostics</summary><p class="notice neutral">Descriptive simulation diagnostics, not strategy reliability certification or a guarantee of future profit. Historical engine inputs and source/build identity remain unauthenticated; p-hacking is not eliminated.</p>
 ${metrics([[pct(m.total_return),'simulated total return'],[pct(m.max_drawdown),'maximum portfolio drawdown'],[String(c.independent_replay.observed_fills),'saved matched fills'],[num(d.final_nav)+' USDT','final portfolio NAV']])}
 <h2 class="section-gap">Portfolio NAV</h2><div class="legend"><span>Receiver portfolio NAV</span><span class="bench">Buy & hold benchmark</span></div>${chart(d.series,'nav','Saved receiver portfolio NAV and benchmark',true)}
 <p class="subtle">${d.series.length.toLocaleString()} saved portfolio-day observations. Derived portfolio aggregates, not raw BTC/ETH market prices. Benchmark exposure and weights differ.</p>
 <h2>Drawdown from previous portfolio peak</h2>${chart(d.series,'drawdown','Saved receiver portfolio drawdown')}
 <h2>Exposure and trading fees</h2>${metrics([[pct(m.average_close_exposure),'mean close exposure'],[num(m.total_fees)+' USDT','total simulated fees'],[String(m.flat_close_days),'flat close days'],[String(m.closed_round_trips),'closed round trips']])}
 <h3 class="section-gap">Monthly mean close exposure</h3>${chart(d.monthly,'exposure','Monthly mean receiver close exposure')}
 <h3>Monthly fee contribution</h3>${chart(d.monthly,'cost','Monthly sum of saved daily fee contributions')}<p class="subtle">${esc(d.monthly_scope)} Monthly aggregation withholds individual trade timing and trade details.</p>
 <h2 class="section-gap">Annual performance</h2>${table(['Year','Strategy','Benchmark','Difference'],d.annual.map(x=>[String(x.year)+(x.partial_year?' (partial year)':''),pct(x.strategy),pct(x.benchmark),num(x.difference_pp)+' pp']))}
 <h2 class="section-gap">Market-state diagnostics</h2>${table(['Lagged BTC state','Days','Strategy bp/day','Benchmark bp/day','Mean close exposure','Cost bp/day'],d.regimes.map(x=>[esc(stateName(x.regime)),String(x.days),num(x.strategy_mean_daily_bps),num(x.benchmark_mean_daily_bps),pct(x.strategy_mean_close_exposure),num(x.strategy_mean_fee_daily_bps)]))}<p class="subtle">States use lagged BTC market conditions. Warm-up days are unclassified. These are descriptive observations, not causal or out-of-sample evidence.</p>
 <h2 class="section-gap">Profit concentration</h2>${table(['Top N winning round trips','Combined net profit USDT','Share of closed net profit'],d.concentration.map(x=>[String(x.n),num(x.net_pnl),pct(x.share_of_closed_net_profit)]))}<p class="subtle">A share above 100% means other closed trades lost money. Individual transactions and the raw ledger are withheld.</p></details>
 <section class="panel"><h2>Redacted historical report</h2><p>The download contains the same allowlisted saved checks and portfolio aggregates displayed here. It excludes raw market data, trade-level records, strategy source, executables, local paths and the original research package.</p><a class="button primary" id="downloadReviewerReport" href="${reportURL}" download="williams14-redacted-historical-review.json">Download Redacted Historical Report</a>
 <details><summary>Saved evidence and scope</summary>${table(['Observation','Saved value'],[['Audit ID',esc(report.audit_id)],['Manifest SHA-256',`<span class="mono hash">${esc(c.file_integrity.manifest_sha256)}</span>`],['Source audit record SHA-256',`<span class="mono hash">${esc(report.source_record_sha256)}</span>`],['Binance coverage',`${c.market_data.coverage.expected_bars} expected / ${c.market_data.coverage.official_bars} official bars; ${c.market_data.mismatch_count} differences`],['Precision policy',esc(c.market_data.precision_policy)]])}<p>These are publication metadata for a saved observation. This static download is a redacted derivative, not the original audit record, Manifest or Proof.</p></details></section>`;
 $('reviewerDemoResults').hidden=false;
}
export function mountReviewCaseStudy(target){
target.innerHTML=`<h2>Williams14 · Review Case Study</h2>
<section class="notice neutral" id="replayNotice"><strong>Historical results replay — not a live audit.</strong><p>This static page does not upload research files, rerun calculations, query the blockchain or fetch Binance data. Loading the example displays previously completed receiver results. No new verification is performed.</p></section>
<section class="panel"><h2>Williams14 · BTC / ETH</h2><p>1 Jan 2022 – 31 Oct 2026 · Saved Record #1 · Receiver-recomputed diagnostics</p><button class="primary" id="loadReviewerDemo">Load Williams14 Example</button> <button id="clearReviewerDemo" disabled>Clear Display</button><p id="demoStatus" role="status">No example loaded. Nothing is being verified.</p></section><div id="reviewerDemoResults" hidden></div>`;
$('loadReviewerDemo').onclick=async()=>{
 const button=$('loadReviewerDemo');button.disabled=true;$('demoStatus').textContent='Loading the saved historical report…';
 try{
  const response=await fetch(reportURL);if(!response.ok)throw Error('Saved report unavailable');const report=await response.json();
  if(report.schema!=='argo.public-reviewer-demo.v1'||report.historical_replay!==true||report.live_checks_performed!==false)throw Error('Unexpected historical report format');
  render(report);$('demoStatus').textContent='Historical example loaded. No live checks were performed.';$('clearReviewerDemo').disabled=false;window.demoLoaded=true;
 }catch(error){$('demoStatus').textContent=error.message;window.demoLoaded=false;}
 finally{button.disabled=false;}
};
$('clearReviewerDemo').onclick=()=>{$('reviewerDemoResults').replaceChildren();$('reviewerDemoResults').hidden=true;$('clearReviewerDemo').disabled=true;$('demoStatus').textContent='Display cleared. Nothing is being verified.';window.demoLoaded=false;};
window.demoLoaded=false;
}
if(document.body.dataset.page==='reviewer-demo'){mountReviewCaseStudy($('app'));window.siteReady=true;}
