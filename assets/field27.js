(()=>{
 const $=s=>document.querySelector(s);
 const date=()=>new Date(Date.now()-28800000).toISOString().slice(0,10);
 const get=async name=>{
  const res=await fetch('/assets/data/'+name+'.json',{cache:'no-cache'});
  if(!res.ok) throw Error('unavailable');
  return res.json();
 };
 const norm=x=>x.toLowerCase().replace(/[^a-z0-9]/g,'');
 const field=$('#field-now'),history=$('#field-history'),mode=$('#field-mode');
 function link(el,label,url){
   const a=document.createElement('a');a.href=url;a.textContent=label;el.append(a);
 }
 function card(title,lines,source){
   const c=document.createElement('canvas'),ctx=c.getContext('2d');
   c.width=1200;c.height=350+lines.length*76;
   const grad=ctx.createLinearGradient(0,0,1200,c.height);
   grad.addColorStop(0,'#1e303a');grad.addColorStop(.7,'#0d131c');grad.addColorStop(1,'#482419');
   ctx.fillStyle=grad;ctx.fillRect(0,0,c.width,c.height);
   function txt(str,x,y,size,color,max){ctx.fillStyle=color;ctx.font='bold '+size+'px Arial';ctx.fillText(str,x,y,max)}
   txt('R A I G U L U S    /    THE DIVISION 2',58,78,27,'#ff994f',1080);
   txt(title,58,162,56,'#fff',1080);
   lines.forEach(([a,b],i)=>{
     const y=245+76*i;
     ctx.fillStyle=i%2?'#ffffff08':'#ffffff10';ctx.fillRect(44,y-44,1112,65);
     txt(a,62,y,30,'#b5c6d7',500);txt(b,590,y,32,'#fff',545);
   });
   txt(source,58,c.height-56,26,'#ffad72',1080);
   const a=document.createElement('a');a.download='raigulus-'+date()+'.png';a.href=c.toDataURL();a.click();
 }
 if($('#field-week')){
   const runs=document.querySelectorAll('.field-panel');
   const current=runs[Math.floor((Date.now()-345600000)/604800000)%runs.length];
   link($('#field-week'),' '+current.querySelector('h2').textContent+' →',current.querySelector('a').href);
 }
 if(mode){
   function compact(on){
    document.body.classList.toggle('field-compact',on);
    mode.setAttribute('aria-pressed',String(on));mode.textContent=on?'Show presets':'Compact';
   }
   const library=()=>location.hash==='#run-library';
   compact(!library()&&matchMedia('(max-width:720px)').matches);
   mode.onclick=()=>compact(!document.body.classList.contains('field-compact'));
   addEventListener('hashchange',()=>{if(library()){compact(false);$('#run-library').scrollIntoView()}});
   const slots=$('.bm-slots'),find=document.createElement('div');
   find.className='field-find';slots.after(find);
   const load=()=>Array.from(slots.querySelectorAll('.bm-slot'),s=>[s.querySelector('.bm-slot-label')?.textContent||s.dataset.slot,s.querySelector('.bm-slot-name')?.textContent||'Empty']);
   $('#field-share').onclick=()=>card('My loadout',load(),'raigulus.github.io/division-2/build-maker/');
   let farm=[];
   async function syncFarm(){
     try{
       const live=await get('escalation-target-loot');
       farm=live.status==='ok'&&live.date===date()?live.missions:[];
     }catch{farm=[]}
     update();
   }
   syncFarm();setInterval(syncFarm,300000);
   function update(){
    const targets=new Set(Array.from(slots.querySelectorAll('.bm-slot:not(.rar-exotic) .bm-slot-sub'),e=>e.textContent.trim()).filter(x=>x&&x!=='N/A'&&!/exotic/i.test(x)));
    for(const slot of slots.querySelectorAll('.bm-slot')){
     slot.classList.toggle('field-set',/Negotiator|Striker|Tipping Scales|Apex Protocol/i.test(slot.querySelector('.bm-slot-name')?.textContent||''));
    }
    if(load().some(([,v])=>v.includes('Exodus')))targets.add('Gloves');
    find.replaceChildren();
    if(targets.size) find.append('Find gear categories (specific drops aren’t guaranteed) · ');
    for(const t of targets){
     const hits=farm.filter(m=>norm(m.loot)===norm(t));
     link(find,t+(hits.length?' · '+hits.map(m=>m.mission).join(', '):''),'/division-2/loot/?target='+encodeURIComponent(t)+'#rotation-history');
    }
    link(find,'Set a private loot alert →','/division-2/loot/#edi-alerts');
   }
   new MutationObserver(update).observe(slots,{childList:true,subtree:true});update();
 }
 if(field){
   const picks=$('#field-picks'),links=$('#field-links');
   const map={'World Boss':'/diablo-4/world-boss-timer/','PoE 2 status':'/path-of-exile-2/server-status/','Lost Sector':'/destiny-2/lost-sector-tracker/','Build Maker':'/division-2/build-maker/','Find a group':'/division-2/incursions-raids/'};
   let selected=new Set();
   try{selected=new Set(JSON.parse(localStorage.getItem('rg.shortcuts')||'[]'))}catch{}
   const paint=()=>{links.replaceChildren();for(const [name,url] of Object.entries(map))if(selected.has(name))link(links,name,url)};
   for(const name of Object.keys(map)){
    const b=document.createElement('button');b.type='button';b.textContent=name;
    b.setAttribute('aria-pressed',String(selected.has(name)));picks.append(b);
    b.onclick=()=>{selected.has(name)?selected.delete(name):selected.add(name);
      b.setAttribute('aria-pressed',String(selected.has(name)));paint();
      try{localStorage.setItem('rg.shortcuts',JSON.stringify([...selected]))}catch{$('#field-track small').textContent='For this visit only.'}};
   }
   paint();
 }
 if(!field&&!history)return;
 const reset=$('#field-clock');
 function clock(){
  const n=new Date(),left=86400-((n.getUTCHours()+16)%24*3600+n.getUTCMinutes()*60+n.getUTCSeconds());
  reset.textContent='Reset in '+Math.floor(left/3600)+'h '+Math.floor(left%3600/60)+'m';
 }
 if(reset){clock();setInterval(clock,30000)}
 async function refresh(){
   if(field){field.textContent='Today’s targets';field.href='/division-2/loot/'}
   if(history)history.querySelector('div')?.remove();
   const live=await get('escalation-target-loot');
   const valid=live.status==='ok'&&live.date===date()&&live.missions?.length;
   if(field&&valid){
    let fav=[];try{fav=JSON.parse(localStorage.getItem('rg-watch-v1')||'[]').filter(v=>typeof v==='string').map(norm)}catch{}
    try{
     const resolved=JSON.parse(localStorage.getItem('rg.watch.resolved'));
     if(JSON.stringify(resolved.original.map(norm))===JSON.stringify(fav))fav.push(...resolved.keys);
    }catch{}
    if(fav.includes('memento'))fav.push('backpack');
    const hits=live.missions.filter(m=>fav.includes(norm(m.loot))||fav.includes(norm(m.mission)));
    field.textContent=hits.length?'★ '+hits[0].loot+(hits.length>1?' +'+(hits.length-1):''):valid+' mission drops';
    if(hits.length)field.href='/division-2/loot/?target='+encodeURIComponent(hits[0].loot)+'#rotation-history';
   }
   if(!history)return;
   const {loot}=await get('rotation-history'),last=new Map(),panel=document.createElement('div');
   for(const d of Object.keys(loot).sort())if(d<date())for(const [,item] of loot[d])last.set(item,d);
   if(valid)for(const m of live.missions)last.set(m.loot,live.date);
   panel.textContent='Longest waits among recorded targets (up to 90 days). Missing days are unknown. No drop prediction.';
   const ol=document.createElement('ol');panel.append(ol);
   if(valid){
    const runs={'campwhiteoak':['13:50','a3GPprVwoqQ'],'dcdheadquarters':['Bluescreen','o6EkKZIKrTc']};
    for(const m of live.missions){
     const ref=runs[norm(m.mission)];
     if(ref)link(panel,m.mission+' · '+m.loot+' · Watch '+ref[0]+' ↗ ','https://youtu.be/'+ref[1]);
    }
   }
   for(const [item,d] of [...last].sort((a,b)=>a[1].localeCompare(b[1])).slice(0,5)){
    const li=document.createElement('li');link(li,item+' · last recorded '+d,'?target='+encodeURIComponent(item)+'#rotation-history');ol.append(li);
   }
   if(valid){
    const b=document.createElement('button');b.type='button';b.textContent='Download today’s loot card';
    b.onclick=()=>live.date===date()?card('Escalation · '+live.date,live.missions.map(m=>[m.mission,m.loot]),'Source: ProtoTrack.gg    /    raigulus.github.io/division-2/loot/'):location.reload();
    panel.append(b);
   }
   history.append(panel);
 }
 function run(){refresh().catch(()=>{if(history&&!history.querySelector('div')){const d=document.createElement('div');d.textContent='History temporarily unavailable.';history.append(d)}})}
 run();setInterval(run,300000);
})();
