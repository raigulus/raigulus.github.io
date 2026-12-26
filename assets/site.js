document.addEventListener("DOMContentLoaded",function(){for(var links=document.querySelectorAll('a[href^="http://"], a[href^="https://"]'),i=0;i<links.length;i++){var a=links[i];try{if(new URL(a.getAttribute("href"),window.location.href).origin===window.location.origin)continue;a.setAttribute("target","_blank");var rel=(a.getAttribute("rel")||"").split(/\s+/).filter(function(t){return t.length>0});-1===rel.indexOf("noopener")&&rel.push("noopener"),a.setAttribute("rel",rel.join(" "))}catch(e){}}for(var widgets=document.querySelectorAll('iframe[data-src*="discord.com/widget"]'),j=0;j<widgets.length;j++)(function(frame){var src="https://discord.com/widget?id=1170714894509805680&theme=dark";if(frame.getAttribute("data-src")===src){var btn=document.createElement("button");btn.type="button",btn.className="discord-facade-button",btn.textContent="Load Discord widget",btn.setAttribute("aria-label","Load the Raigulus Discord server widget");var w=frame.getAttribute("width")||"350",h=frame.getAttribute("height")||"500";btn.style.maxWidth=w+"px",btn.style.minHeight=Math.min(parseInt(h,10)||500,240)+"px",frame.style.display="none",btn.addEventListener("click",function(){frame.setAttribute("src",src),frame.removeAttribute("data-src"),frame.style.display="",btn.remove()}),frame.parentNode.insertBefore(btn,frame)}})(widgets[j]);for(var giscusCfg={"data-repo":"raigulus/raigulus.github.io","data-repo-id":"R_kgDOS0xxMw","data-category":"General","data-category-id":"DIC_kwDOS0xxM84DGN2n","data-mapping":"pathname","data-strict":"0","data-reactions-enabled":"1","data-emit-metadata":"0","data-input-position":"bottom","data-theme":"dark","data-lang":"en","data-loading":"lazy"},giscusBtns=document.querySelectorAll("button[data-giscus-facade]"),g=0;g<giscusBtns.length;g++)(function(btn){btn.addEventListener("click",function(){var el=document.createElement("script");for(var key in el.src="https://giscus.app/client.js",el.async=!0,el.crossOrigin="anonymous",giscusCfg)Object.prototype.hasOwnProperty.call(giscusCfg,key)&&el.setAttribute(key,giscusCfg[key]);btn.parentNode.replaceChild(el,btn)})})(giscusBtns[g]);var thumbOrder=["maxresdefault","hqdefault","mqdefault","default"];function thumbFallback(img){if("done"!==img.getAttribute("data-thumb-fallback")){var parsed=function(src){if(0!==src.indexOf("/assets/img/yt/"))return null;var rest=src.slice(15),dash=rest.lastIndexOf("-"),dot=rest.lastIndexOf(".");return-1===dash||-1===dot||dot<dash?null:{id:rest.slice(0,dash),size:rest.slice(dash+1,dot)}}(img.getAttribute("src")||"");if(parsed){var index=thumbOrder.indexOf(parsed.size);-1!==index&&index<thumbOrder.length-1?img.setAttribute("src","/assets/img/yt/"+parsed.id+"-"+thumbOrder[index+1]+".jpg"):(img.setAttribute("src","https://i.ytimg.com/vi/"+parsed.id+"/"+parsed.size+".jpg"),img.setAttribute("data-thumb-fallback","done"))}}}for(var thumbs=document.querySelectorAll('img[src*="/assets/img/yt/"]'),k=0;k<thumbs.length;k++)(function(img){img.addEventListener("error",function(){thumbFallback(img)}),img.complete&&0===img.naturalWidth&&img.getAttribute("src")&&thumbFallback(img)})(thumbs[k])}),function(){var dialog=document.getElementById("site-search-overlay");if(dialog){var openBtn=document.querySelector("[data-search-open]"),input=dialog.querySelector("#site-search-overlay-input"),results=dialog.querySelector("#site-search-overlay-results"),status=dialog.querySelector("#site-search-overlay-status"),closeBtn=dialog.querySelector("[data-search-close]"),indexRequest=null,pages=null,lastFocus=null,background=Array.prototype.filter.call(document.querySelectorAll(".site-header, main, .site-footer"),function(el){return el&&!dialog.contains(el)});status&&(status.setAttribute("aria-live","polite"),status.setAttribute("aria-atomic","true")),openBtn&&(openBtn.setAttribute("aria-expanded","false"),openBtn.setAttribute("aria-controls",dialog.id)),openBtn&&openBtn.addEventListener("click",open),closeBtn&&closeBtn.addEventListener("click",close),dialog.addEventListener("click",function(e){(e.target===dialog||e.target.closest("[data-search-close]"))&&close()}),input.addEventListener("input",function(){ensureIndex().then(function(){render()})}),document.addEventListener("keydown",function(e){if("Escape"!==e.key||dialog.hidden)if(dialog.hidden||"Tab"!==e.key){if(dialog.hidden&&("/"===e.key||(e.ctrlKey||e.metaKey)&&"k"===e.key.toLowerCase())){var t=e.target;if(t&&("INPUT"===t.tagName||"TEXTAREA"===t.tagName||t.isContentEditable))return;e.preventDefault(),open()}}else!function(e){var items=Array.prototype.filter.call(dialog.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'),function(el){return el.offsetWidth>0||el.offsetHeight>0||el===document.activeElement});if(0!==items.length){var first=items[0],last=items[items.length-1],active=document.activeElement;e.shiftKey?active!==first&&dialog.contains(active)||(e.preventDefault(),last.focus()):active!==last&&dialog.contains(active)||(e.preventDefault(),first.focus())}else e.preventDefault()}(e);else close()})}function esc(s){return String(null==s?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;")}function ensureIndex(){return pages?Promise.resolve(pages):indexRequest||(status.textContent="Loading the index...",indexRequest=fetch("/assets/data/search-index.json",{cache:"no-cache"}).then(function(r){if(!r.ok)throw new Error("index missing");return r.json()}).then(function(data){return pages=data.pages||[],indexRequest=null,pages}).catch(function(){return indexRequest=null,status.textContent="Search index failed to load.",[]}))}function scorePage(p,terms){for(var title=(p.t||"").toLowerCase(),rest=((p.d||"")+" "+(p.b||"")+" "+(p.u||"")+" "+(p.s||"")).toLowerCase(),sc=0,i=0;i<terms.length;i++){var inTitle=-1!==title.indexOf(terms[i]);if(!inTitle&&-1===rest.indexOf(terms[i]))return-1;sc+=inTitle?2:1}return sc}function render(){var q=input.value.trim();if(pages){var terms=q.toLowerCase().split(/\s+/).filter(function(t){return t.length>0});if(!terms.length)return results.innerHTML="",void(status.textContent="Type to search "+pages.length+" pages.");for(var hits=[],i=0;i<pages.length;i++){var sc=scorePage(pages[i],terms);sc>=0&&hits.push({p:pages[i],sc:sc})}hits.sort(function(a,b){return b.sc-a.sc}),hits=hits.slice(0,8),status.textContent=hits.length+(1===hits.length?" result":" results")+' for "'+q+'"',results.innerHTML=hits.map(function(h){return'<a class="site-search-hit" href="'+esc(h.p.u)+'"><span class="site-search-hit-eyebrow">'+esc((map={"division-2":"Division 2","destiny-2":"Destiny 2","diablo-4":"Diablo 4",guides:"Guides",lore:"Lore",home:"Raigulus"})[s=h.p.s]?map[s]:String(s||"").replace(/-/g," ").replace(/\b\w/g,function(c){return c.toUpperCase()}))+"</span><strong>"+esc(h.p.t)+"</strong></a>";var s,map}).join("")||'<p class="site-search-empty">No matches. Try fewer words.</p>'}else results.innerHTML=""}function open(){lastFocus=document.activeElement,dialog.hidden=!1,document.body.classList.add("has-search-open"),background.forEach(function(el){el.setAttribute("inert","")}),openBtn&&openBtn.setAttribute("aria-expanded","true"),input.value="",results.innerHTML="",ensureIndex().then(function(){render()}),input.focus()}function close(){dialog.hidden=!0,document.body.classList.remove("has-search-open"),background.forEach(function(el){el.removeAttribute("inert")}),openBtn&&openBtn.setAttribute("aria-expanded","false"),lastFocus&&lastFocus.focus&&lastFocus.focus()}}();

(function () {
  function init() {
    const nav = document.querySelector(".site-header nav");
    if (!nav) return;
    let active = null;
    let closeTimer;
    const hover = matchMedia("(hover: hover) and (pointer: fine)");

    function positionMenu() {
      if (!active) return;
      const rect = active.trigger.getBoundingClientRect();
      if (rect.bottom <= 0 || rect.top >= window.innerHeight) {
        closeMenu();
        return;
      }
      const left = Math.max(8, Math.min(rect.left, document.documentElement.clientWidth - active.panel.offsetWidth - 8));
      active.panel.style.setProperty("--submenu-left", left + "px");
      active.panel.style.setProperty("--submenu-top", Math.max(8, rect.bottom + 5) + "px");
    }

    function closeMenu() {
      clearTimeout(closeTimer);
      if (!active) return;
      active.panel.hidden = true;
      active.panel.classList.remove("is-open");
      active.trigger.setAttribute("aria-expanded", "false");
      active = null;
    }

    nav.querySelectorAll("a[aria-controls]").forEach(function (trigger) {
      const panel = document.getElementById(trigger.getAttribute("aria-controls"));
      if (!panel) return;

      function openMenu(pinned) {
        closeMenu();
        active = { trigger, panel, pinned };
        panel.hidden = false;
        panel.classList.add("is-open");
        trigger.setAttribute("aria-expanded", "true");
        positionMenu();
      }

      trigger.addEventListener("click", function (event) {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (active && active.trigger === trigger && active.pinned) closeMenu();
        else openMenu(true);
      });
      trigger.addEventListener("keydown", function (event) {
        if (event.key !== "ArrowDown") return;
        event.preventDefault();
        openMenu(true);
        panel.firstElementChild.focus();
      });
      trigger.addEventListener("mouseenter", function () {
        if (!hover.matches) return;
        if (active && active.trigger === trigger) clearTimeout(closeTimer);
        else if (!active || !active.pinned) openMenu(false);
      });
      panel.addEventListener("mouseenter", function () {
        if (active && active.panel === panel) clearTimeout(closeTimer);
      });

      function scheduleClose() {
        if (active && active.panel === panel && !active.pinned) {
          closeTimer = setTimeout(closeMenu, 180);
        }
      }
      trigger.addEventListener("mouseleave", scheduleClose);
      panel.addEventListener("mouseleave", scheduleClose);
    });

    document.addEventListener("click", function (event) {
      if (active && !active.trigger.contains(event.target) && !active.panel.contains(event.target)) closeMenu();
    });
    document.addEventListener("focusin", function (event) {
      if (active && !active.trigger.contains(event.target) && !active.panel.contains(event.target)) closeMenu();
    });
    nav.addEventListener("keydown", function (event) {
      if (event.key !== "Escape" || !active) return;
      const trigger = active.trigger;
      closeMenu();
      trigger.focus();
    });
    window.addEventListener("scroll", positionMenu, { passive: true });
    window.addEventListener("resize", positionMenu);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
}());

!function(){"use strict";var mc=document.modelContext;if(!mc||"function"!=typeof mc.registerTool)return;function clean(s){return String(s==null?"":s).replace(/\s+/g," ").trim()}var tools=[{name:"searchRaigulusGuides",description:"Find guide cards on the current Raigulus page by keyword. Returns matching titles and URLs.",inputSchema:{type:"object",properties:{query:{type:"string",description:"Keyword or tag to look for."}},required:["query"]},annotations:{readOnlyHint:true,untrustedContentHint:true,debugging:false},execute:async function(input){var q=clean(input&&input.query).toLowerCase();if(q.length<2)return {count:0,results:[]};var out=[],cards=[].slice.call(document.querySelectorAll("[data-search-card]"));cards.forEach(function(card){var hay=clean(card.getAttribute("data-search")).toLowerCase();if(-1!==hay.indexOf(q)&&out.length<10){var a=card.querySelector("a[href]");out.push({title:clean(card.textContent).slice(0,120),url:a?new URL(a.getAttribute("href"),location.href).href:location.href})}});return {count:out.length,results:out}}},{name:"listLatestRaigulusVideos",description:"List the most recent Raigulus Division 2 video uploads with titles and links.",inputSchema:{type:"object",properties:{limit:{type:"integer",description:"Maximum number of videos to return, from 1 to 10."}}},annotations:{readOnlyHint:true,untrustedContentHint:true,debugging:false},execute:async function(input){var n=parseInt(input&&input.limit,10);n=isFinite(n)?Math.max(1,Math.min(10,n)):3;try{var r=await fetch("/assets/data/landing-data.json",{cache:"no-store"}),d=await r.json(),v=(d.latest_videos||[]).slice(0,n).map(function(x){return {title:clean(x.title),url:clean(x.url),published_date:clean(x.published_date),cluster:clean(x.cluster)}});return {count:v.length,videos:v}}catch(e){return {count:0,videos:[],error:"unavailable"}}}}];tools.forEach(function(t){try{Promise.resolve(mc.registerTool(t)).catch(function(){})}catch(e){}})}();
!function(){document.querySelectorAll("link[data-defer-css][media='print']").forEach(function(l){l.media="all"})}();