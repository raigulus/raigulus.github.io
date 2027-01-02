(() => {
  const root=document.getElementById('inventory');
  if (!root || !window.rgInventory) return;
  root.innerHTML=`
    <div class="m-tabs"><button data-mode="Inventory">Inventory</button><button data-mode="Calculator">Compare</button><button data-mode="Showcase">Showcase</button><button data-mode="Profile">Profile</button></div>
    <div class="m-bar"><strong id="m-count"></strong><select id="m-presets" aria-label="Load a preset"><option value="">Load a preset</option></select><a href="#bm-loadout-heading">Edit rolls & mods</a></div>
    <section data-page="Inventory"><div class="m-bar"><button id="m-compare">Pin & compare</button><label><input id="m-expand" type="checkbox"> Show all details</label></div>
      <div id="m-grid"></div><div id="m-bonus"></div>
      <p>Rolls show planner maximums. Select an item to replace it, or expand its details to edit rolls.</p></section>
    <section data-page="Calculator" hidden>
      <div class="m-bar"><button id="m-pin">Pin current stats</button><button id="m-clear">Clear comparison</button><a href="#calculator">Weapon DPS & armor calculator</a></div>
      <p>Pin A, then choose another preset above for B or change gear in Inventory. Differences use the planner’s bonuses, not combat damage. The baseline lasts until reload.</p>
      <div id="m-pair"></div><label><input type="checkbox" id="m-diff"> Differences only</label>
      <h3>Equipment</h3><div id="m-slots"></div>
      <h3>Stat changes</h3><p>pp = percentage points. Both equipped weapons count toward planner totals.</p><div id="m-stats"></div>
    </section>
    <section data-page="Profile" hidden>
      <h3>My loadouts</h3>
      <p>Your library stays in this browser. Save a build, pin it as A, then open another as B.</p>
      <div class="m-bar"><input id="m-local" maxlength="60" aria-label="Local build name" placeholder="Name this build"><button id="m-store">Save locally</button></div>
      <div id="m-saved"></div><p role="status" id="m-feedback"></p>
      <h3>Public player profile</h3>
      <p>Add a player alias when submitting to Community. Once approved, those builds appear together under your alias. Your private library stays here.</p>
      <div class="m-bar"><button id="m-profile-submit">Submit a build</button><a href="/division-2/community-builds/">Browse player builds</a></div>
    </section>
    <section data-page="Showcase" hidden>
      <label>Build title <input maxlength="55" id="m-title" placeholder="My loadout"></label>
      <canvas width="1920" height="1080" aria-label="Build card preview"></canvas>
      <div class="m-bar"><button id="m-save">Download PNG</button><button id="m-copy">Copy image</button><button id="m-link">Copy build link</button><a href="https://discord.com/channels/1170714894509805680/1539617856101023795" target="_blank" rel="noopener">Open #d2-builds ↗</a><button id="m-submit">Submit to Community</button></div>
      <p>Illustrations and symbols represent item types when photos are unavailable. Paste your image and link in Discord, or submit the build for review. The title appears on the image only.</p>
      <div role="status" id="m-status"></div>
    </section>`;
  const $=q=>root.querySelector(q);
  const canvas=$('canvas'), ctx=canvas.getContext('2d');
  const colors={empty:'#95a1ae',standard:'#ffc068',set:'#5ce0bc',exotic:'#ff795a'};
  let mode='Inventory', build, baseline, revision=0, ready;
  function node(parent,tag,text){
    const el=document.createElement(tag);
    if(text!=null) el.textContent=text;
    parent.append(el);
    return el;
  }
  const order=[6,7,0,2,1,3,4,5,8,9];
  const sections={0:'Weapons',2:'Gear',8:'Skills'};
  const kit=['mask','chest','backpack','gloves','holster','knees'];
  function tiles(){
    return order.map(n=>{
      const s=build.slots[n];
      const sprite=s.symbol?kit.indexOf(s.key):-1;
      const art=sprite<0?s.art:'/assets/img/loadout/kit.png';
      const badge=kit.includes(s.key)&&s.kind!=='exotic'&&s.sub?s.sub.split(/[^A-Za-z0-9]+/).filter(w=>w.length>1).map(w=>w[0]).join('').slice(0,3).toUpperCase():'';
      const rolls=s.details.filter(t=>t.value!=='Not set' && /^(core|minor|mod )/.test(t.label));
      return {...s,art,sprite,badge,rolls};
    });
  }
  function inventory(){
    const grid=$('#m-grid');
    const opened=new Set([...grid.querySelectorAll('details[open]')].map(d=>d.dataset.slot));
    grid.replaceChildren();
    const bonuses=$('#m-bonus');
    bonuses.replaceChildren();
    node(bonuses,'strong',build.context);
    for(const bonus of build.bonuses) node(bonuses,'div',bonus);
    for(const [i,s] of tiles().entries()){
      if(sections[i])node(grid,'h3',sections[i]);
      const card=node(grid,'article');
      const b=node(card,'button');
      b.style.setProperty('--tone',colors[s.kind]);
      b.dataset.key=s.key;
      b.dataset.rarity=s.kind;
      b.setAttribute('aria-label',s.label+' · '+(s.name||'Choose item'));
      if(s.badge)node(b,'em',s.badge);
      const marks=node(b,'i');
      for(const roll of s.rolls){
        const m=node(marks,'i');
        m.title=roll.value;
        m.style.background=/armor|health|resist|protection/i.test(roll.value)?'#6baeff':/skill|haste|status/i.test(roll.value)?'#ffd15a':'#ff674d';
      }
      const art=node(b,'span',s.name?s.label.slice(0,2).toUpperCase(): '＋');
      if(s.sprite>=0){
        art.textContent='';
        art.className='m-kit';
        art.style.backgroundPosition=(s.sprite%3*50)+'% '+(s.sprite>2?100:0)+'%';
      } else if(s.art){
        const img=new Image();
        img.onload=()=>art.replaceChildren(img);
        img.alt=s.symbol?'Category icon':''; img.src=s.art;
      }
      const box=node(b,'div');
      node(box,'small',s.label);
      node(box,'strong',s.name||'Choose item');
      if(s.sub && !s.badge) node(box,'span',s.sub);
      b.onclick=()=>window.rgPickItem(s.key);
      if(!s.name) continue;
      const panel=node(card,'details');
      panel.dataset.slot=s.key;
      panel.open=opened.has(s.key)||$('#m-expand').checked;
      node(panel,'summary','Item details');
      for(const line of s.details){
        const row=node(panel,'div');
        node(row,'small',line.label);
        node(row,'div',line.value);
        if(line.tip)node(row,'span',line.tip);
      }
      const edit=document.querySelector('.bm-slot[data-slot="'+s.key+'"] .bm-slot-config');
      if(edit)node(panel,'button','Edit rolls & mods').onclick=()=>{
        edit.open=true;
        edit.scrollIntoView({block:'center'});
      };
      if(!s.details.length)node(panel,'div',s.sub||s.label);
    }
  }
  function calculator(){
    const table=$('#m-stats');
    const diff=$('#m-diff').checked && !!baseline;
    const pair=$('#m-pair'),slots=$('#m-slots');
    pair.replaceChildren();slots.replaceChildren();
    for(const [letter,loadout] of [['A',baseline],['B',build]]){
      const col=node(pair,'div');
      node(col,'small',letter==='A'?'A   /   PINNED':'B   /   CURRENT');
      const sets=loadout?.slots.filter(s=>s.kind==='set').map(s=>s.sub)||[];
      const top=sets.find(x=>sets.filter(v=>v===x).length>=2);
      node(col,'strong',top||loadout?.slots[6].name||(loadout?'Custom loadout':'Pin a build to begin'));
      if(top)node(col,'div',loadout.slots[6].name||'No primary equipped');
      node(col,'div',loadout?.context||'');
      for(const bonus of loadout?.bonuses||[])node(col,'div',bonus);
    }
    build.slots.forEach((s,i)=>{
      const a=baseline?.slots[i];
      if(diff && JSON.stringify(a)===JSON.stringify(s))return;
      const row=node(slots,'div');
      node(row,'small',s.label);
      for(const entry of [a,s]){
        const col=node(row,'div');
        node(col,'strong',entry?.name||'—');
        for(const line of entry?.details||[])if(line.value!=='Not set')node(col,'div',line.label+' · '+line.value);
      }
    });
    if(!slots.childElementCount)node(slots,'p','No equipment differences.');
    table.replaceChildren();
    const row=(...values)=>values.forEach(v=>node(table,'span',v));
    row('Bonus','Pinned','Current','Change');
    const before=new Map((baseline?.stats||[]).map(t=>[t.stat,t]));
    const now=new Map(build.stats.map(t=>[t.stat,t]));
    for(const id of new Set([...now.keys(),...before.keys()])){
      const a=before.get(id), b=now.get(id);
      const n=Math.round(((b?.v||0)-(a?.v||0))*10)/10;
      if(diff && n===0)continue;
      row((b||a).label,a?.display||'—',b?.display||'—',baseline?(n>0?'+':'')+n+((b||a).u==='%'?' pp':''):'—');
    }
    $('#m-clear').disabled=!baseline;
  }
  async function draw(){
    const rev=++revision;
    const items=tiles();
    const pictures=await Promise.all(items.map(async s=>{
      if(!s.art) return;
      const img=new Image(); img.src=s.art;
      try { await img.decode(); return img; } catch {}
    }));
    if(rev!==revision) return;
    function rect(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(x,y,w,h);}
    function label(str,x,y,size,c,w){
      ctx.fillStyle=c;ctx.font='bold '+size+'px Arial';
      while(size>21 && ctx.measureText(str).width>w) ctx.font='bold '+(--size)+'px Arial';
      ctx.fillText(str,x,y,w);
    }
    const bg=ctx.createLinearGradient(0,0,1800,1080);
    bg.addColorStop(0,'#26323a');bg.addColorStop(1,'#080d13');
    rect(0,0,1920,1080,bg);
    label('RAIGULUS     /     THE DIVISION 2                                     LOADOUT    '+items.filter(s=>s.name).length+' / 10',72,72,30,'#ffad59',1776);
    label($('#m-title').value.trim()||'My loadout',72,158,68,'white',1770);
    items.forEach((s,i)=>{
      const x=72+(i%2)*900,y=202+Math.floor(i/2)*154,c=colors[s.kind];
      const band=ctx.createLinearGradient(x,y,x+876,y);
      band.addColorStop(0,c+'60');band.addColorStop(1,'#191a22');
      rect(x,y,876,140,band);rect(x,y,12,140,c);
      label(s.badge,x+35,y+79,37,'#e2e4ec',105);
      s.rolls.forEach((v,n)=>rect(x+35+n*21,y+110,14,14,c));
      const img=pictures[i];
      if(img && s.sprite>=0){
        ctx.drawImage(img,s.sprite%3*512,Math.floor(s.sprite/3)*512,512,512,x+155,y+1,138,138);
      } else if(img){
        const k=Math.min(224/img.width,126/img.height);
        if(s.art.includes('/empty-')) ctx.filter='brightness(3)';
        ctx.drawImage(img,x+179-img.width*k/2,y+70-img.height*k/2,img.width*k,img.height*k); ctx.filter="none";
      } else label(String(i+1).padStart(2,'0'),46+x,y+88,48,'#81929e',90);
      label(s.label.toUpperCase(),x+315,y+36,23,c,540);
      label(s.name||'Empty',x+315,y+84,38,'#ffffff',540);
      label(s.sub,x+315,y+119,25,'#bbcad5',540);
    });
    label('raigulus.github.io/division-2/build-maker/',72,1033,31,'#ccd6df',1740);
  }
  function refresh(){
    build=window.rgInventory();
    if(!build) return;
    $('#m-count').textContent=build.slots.filter(s=>s.name).length+' / 10 equipped';
    if(mode==='Inventory') inventory();
    else if(mode==='Calculator') calculator();
    else if(mode==='Profile') profile();
    else ready=draw();
  }
  function select(name){
    mode=name;
    root.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));
    root.querySelectorAll('[data-page]').forEach(p=>p.hidden=p.dataset.page!==mode);
    refresh();
  }
  root.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>select(b.dataset.mode));
  function profile(){
    const saved=$('#m-saved');
    saved.replaceChildren();
    for(const entry of window.rgSavedBuilds()){
      const line=node(saved,'div');
      line.className='m-bar';
      node(line,'strong',entry.name);
      node(line,'button','Open').onclick=()=>{if(window.rgPreset(entry.code))select('Inventory');};
      node(line,'button','Compare with current').onclick=()=>{
        baseline=build;
        if(window.rgPreset(entry.code))select('Calculator');
      };
    }
    if(!saved.childElementCount)node(saved,'p','No local builds yet.');
  }
  $('#m-store').onclick=()=>{
    const title=$('#m-local').value.trim();
    const feedback=$('#m-feedback');
    if(!title){feedback.textContent='Enter a name first.';return;}
    const input=document.getElementById('bm-library-name');
    input.value=title;
    document.getElementById('bm-library-add').click();
    profile();
    feedback.textContent=window.rgSavedBuilds().some(b=>b.name===title && b.code===build.code)?'Saved locally.':'Check your library name and storage.';
  };
  $('#m-profile-submit').onclick=()=>$('#m-submit').click();
  $('#m-expand').onchange=e=>root.querySelectorAll('#m-grid details').forEach(d=>d.open=e.target.checked);
  $('#m-compare').onclick=()=>{baseline=build;select('Calculator');};
  $('#m-diff').onchange=calculator;
  $('#m-pin').onclick=()=>{baseline=build;calculator();};
  $('#m-clear').onclick=()=>{baseline=null;calculator();};
  $('#m-title').oninput=()=>{ready=draw();};
  async function png(){
    let task;
    do {task=ready;await task;} while(task!==ready);
    return new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
  }
  const status=text=>$('#m-status').textContent=text;
  $('#m-save').onclick=async()=>{
    const a=document.createElement('a');
    a.href=URL.createObjectURL(await png());a.download='Raigulus-loadout.png';a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  };
  $('#m-copy').onclick=async()=>{
    try {await navigator.clipboard.write([new ClipboardItem({'image/png':png()})]);status('Image copied. Paste it in Discord.');}
    catch {status('Clipboard unavailable. Download the PNG instead.');}
  };
  $('#m-link').onclick=async()=>{
    const url=location.href.split('#')[0]+'#'+build.code;
    try{await navigator.clipboard.writeText(url);status('Build link copied.');}catch{status(url);}
  };
  $('#m-submit').onclick=()=>{
    const form=document.querySelector('#community-form');
    form.open=true;
    const name=form.querySelector('[name=name]');
    if(name && !name.value) name.value=$('#m-title').value.trim();
    form.scrollIntoView();
  };
  const presets=$('#m-presets');
  document.querySelectorAll('.bm-preset a[href*="#ey"]').forEach(link=>{
    presets.add(new Option([...link.querySelectorAll('strong,small')].map(n=>n.textContent.trim()).join(' / '),link.hash.slice(1)));
  });
  presets.onchange=()=>{
    if(presets.value && window.rgPreset(presets.value)) select(mode==='Calculator' && baseline ? 'Calculator':'Inventory');
    presets.selectedIndex=0;
  };
  document.addEventListener('rg-build',()=>requestAnimationFrame(refresh));
  select(mode);
  const vs=new URLSearchParams(location.search).get('vs');
  if(vs && /^[a-f0-9]{16}$/.test(vs)){
    const info=document.createElement('p');
    info.setAttribute('role','status');
    root.prepend(info);
    info.textContent='Loading community build…';
    (async()=>{
      try{
        const response=await fetch('/division-2/community-builds/'+vs+'/');
        if(!response.ok)throw Error();
        const code=(await response.text()).match(/href="\/division-2\/build-maker\/#([a-zA-Z0-9_-]+)"/)?.[1];
        if(!code)throw Error();
        if(!window.rgInventory())await new Promise((resolve,reject)=>{
          const timeout=setTimeout(reject,15000);
          document.addEventListener('rg-build',()=>{clearTimeout(timeout);resolve();},{once:true});
        });
        baseline=window.rgCompareSnapshot(code);
        if(!baseline)throw Error();
        info.textContent='Community build pinned as A. Choose a preset or edit your inventory for B.';
        select('Calculator');
        root.scrollIntoView();
      }catch{info.textContent='Could not load this community build. Open the build page and try again.';}
    })();
  }
})();
