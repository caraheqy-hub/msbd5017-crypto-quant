import {mountLiveVerification} from './app.js';
import {mountReviewCaseStudy} from './reviewer-demo.js';
const $=id=>document.getElementById(id);
async function main(){
 const response=await fetch('data/site.json');if(!response.ok)throw Error('Review configuration unavailable');const data=await response.json();
 document.title='Research Review · Argo Research & Audit';
 $('breadcrumb').textContent='Research workspace / Research Review';
 $('buildMode').textContent=data.build_mode==='preview'?'LOCAL REVIEW · TRADE PUBLICATION PENDING':'PUBLIC BUILD · AGGREGATE DATA';
 document.querySelectorAll('[data-nav]').forEach(a=>{const active=a.dataset.nav==='research-review';a.classList.toggle('active',active);if(active)a.setAttribute('aria-current','page')});
 $('app').innerHTML=`<div class="page-head"><span class="eyebrow">Research evidence</span><h1>Research Review</h1><p class="lede">Verify the registered MA60 sample, or explore a completed Williams14 review.</p></div>
 <section class="notice neutral"><p><strong>Reviewing your own complete Review Package?</strong> Open the local Reviewer Workspace and select the complete ZIP. It identifies the materials and Proof, and provides independent replay and optional market-data verification.</p><a href="help.html#reviewer-guide">Local Reviewer Workspace guide →</a></section>
 <div class="tabs review-tabs" role="tablist" aria-label="Research review views"><button id="liveTab" role="tab" aria-controls="livePanel" aria-selected="true">Live Verification</button><button id="caseTab" role="tab" aria-controls="casePanel" aria-selected="false" tabindex="-1">Review Case Study</button></div>
 <section id="livePanel" role="tabpanel" aria-labelledby="liveTab"></section><section id="casePanel" role="tabpanel" aria-labelledby="caseTab" hidden></section>`;
 mountLiveVerification(data,$('livePanel'));mountReviewCaseStudy($('casePanel'));
 function selectTab(key){const historical=key==='case-study';for(const [id,selected] of [['live',!historical],['case',historical]]){const button=$(id+'Tab');button.setAttribute('aria-selected',String(selected));button.tabIndex=selected?0:-1;button.classList.toggle('selected',selected);$(id+'Panel').hidden=!selected}}
 function activate(key){selectTab(key);history.replaceState(null,'','#'+key)}
 $('liveTab').onclick=()=>activate('live');$('caseTab').onclick=()=>activate('case-study');
 for(const [id,other] of [['liveTab','caseTab'],['caseTab','liveTab']])$(id).onkeydown=e=>{let target;if(e.key==='ArrowLeft'||e.key==='ArrowRight')target=other;else if(e.key==='Home')target='liveTab';else if(e.key==='End')target='caseTab';if(target){e.preventDefault();$(target).click();$(target).focus()}};
 const fromHash=()=>selectTab(location.hash==='#case-study'||(!location.hash&&location.pathname.endsWith('/reviewer-demo.html'))?'case-study':'live');
 fromHash();window.addEventListener('hashchange',fromHash);window.siteReady=true;
}
main().catch(error=>{$('app').textContent='Research Review could not load: '+error.message});
