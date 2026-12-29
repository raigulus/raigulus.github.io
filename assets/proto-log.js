(() => {
  const $ = id => document.getElementById(id);
  const key = 'rg-proto-v1';
  const fields = {mission:'Mission',tier:'Tier',players:'Players',mods:'Modifiers',patch:'Season / patch'};
  const reports = Array.from($('runs').rows, row => {
    const [name,tier,players,time,proto,exotic] = Array.from(row.cells,c=>c.textContent);
    return {name,mission:name.split(' #')[0],tier,players,time,proto,exotic,mods:'Unknown',patch:'Unknown',row};
  });
  let own = [], personal = false;
  try {
    const saved = JSON.parse(localStorage.getItem(key)||'[]');
    if (Array.isArray(saved)) own = saved.filter(r=>r && typeof r.mission==='string' && Number.isFinite(+r.proto));
  } catch {}
  function save(next) {
    try { localStorage.setItem(key,JSON.stringify(next)); own=next; return true; }
    catch { $('status').textContent=' Storage unavailable. Changes were not saved.'; return false; }
  }
  function add(parent,tag,value='') {
    const el=document.createElement(tag);
    el.textContent=value;
    parent.append(el);
    return el;
  }
  function seconds(r) {
    const [m,s]=String(r.time).split(':');
    return +m*60 + +s || 0;
  }
  function summary(list) {
    const total=list.reduce((a,r)=>a+parseInt(r.proto,10),0);
    const plus=list.some(r=>String(r.proto).includes('+'))?'+':'';
    const timed=list.filter(seconds);
    const duration=timed.reduce((a,r)=>a+seconds(r),0);
    const items=timed.reduce((a,r)=>a+parseInt(r.proto,10),0);
    const rate=duration?items*3600/duration:null;
    return {total:total+plus,avg:list.length?(total/list.length).toFixed(1)+plus:'-',rate,
      hourly:duration?rate.toFixed(1)+plus:'-',n:timed.length};
  }
  function render() {
    const selected=Array.from(new FormData($('filters')));
    const list=(personal?own:reports).filter(r=>selected.every(([k,v])=>!v||v===r[k]));
    const s=summary(list);
    $('stats').replaceChildren();
    for(const [label,value] of [['Runs',list.length],['Prototype',s.total],['Per run',s.avg],['Per hour ('+s.n+' timed)',s.hourly]]) {
      const card=add($('stats'),'div');
      add(card,'span',label); add(card,'strong',value);
    }
    const chart=$('chart');
    chart.replaceChildren();
    const groups=Array.from(new Set(list.map(r=>r.mission)),mission=>({mission,...summary(list.filter(r=>r.mission===mission))}));
    const ranked=groups.filter(g=>g.n>=10).sort((a,b)=>b.rate-a.rate);
    add(chart,'b',ranked.length>=2?'Highest observed hourly yield: '+ranked[0].mission:'Hourly ranking needs 10 timed runs each for at least two missions.');
    for(const g of groups) {
      const row=add(chart,'div');
      add(row,'span',g.mission+' ('+g.n+' timed)');
      const meter=add(row,'progress');
      meter.max=Math.max(1,...groups.map(g=>g.rate)); meter.value=g.rate||0;
      meter.setAttribute('aria-label',g.mission+' drops per hour');
      add(row,'b',g.rate===null?'No time':g.hourly+'/h');
    }
    $('runs').replaceChildren();
    $('empty').hidden=!!list.length;
    for (const r of list) {
      if(!personal){$('runs').append(r.row);continue;}
      const tr=add($('runs'),'tr');
      for(const v of [r.mission+' '+r.date,r.tier,r.players,r.time,r.proto,r.exotic]) add(tr,'td',v||'Unknown');
      const td=add(tr,'td');
      const copy=add(td,'button','Copy report');
      copy.onclick=async()=>{
        try {await navigator.clipboard.writeText(JSON.stringify(r));copy.textContent='Copied';}
        catch {add(td,'textarea',JSON.stringify(r)).select();}
      };
      add(td,'button','Delete').onclick=()=>{if(confirm('Delete this run from this device?')&&save(own.filter(x=>x!==r))) switchTo(true);};
    }
  }
  function switchTo(value) {
    personal=value;
    $('publicRuns').setAttribute('aria-pressed',String(!value));
    $('mine').setAttribute('aria-pressed',String(value));
    $('sourceName').textContent=value?'My runs':'Field reports';
    $('filters').replaceChildren();
    for(const [k,label] of Object.entries(fields)){
      const select=add(add($('filters'),'label',label),'select');
      select.name=k;
      select.add(new Option('All',''));
      for(const v of new Set((value?own:reports).map(r=>r[k]))) select.add(new Option(v,v));
    }
    render();
  }
  $('filters').onchange=render;
  $('mine').onclick=()=>switchTo(true);
  $('publicRuns').onclick=()=>switchTo(false);
  $('record').onsubmit=e=>{
    e.preventDefault();
    const r=Object.fromEntries(new FormData(e.target));
    r.patch=r.patch.trim()||'Unknown';
    if(r.time&&!seconds(r)){ $('status').textContent=' Enter a duration above zero.';return; }
    if(own.some(x=>x.date===r.date&&x.mission===r.mission)){ $('status').textContent=' Already logged for this minute.';return; }
    if(save([r,...own])) {switchTo(true);e.target.reset();$('status').textContent=' Saved in My runs.';}
  };
  switchTo(false);
})();
