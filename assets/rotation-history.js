(() => {
  const root = document.getElementById('rotation-history');
  if (!root) return;
  const refreshDay = () => {
    if (day(Date.now()) !== day(now) || day(Date.now()-8*hour) !== day(now-8*hour)) {
      if (!document.hidden && !root.contains(document.activeElement)) {
        const note = root.querySelector('[data-refresh]');
        if (!note) {
          const a = node('a','A new UTC day or rotation has started. Refresh history.',root);
          a.dataset.refresh = '1';
          a.href = location.href.split('#')[0] + '#rotation-history';
          a.addEventListener('click', ev => {ev.preventDefault();location.reload();});
        }
      }
    }
  };
  const output = root.querySelector('[data-results]');
  const node = (tag, text, parent = output) => {
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  };
  const day = ms => new Date(ms).toISOString().slice(0, 10);
  const hour = 3600000;
  const now = Date.now();
  setInterval(refreshDay,60000);
  const cutoff = day(now - 29 * 24 * hour);
  function statusChart(checks) {
    const rows = Object.entries(checks).filter(([t]) => t >= cutoff).sort();
    if (!rows.length) throw Error();
    output.replaceChildren();
    const days = Array.from({length: 30}, (_, i) => day(now - (29-i)*24*hour));
    const titles = {o:'Operational', m:'Maintenance', x:'Outage', p:'Problems', '?':'No data'};
    const panel = node('div','');
    panel.className = 'rh-trend';
    const choose = (name, options) => {
      const label = node('label',name+' ',panel);
      const select = node('select','',label);
      options.forEach(v => node('option',v,select));
      return select;
    };
    const device = choose('Platform',['PC','PlayStation','Xbox']);
    const range = choose('History',['7 days','14 days','30 days']);
    const bars = node('div','',panel);
    bars.className = 'rh-bars';
    const caption = node('p','',panel);
    const detail = node('p','',panel);
    detail.setAttribute('aria-live','polite');
    function draw(){
      bars.replaceChildren();
      let normal = 0, known = 0;
      const windowDays = days.slice(-parseInt(range.value,10));
      for(const date of windowDays){
        const samples = rows.filter(([t,c])=>t.startsWith(date) && 'ompx'.includes(c[device.selectedIndex]));
        const count = key => samples.filter(([,c])=>c[device.selectedIndex]===key).length;
        const label = date+' UTC · '+(samples.length ?
          Object.entries(titles).filter(([key])=>count(key)).map(([key,title])=>title+' '+count(key)).join(' · ') : 'No verified checks');
        const bar = node('button','',bars);
        bar.type='button';
        bar.setAttribute('aria-label',label);
        bar.title=label;
        for(const code of ['x','p','m','o']){
          if(!count(code)) continue;
          const part=node('span','',bar);
          part.dataset.state=code;
          part.style.flexGrow=count(code);
        }
        bar.onclick=()=>{
          for(const other of bars.children) other.setAttribute('aria-pressed',String(other===bar));
          detail.textContent=label;
        };
        normal+=count('o');
        known+=samples.length;
      }
      caption.textContent=windowDays[0]+' → '+windowDays.at(-1)+' · '+normal+'/'+known+' operational checks'+
        (known?' ('+(normal/known*100).toFixed(1)+'%)':'')+'.';
      bars.lastElementChild.click();
    }
    device.onchange=range.onchange=draw;
    draw();
    node('p', 'Last archived check: ' + rows.at(-1)[0] + ' UTC');
    ['PC','PlayStation','Xbox'].forEach((name, i) => {
      const grid = node('div', '', output);
      grid.className = 'rh-grid';
      node('strong', name, grid);
      for (const d of days) {
        const flags = rows.filter(([t]) => t.startsWith(d)).map(([,v]) => v[i]);
        const flag = ['x','p','m','o'].find(c => flags.includes(c)) || '?';
        const tile = node('span', flag === 'o' ? '·' : flag.toUpperCase(), grid);
        tile.dataset.state = flag;
        tile.title = d + ' · ' + titles[flag] + ' · ' + flags.length + ' checks';
        tile.setAttribute('aria-label', tile.title);
      }
    });
    node('p', cutoff + ' → ' + day(now) + ' UTC · Each day shows the most severe observation.');
    node('small','· Normal   M Maintenance   P Problems   X Outage   ? No data');
    for (const [i,name] of ['PC','PlayStation','Xbox'].entries()) {
      let outages=0, last=0, samples=0;
      for (const [stamp,codes] of rows) {
        const ms=Date.parse(stamp.replace(' ','T')+'Z');
        if (/^[ompx]$/.test(codes[i])) samples++;
        if (codes[i]==='x' && (!last || ms-last>1.5*hour)) outages++;
        last=codes[i]==='x' ? ms : 0;
      }
      node('p',name+' · '+(samples ? outages+' observed outage periods across '+samples+' checks' : 'No verified checks'));
    }
    const periods = [];
    for (const [stamp, codes] of rows) {
      const ms = Date.parse(stamp.replace(' ','T')+'Z');
      const prev = periods.at(-1);
      if (prev && prev.codes === codes && ms-prev.end <= 1.5*hour) prev.end = ms;
      else periods.push({codes,start:ms,end:ms});
    }
    const events = periods.reverse().filter(e => /[mpx]/.test(e.codes));
    if (!events.length) node('p','No incidents observed in the available checks.');
    const fmt = ms => new Date(ms).toISOString().slice(0,16).replace('T',' ');
    for (const {codes,start,end} of events) {
      const labels = [...codes].map((c,i) => ['PC','PS','Xbox'][i]+' '+titles[c]);
      const label = new Set(codes).size === 1 ? titles[codes[0]]+' · All platforms' : labels.join(' / ');
      node('p', label + ' — ' + fmt(start) + (end === start ? ' UTC · one check' :
        ' to ' + fmt(end) + ' UTC · ' + Math.round((end-start)/60000) + ' min between observations'));
    }
  }
  function finder(loot, live) {
    let today = day(Date.now() - 8*hour);
    let current = live && live.status === 'ok' && live.date === today;
    const input = root.querySelector('input');
    if (current) loot[today] = live.missions.map(m => [m.mission,m.loot]);
    const rows = Object.entries(loot).filter(([d]) => d >= day(Date.parse(today)-89*24*hour) && d <= today)
      .sort().reverse().flatMap(([d,pairs]) => pairs.map(([mission,item]) => ({d,mission,item})));
    const itemTypes = {
      "Acosta's Go-Bag": "Backpack",
      "Acosta Kneepads": "Kneepad",
      "Backfire": "SMG",
      "Beacon": "Body Armor",
      "Big Alejandro": "LMG",
      "Bloody Knuckles": "Gloves",
      "BTSU Datagloves": "Gloves",
      "Bullet King": "LMG",
      "Busy Little Bee": "Pistol",
      "Caduceus": "Assault Rifle",
      "Capacitor": "Assault Rifle",
      "Centurion Scabbard": "Holster",
      "Chameleon": "Assault Rifle",
      "Doctor Home": "Rifle",
      "Dread Edict": "Marksman Rifle",
      "Exodus Gloves": "Gloves",
      "Harrier Pride": "Backpack",
      "Imperial Dynasty": "Holster",
      "Iron Lung": "LMG",
      "Lady Death": "SMG",
      "Mantis": "Marksman Rifle",
      "Memento": "Backpack",
      "Mosquito": "Pistol",
      "Nimble Holster": "Holster",
      "NinjaBike Messenger Backpack": "Backpack",
      "NinjaBike Messenger Kneepads": "Kneepad",
      "Nurse's Kneepads": "Kneepad",
      "Overdogs": "Gloves",
      "Overlord": "Shotgun",
      "Oxpecker": "SMG",
      "Pakhan": "LMG",
      "Pestilence": "LMG",
      "Rugged Gauntlets": "Gloves",
      "Sacrum Imperium": "Marksman Rifle",
      "Sawyer's Kneepads": "Kneepad",
      "Scorpio": "Shotgun",
      "Shocker Punch": "Holster",
      "Shroud": "Marksman Rifle",
      "St. Elmo's Engine": "Assault Rifle",
      "Strega": "Assault Rifle",
      "Sweet Dreams": "Shotgun",
      "Tardigrade Armor System": "Body Armor",
      "Vile": "Mask",
      "Waveform": "Holster"
};
    const targets = [...new Set(rows.map(r=>r.item))].sort();
    [...targets,...Object.keys(itemTypes)].sort().forEach(t => node('option',t,root.querySelector('datalist')).value=t);
    const norm = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]/g,'');
    const period=root.querySelector('#rg-window'),stars=root.querySelector('#rg-stars'),add=root.querySelector('#rg-add');
    const watchKey='rg-watch-v1';
    let savedItems=[],sample=[];
    try {
      const raw=JSON.parse(localStorage.getItem(watchKey));
      if(Array.isArray(raw))savedItems=raw.filter(v=>typeof v==='string'&&norm(v));
    } catch {}
    function save(items){
      try {localStorage.setItem(watchKey,JSON.stringify(items));savedItems=items;search()}
      catch {stars.textContent='Storage unavailable in this browser.'}
    }
    function resolve(value,explain){
      const key = norm(value);
      const named = Object.keys(itemTypes).find(n=>norm(n) === key);
      if (named && explain) node("p", named+" · Match by category: "+itemTypes[named]+". Individual drops are random.");
      const query = named ? norm(itemTypes[named]) : ({ar:'assaultrifle',mmr:'marksmanrifle',kneepads:'kneepad',chest:'bodyarmor'})[key] || key;
      const exact = targets.some(t => norm(t) === query);
      return {query,exact};
    }
    function find(value,explain){
      const {query,exact}=resolve(value,explain);
      return sample.filter(r => exact ? norm(r.item) === query :
        norm(r.mission).includes(query) || norm(r.item).includes(query));
    }
    const field=root.querySelector('#edi-list'),copy=root.querySelector('#edi-copy'),status=root.querySelector('#edi-state');
    const picks=root.querySelector('#edi-picks'),preview=root.querySelector('#edi-preview');
    const enable=root.querySelector('#edi-save'),manual=root.querySelector('#edi-manual'),feedback=root.querySelector('#edi-copy-status');
    let previousList;
    function discordList(){
      if(!field)return;
      const signature=JSON.stringify([today,savedItems,rows.length]);
      if(previousList===signature)return;
      previousList=signature;
      if(manual)manual.hidden=true;
      if(feedback)feedback.textContent='';
      picks.replaceChildren();
      preview.replaceChildren();
      {
        for(const target of ['Memento','Assault Rifle','DCD Headquarters']){
          if(savedItems.some(v=>norm(v)===norm(target)))continue;
          const quick=node('button','+ '+target,picks);
          quick.type='button';
          quick.onclick=()=>save([...savedItems,target]);
        }
      }
      const names=new Set(rows.flatMap(r=>[r.item,r.mission]));
      const result=new Set(),unknown=[];
      for(const v of savedItems){
        const {query}=resolve(v,false);
        const exact=[...names].find(n=>norm(n)===query);
        const partial=[...names].filter(n=>norm(n).includes(query));
        const resolved=exact||(partial.length===1?partial[0]:null);
        if(resolved)result.add(resolved);
        else unknown.push(v);
        const row=node('div',resolved?(resolved===v?v:v+' → '+resolved):v+' · Choose a more specific target above',preview);
        const remove=node('button','×',row);
        remove.setAttribute('aria-label','Remove '+v+' from watchlist');
        remove.onclick=()=>save(savedItems.filter(item=>item!==v));
      }
      field.value=[...result].join(' | ');
      copy.disabled=!!unknown.length||!result.size||result.size>25;
      if(enable)enable.disabled=copy.disabled||field.value.length>1000;
      copy.textContent=result.size?'Copy '+result.size+' target'+(result.size===1?'':'s'):'Copy targets';
      status.textContent=unknown.length?'Resolve unmatched entries before copying.':result.size>25?'Choose at most 25 targets.':!result.size?'Pick a suggestion or add a favorite above.':'Named gear alerts match the category, not a guaranteed drop.';
    }
    if(copy)copy.onclick=async()=>{
      const value=field.value;
      try {
        await navigator.clipboard.writeText(value);
        if(field.value!==value)return;
        copy.textContent='Copied ✓';
        feedback.textContent='One more step. Submit /loot-alert in Discord to activate this list.';
      } catch {
        manual.value=value;manual.hidden=false;manual.focus();manual.select();
        feedback.textContent='Copy the selected text manually, then continue in Discord.';
      }
    };
    period.onchange=search;
    add.onclick=()=>save([...savedItems,input.value.trim().slice(0,80)]);
    function search() {
      output.replaceChildren();
      try { localStorage.setItem('rg.watch.resolved',JSON.stringify({original:savedItems,keys:savedItems.map(v=>resolve(v,false).query)})); } catch {}
      const start=day(Date.parse(today)-(+period.value-1)*24*hour);
      sample=rows.filter(r=>r.d>=start&&(r.d<today||current));
      const days=a=>new Set(a.map(r=>r.d)).size;
      const count=a=>days(a)+' of '+days(sample)+' recorded days';
      const key=norm(input.value.trim().slice(0,80));
      add.disabled=!key||savedItems.some(v=>norm(v)===key);
      stars.replaceChildren();
      discordList();
      for(const item of savedItems){
        const found=find(item,false),last=found[0];
        const row=node('div','',stars);
        node('button',item,row).onclick=()=>{input.value=item;search()};
        node('span',count(found)+' · '+(!last?'No match':last.d===today?'Today: '+found.filter(r=>r.d===today).map(r=>r.mission).join(', '):'Last seen '+last.d),row);
        node('button','Remove '+item,row).onclick=()=>save(savedItems.filter(v=>v!==item));
      }
      const matches=find(input.value,true);
      if(key)node('p',count(matches));
      const active = matches.filter(r => current && r.d === today);
      const older = matches.filter(r => r.d < today);
      node('strong', !current ? 'Today’s rotation is unconfirmed.' : active.length ?
        'Today · '+today : 'No match in today’s Escalation missions.');
      for (const r of active) node('p',r.item+' — '+r.mission);
      if (older.length) {
        const detail = node('details','');
        node('summary','Last seen before today: '+older[0].d+' · '+older[0].item+' — '+older[0].mission,detail);
        for (const r of older) node('p',r.d+' · '+r.item+' — '+r.mission,detail);
      } else node('p','No earlier match in the recorded rotations.');
    }
    input.value = (new URLSearchParams(location.search).get('target') || '').slice(0,80);
    const saved = root.querySelector('.farm-save');
    if (saved) {
      const key = 'rg-farm-target';
      const message = saved.querySelector('span');
      const clear = saved.querySelector('#clear-target');
      const show = value => {
        message.textContent = value ? 'Saved on this device: ' + value : '';
        clear.hidden = !value;
      };
      try {
        const previous = (localStorage.getItem(key) || '').slice(0,80);
        if (!location.search.includes('target=') && previous) input.value = previous;
        show(previous);
        saved.hidden = false;
        saved.querySelector('#save-target').onclick = () => {
          const value = input.value.trim().slice(0,80);
          if (!norm(value)) { input.focus(); return; }
          try { localStorage.setItem(key, value); show(value); }
          catch { message.textContent = 'Storage unavailable in this browser.'; }
        };
        clear.onclick = () => {
          try { localStorage.removeItem(key); show(''); input.value = ''; search(); }
          catch { message.textContent = 'Could not remove the saved target.'; }
        };
      } catch { saved.hidden = true; }
    }
    input.disabled = false;
    input.addEventListener('input',search);
    document.addEventListener('rg-loot', ({detail}) => {
      const next = day(Date.now() - 8*hour);
      if (today !== next || JSON.stringify(live) !== JSON.stringify(detail)) {
        live = detail;
        today = next;
        current = live.status === 'ok' && live.date === today;
        if (current) {
          for (let i=rows.length-1;i>=0;i--) if (rows[i].d === today) rows.splice(i,1);
          rows.unshift(...live.missions.map(m=>({d:today,item:m.loot,mission:m.mission})));
        }
        search();
      }
    });
    search();
  }
  const get = async name => {
    const r = await fetch('/assets/data/'+name+'.json',{cache:'no-store'});
    if (!r.ok) throw Error();
    return r.json();
  };
  const isLoot = !!root.querySelector('input');
  Promise.all([get('rotation-history'),isLoot ? get('escalation-target-loot').catch(()=>null) : null])
    .then(([history,live])=>isLoot ? finder(history.loot,live) : statusChart(history.checks))
    .catch(()=>{ output.textContent='History unavailable. See the main tracker for the latest check.'; });
})();
