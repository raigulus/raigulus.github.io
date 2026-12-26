(() => {
  const get = id => document.getElementById('farm-' + id);
  if (!get('plan')) return;
  const key = 'raigulus.farm.v1';
  const items = new Map();
  const aliases = {AR:'Assault Rifle', MMR:'Marksman Rifle', Chest:'Body Armor', Kneepads:'Kneepad'};
  const node = (parent,tag,text) => {
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  };
  let storage = true, daily;
  const today = () => new Date(Date.now()-8*3600000).toISOString().slice(0,10);
  function route(source) {
    if (/iron horse/i.test(source)) return 'Operation Iron Horse';
    if (/dark hours/i.test(source)) return 'Operation Dark Hours';
    if (/paradise lost/i.test(source)) return 'Paradise Lost';
    if (/summit/i.test(source)) return 'The Summit';
    if (/manhunt|climax/i.test(source)) return 'Manhunts';
    const match = source.match(/targeted loot \(([^)]+)\)/i);
    if (match) return 'Targeted loot / '+(aliases[match[1]] || match[1]);
    if (/historical|season|event/i.test(source)) return 'Check current availability';
    return source;
  }
  document.querySelectorAll('article[data-route]').forEach(card => {
    const link=card.querySelector('h3 a');
    const button=node(card.querySelector('.card-body'),'button','Add to plan');
    button.type='button';
    button.className='farm-pick';
    const id=link.pathname;
    items.set(id,{name:link.textContent, source:card.dataset.route,button});
    button.onclick=()=>toggle(id);
  });
  let selected=new Set();
  try {
    const ids=JSON.parse(localStorage.getItem(key)||'[]');
    if(Array.isArray(ids)) selected=new Set(ids.filter(id=>items.has(id)));
  } catch {storage=false;}
  function toggle(id){
    if(!items.has(id)) return;
    if(!selected.delete(id)) selected.add(id);
    try {localStorage.setItem(key,JSON.stringify([...selected]));} catch {storage=false;}
    draw();
  }
  function draw(){
    const groups=new Map();
    const choice=get('choice'), prev=choice.value;
    choice.replaceChildren();
    for(const [id,item] of [...items].sort((a,b)=>a[1].name.localeCompare(b[1].name))){
      const on=selected.has(id);
      item.button.textContent=on?'Remove from plan':'Add to plan';
      item.button.setAttribute('aria-pressed',String(on));
      item.button.setAttribute('aria-label',item.button.textContent+' / '+item.name);
      if(!on){node(choice,'option',item.name).value=id;continue;}
      const group=route(item.source);
      if(!groups.has(group)) groups.set(group,[]);
      groups.get(group).push(id);
    }
    if(items.has(prev)&&!selected.has(prev)) choice.value=prev;
    get('add').disabled=!choice.options.length;
    const out=get('routes');
    out.replaceChildren();
    const current=daily?.status==='ok' && daily.date===today() && Array.isArray(daily.missions);
    const tasks=[...groups].map(([group,ids])=>{
      const target=group.startsWith('Targeted loot / ')?group.split(' / ')[1]:'';
      const matches=current&&target?daily.missions.filter(m=>m.loot===target):[];
      return {group,ids,target,matches};
    }).sort((a,b)=>Number(!!b.matches.length)-Number(!!a.matches.length)||b.ids.length-a.ids.length);
    get('status').textContent=selected.size+' selected / '+groups.size+' groups. '+(storage?'':'Storage unavailable. Changes last for this visit. ');
    for(const {group,ids,target,matches} of tasks){
      const box=node(out,'section','');
      node(box,'h3',group);
      if(target){
        node(box,'p',!current?'Daily rotation unconfirmed.':matches.length?daily.date+' / '+matches.map(m=>m.mission).join(', '):'No matching category in the current rotation.');
        node(box,'a','Check rotation history').href='/division-2/loot/?target='+encodeURIComponent(target)+'#rotation-history';
      }
      for(const id of ids){
        const item=items.get(id);
        const row=node(box,'div','');
        node(row,'a',item.name).href=id;
        const button=node(row,'button','Remove');
        button.type='button';
        button.setAttribute('aria-label','Remove '+item.name);
        button.onclick=()=>toggle(id);
        if(group!==item.source) node(row,'small',item.source);
      }
    }
  }
  get('add').onclick=()=>toggle(get('choice').value);
  get('controls').hidden=false;
  draw();
  async function refresh(){
    try {
      const response=await fetch('/assets/data/escalation-target-loot.json',{cache:'no-store'});
      daily=response.ok?await response.json():null;
    }catch{daily=null;}
    draw();
  }
  refresh();
  let last=today();
  setInterval(()=>{if(last!==today()){last=today();daily=null;draw();refresh();}},60000);
})();
