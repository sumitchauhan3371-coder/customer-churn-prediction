'use strict';
const $ = id => document.getElementById(id);
const {model,metrics,rows} = JSON.parse($('dataset').textContent);
const ranked = Engine.order(rows), N = ranked.length;
const colors = {High:'#f47462', Medium:'#f5b447', Low:'#6252e8'};
const fmt = p => (p*100).toFixed(1)+'%';
const riskPct = p => p>0.9995?'>99.9%':p<0.0005?'<0.1%':fmt(p);
const plan = code => code===1?'Pay as you go':'Contract';
const labels = ['Failed calls','Complaint','Tenure (months)','Charge band','Call seconds','Calls','Text messages','Distinct numbers','Plan'];
const paths = {
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  people:'M15 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M16 4a4 4 0 0 1 0 7 M21 21v-2a4 4 0 0 0-3-3.9',
  person:'M19 21v-2a5 5 0 0 0-5-5h-4a5 5 0 0 0-5 5v2 M12 10a4 4 0 1 0 0-8 4 4 0 1 0 0 8',
  sliders:'M4 6h5m4 0h7M9 4v4h4V4zM4 17h10m4 0h2m-6-2v4h4v-4z',
  pulse:'M2 12h5l3-8 4 16 3-8h5',
  database:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 1 0 16 0V6M4 12a8 3 0 1 0 16 0',
  help:'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0 M9 9a3 3 0 1 1 4.6 2.5Q12 12.4 12 14 M12 17h.01',
  download:'M12 3v12m-5-5 5 5 5-5 M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  target:'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0 M17 12A5 5 0 1 1 7 12a5 5 0 1 1 10 0 M12 12h.01',
  growth:'M3 18l7-7 4 4 7-9m-6 0h6v6',
  exit:'M9 4H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h4 M10 12h11m-5-5 5 5-5 5',
  next:'m9 6 6 6-6 6', prev:'m15 6-6 6 6 6', close:'M6 6l12 12M6 18 18 6',
  search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0 M16 16l5 5',
  reset:'M3 4v6h6M3.5 10a9 9 0 1 1 1 7'
};
const icon = name => '<i aria-hidden="true"><svg viewBox="0 0 24 24"><path d="'+paths[name]+'"/></svg></i>';
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon));
let limit=100, current='', page=0, filtered=[], chosen='All', preset=null, toastTimer;
const cumulative=[0];
ranked.forEach(r=>cumulative.push(cumulative.at(-1)+r[3]));
const total = cumulative[N];
function toast(message){
  $('toast').textContent=message;
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>$('toast').textContent='',2700);
}
function saveCSV(name,headers,items){
  const blob = new Blob([[headers,...items].map(r=>r.join(',')).join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob); a.download=name; document.body.append(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),3000);
  toast('Exported '+items.length+(items.length===1?' row':' rows'));
}
function exportRows(list) {
  saveCSV('churn-'+(current==='overview'?'shortlist':'customers')+'.csv',
    ['customer_id',...model.fields,'probability','risk_band','churn'],
    list.map(([id,v,p,y])=>[id,...v,p.toFixed(8),Engine.band(p),y]));
}
function head(title,intro,button,fn,ico='download'){
  $('title').textContent=title; $('intro').textContent=intro;
  $('action').innerHTML=button?'<button id="top" class="primary">'+icon(ico)+button+'</button>':'';
  if(button) $('top').onclick=fn;
  document.title=title+' · Switchboard';
}
function card(label,value,caption,ico,tint=''){
  return '<section class="panel stat"><div class="metric-top">'+label+'<div class="tile '+tint+'">'+icon(ico)+'</div></div><strong>'+value+'</strong><small>'+caption+'</small></section>';
}
function showModal(title,body){
  $('detail').innerHTML='<div class="btw"><h2 id="modalTitle">'+title+'</h2><button id="close" class="quiet" aria-label="Close">'+icon('close')+'</button></div>'+body;
  $('close').onclick=()=>$('modal').close();
  $('modal').showModal();
}
$('help').onclick=()=>showModal('Using Switchboard',
  '<p><b>Overview.</b> Move the contact limit to see how many historical churners were in the most at-risk group. Export the top accounts as a CSV.</p>'+
  '<p><b>Customers.</b> Search the test set, filter by plan or risk and select a row for details. Churned and Stayed are known month 12 outcomes.</p>'+
  '<p><b>Risk simulator.</b> Change a customer profile to calculate a new three-month risk estimate or try a CSV. Inputs stay in this browser.</p>'+
  '<p><b>Model report.</b> Compare results against simpler methods. Estimated risk does not tell us whether an intervention would work.</p>'+
  '<p>Source · <a href="https://doi.org/10.24432/C5JW3Z" rel="noopener" target="_blank">Iranian Churn (2020)</a>, UCI, CC BY 4.0. Data was grouped, split and scored. IDs refer to source rows.</p>');

function ring(){
  let start=0, circles='', list='';
  for(const b of ['High','Medium','Low']){
    const count=ranked.filter(r=>Engine.band(r[2])===b).length;
    const share=count/N*100;
    circles+='<circle cx="100" cy="100" r="81" pathLength="100" stroke="'+colors[b]+'" stroke-dasharray="'+(share-.65)+' 100" stroke-dashoffset="'+(-start)+'"/>';
    start+=share;
    list+='<button class="riskrow" data-band="'+b+'"><span><b class="dot" style="background:'+colors[b]+'"></b>'+b+' risk</span><b>'+count+'</b><span class="muted">'+fmt(count/N)+'</span>'+icon('next')+'</button>';
  }
  return '<div class="heading"><h2>Risk breakdown</h2><p>Predicted risk across the test set</p></div>'+
    '<div class="ring"><svg aria-hidden="true" viewBox="0 0 200 200"><g transform="rotate(-90 100 100)" fill="none" stroke-width="24">'+circles+'</g></svg>'+
    '<div class="ringcenter"><strong>'+N+'</strong><small>Customers</small></div></div><div class="risklist">'+list+'</div>';
}
function plot(){
  const parent=$('plot');
  if(!parent) return;
  const w=parent.clientWidth,h=parent.clientHeight,l=41,r=w-14,t=13,b=h-26;
  const X=i=>l+(r-l)*i/N, Y=p=>b-p*(b-t);
  let svg='<defs><linearGradient id="area" x2="0" y2="1"><stop stop-color="#6b59ed" stop-opacity=".22"/><stop offset="1" stop-color="#6b59ed" stop-opacity=".018"/></linearGradient></defs>';
  for(const v of [0,.25,.5,.75,1]){
    svg+='<path d="M'+l+' '+Y(v)+'H'+r+'" stroke="#e2e5ef" stroke-dasharray="3 4"/><text x="'+(l-9)+'" y="'+(Y(v)+4)+'" text-anchor="end">'+v*100+'%</text>';
  }
  for(const n of (w<430?[0,200,400,N]:[0,100,200,300,400,500,N])) svg+='<text x="'+X(n)+'" y="'+(h-5)+'" text-anchor="middle">'+n+'</text>';
  let path='M'+l+' '+b;
  for(let i=1;i<=N;i++) if(cumulative[i]>cumulative[i-1]) path+='H'+X(i).toFixed(2)+'V'+Y(cumulative[i]/total).toFixed(2);
  path+='H'+r;
  const x=X(limit),p=cumulative[limit]/total,y=Y(p);
  svg+='<path fill="url(#area)" d="'+path+'V'+b+'H'+l+'Z"/><path d="M'+l+' '+b+'L'+r+' '+t+'" stroke="#a1abc0" stroke-dasharray="6 5" stroke-width="1.8"/>'+
    '<path fill="none" stroke="#6050e9" stroke-linejoin="round" stroke-width="2.7" d="'+path+'"/>'+
    '<path stroke="#8174f3" stroke-dasharray="4 4" d="M'+x+' '+y+'V'+b+'"/><circle cx="'+x+'" cy="'+y+'" r="6" fill="#5949ed" stroke="white" stroke-width="2.4"/>';
  const bx=Math.max(l+31,Math.min(r-32,x)),by=y<40?y+12:y-36;
  svg+='<rect x="'+(bx-31)+'" y="'+by+'" width="62" height="25" rx="6" fill="#5041db"/><text x="'+bx+'" y="'+(by+17)+'" text-anchor="middle" class="bubble">'+fmt(p)+'</text>';
  parent.innerHTML='<svg viewBox="0 0 '+w+' '+h+'" aria-label="Top '+limit+' customers include '+fmt(p)+' of all churners" role="img">'+svg+'</svg>';
  parent.onclick=e=>changeLimit(Math.max(1,Math.min(N,Math.round((e.clientX-parent.getBoundingClientRect().left-l)/(r-l)*N))));
}
window.addEventListener('resize',()=>{if(current==='overview') plot()});
function changeLimit(value){
  limit=value;
  const {found,precision,recall,lift}=Engine.summary(ranked,limit);
  $('cards').innerHTML=card('Test customers',N,'Held out from training','people')+
    card('Churn rate',fmt(total/N),total+' customers left','exit','coral')+
    card('Churners found',found+'<span> / '+total+'</span>','<b>'+fmt(recall)+'</b> of all churners','target','teal')+
    card('Lift vs. random',lift.toFixed(2)+'×','At '+limit+(limit===1?' contact':' contacts'),'growth','blue');
  $('capacity').value=limit;
  $('capacity').style.setProperty('--filled',100*(limit-1)/(N-1)+'%');
  $('limit').textContent=limit+' of '+N;
  $('note').textContent=limit===1 ? 'The highest-ranked customer '+(found?'churned.':'stayed.') : found+' of the top '+limit+' churned ('+fmt(precision)+'). Random selection would find about '+(limit*total/N).toFixed(1)+'.';
  $('shortlist').textContent='Top '+limit+' customers by predicted churn risk';
  plot(); page=0; updateList();
}
function overview(){
  head('Churn overview','Three-month churn predictions compared with actual outcomes.','Export shortlist',()=>exportRows(ranked.slice(0,limit)));
  $('content').innerHTML='<div class="stack"><div class="stats" id="cards"></div><div class="charts">'+
    '<section class="panel pad"><div class="btw charthead"><h2>Churn capture</h2><div class="legend"><span><i></i>Model</span><span><i class="dash"></i>Random</span></div></div>'+
    '<p>Share of churners found as the contact list grows</p><div id="plot" class="plot"></div>'+
    '<div class="cap"><div class="capline"><label for="capacity">Contact limit</label><output for="capacity" id="limit"></output></div>'+
    '<input id="capacity" type="range" min="1" max="'+N+'" value="'+limit+'"><small id="note" aria-live="polite"></small></div></section>'+
    '<section class="panel risk pad">'+ring()+'</section></div>'+tableLayout(true)+'</div>';
  $('capacity').oninput=e=>changeLimit(+e.target.value);
  document.querySelectorAll('[data-band]').forEach(b=>b.onclick=()=>{chosen=b.dataset.band; location.hash='customers'});
  changeLimit(limit);
}

function tableLayout(short){
  const controls=short?'<h2>Priority list</h2><p id="shortlist"></p>':'<h2 id="match"></h2>';
  const filters=short?'<a class="plain" href="#customers">All customers '+icon('next')+'</a>':
    '<div class="filters"><label class="find">'+icon('search')+'<input type="search" id="query" placeholder="Customer ID" aria-label="Customer ID"></label>'+
    '<select aria-label="Risk band" id="band"><option value="All">All risk bands</option><option>High</option><option>Medium</option><option>Low</option></select>'+
    '<select id="plan" aria-label="Plan"><option value="0">All plans</option><option value="1">Pay as you go</option><option value="2">Contract</option></select>'+
    '<button id="reset">'+icon('reset')+'Reset</button></div>';
  return '<section class="panel tablebox"><div class="toolbar"><div>'+controls+'</div>'+filters+'</div>'+
    '<div class="scroll"><table><thead><tr><th>Customer</th><th>Plan</th><th>Tenure</th><th>Complaint</th><th>Churn risk</th><th>Band</th><th>Outcome</th><th aria-label="Details"></th></tr></thead><tbody id="list"></tbody></table></div>'+
    '<div class="foot"><span id="count"></span><div class="inline"><button id="prev" aria-label="Previous page">'+icon('prev')+'</button><button id="next" aria-label="Next page">'+icon('next')+'</button></div></div></section>';
}
function updateList(){
  const short=current==='overview';
  if(short) filtered=ranked.slice(0,limit);
  else {
    const field=$('query').value.trim().toUpperCase(), chosenBand=$('band').value, code=+$('plan').value;
    filtered=ranked.filter(([id,v,p])=>id.includes(field) && (!code||code===v[8]) && (chosenBand==='All'||Engine.band(p)===chosenBand));
    $('match').textContent=filtered.length+' '+(filtered.length===1?'customer':'customers');
    $('top').disabled=!filtered.length;
  }
  const size=short?5:12, start=page*size,end=Math.min(start+size,filtered.length);
  $('list').innerHTML=filtered.slice(start,end).map(([id,v,p,y])=>{
    const b=Engine.band(p);
    return '<tr data-id="'+id+'"><td><button class="id">'+icon('person')+id+'</button></td><td>'+plan(v[8])+'</td><td>'+v[2]+' mo</td><td>'+(v[1]?'Yes':'No')+'</td>'+
      '<td><span class="riskvalue"><span class="track"><b style="width:'+100*p+'%;background:'+colors[b]+'"></b></span>'+riskPct(p)+'</span></td>'+
      '<td><span class="tag '+b+'">'+b+'</span></td><td>'+(y?'Churned':'Stayed')+'</td><td class="last">'+icon('next')+'</td></tr>';
  }).join('')||'<tr><td colspan="8" class="empty">No matching customers. Clear a filter or try another ID.</td></tr>';
  $('count').textContent=filtered.length?(start+1)+'–'+end+' of '+filtered.length:'0 results';
  $('prev').disabled=page===0; $('next').disabled=end>=filtered.length;
  $('prev').onclick=()=>{page--;updateList()};
  $('next').onclick=()=>{page++;updateList()};
  for(const tr of $('list').querySelectorAll('[data-id]')) tr.onclick=()=>profile(ranked.find(r=>r[0]===tr.dataset.id));
}
function customers(){
  head('Customers','Review the held-out customers in descending order of predicted risk. Select a row for details.','Export results',()=>exportRows(filtered));
  $('content').innerHTML=tableLayout(false);
  $('band').value=chosen; chosen='All';
  for (const k of ['band','plan','query']) $(k).oninput=()=>{page=0;updateList()};
  $('reset').onclick=()=>{page=0; $('band').value='All';$('plan').value='0';$('query').value='';updateList()};
  updateList();
}
function profile([id,v,p,y]){
  showModal('Customer '+id,'<p>Predicted churn risk <b>'+riskPct(p)+'</b> · '+(y?'Churned':'Stayed')+' at month 12</p>'+
    '<dl>'+labels.map((label,i)=>'<dt>'+label+'</dt><dd>'+(i===8?plan(v[i]):i===1?(v[i]?'Yes':'No'):v[i].toLocaleString('en-US'))+'</dd>').join('')+'</dl>'+
    '<button id="try" class="primary">'+icon('sliders')+'Try in simulator</button>');
  $('try').onclick=()=>{$('modal').close();preset=id;location.hash='simulator'};
}
function simulator(){
  head('Risk simulator','Change a profile to score it instantly. All calculations run in this browser.','Reset profile',()=>setSample(ranked[99][0]),'reset');
  const samples=[ranked[99],ranked[0],ranked[600]];
  if(preset && !samples.some(r=>r[0]===preset)) samples.unshift(ranked.find(r=>r[0]===preset));
  const fields=labels.map((label,i)=>{
    const [lo,hi]=model.bounds[i];
    let control='<input type="number" id="x'+i+'" min="'+lo+'" max="'+hi+'" step="1" required>';
    if(i===1)control='<select id="x1"><option value="0">No</option><option value="1">Yes</option></select>';
    if(i===8)control='<select id="x8"><option value="1">Pay as you go</option><option value="2">Contract</option></select>';
    return '<label>'+label+control+'</label>';
  }).join('');
  $('content').innerHTML='<div class="stack"><div class="twocol"><section class="panel pad"><div class="btw"><h2>Customer profile</h2>'+
    '<select id="sample" aria-label="Sample profile">'+samples.map(r=>'<option value="'+r[0]+'">Sample '+r[0]+'</option>').join('')+'<option value="" disabled>Custom profile</option></select></div>'+
    '<p>Use totals from the first nine months.</p><div class="formgrid" id="fields">'+fields+'</div>'+
    '<p class="push">Charge band is an ordered code from 0 to 10. It has no currency unit.</p></section>'+
    '<section class="panel pad"><h2>Estimated churn risk</h2><p>Chance of churn by month 12</p><div id="result" aria-live="polite"></div></section></div>'+
    '<section class="panel pad"><h2>Score a CSV</h2><p>Try the example as is, or replace the rows with up to 10,000 numeric profiles. Keep the nine columns in order. Leave out names and contact information.</p>'+
    '<div class="inline spaced"><button id="example">'+icon('download')+'Example CSV</button><input id="file" aria-label="Choose a CSV" type="file" accept=".csv,text/csv"><button id="batch" class="primary" disabled>Download scores</button></div>'+
    '<p id="status" class="push" role="status"></p></section></div>';
  $('sample').onchange=e=>setSample(e.target.value);
  $('fields').oninput=()=>{$('sample').value='';updateScore()};
  setSample(preset||ranked[99][0]); preset=null;
  $('example').onclick=()=>saveCSV('example.csv',model.fields,[ranked[0][1],ranked[99][1],ranked[600][1]]);
  let batch=[],version=0;
  $('file').onchange=async e=>{
    const file=e.target.files[0],v=++version;
    $('batch').disabled=true; batch=[]; $('status').textContent='';
    if(!file)return;
    try{
      if(file.size>2000000)throw Error('The CSV must be smaller than 2 MB.');
      const text=await file.text();
      if(v!==version||current!=='simulator')return;
      batch=Engine.batch(model,text);
      $('status').textContent=batch.length+' profiles scored. '+batch.filter(r=>r[2]==='High').length+' in the high-risk band.';
      $('batch').disabled=false;
    }catch(err){if(v===version&&current==='simulator')$('status').textContent=err.message}
  };
  $('batch').onclick=()=>saveCSV('scores.csv',['source_line','probability','risk_band'],batch.map(([n,p,b])=>[n,p.toFixed(8),b]));
}
function setSample(id){
  const row=ranked.find(r=>r[0]===id);
  $('sample').value=id;
  row[1].forEach((v,i)=>$('x'+i).value=v);
  updateScore();
}
function updateScore(){
  const v=labels.map((_,i)=>$('x'+i).value===''?NaN:+$('x'+i).value);
  const invalid=v.findIndex((x,i)=>!Number.isInteger(x)||x<model.bounds[i][0]||x>model.bounds[i][1]);
  if(invalid>=0){
    $('result').innerHTML='<p class="callout alert">'+labels[invalid]+' must be a whole number in the range '+model.bounds[invalid].join('–')+'.</p>';
    return;
  }
  const p=Engine.predict(model,v), b=Engine.band(p);
  // Change one field at a time. These are model sensitivities, not causal effects.
  const changes=[[1,1-v[1]],[5,v[5]<40?80:10],[6,v[6]<30?60:5],[3,v[3]===0?2:0],[0,v[0]<5?10:1],[4,v[4]<1000?4000:500]];
  const diffs=changes.map(([i,x])=>{
    const other=[...v]; other[i]=x;
    return {i,x,d:100*(Engine.predict(model,other)-p)};
  }).sort((a,b)=>Math.abs(b.d)-Math.abs(a.d)).slice(0,3);
  $('result').innerHTML='<div class="btw spaced"><strong class="score">'+riskPct(p)+'</strong><span class="tag '+b+'">'+b+' risk</span></div>'+
    '<div class="track" style="width:100%;height:10px"><b style="width:'+100*p+'%;background:'+colors[b]+'"></b></div>'+
    '<div class="line"></div><h3>What changes the score?</h3><p>Largest shifts across six example changes, in percentage points. Each row changes one input.</p>'+
    '<dl>'+diffs.map(({i,x,d})=>'<dt>'+labels[i]+' set to '+(i===1?(x?'Yes':'No'):x)+'</dt><dd>'+(d>0?'+':'')+d.toFixed(1)+' pp</dd>').join('')+'</dl>'+
    '<div class="callout">These comparisons describe model behaviour. They cannot tell you whether changing a service would prevent churn.</div>'+
    (v[7]>v[5]?'<p class="push">Check the call counts. Distinct numbers exceed total calls, which also occurs in the source data.</p>':'');
}

function report(){
  head('Model report','A three-month prediction window, evaluated on profiles excluded from training.','Export test data',()=>exportRows(ranked));
  const M=metrics.test_metrics['Calibrated trees'];
  const comparison=d=>Object.entries(d).map(([name,s])=>'<tr><td>'+name+'</td><td>'+s.roc_auc.toFixed(3)+'</td><td>'+s.average_precision.toFixed(3)+'</td><td>'+s.brier.toFixed(3)+'</td></tr>').join('');
  const columns='<thead><tr><th>Model</th><th>ROC AUC ↑</th><th>Average precision ↑</th><th>Brier loss ↓</th></tr></thead>';
  const calibration=['High','Medium','Low'].map((b,i)=>{
    const group=ranked.filter(r=>Engine.band(r[2])===b);
    return '<tr><td><span class="tag '+b+'">'+b+'</span></td><td>'+['50% or more','20% to below 50%','Below 20%'][i]+'</td><td>'+group.length+'</td><td>'+fmt(group.reduce((s,r)=>s+r[2],0)/group.length)+'</td><td>'+fmt(group.reduce((s,r)=>s+r[3],0)/group.length)+'</td></tr>';
  }).join('');
  $('content').innerHTML='<div class="stack"><div class="stats">'+card('Training rows',metrics.train.toLocaleString('en-US'),metrics.train_positives+' churned','people')+
    card('Test rows',N,metrics.test_profiles+' distinct profiles','database','blue')+
    card('ROC AUC',M.roc_auc.toFixed(3),'Ranking quality','growth','teal')+card('Avg. precision',M.average_precision.toFixed(3),'Precision across recall','target','coral')+'</div>'+
    '<section class="panel tablebox"><div class="toolbar"><div><h2>Test performance</h2><p>All three methods use the same '+N+' held-out records.</p></div></div>'+
    '<div class="scroll"><table>'+columns+'<tbody>'+comparison(metrics.test_metrics)+'</tbody></table></div><div class="legendbox">95% bootstrap interval for the calibrated model’s ROC AUC · '+metrics.auc_interval.map(x=>x.toFixed(3)).join(' to ')+' across 500 resamples of test profiles.</div></section>'+
    '<section class="panel tablebox"><div class="toolbar"><div><h2>Risk calibration</h2><p>Compare mean predicted risk with the fraction that actually churned.</p></div></div><div class="scroll"><table><thead><tr><th>Band</th><th>Score range</th><th>Customers</th><th>Predicted</th><th>Observed</th></tr></thead><tbody>'+calibration+'</tbody></table></div></section>'+
    '<section class="panel pad"><h2>How the model works</h2><p>The model uses nine telecom measures from months 1–9 to predict the recorded churn status at month 12. A gradient boosting classifier combines 150 shallow trees. A sigmoid fitted to out-of-fold training scores converts the output to estimated risk.</p>'+
    '<details><summary>What do the metrics mean?</summary><p>ROC AUC measures how often a churner ranks above a non-churner, allowing half credit for ties. Average precision summarises how precisely the model finds churners as the list grows. Both are better when higher. Brier loss measures mean squared error on probabilities. Lower is better.</p></details>'+
    '<details><summary>Training and validation</summary><p>Identical nine-field profiles stay together in the outer split and in five training folds. This reduces leakage from repeated records. Here are the validation scores before calibration.</p><div class="scroll spaced"><table>'+columns+'<tbody>'+comparison(metrics.validation)+'</tbody></table></div></details>'+
    '<details><summary>Limits of this study</summary><p>This is one historical sample with no calendar timestamps or stable customer IDs. It tests new profiles within the same study. A later cohort is needed to measure future performance. Age, age group, the status flag and customer value are excluded. Seven outlying charge codes and 120 conflicting call counts are retained as recorded.</p>'+
    '<p>Risk bands are descriptive cutoffs. The contact list ranks scores and breaks ties by row ID. Contacting these accounts has no measured impact here. Test retention treatments separately using a randomised comparison.</p></details></section></div>';
}
function render(){
  const routes={overview,customers,simulator,model:report};
  const dest=location.hash.slice(1);
  current=Object.hasOwn(routes,dest)?dest:'overview';
  if($('modal').open)$('modal').close();
  for(const el of document.querySelectorAll('[data-page]')){
    if(el.dataset.page===current)el.setAttribute('aria-current','page');
    else el.removeAttribute('aria-current');
  }
  page=0;routes[current]();window.scrollTo(0,0);
}
window.addEventListener('hashchange',render);
render();
