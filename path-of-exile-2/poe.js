(() => {
const el=id=>document.getElementById(id);
function add(p,tag,text='',cls=''){
 const n=document.createElement(tag);n.textContent=text;n.className=cls;p.append(n);return n;
}
function link(p,text,url){add(p,'a',text+' ↗').href=url}
const local=t=>new Date(t).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});
function load(name,id,render){
 if(!el(id))return;
 fetch('/path-of-exile-2/'+name+'.json',{cache:'no-cache'}).then(r=>r.json()).then(render).catch(()=>el(id).textContent='Data unavailable. Please check the source.');
}
function left(ms){
 const m=Math.ceil(ms/60000);
 return Math.floor(m/1440)+'d '+Math.floor(m/60)%24+'h '+m%60+'m';
}
const ids=['spot','status','league','drops','maintenance'].filter(el);
if(ids.length)load('calendar',ids[0],d=>{
 function draw(){
 const now=Date.now();
 for(const id of ids){
  const root=el(id);root.replaceChildren();
  if(id==='status'||id==='spot'){
   const p=add(root,'article');
   add(p,'small','SERVICE BULLETIN · REVIEWED '+d.reviewed);
   const planned=d.events.some(([k,,a,b])=>k==='maintenance'&&Date.parse(a)<=now&&Date.parse(b)>now);
   add(p,'strong',planned?'Scheduled maintenance window':now-Date.parse(d.reviewed)>86400000?'Current status unconfirmed':d.status);
   add(p,'p','Editorial notices only. Individual gateways and login queues are not monitored.');
   link(p,'Official GGG updates',d.statusUrl);continue;
  }
  const items=d.events.filter(e=>e[0]===id);
  if(!items.some(e=>Date.parse(e[3]||e[2])>now))add(root,'p',id==='league'?'Next league start not yet listed.':'No upcoming window in this calendar.');
  const grid=add(root,'div','','grid');
  for(const [,name,a,b,body,url] of items){
   const p=add(grid,'article');
   add(p,'small',now<Date.parse(a)?'Starts in '+left(Date.parse(a)-now):!b?'Launched':Date.parse(b)<=now?'Ended':'Ends in '+left(Date.parse(b)-now),'eyebrow');
   add(p,'strong',name);add(p,'p',body);add(p,'small',local(a)+(b?' – '+local(b):'')+' · local time');
   link(p,'Grinding Gear Games',url);
  }
 }
 }
 draw();setInterval(draw,60000);
});
load('feed','stamp',({economy:e})=>{
 const q=e.quotes,fmt=n=>n.toLocaleString('en-US',{maximumSignificantDigits:5});
 el('stamp').textContent=e.league+' · '+local(e.checked)+(Date.now()-Date.parse(e.checked)>10800000?' · Delayed snapshot, check the source':' · Snapshot');
 const a=el('from'),b=el('to'),amt=el('amt');
 for(const s of [a,b])for(const k of Object.keys(q).sort())s.add(new Option(k,k));
 a.value=e.unit;b.value=q['Exalted Orb']?'Exalted Orb':Object.keys(q)[1];
 function update(){
  const v=amt.valueAsNumber*q[a.value]/q[b.value];
  el('total').textContent=v>=0&&Number.isFinite(v)?'≈ '+fmt(v)+' × '+b.value:'Enter a valid amount.';
 }
 for(const s of [a,b,amt])s.oninput=update;
 el('swap').onclick=()=>{[a.value,b.value]=[b.value,a.value];update()};update();
 for(const k of ['Exalted Orb','Chaos Orb','Orb of Alchemy','Regal Orb','Orb of Annulment','Vaal Orb']){
  if(!q[k]||k===e.unit)continue;
  const row=add(el('rates'),'div','','row');add(row,'span','1 '+e.unit);add(row,'b','≈ '+fmt(1/q[k])+' '+k);
 }
});
const notice=document.querySelector('[data-notices]');
if(notice)load('notices','notice-links',rows=>{
 const picked=rows.filter(x=>x.kind===notice.dataset.notices);
 if(!picked.length)return;
 add(notice,'h2','Community posts');
 add(notice,'small','GGG community via Google Alerts · Discovery dates only. Check the linked post for timing.');
 for(const x of picked){
  const line=add(notice,'div','','row');
  add(line,'span',new Date(x.stamp*1000).toLocaleDateString());
  link(line,x.title,'https://pathofexile2.com/community/post/'+x.post);
 }
});
load('publisher','publisher',items=>{
 for(const item of items){
  const row=add(el('publisher'),'div','','row');
  add(row,'span',new Date(item.date*1000).toLocaleDateString());
  add(row,'strong',item.title);
 }
});
// Keep the server-rendered archive available if the feed is offline.
if(el('replays')) fetch('/path-of-exile-2/journey.json',{cache:'no-cache'})
 .then(res=>res.json()).then(rows=>{
  const latest=el('latest-run');
  const archive=el('replays');
  if(!Array.isArray(rows)||rows.length<=archive.children.length)return;
  if(!rows.every((r,i)=>r.day===i+1&&/^[A-Za-z0-9_-]{11}$/.test(r.video)&&
    typeof r.class==='string'&&Number.isInteger(r.level)&&Number.isInteger(r.deaths)))return;
  const extra=document.createDocumentFragment();
  for(const r of rows.slice(archive.children.length).reverse()){
   const row=add(extra,'div','','row'), info=add(row,'div');
   add(info,'b','Day '+r.day+' · '+r.class);
   add(info,'small','Level '+r.level+' · '+r.deaths+(r.deaths===1?' death':' deaths'));
   link(row,'Watch Day '+r.day,'https://youtu.be/'+r.video);
  }
  const r=rows.at(-1);
  latest.href='https://youtu.be/'+r.video;
  latest.replaceChildren();
  add(latest,'small','Day '+r.day+' · Latest replay');
  add(latest,'h3',r.class+' · Level '+r.level);
  add(latest,'span','Watch the full session ↗');
  archive.prepend(extra);
 }).catch(()=>{ /* Static replay links remain usable. */ });
load('journey','runs',rows=>{
 const last=rows.at(-1),t=rows.reduce((n,r)=>n+r.deaths,0);
 add(el('runs'),'h2',last.class+' · Level '+last.level+' · '+t+' recorded deaths');
 for(const r of rows.reverse()){
  const p=add(el('runs'),'article');
  add(p,'strong','Day '+r.day+' · '+r.class+' · Level '+r.level);
  add(p,'p',r.deaths+' deaths'+(r.bosses.length?' · Confirmed in log: '+r.bosses.join(', '):''));
  if(r.video)link(p,'Watch replay','https://youtu.be/'+r.video);
 }
});

load('videos','clips',clips=>{
 if(clips.length)el('clips').replaceChildren();
 const replay = ['x6wWvmPn3cY','25l6FHvsY1c','wvpiQFNggFA'];
 const day = {xWjFK1Dha2g:1,uYsj048DkE4:1,vTe3Yfm_B14:1,ygK_pXo4GqM:1,'0agUQewTOAk':1,M2QtpFoKevo:1,R8Z9o8NsYOY:1,OZxLcRoX6nA:1,FcIncMpbmkc:1,rjDafALsUYQ:1,O1YzVbeMg4M:2,'4TEs3KrERSE':3,Hf6eg30lA0g:3};
 for(const r of clips.filter(r=>!r.title.includes('LIVE |')).slice(0,10)){
  const row=add(el('clips'),'div','','row');
  link(row,r.title,'https://youtu.be/'+r.id);const note=add(row,'small',r.published+' · ');
  const d=day[r.id];
  link(note,d?'Day '+d+' full run':'Browse replays',d?'https://youtu.be/'+replay[d-1]:'/path-of-exile-2/journey/');
 }
});
if(el('find')){
 const buttons=document.querySelectorAll('.poe .filters button');
 let act='All';
 function filter(){let count=0;for(const row of el('fights').children){
  row.hidden=!(act==='All'||row.textContent.includes(act))||!row.textContent.toLowerCase().includes(el('find').value.trim().toLowerCase());
  if(!row.hidden)count++;
 }el('count').textContent=count+' encounters'}
 buttons.forEach(b=>b.onclick=()=>{act=b.textContent;buttons.forEach(x=>x.setAttribute('aria-pressed',String(x===b)));filter()});
 el('find').oninput=filter;filter();
}
if(el('builder')){
 const key='raigulus.poe2.builds.v1',form=el('builder'),list=el('buildlist');
 form.elements.Level.type='number';form.elements.Level.min=1;form.elements.Level.max=100;
 let rows=[];try{rows=JSON.parse(localStorage.getItem(key)||'[]')}catch{}
 function save(){try{localStorage.setItem(key,JSON.stringify(rows));render()}catch{add(list,'p','Storage unavailable. Copy your notes before leaving.')}}
 function render(){
  list.replaceChildren();const grid=add(list,'div','','grid');
  rows.forEach((r,i)=>{
   const p=add(grid,'article'),entries=Object.entries(r);
   add(p,'h3',r.Build);
   for(const [k,v] of entries.slice(1))add(p,'p',k+' · '+v);
   add(p,'button','Copy').onclick=async e=>{const b=e.currentTarget;const text=entries.map(x=>x.join(' · ')).join('\n');try{await navigator.clipboard.writeText(text);b.textContent='Copied'}catch{add(p,'pre',text)}};
   add(p,'button','Use as base').onclick=()=>{entries.forEach(([k,v])=>form.elements.namedItem(k).value=v);form.elements.Build.focus()};
   add(p,'button','Remove').onclick=()=>{if(confirm('Remove this saved snapshot?')){rows.splice(i,1);save()}};
  });
 }
 form.onsubmit=e=>{e.preventDefault();rows.unshift(Object.fromEntries(new FormData(form)));save()};render();
}
})();
