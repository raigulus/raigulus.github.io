(() => {
  'use strict';
  const key = 'raigulus-analytics-consent', logKey='raigulus-consent-log', version='2026-12-29';
  const ga='G-C8XHNXWMVQ';
  const gpc=()=>navigator.globalPrivacyControl===true;
  function log(){
    try{const entries=JSON.parse(localStorage.getItem(logKey));return Array.isArray(entries)?entries:[]}catch{return []}
  }
  function current(){
    const last=log().at(-1);
    if(last?.policy===version && Date.now()-Date.parse(last.at)<180*86400000 &&
      ['granted','denied'].includes(last.choice)) return last.choice;
    return null;
  }
  const load=src=>{
    const s=document.createElement('script');s.src=src;s.async=true;document.head.append(s);
  };
  let analytics=false;
  function apply(value){
    const a=!gpc() && value==='granted';
    document.documentElement.dataset.analytics=a?'granted':'denied';
    window['ga-disable-'+ga]=!a;
    for(const part of document.cookie.split(';')){
      const name=part.trim().split('=')[0];
      if((!a && /^_ga($|_)/.test(name))||(/^_cl(ck|sk)$/.test(name)))
        for(const domain of ['', '; Domain='+location.hostname])
          document.cookie=name+'=; Max-Age=0; Path=/'+domain;
    }
    if(analytics&&!a){location.reload();return}
    if(a&&!analytics){
      analytics=true;
      window.dataLayer=[];
      window.gtag=function(){window.dataLayer.push(arguments)};
      window.gtag('consent','default',{analytics_storage:'granted',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'});
      window.gtag('js',new Date());
      window.gtag('config',ga,{cookie_expires:15552000,cookie_update:false,allow_google_signals:false,page_location:location.origin+location.pathname});
      load('https://www.googletagmanager.com/gtag/js?id='+ga);
    }
  }
  function openDialog(){
    document.querySelector('.rg-consent')?.remove();
    const before=document.activeElement;
    const bar=document.createElement('section');
    bar.className='rg-consent';bar.setAttribute('role','dialog');bar.setAttribute('aria-label','Cookie settings');bar.tabIndex=-1;
    bar.innerHTML='<p class="rg-consent-text">Allow Google Analytics cookies to count visits and link clicks? You can change this in Cookie settings. <a href="/privacy/">Privacy notice</a> · <a href="/cookies/">Cookies</a></p><div class="rg-consent-actions"></div>';
    const actions=bar.querySelector('.rg-consent-actions');
    function close(){bar.remove();document.documentElement.removeAttribute('data-consent-dialog');before?.focus({preventScroll:true})}
    function choose(v){
      try{
        localStorage.setItem(key,v);
        localStorage.setItem(logKey,JSON.stringify([...log(),{choice:v,policy:version,at:new Date().toISOString()}].slice(-20)));
      }catch{try{localStorage.removeItem(logKey)}catch{}}
      close();apply(v);
    }
    function button(container,label,fn){
      const b=document.createElement('button');b.type='button';b.className='rg-consent-btn';b.textContent=label;b.onclick=fn;container.append(b);return b;
    }
    if(gpc()){
      bar.querySelector('p').textContent='Global Privacy Control is on. Analytics is off.';
      button(actions,'Close',close);
    }else{
      button(actions,'Decline',()=>choose('denied'));
      button(actions,'Accept',()=>choose('granted'));
    }
    bar.onkeydown=e=>{if(e.key==='Escape')close()};
    document.body.append(bar);document.documentElement.dataset.consentDialog='open';bar.focus({preventScroll:true});
  }
  window.raigulusConsent={open:openDialog,version};
  document.addEventListener('click',e=>{if(e.target.closest('[data-consent-open]')){e.preventDefault();openDialog()}});
  window.addEventListener('storage',e=>{if(!e.key||e.key===logKey){document.querySelector('.rg-consent')?.remove();document.documentElement.removeAttribute('data-consent-dialog');apply(current())}});
  const start=()=>{const choice=current();apply(choice);if(!choice&&!gpc())openDialog()};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
