(()=>{
 const root=document.getElementById('weapon-calc');
 const el=(p,t,v)=>{const e=document.createElement(t);e.textContent=v;p.append(e);return e};
 const fmt=x=>Math.round(x).toLocaleString('en');
 let equipped=[],ready=false,panels=[];
 document.addEventListener('rg-build',({detail})=>{
  equipped=detail.equipped;
  if(ready)return;
  ready=true;
  const list=Object.values(detail.weapons).flat().sort((a,b)=>a.name.localeCompare(b.name));
  const field=(p,label,value,max=1e10)=>{
   const input=el(el(p,'label',label),'input','');
   Object.assign(input,{type:'number',step:'any',min:0,max,value,required:true});return input;
  };
  root.replaceChildren();
  const use=el(root,'button','Load equipped weapon bases');
  const message=el(root,'small','');
  const grid=el(root,'div','');grid.className='rg-cols';
  for(const [i,start] of ['Caduceus','Bluescreen'].entries()){
   const panel=el(grid,'section','');
   const pick=el(el(panel,'label','Weapon '+(i?'B':'A')),'select','');
   list.forEach((w,j)=>el(pick,'option',w.name+' · '+w.family).value=j);
   const fields=el(panel,'div','');fields.className='rg-fields';
   const base=['Non-crit body hit','RPM','Magazine','Reload (s)'].map(t=>field(fields,t,''));
   base[2].step=1;
   const chance=field(fields,'Crit chance (%)',0,60),crit=field(fields,'Crit damage (%)',0,1000);
   const extra=field(fields,'Final boost (%)',0,1000);
   const toggle=el(panel,'button','Boost off');
   toggle.setAttribute('aria-pressed','false');
   const out=el(panel,'div','');out.className='rg-result';out.setAttribute('aria-live','polite');
   function draw(){
    if([...base,chance,crit,extra].some(e=>!e.validity.valid)||base.some(e=>+e.value<=0)){
     out.textContent='Enter positive weapon stats and check percentages (crit chance 0–60%).';return;
    }
    const [hit,rpm,mag,reload]=base.map(e=>+e.value);
    const dmg=hit*(toggle.ariaPressed==='true'?1+extra.value/100:1);
    const avg=dmg*(1+chance.value*crit.value/10000),rate=mag/(mag*60/rpm+reload);
    out.textContent='Burst '+fmt(avg*rpm/60)+' DPS · Sustained '+fmt(avg*rate)+' DPS';
    if(list[pick.value].name==='Caduceus')el(out,'p','Potential repair per target · '+fmt(dmg*(1+crit.value/100)*chance.value/100*rate*.03)+' armor/s');
   }
   function load(j){
    pick.value=j;
    const w=list[j];
    [w.base_damage,w.base_rpm,w.base_mag_size,w.base_reload_time].forEach((v,i)=>base[i].value=Number(v)>0?v:'');
    draw();
   }
   pick.onchange=()=>load(+pick.value);
   fields.oninput=draw;
   toggle.onclick=()=>{const on=toggle.ariaPressed!=='true';toggle.setAttribute('aria-pressed',String(on));toggle.textContent=on?'Boost on':'Boost off';draw()};
   panels.push(load);
   load(list.findIndex(w=>w.name===start));
  }
  use.onclick=()=>{
   let n=0;
   equipped.forEach((name,i)=>{const j=list.findIndex(w=>w.name===name);if(j>=0){panels[i](j);n++}});
   message.textContent=n+' equipped base(s) loaded. Empty slots leave the comparison unchanged. Crit and boost inputs stay manual.';
  };
  const defense=el(root,'div','');defense.className='rg-fields';
  const armor=field(defense,'Armor',1000000),dr=field(defense,'Damage reduction (%)',0,99.99);
  const result=el(root,'p','');
  defense.oninput=()=>result.textContent=armor.validity.valid&&dr.validity.valid?'Effective armor against this damage type · '+fmt(armor.value/(1-dr.value/100)):'Check armor and reduction (0–99.99%).';
  defense.oninput();
 });
})();