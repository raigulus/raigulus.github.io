(() => {
  const get = id => document.getElementById('rg-'+id);
  const filter=get('filter'), sheet=get('sheet'), result=get('result');
  const tags = {
    'Eagle Bearer + Exodus':['No Prototype'],
    'Bluescreen':['Solo'], 'Whiplash':['Solo'],
    'Negotiator’s Dilemma':['Group','No Prototype'],
    'Bluescreen support':['Group','No Prototype'],
    'Striker’s Battlegear':['Solo']
  };
  const make=(parent,tag,text)=>{
    const el=document.createElement(tag);
    el.textContent=text;
    parent.append(el);
    return el;
  };
  const entries = Array.from(document.querySelectorAll('.bm-preset'), card=>{
    const name=card.querySelector('strong').textContent;
    const modes=card.dataset.guide ? ['PvP'] : ['PvE',...(tags[name]||[])];
    const star=make(card,'button','☆');
    star.type='button';
    star.setAttribute('aria-label','Favorite '+name);
    const key='rg.fav.'+name;
    function paint(on) {
      star.textContent=on?'★':'☆';
      star.setAttribute('aria-pressed',String(on));
    }
    try { paint(localStorage.getItem(key)==='1'); } catch { paint(false); }
    star.onclick=()=>{
      const on=star.getAttribute('aria-pressed')!=='true';
      paint(on);
      refresh();
      try { localStorage.setItem(key,on?'1':'0'); }
      catch { result.textContent='Saved for this visit only'; }
    };
    return {card,modes,star,name,link:card.querySelector('a')};
  });
  function refresh(){
    for(const {card,modes,star} of entries)
      card.hidden=filter.value==='Favorites'?star.getAttribute('aria-pressed')!=='true':
        !!filter.value&&!modes.includes(filter.value);
    const count=entries.filter(e=>!e.card.hidden).length;
    result.textContent=count?count+' shown':'No matches. Use ☆ to save a favorite.';
  }
  filter.onchange=refresh;
  const presets=entries.filter(e=>e.link.hash.startsWith('#ey'));
  function codeFor(build){
    return btoa(JSON.stringify(build)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
  }
  function template(name,code,source){
    const link=new URL('/division-2/build-maker/',location.origin);
    link.hash=code;
    presets.push({name,link,source});
  }
  for(const gun of ['Eagle Bearer','Big Alejandro']){
    for(const set of ["Negotiator's Dilemma","Striker's Battlegear"]){
      template(set.split("'")[0]+' / '+gun,codeFor({
        m:set+' Mask',g:set+' Gloves',h:set+' Holster',k:set+' Kneepads',w1:gun
      }),'Museum template');
    }
  }
  function valid(code){
    if(!/^[A-Za-z0-9_-]{2,6000}$/.test(code))return false;
    try{
      const gear=JSON.parse(atob(code.replaceAll('-','+').replaceAll('_','/')));
      return gear && Object.keys(gear).length>0 && Object.entries(gear).every(([k,v])=>{
        if(k==='cf')return v && typeof v==='object' && Object.entries(v).every(([id,x])=>
          /^[a-z]+:[a-z0-9_]+$/.test(id) && typeof x==='string' && x.length<180);
        if(['pv','shd','w'].includes(k))return Number.isInteger(v)&&v>=0&&v<=1000000;
        return ['m','c','b','g','h','k','w1','w2','s1','s2','sp'].includes(k)
          && (v===null || typeof v==='string' && v.length<180);
      });
    }catch{return false;}
  }
  const initial=location.hash;
  const codes=initial.slice(9).split('.');
  const shared=initial.startsWith('#compare=') && codes.length===2 && codes.every(valid);
  const museum=presets.length-4;
  if(shared)codes.forEach((c,i)=>template('Shared build '+(i?'B':'A'),c,'Shared'));
  const sides=['Left','Right'].map((side,i)=>{
    const select=make(sheet,'select','');
    select.setAttribute('aria-label',side+' preset');
    for(const e of presets) make(select,'option',e.name);
    select.selectedIndex=presets.findIndex(e=>e.name.startsWith(i?'Striker':'Negotiator'));
    select.onchange=render;
    return select;
  });
  const baseCount=presets.length;
  const swap=make(sheet,'button','Swap sides');
  swap.type='button';
  swap.onclick=()=>{
    const left=sides[0].selectedIndex;
    sides[0].selectedIndex=sides[1].selectedIndex;
    sides[1].selectedIndex=left;
    render();
  };
  const diff=make(sheet,'button','Differences only');
  diff.type='button';
  diff.setAttribute('aria-pressed','false');
  diff.onclick=()=>{
    diff.setAttribute('aria-pressed',String(diff.getAttribute('aria-pressed')!=='true'));
    render();
  };
  function includeSaved(){
    presets.length=baseCount;
    const indexes=sides.map(s=>s.selectedIndex);
    sides.forEach(s=>{while(s.options.length>baseCount)s.remove(baseCount);});
    try{
      const {builds}=JSON.parse(localStorage.getItem('raigulus-build-library')||'{}');
      if(!Array.isArray(builds)) return;
      for(const b of builds.slice(0,24)){
        if(!b?.state || typeof b.name!=='string')continue;
        const name='Saved · '+b.name;
        const link=new URL(location.href);
        link.hash=btoa(JSON.stringify(b.state)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
        presets.push({name,link,saved:true});
        sides.forEach(s=>make(s,'option',name));
      }
      sides.forEach((s,i)=>{if(indexes[i]<presets.length)s.selectedIndex=indexes[i];});
    }catch{}
  }
  const share=make(sheet,'button','Copy comparison link');
  share.type='button';
  const fallback=make(sheet,'input','');
  fallback.hidden=true;
  fallback.readOnly=true;
  fallback.setAttribute('aria-label','Comparison link');
  share.onclick=async()=>{
    const pair=sides.map(s=>presets[s.selectedIndex].link.hash.slice(1));
    if(!pair.every(valid)){share.textContent='Check build format';return;}
    const link=location.origin+'/division-2/build-maker/#compare='+pair.join('.');
    try{await navigator.clipboard.writeText(link);share.textContent='Link copied';}
    catch{fallback.hidden=false;fallback.value=link;fallback.select();}
  };
  make(sheet,'small','Links include loadouts only. Ratings, checklist and saved names stay here.');
  const hint=make(sheet,'small','Check pieces you own. Open slots are excluded. Ratings and gear stay in this browser.');
  const table=make(sheet,'table','');
  const owned=new Set();
  const ratings=new Map();
  function stored(key) {
    try { return localStorage.getItem('rg.run.'+key); } catch { return null; }
  }
  function save(key,value) {
    try { localStorage.setItem('rg.run.'+key,value); }
    catch { hint.textContent='Storage unavailable. Changes last for this visit.'; }
  }
  function render(){
    share.textContent='Copy comparison link';
    fallback.hidden=true;
    const pair=sides.map(s=>presets[s.selectedIndex]);
    const gear=pair.map(e=>JSON.parse(atob(e.link.hash.slice(1).replace(/-/g,'+').replace(/_/g,'/'))));
    table.replaceChildren();
    function row(name,values){
      const tr=make(table,'tr','');
      make(tr,'th',name).scope='row';
      if(values[0]!==values[1])tr.className='field-change';
      for(const value of values) make(tr,'td',value);
      if(diff.getAttribute('aria-pressed')==='true' && values[0]===values[1] && name!=='Run')tr.hidden=true;
      return tr;
    }
    row('Run',pair.map(e=>e.saved?'My library':e.source||e.card.querySelector('small').textContent));
    row('Mode',gear.map(g=>g.pv?'PvP':'PvE'));
    row('SHD',gear.map(g=>String(g.shd||(g.w?1000:0))));
    row('Spec',gear.map(g=>g.sp||'None'));
    const fields={m:'Mask',c:'Chest',b:'Pack',g:'Gloves',h:'Holster',k:'Knees',w1:'Primary',w2:'Secondary',s1:'Skill 1',s2:'Skill 2'};
    const changed=Object.keys(fields).filter(k=>gear[0][k]!==gear[1][k] && (gear[0][k]||gear[1][k]));
    hint.textContent=changed.length+' different slots. Check items you own. Green marks the larger modeled bonus. Open rolls and combat stacks are excluded. These are not measured DPS values.';
    const data=gear.map(g=>window.rgLoadoutSummary?.(g));
    if(data.every(Boolean)){
      row('Talents',data.map(x=>x.talents.join(' / ')||'-'));
      const keys=new Set(data.flatMap(x=>x.stats.map(t=>t.stat)));
      for(const key of keys){
        const stats=data.map(x=>x.stats.find(t=>t.stat===key));
        const tr=row(stats.find(Boolean).label,stats.map(t=>t?.display||'-'));
        const [a,b]=stats.map(t=>t?.v||0);
        if(Math.abs(a-b)>0.001){
          const cell=tr.cells[a>b?1:2];
          cell.classList.add('rg-higher');
          cell.append(' ↑');
        }
      }
    }else row('Stats',['Loading data','Loading data']);
    const rating=make(table,'tr','');
    make(rating,'th','My rating');
    for(const e of pair) {
      const field=make(make(rating,'td',''),'select','');
      field.setAttribute('aria-label','Rate '+e.name);
      for(const score of ['–','1','2','3','4','5']) make(field,'option',score);
      field.value=ratings.get(e.name)||stored('rate.'+e.name)||'–';
      field.onchange=()=>{
        ratings.set(e.name,field.value);
        save('rate.'+e.name,field.value);
        for(const input of rating.querySelectorAll('select'))
          if(input.getAttribute('aria-label')===field.getAttribute('aria-label')) input.value=field.value;
      };
    }
    const checks=[];
    const totals=[];
    const update=()=>totals.forEach((cell,i)=>{
      cell.textContent=checks.filter(c=>c.i===i&&!c.box.checked).length+' to find';
    });
    for(const [key,label] of Object.entries(fields))
    {
      if(!gear[0][key]&&!gear[1][key])continue;
      const line=make(table,'tr','');
      line.hidden=diff.getAttribute('aria-pressed')==='true'&&!changed.includes(key);
      make(line,'th',label);
      gear.forEach((g,i)=>{
        const item=g[key], cell=make(line,'td',item?'':'Open');
        if(!item) return;
        const wrap=make(cell,'label','');
        const box=make(wrap,'input','');
        box.type='checkbox';
        box.checked=owned.has(item)||stored('own.'+item)==='1';
        wrap.append(' '+item);
        checks.push({item,i,box});
        box.onchange=()=>{
          if(box.checked) owned.add(item); else owned.delete(item);
          save('own.'+item,box.checked?'1':'0');
          for(const c of checks) if(c.item===item) c.box.checked=box.checked;
          update();
        };
      });
    }
    const missing=make(table,'tr','');
    make(make(missing,'th',''),'a','Loot').href='/division-2/loot/';
    for(const e of pair) totals.push(make(missing,'td',''));
    update();
    const tr=make(table,'tr','');
    make(tr,'th','Planner');
    for(const e of pair) {
      const a=make(make(tr,'td',''),'a','Open ↗');
      a.href=e.link.href;
      a.target='_blank';
      a.rel='noopener';
      a.setAttribute('aria-label','Open '+e.name);
    }
  }
  const toggle=get('compare');
  toggle.setAttribute('aria-expanded','false');
  toggle.onclick=()=>{
    sheet.hidden=!sheet.hidden;
    toggle.setAttribute('aria-expanded',String(!sheet.hidden));
    if(!sheet.hidden){includeSaved();render();}
  };
  filter.closest('.rg-tools').hidden=false;
  function restorePair(hash){
    if(!hash.startsWith('#compare='))return;
    let start;
    if(hash==='#compare=eb')start=museum;
    else if(hash==='#compare=ba')start=museum+2;
    else if(hash===initial && shared)start=baseCount-2;
    else {result.textContent='Invalid comparison link. Choose two builds.';return;}
    includeSaved();
    sides.forEach((s,i)=>s.selectedIndex=start+i);
    sheet.hidden=false;
    toggle.setAttribute('aria-expanded','true');
    render();
    sheet.scrollIntoView({block:'start'});
  }
  document.addEventListener('rg-data-ready',()=>{if(!sheet.hidden)render();});
  window.addEventListener('hashchange',()=>restorePair(location.hash));
  refresh();
  for(const a of document.querySelectorAll('a[href^="#compare="]')){
    a.addEventListener('click',()=>{if(location.hash===a.hash)restorePair(a.hash);});
  }
  restorePair(initial);
})();
