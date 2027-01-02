(() => {
  const $=id=>document.getElementById(id);
  function authorize(targets){
    const form=document.createElement('form');
    form.method='post';
    form.action='https://raigulus-loot.barzhooo.workers.dev/start';
    for(const [name,value] of Object.entries({action:'save',targets})){
      const input=document.createElement('input');
      Object.assign(input,{type:'hidden',name,value});
      form.append(input);
    }
    document.body.append(form);
    form.submit();
  }
  if($('cb-submit')){
    const open=()=>{
      if(location.hash==='#community-form'){
        $('community-form').open=true;
        $('community-form').scrollIntoView();
      }
    };
    window.addEventListener('hashchange',open);
    open();
    $('cb-submit').onsubmit=e=>{
      e.preventDefault();
      const fail=msg=>$('cb-error').textContent=msg;
      const code=window.rgCommunityCode?.();
      if(!code)return fail('Wait for the planner to load.');
      const gear=JSON.parse(atob(code.replaceAll('-','+').replaceAll('_','/')));
      if(!['m','c','b','g','h','k','w1'].every(k=>gear[k]))return fail('Equip all six gear slots and a primary weapon first.');
      const data=new FormData(e.target);
      const tags=data.getAll('tags');
      if(!tags.length)return fail('Select at least one playstyle.');
      const fields={};
      for(const [key,min] of Object.entries({name:3,purpose:6,description:25})){
        const text=data.get(key).trim().replace(/\s+/g,' ').replace(/[‘’]/g,"'").replace(/[“”]/g,'"').replace(/[–—]/g,'-');
        if(text.length<min || /[^\x20-\x7e]|[<>{}@|\\]|https?:|www\.|discord\.|[a-z0-9]\.[a-z]{2,}|\d{9}/i.test(text))return fail('Check '+key+'. Use plain English without links or mentions. Minimum '+min+' characters.');
        fields[key]=text;
      }
      const alias=data.get('alias')?.trim();
      if(alias) fields.alias=alias;
      const payload='build:'+JSON.stringify({...fields,tags,prototype:data.get('prototype')==='Prototype',code});
      if(code.length>3200||payload.length>4500)return fail('This build exceeds the submission size limit.');
      authorize(payload);
    };
  }
  function refresh(){
    if(!$('cb-list'))return;
    const cards=[...document.querySelectorAll('#cb-list article')];
    let n=0;
    for(const c of cards){
      c.hidden=!!(($('cb-mode').value&&!c.dataset.tags.split(' ').includes($('cb-mode').value))||
        ($('cb-type').value&&c.dataset.type!==$('cb-type').value)||
        ($('cb-stars').checked&&c.querySelector('[data-fav]').getAttribute('aria-pressed')!=='true'));
      if(!c.hidden)n++;
    }
    $('cb-count').textContent=!cards.length?'No approved builds yet. Be the first to submit one.':n?n+' results':'No matches. Try other filters.';
  }
  for(const el of document.querySelectorAll('#cb [data-build]')){
    const id=el.dataset.build;
    const fav=el.querySelector('[data-fav]');
    const key='rg.community.'+id;
    function paint(on){
      fav.setAttribute('aria-pressed',String(on));
      fav.textContent=on?'★ Saved':'☆ Favorite';
    }
    try{paint(localStorage.getItem(key)==='1');}catch{paint(false);}
    fav.onclick=()=>{
      const on=fav.getAttribute('aria-pressed')!=='true';
      try{if(on)localStorage.setItem(key,'1');else localStorage.removeItem(key);}
      catch{fav.title='This visit only';}
      paint(on);refresh();
    };
    for(const btn of el.querySelectorAll('[data-vote]'))btn.onclick=()=>authorize(btn.dataset.vote+':'+id);
  }
  $('cb-filters')?.addEventListener('change',refresh);
  refresh();
})();
