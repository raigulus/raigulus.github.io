(() => {
  const root=document.getElementById('inventory');
  if (!root || !window.rgInventory) return;
  root.innerHTML=`
    <div class="m-tabs"><button data-mode="Inventory">Inventory</button><button data-mode="Calculator">Calculator</button><button data-mode="Showcase">Showcase</button></div>
    <div class="m-bar"><strong id="m-count"></strong><select id="m-presets" aria-label="Load a preset"><option value="">Load a preset</option></select><a href="#bm-loadout-heading">Edit rolls & mods</a></div>
    <section data-page="Inventory"><div id="m-grid"></div></section>
    <section data-page="Calculator" hidden>
      <div class="m-bar"><button id="m-pin">Pin current stats</button><button id="m-clear">Clear comparison</button><a href="#calculator">Weapon DPS & armor calculator</a></div>
      <p>Pin a baseline, then change gear in Inventory. Differences use the planner’s bonuses, not combat damage. The baseline lasts until reload.</p>
      <div id="m-stats"></div>
    </section>
    <section data-page="Showcase" hidden>
      <label>Build title <input maxlength="55" id="m-title" placeholder="My loadout"></label>
      <canvas width="1920" height="1080" aria-label="Build card preview"></canvas>
      <div class="m-bar"><button id="m-save">Download PNG</button><button id="m-copy">Copy image</button><button id="m-link">Copy build link</button><a href="https://discord.com/channels/1170714894509805680/1539617856101023795" target="_blank" rel="noopener">Open #d2-builds ↗</a><button id="m-submit">Submit to Community</button></div>
      <p>Icons represent item types when photos are unavailable. Paste your image and link in Discord, or submit the build for review. The title appears on the image only.</p>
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
  function inventory(){
    const grid=$('#m-grid');
    grid.replaceChildren();
    for(const s of build.slots){
      const b=node(grid,'button');
      b.style.setProperty('--tone',colors[s.kind]);
      b.dataset.key=s.key;
      const art=node(b,'span',s.name?s.label.slice(0,2).toUpperCase(): '＋');
      if(s.art){
        const img=new Image();
        img.onload=()=>art.replaceChildren(img);
        img.alt=s.symbol?'Category icon':''; img.src=s.art;
      }
      const box=node(b,'div');
      node(box,'small',s.label);
      node(box,'strong',s.name||'Choose item');
      if(s.sub) node(box,'span',s.sub);
      b.onclick=()=>window.rgPickItem(s.key);
    }
  }
  function calculator(){
    const table=$('#m-stats');
    table.replaceChildren();
    const row=(...values)=>values.forEach(v=>node(table,'span',v));
    row('Bonus','Pinned','Current','Change');
    const before=new Map((baseline||[]).map(t=>[t.stat,t]));
    const now=new Map(build.stats.map(t=>[t.stat,t]));
    for(const id of new Set([...now.keys(),...before.keys()])){
      const a=before.get(id), b=now.get(id);
      const n=Math.round(((b?.v||0)-(a?.v||0))*10)/10;
      row((b||a).label,a?.display||'—',b?.display||'—',baseline?(n>0?'+':'')+n+((b||a).u==='%'?' pp':''):'—');
    }
    $('#m-clear').disabled=!baseline;
  }
  async function draw(){
    const rev=++revision;
    const items=build.slots;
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
      rect(x,y,876,140,'#202930');rect(x,y,7,140,c);
      const img=pictures[i];
      if(img){
        const k=Math.min(120/img.width,120/img.height);
        if(s.art.includes('/empty-')) ctx.filter='brightness(3)';
        ctx.drawImage(img,x+79-img.width*k/2,y+70-img.height*k/2,img.width*k,img.height*k); ctx.filter="none";
      } else label(String(i+1).padStart(2,'0'),46+x,y+88,48,'#81929e',90);
      label(s.label.toUpperCase(),x+157,y+36,23,c,688);
      label(s.name||'Empty',x+157,y+84,40,'#ffffff',688);
      label(s.sub,x+157,y+119,25,'#bbcad5',688);
    });
    label('raigulus.github.io/division-2/build-maker/',72,1033,31,'#ccd6df',1740);
  }
  function refresh(){
    build=window.rgInventory();
    if(!build) return;
    $('#m-count').textContent=build.slots.filter(s=>s.name).length+' / 10 equipped';
    if(mode==='Inventory') inventory();
    else if(mode==='Calculator') calculator();
    else ready=draw();
  }
  function select(name){
    mode=name;
    root.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));
    root.querySelectorAll('[data-page]').forEach(p=>p.hidden=p.dataset.page!==mode);
    refresh();
  }
  root.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>select(b.dataset.mode));
  $('#m-pin').onclick=()=>{baseline=build.stats;calculator();};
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
    if(presets.value && window.rgPreset(presets.value)) select('Inventory');
    presets.selectedIndex=0;
  };
  document.addEventListener('rg-build',()=>requestAnimationFrame(refresh));
  select(mode);
})();
