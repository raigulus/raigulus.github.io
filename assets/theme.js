(function () {
  "use strict";

  const storageKey = "raigulus-theme";
  const themes = ["", "ice", "toxic", "void", "light"];
  const names = { "": "Division", ice: "Ice", toxic: "Toxin", void: "Void", light: "Light" };
  const root = document.documentElement;
  let activeTheme = "";
  let control;

  function readTheme() {
    try {
      return window.localStorage.getItem(storageKey);
    } catch {
      return activeTheme;
    }
  }

  function applyTheme(selection) {
    activeTheme = themes.includes(selection) ? selection : "";
    if (activeTheme) {
      root.setAttribute("data-theme", activeTheme);
    } else {
      root.removeAttribute("data-theme");
    }

    if (control) {
      control.textContent = "Theme: " + names[activeTheme];
    }
  }

  function updateBrowserColor() {
    const meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) return;

    const color = window.getComputedStyle(root).getPropertyValue("--page-bg").trim();
    if (color) meta.setAttribute("content", color);
  }

  function restoreTheme() {
    applyTheme(readTheme());
    updateBrowserColor();
  }

  function mountThemeControl() {
    let footer = document.querySelector(".footer-right") || document.querySelector("[data-theme-host]");
    if (!footer) {
      const shell = document.querySelector(".site-footer");
      if (!shell) return;
      footer = document.createElement("div");
      footer.className = "footer-right footer-right-fallback";
      shell.appendChild(footer);
    }

    control = document.createElement("button");
    control.type = "button";
    control.className = "theme-cycle";
    control.setAttribute("data-theme-cycle", "");
    control.textContent = "Theme: " + names[activeTheme];
    control.addEventListener("click", function () {
      const next = themes[(themes.indexOf(activeTheme) + 1) % themes.length];
      applyTheme(next);
      try {
        window.localStorage.setItem(storageKey, next);
      } catch {
        // If storage is unavailable, the selection still works on this page.
      }
      updateBrowserColor();
    });
    footer.appendChild(control);
  }

  // This script runs before the first stylesheet so navigation starts in the selected theme.
  applyTheme(readTheme());
  function initialize() {
    updateBrowserColor();
    mountThemeControl();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }

  window.addEventListener("pageshow", restoreTheme);
  window.addEventListener("storage", function (event) {
    if (event.key === storageKey || event.key === null) restoreTheme();
  });
}());
/* Shared across generated guide pages. */
(() => {
  const root = document.documentElement;
  if (!document.head || !root.dataset || !window.location.pathname) return;
  const slug = window.location.pathname.split('/')[1];
  root.dataset.hub = slug;
  const sheet = document.createElement('link');
  sheet.rel = 'stylesheet';
  sheet.href = '/assets/my-hub.css';
  document.head.append(sheet);
  document.addEventListener('DOMContentLoaded', () => {
    const nav = document.querySelector('.site-header nav');
    if (nav) for (const a of nav.querySelectorAll(':scope > a[href]')) {
      if (a.pathname === location.pathname) a.setAttribute('aria-current','page');
      else if (slug && a.pathname === '/'+slug+'/') a.dataset.here='true';
    }
    const recentKey = 'rg-recent-v1';
    const read = (key, fallback) => {
      try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
    };
    const list = key => {
      const a = read(key,[]);
      return Array.isArray(a) ? a.filter(v => typeof v === 'string') : [];
    };
    const valid = path => /^\/(division-2|path-of-exile-2|grand-theft-auto|destiny-2|diablo-4|lore|aion-2)\/[a-z0-9_/-]+\/$/.test(path);
    const historyOn = () => read('rg-history-enabled',false) === true && !navigator.globalPrivacyControl;
    if (historyOn() && valid(location.pathname) && document.querySelector('main h1')) {
      try { localStorage.setItem(recentKey, JSON.stringify([...new Set([location.pathname,...list(recentKey)])].slice(0,5))); } catch {}
    }
    if (slug==='division-2' && location.pathname==='/division-2/build-maker/' && location.search==='?library=1') {
      window.addEventListener('load',()=>{
        const button=document.querySelector('#bm-library[aria-expanded="false"]');
        if(button && !button.disabled){button.click();button.scrollIntoView({block:'center'})}
      },{once:true});
    }
    const panel = document.querySelector('#my-hub');
    if (!panel) return;
    const el = id => document.getElementById(id);
    const games = {'division-2':'Division 2','path-of-exile-2':'PoE 2','grand-theft-auto':'GTA III','diablo-4':'Diablo IV','destiny-2':'Destiny 2'};
    const save = (key,val) => {
      try {localStorage.setItem(key,JSON.stringify(val));return true}
      catch {el('hub-status').textContent='Storage unavailable. Allow site storage to save changes.';return false}
    };
    function link(dest,text,href) {
      const a=document.createElement('a');
      a.textContent=text;a.href=href;dest.append(a);return a;
    }
    function draw(){
      const fav=list('rg-games-v1').filter(k=>Object.hasOwn(games,k));
      const links=el('hub-games'), prefs=el('hub-prefs'), recent=el('hub-recent');
      for(const e of [links,prefs,recent]) e.replaceChildren();
      for(const [key,label] of Object.entries(games)){
        if(!fav.length || fav.includes(key)) link(links,label,'/'+key+'/').dataset.hub=key;
        const box=document.createElement('input'), l=document.createElement('label');
        box.type='checkbox';box.checked=fav.includes(key);
        box.onchange=()=>{if(save('rg-games-v1',box.checked?[...fav,key]:fav.filter(x=>x!==key))) {draw();prefs.querySelectorAll('input')[Object.keys(games).indexOf(key)].focus()}};
        l.append(box,label);prefs.append(l);
      }
      el('hub-history').checked=historyOn();
      el('hub-history').disabled=!!navigator.globalPrivacyControl;
      if(navigator.globalPrivacyControl) el('hub-status').textContent='Recent guides are off with Global Privacy Control.';
      if(historyOn()) for(const path of list(recentKey).filter(valid).slice(0,5))
        link(recent,path.split('/').at(-2).replaceAll('-',' '),path);
      recent.hidden=!recent.childElementCount;
      const grid=panel.querySelector('.hub-grid');
      for(const card of grid.children) card.hidden=fav.length ? !fav.includes(card.pathname.split('/')[1]) : !['division-2','diablo-4'].includes(card.pathname.split('/')[1]);
      const builds=read('raigulus-build-library',{}).builds;
      const count=Array.isArray(builds)?builds.length:0;
      el('hub-builds').textContent=count?count+' saved · Open library':'Create a build';
      const loot=list('rg-watch-v1');
      el('hub-loot').textContent=loot.length?loot.join(' · '):'Pick your loot';
    }
    el('hub-history').onchange=e=>{
      if(!e.target.checked)try{localStorage.removeItem(recentKey)}catch{}
      save('rg-history-enabled',e.target.checked);draw();
    };
    el('hub-clear').onclick=()=>{
      try {for(const k of ['rg-games-v1','rg-history-enabled',recentKey])localStorage.removeItem(k);
        el('hub-status').textContent='Game picks and recent guides cleared. Builds and loot kept.';draw();
      }catch{el('hub-status').textContent='Storage unavailable.'}
    };
    function tick(){
      const now=Date.now(),period=210*60000;
      const next=(interval,anchor)=>interval-((now-anchor)%interval+interval)%interval;
      const fmt=ms=>Math.floor(ms/3600000)+'h '+Math.floor(ms%3600000/60000)+'m';
      el('hub-reset').textContent='Reset in '+fmt(next(86400000,8*3600000));
      el('hub-boss').textContent='Spawns in ~'+fmt(next(period,Date.UTC(2026,9,30)));
    }
    draw();tick();setInterval(tick,30000);
    window.addEventListener('pageshow',draw);window.addEventListener('storage',draw);
  });
})();
