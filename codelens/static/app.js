'use strict';
const $ = sel => document.querySelector(sel);
const main = $('#main'), modal = $('#modal');
const shapes = {
  plus:'M12 5v14M5 12h14', arrow:'M5 12h14m-6-6 6 6-6 6', left:'M19 12H5m6 6-6-6 6-6',
  review:'M7 4h10a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM9 9h6M9 13h6M9 17h3M9 3v2m6-2v2',
  history:'M3 11a9 9 0 1 1 2 7M3 4v7h7M12 7v5l3 2',
  insights:'M4 4v16h16M8 15v-4m5 4V6m5 9V9',
  settings:'M4 7h9m4 0h3M4 17h4m4 0h8M17 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM12 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  pull:'M6 8v8m12 0v-5a5 5 0 0 0-5-5h-1m3-3-3 3 3 3M8 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM8 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM20 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
  file:'M6 3h8l5 5v13H5V3h1m8 0v6h5M10 12l-2 2 2 2m4-4 2 2-2 2',
  close:'M6 6l12 12m0-12L6 18', check:'M4 12l5 5L20 6',
  copy:'M8 8h12v13H8zM4 16V4h12',
  chevron:'M9 5l7 7-7 7', spark:'M10 4c0 6-2 8-8 8 6 0 8 2 8 8 0-6 2-8 8-8-6 0-8-2-8-8Zm9-2v6m-3-3h6m-3 12v4m-2-2h4',
  bulb:'M9 18c0-3-4-4-4-9a7 7 0 1 1 14 0c0 5-4 6-4 9H9Zm1 3h4',
  trash:'M4 6h16M7 6l1 15h8l1-15M9 6V3h6v3',
  test:'M8 3h8m-6 0v7L4 20a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1l-6-10V3M7 15h10',
  monitor:'M3 4h18v13H3zM12 17v4m-4 0h8', menu:'M3 6h18M3 12h18M3 18h18',
  high:'M12 3 2 21h20L12 3Zm0 7v4m0 3v.3', medium:'M12 7v6m0 3v.15M12 2a10 10 0 1 1 0 20 10 10 0 1 1 0-20Z',
  low:'M12 17v-6m0-3v-.15M12 2a10 10 0 1 1 0 20 10 10 0 1 1 0-20Z'
};
const icon = (name,size=17) => '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+shapes[name]+'"/></svg>';
const esc = s => String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const cap = s => s.charAt(0).toUpperCase()+s.slice(1);
const count = (n,word) => n+' '+word+(n === 1 ? '' : 's');
const date = s => new Date(s).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
const severities = ['high','medium','low'];
let view='review', current=null, historyList=[], selected=0, filter='all', config={}, timer, busy=false;
const tabs = {review:'Review', history:'History', insights:'Insights', settings:'Setup'};
function notify(msg) {
  const toast=$('#toast'); toast.hidden=false; toast.textContent=msg;
  clearTimeout(timer);timer=setTimeout(()=>toast.hidden=true,3300);
}
async function api(path,method='GET',data) {
  const res=await fetch('/api/'+path,{method,headers:{'X-CodeLens':'local','Content-Type':'application/json'},body:data?JSON.stringify(data):undefined});
  const result=await res.json().catch(()=>({}));
  if(!res.ok) throw new Error(typeof result.detail==='string'?result.detail:'Request failed. Check the diff size or input format.');
  return result;
}
async function refresh(){ historyList=await api('reviews'); }
function setReview(data) {
  current=data; view='review'; filter='all';
  selected=data.findings.find(f=>f.status==='open')?.id??0;
  render();
}
function side() {
  $('#sidebar').innerHTML=`<div class="brand"><img src="/assets/mark.svg" alt="">CodeLens</div>
  <button class="new" data-do="new">${icon('plus',19)} New review</button>
  <nav>${['review','history','insights'].map(k=>`<button class="nav ${view===k?'active':''}" data-view="${k}">${icon(k,19)} ${tabs[k]}</button>`).join('')}</nav>
  <div class="recent"><div class="eyebrow">Recent reviews</div>${historyList.slice(0,5).map(h=>`<button class="recent-item" data-id="${h.id}">${icon('pull',16)}<span><b>${esc(h.repo.split('/').pop())}${h.number?' #'+esc(h.number):''}</b><small>${esc(h.title)}</small></span></button>`).join('')}</div>
  <div class="sideFoot"><button class="nav ${view==='settings'?'active':''}" data-view="settings">${icon('settings',19)} Setup</button>
  <div class="device"><i></i> Local workspace</div></div>`;
}
function render(){
  side();
  const review=view==='review'&&current;
  $('#top').innerHTML=`<button class="plain mobile" data-do="menu" aria-label="Toggle sidebar">${icon('menu',21)}</button>
  <div class="crumbs">${review?`${icon('pull',18)}<span>${esc(current.repo)}</span>${current.number?`<span class="slash">/</span><b>#${esc(current.number)}</b>`:''}${current.kind==='sample'?'<em>Sample PR</em>':''}`:`<b>${tabs[view]}</b>`}</div>
  ${review?`<a class="button" href="/api/reviews/${current.id}/report" download>${icon('download')} Export report</a>`:`<button class="button" data-do="new">${icon('plus')} New review</button>`}`;
  if(view==='review') showReview();
  if(view==='history') showHistory();
  if(view==='insights') showInsights();
  if(view==='settings') setup();
}
function filtered() {
  return current.findings.filter(f=>filter==='all'||f.severity===filter||f.status===filter||f.source===filter);
}
const badge = f=>`<span class="badge ${f.severity}"><i></i>${cap(f.severity)}</span>`;
function showReview(){
  if(!current){
    main.innerHTML='<h1>Review a change</h1><div class="panel empty">Import a pull request, paste a diff or try a sample.<br><button class="primary" data-do="new">New review</button></div>';return;
  }
  const d=current, fs=d.findings, done=fs.filter(x=>x.status!=='open').length;
  const rows=filtered();
  if(!rows.some(f=>f.id===selected))selected=rows[0]?.id;
  const f=fs[selected];
  main.innerHTML=`<div class="heading"><h1>${esc(d.title)}</h1></div>
    <div class="meta">${d.head?`<code>${esc(d.head)}</code>${icon('arrow',14)}<code>${esc(d.base)}</code><span class="dot">·</span>`:''}
    <span>${count(d.files.length,'file')} with additions</span><b class="positive">+${d.additions}</b><b class="negative">−${d.deletions}</b>
    <span class="dot">·</span><span class="engine">${icon(d.model?'spark':'review',15)}${d.model?'Checks + '+esc(d.model):'Built-in checks'}</span></div>
    ${d.notes.map(n=>`<p class="notice">${esc(n)}</p>`).join('')}
    <div class="summary panel">${severities.map(s=>`<button data-filter="${filter===s?'all':s}" class="stat ${filter===s?'chosen':''}"><span class="square ${s}">${icon(s,18)}</span><b>${fs.filter(f=>f.severity===s).length}</b> ${cap(s)}</button>`).join('')}
      <div class="progress"><div><b>Review progress</b><span>${done} / ${fs.length}</span></div><progress value="${done}" max="${fs.length||1}"></progress></div>
    </div>
    <div class="columns"><section class="panel list"><div class="bar"><h2>Findings <em>${rows.length}</em></h2>
    <select id="filter" aria-label="Filter findings">${['all',...severities,'open','reviewed','dismissed','AI','Checks'].map(s=>`<option value="${s}" ${filter===s?'selected':''}>${s==='all'?'All findings':cap(s)}</option>`).join('')}</select></div>
    <div class="rows">${rows.map(x=>`<button class="finding ${selected===x.id?'active':''}" data-fid="${x.id}" aria-pressed="${selected===x.id}">
      <span class="tags">${badge(x)} ${x.source==='AI'?'AI · ':''}${esc(x.category)}${x.status!=='open'?'<strong>'+cap(x.status)+'</strong>':''}</span>
      <b>${esc(x.title)}</b><small>${icon('file',14)} <span>${esc(x.path)}:${x.line}</span></small></button>`).join('')||'<div class="empty">No matching findings.</div>'}</div></section>
    <section class="panel detail" id="detail">${f?detail(f):`<div class="empty">${!fs.length?'No findings from this run. Review the changes manually before merging.':'Select another filter to see more findings.'}</div>`}</section></div>`;
  $('#filter').onchange=e=>{filter=e.target.value;showReview();};
}
function highlight(text) {
  const rx=/(#[^\n]*|\/\/[^\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b(?:if|def|return|yield|in|for|try|except|export|function|const|let|var|async|await|class|public|static|void|private|new|else|throw)\b|\b(?:None|True|False|true|false|null|\d+)\b|\b\w+(?=\())/g;
  return text.split(rx).map((part,i)=>{
    if(i%2===0)return esc(part);
    const color=/^['"]/.test(part)?'str':/^(#|\/\/)/.test(part)?'comment':/^(None|True|False|true|false|null|\d+)$/.test(part)?'num':/^(if|def|return|yield|in|for|try|except|export|function|const|let|var|async|await|class|public|static|void|private|new|else|throw)$/.test(part)?'key':'fn';
    return '<span class="'+color+'">'+esc(part)+'</span>';
  }).join('');
}
function detail(f) {
  return `<div class="detailHead"><div><h2>${esc(f.title)}</h2><div class="tags">${badge(f)} ${esc(f.category)} <span>·</span> ${f.source==='AI'?'AI suggestion':esc(f.rule)}</div></div>
    <button class="plain" data-do="copy" title="Copy finding" aria-label="Copy finding">${icon('copy',18)}</button></div>
    <div class="code"><div class="codeHead">${icon('file',15)}<span>${esc(f.path)}</span><b>Line ${f.line}</b></div>
      <div class="codeBody">${f.context.map(([n,k,t])=>`<div class="codeRow ${n===f.line?'focus':k==='-'?'removed':''}"><span class="line">${n??' '}</span><span class="mark">${k}</span><code>${highlight(t)}</code></div>`).join('')}</div></div>
    <div class="explain"><h3>Why it matters</h3><p>${esc(f.why)}</p>
    <h3 class="green">${icon('bulb',17)} Suggested fix</h3><p>${esc(f.fix)}</p>
    <details><summary>${icon('test',16)} ${f.source==='AI'?'Unit test draft':'Regression test idea'}${icon('chevron',13)}</summary><p>${esc(f.test)}</p></details></div>
    <div class="actions">${f.status==='open'?`<button class="button" data-status="dismissed">Dismiss</button><button class="primary" data-status="reviewed">${icon('check')} Mark reviewed</button>`:`<span>${cap(f.status)}</span><button class="button" data-status="open">Reopen finding</button>`}</div>`;
}
function showHistory(){
  main.innerHTML=`<h1>Review history</h1><p class="sub">Up to 50 recent reviews saved on this computer.</p>
  <div class="panel">${historyList.map(h=>`<div class="hist"><button data-id="${h.id}">${icon('pull',20)}<span><b>${esc(h.title)}</b><small>${esc(h.repo)} · ${date(h.created)} · ${count(h.findings.length,'finding')}${h.kind==='sample'?' · Sample':''}</small></span></button>
  <button class="plain" data-delete="${h.id}" aria-label="Delete review">${icon('trash')}</button></div>`).join('')||'<div class="empty">No saved reviews.</div>'}</div>`;
}
function showInsights(){
  const real=historyList.filter(h=>h.kind!=='sample');
  const findings=real.flatMap(h=>h.findings);
  const categories={};
  for(const f of findings) categories[f.category]=(categories[f.category]||0)+1;
  main.innerHTML=`<h1>Review insights</h1><p class="sub">Based on saved reviews. Samples are excluded.</p>
  <div class="panel stats">${[[real.length,'Reviews'],[findings.length,'Findings'],[findings.filter(f=>f.status==='open').length,'Open'],[findings.filter(f=>f.source==='AI').length,'AI findings']].map(([v,k])=>`<div><b>${v}</b>${k}</div>`).join('')}</div>
  <section class="panel pad"><h2>Findings by category</h2>${Object.entries(categories).sort((a,b)=>b[1]-a[1]).map(([k,n])=>`<p class="metric">${esc(k)}<progress value="${n}" max="${findings.length}"></progress>${n}</p>`).join('')||'<p>No findings yet. Review a GitHub pull request or a local diff to populate this chart.</p>'}</section>`;
}
function setup(){
  main.innerHTML=`<h1>Setup</h1><p class="sub">Your review tools run on this computer.</p>
  <section class="panel pad"><h2>Local AI with Ollama</h2><p>Install Ollama and run the following in a terminal. Then enable AI in New review. The model receives a bounded excerpt of your changes. Suggestions can be wrong.</p><pre>ollama pull ${esc(config.model)}</pre>
  <p>To use a different local model, set CODELENS_MODEL before starting CodeLens. Use installed local models only.</p></section>
  <section class="panel pad"><h2>GitHub access</h2><p>${config.token?'A token is configured.':'Public repositories only.'} CodeLens reads pull requests and never posts comments. For private repositories, set CODELENS_GITHUB_TOKEN in your terminal before launch. Grant read access to pull requests for only the repositories you need.</p></section>
  <section class="panel pad"><h2>Local storage</h2><p>Saved reviews include code excerpts and suggestions in a local SQLite database. Delete individual reviews from History. For a review without saved history, use the command line.</p>
  <pre>python -m codelens --sample</pre></section>`;
}
function openModal(){
  modal.innerHTML=`<div class="bar"><h2 id="modal-title">New review</h2><button class="plain" data-do="close" aria-label="Close">${icon('close',20)}</button></div>
    <form id="newform"><div class="tabs"><button type="button" data-kind="github" class="on">GitHub PR</button><button type="button" data-kind="diff">Paste diff</button><button type="button" data-kind="sample">Sample</button></div>
    <div id="github"><label for="url">Pull request URL</label><input type="url" id="url" placeholder="https://github.com/owner/repo/pull/42"><p class="help">Read-only import. No comments are posted.</p></div>
    <div id="diff" hidden><label for="title">Review title</label><input id="title" maxlength="100" placeholder="Local changes"><label for="patch">Unified diff</label><textarea id="patch" rows="7" placeholder="+++ b/main.py&#10;@@ -0,0 +1 @@&#10;+def collect(values=[]): pass"></textarea>
    <p class="help">Paste the output of git diff or load a .diff or .patch file.</p><input id="upload" aria-label="Choose a diff" type="file" accept=".patch,.diff,.txt"></div>
    <div id="sample" hidden><h3>Add bulk discounts at checkout</h3><p>Explore five findings in a sample Python and TypeScript pull request.</p></div>
    <label class="ai"><input type="checkbox" id="ai"><span>Include AI review<small>Requires Ollama with ${esc(config.model)} installed locally.</small></span></label>
    <p id="error" role="alert"></p><button class="primary full" id="submit">Run review ${icon('arrow')}</button></form>`;
  modal.showModal();
  $('#url').focus();
  $('#upload').onchange=async e=>{
    const file=e.target.files[0]; if(!file)return;
    if(file.size>240000){$('#error').textContent='Choose a diff smaller than 240 KB.';return;}
    $('#patch').value=await file.text();if(!$('#title').value)$('#title').value=file.name.slice(0,100);
  };
  $('#newform').onsubmit=async e=>{
    e.preventDefault();if(busy)return;
    const kind=$('.on').dataset.kind;
    const payload={kind,value:kind==='github'?$('#url').value.trim():kind==='diff'?$('#patch').value:'',title:$('#title').value,ai:$('#ai').checked};
    $('#error').textContent='';busy=true;
    $('#newform').querySelectorAll('input,button,textarea').forEach(x=>x.disabled=true);
    $('#submit').textContent=payload.ai?'Reviewing with Ollama…':'Reviewing changes…';
    try{const result=await api('reviews','POST',payload);await refresh();setReview(result);modal.close();window.scrollTo(0,0);}
    catch(err){$('#error').textContent=err.message;}
    finally{busy=false;$('#submit').innerHTML='Run review '+icon('arrow');$('#newform').querySelectorAll('input,button,textarea').forEach(x=>x.disabled=false);$('#url').disabled=kind!=='github';}
  };
}
modal.oncancel=e=>{if(busy)e.preventDefault();};
document.addEventListener('click',async e=>{
  const btn=e.target.closest('button');
  if(!btn || busy)return;
  const a=btn.dataset;
  if(a.do==='menu'){document.body.classList.toggle('navOpen');return;}
  document.body.classList.remove('navOpen');
  try{
    if(a.do==='new')openModal();
    if(a.do==='close')modal.close();
    if(a.kind){
      document.querySelectorAll('[data-kind]').forEach(b=>{b.classList.toggle('on',b===btn);$('#'+b.dataset.kind).hidden=b!==btn;});
      $('#url').disabled=a.kind!=='github';$('#error').textContent='';
    }
    if(a.view){view=a.view;render();window.scrollTo(0,0);}
    if(a.id){setReview(await api('reviews/'+a.id));window.scrollTo(0,0);}
    if(a.filter){filter=a.filter;showReview();}
    if(a.fid!==undefined){
      selected=Number(a.fid);
      const scroll=$('.rows').scrollTop;
      showReview();$('.rows').scrollTop=scroll;
      if(innerWidth<=970)$('#detail').scrollIntoView({behavior:'smooth'});
    }
    if(a.do==='copy'){
      const f=current.findings[selected];
      await navigator.clipboard.writeText([f.path+':'+f.line+' — '+f.title,f.why,'Suggested fix: '+f.fix,'Test: '+f.test].join('\n'));
      notify('Finding copied');
    }
    if(a.status){
      const d=await api('reviews/'+current.id+'/findings/'+selected,'PATCH',{status:a.status});
      current=d;await refresh();
      if(a.status!=='open')selected=filtered().find(f=>f.status==='open')?.id??selected;
      showReview();notify(a.status==='open'?'Finding reopened':'Finding '+a.status);
    }
    if(a.delete && confirm('Delete this review and its saved code excerpts?')){
      await api('reviews/'+a.delete,'DELETE');await refresh();
      if(current?.id===a.delete)current=historyList.length?await api('reviews/'+historyList[0].id):null;
      render();
    }
  }catch(err){notify(err.message);}
});
(async()=>{
  try{
    [config,historyList]=await Promise.all([api('config'),api('reviews')]);
    if(historyList.length)setReview(await api('reviews/'+historyList[0].id));
    else{const data=await api('reviews','POST',{kind:'sample'});await refresh();setReview(data);}
  }catch(err){main.textContent='Unable to open CodeLens. '+err.message;}
})();
