(()=>{
 const root=document.querySelector('#ex-compare'), norm=s=>s.toLowerCase().replace(/[^a-z0-9]/g,'');
 const aliases={thecatalyst:'catalyst',ninjabikemessengerbag:'ninjabikemessengerbackpack',birdiesquickfix:'birdiesquickfixpack',exodus:'exodusgloves',acostaskneepads:'acostakneepads',centurionsscabbard:'centurionscabbard',nimble:'nimbleholster'};
 const node=(p,t,v)=>{const e=document.createElement(t);e.textContent=v;p.append(e);return e};
 const get=async name=>{const r=await fetch('/assets/data/'+name+'.json',{cache:'no-cache'});if(!r.ok)throw Error(name);return r.json()};
 const slots={mask:'m',gloves:'g',chest:'c',backpack:'b',knees:'k',holster:'h'};
 const names={'assault-rifle':'Assault Rifle',lmg:'LMG',smg:'SMG',mmr:'Marksman Rifle',knees:'Kneepad',chest:'Body Armor'};
 async function init(){
  const [data,changes,live,videos,history]=await Promise.all(['build-maker','build-maker-changelog','escalation-target-loot','videos','rotation-history'].map((n,i)=>i?get(n).catch(()=>null):get(n)));
  const items=new Map();
  for(const group of ['weapons','gear'])for(const [slot,list] of Object.entries(data[group]))for(const w of list)
   if(w.is_exotic==='TRUE')items.set(norm(w.name),{slot,w});
  const choices=[];
  for(const a of document.querySelectorAll('article[data-route] h3 a')){
   const key=norm(a.textContent),item=items.get(aliases[key]||key);
   if(item)choices.push({...item,a,card:a.closest('article')});
  }
  choices.sort((x,y)=>x.a.textContent.localeCompare(y.a.textContent));
  const grid=node(root,'div','');grid.className='rg-cols';
  for(const [i,start] of ['Caduceus','Bluescreen'].entries()){
   const col=node(grid,'div',''),select=node(col,'select',''),out=node(col,'div','');
   select.setAttribute('aria-label','Exotic '+(i+1));
   for(const {a} of choices)node(select,'option',a.textContent).value=a.textContent;
   select.value=start;
   function draw(){
    const {slot,w,a,card}=choices[select.selectedIndex],category=names[slot]||slot[0].toUpperCase()+slot.slice(1);
    out.replaceChildren();
    const list=node(out,'dl','');
    const line=(key,value)=>{node(list,'dt',key);node(list,'dd',value)};
    line(category,card.querySelector('.card-body > p:not(.eyebrow)').textContent);
    if(w.base_damage)line('Base damage / RPM / magazine',[Math.round(+w.base_damage).toLocaleString('en'),w.base_rpm,w.base_mag_size].join(' / '));
    line('Acquisition',card.dataset.route);
    if(/targeted loot/i.test(card.dataset.route)){
     const today=new Date(Date.now()-28800000).toISOString().slice(0,10);
     line('Escalation category · '+today,live?.status==='ok'&&live.date===today?live.missions.filter(m=>m.loot===category).map(m=>m.mission).join(', ')||'No match today':'Unconfirmed');
     const dates=Object.entries(history?.loot||{}).filter(([d,pairs])=>d<today&&d>=new Date(Date.parse(today)-89*86400000).toISOString().slice(0,10)&&pairs.some(([,target])=>target===category)).map(([d])=>d).sort();
     if(dates.length)line('Previous rotation with '+category,dates.at(-1));
     node(out,'a','Find '+category+' missions').href='/division-2/loot/?target='+encodeURIComponent(category)+'#rotation-history';
    }
    const change=changes?.sections?.flatMap(s=>s.changed||[]).find(c=>c.name===w.name);
    if(change)line('Changed in '+changes.meta.cur_data.slice(0,10),change.fields.join(', ').replaceAll('_',' '));
    const link=(title,url)=>node(out,'a',title).href=url;
    link('Full guide',a.pathname);
    const code=btoa(JSON.stringify({[slots[slot]||'w1']:w.name})).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
    link('Start build with this item','/division-2/build-maker/#'+code);
    const vid=videos?.find(v=>v.game!=='gta'&&v.url.startsWith('https://raigulus.github.io/division-2/videos/')&&a.textContent.length>=5&&v.title.toLowerCase().includes(a.textContent.toLowerCase()));
    if(vid)link(vid.title,vid.url);
   }
   select.onchange=draw;draw();
  }
  node(root,'small','Build Maker snapshot · '+data.meta.generated.slice(0,10)+' · Base stats only. Separate normalized PvP values are unavailable. Check the guide for unlock restrictions.');
 }
 init().catch(()=>node(root,'p','Comparison unavailable. Use the individual guides below.'));
})();