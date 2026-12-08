!function(){"use strict";const fields=[["alignment","Alignment"],["faction","Faction"],["theatre","Theatre"],["content","Content"],["role","Role"]],state={data:null,target:null,dateKey:null,mode:"daily",guesses:[],solved:!1,selected:null,revealLatest:!1},els={};function byId(id){return document.getElementById(id)}function escapeHtml(value){return String(value).replace(/[&<>'"]/g,function(character){return{"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[character]})}function initials(name){return name.split(/\s+/).filter(Boolean).slice(0,2).map(function(part){return part[0]}).join("").toUpperCase()}function factionClass(target){return"Rogue network"===target.factionFamily?"faction-rogue":"Black Tusk"===target.factionFamily?"faction-black":"faction-washington"}function utcDateKey(){return(new Date).toISOString().slice(0,10)}function humanDate(key){const pieces=key.split("-").map(Number);return new Intl.DateTimeFormat("en",{year:"numeric",month:"long",day:"numeric",timeZone:"UTC"}).format(new Date(Date.UTC(pieces[0],pieces[1]-1,pieces[2])))}function stableIndex(key,length){let hash=2166136261;for(let index=0;index<key.length;index+=1)hash^=key.charCodeAt(index),hash=Math.imul(hash,16777619);return(hash>>>0)%length}function solvedDaysKey(){return"raigulus-agent-briefing-solved-v"+state.data.version}function getTargetById(id){return state.data.targets.find(function(target){return target.id===id})}function dailyKey() {
  return "raigulus-agent-briefing-v" + state.data.version + "-" + state.dateKey;
}
function restoreDailyDossier() {
  state.guesses = [];
  state.solved = false;
  try {
    const saved = JSON.parse(localStorage.getItem(dailyKey()) || "{}");
    if (saved.target !== state.target.id || !Array.isArray(saved.guesses)) return;
    state.guesses = Array.from(new Set(saved.guesses)).map(getTargetById).filter(Boolean);
    state.solved = state.guesses.some(function (guess) { return guess.id === state.target.id; });
  } catch (error) {}
}
function saveDailyDossier() {
  if (state.mode !== "daily") return;
  try {
    localStorage.setItem(dailyKey(), JSON.stringify({
      target: state.target.id,
      guesses: state.guesses.map(function (guess) { return guess.id; })
    }));
  } catch (error) {}
}
function clueStatus(guess, target, key) {
  if (guess[key] === target[key]) return "match";
  if (key === "faction") return "miss";
  const family = key + "Family";
  return (target[family] && guess[family] === target[family]) ||
         (key === "theatre" && guess.theatreRegion === target.theatreRegion) ? "near" : "miss";
}
function renderRows() {
  const matchLabels = {match:"Exact match", near:"Related clue", miss:"No match"};
  els.rows.innerHTML = state.guesses.map(function (guess, index) {
    const target = state.target;
    const reveal = state.revealLatest && index === state.guesses.length - 1;
    function cell(label, value, status, position, extraClass, detail) {
      const revealClass = reveal ? " briefing-cell-reveal" : "";
      const delay = reveal ? ' style="--briefing-delay:' + (65 * position) + 'ms"' : "";
      return '<td role="cell" data-label="' + label + '" aria-label="' +
        escapeHtml(label + ": " + value + " · " + (detail || matchLabels[status])) +
        '" class="' + status + (extraClass ? " " + extraClass : "") + revealClass + '"' +
        delay + '><span class="briefing-cell-value">' + escapeHtml(value) + '</span></td>';
    }
    const cells = fields.map(function (field, position) {
      return cell(field[1], guess[field[0]], clueStatus(guess, target, field[0]), position + 1);
    });
    const exactYear = guess.firstSeen === target.firstSeen;
    const later = target.firstSeen > guess.firstSeen;
    const year = String(guess.firstSeen) + (exactYear ? "" : later ? " ↑" : " ↓");
    return '<tr role="row">' +
      cell("Target", guess.name, guess.id === target.id ? "match" : "miss", 0, "target-cell") +
      cells.join("") +
      cell("First seen", year, exactYear ? "match" : "miss", 6, "year-cell",
        exactYear ? "" : later ? "The answer appeared later" : "The answer appeared earlier") + '</tr>';
  }).join("");
  els.empty.hidden = state.guesses.length > 0;
}
function renderResult(){if(!state.solved)return void(els.result.hidden=!0);const attempts=state.guesses.length,streak=function(){if("daily"!==state.mode)return null;try{const days=new Set(JSON.parse(localStorage.getItem(solvedDaysKey())||"[]"));let cursor=new Date(state.dateKey+"T00:00:00Z"),streak=0;for(;days.has(cursor.toISOString().slice(0,10));)streak+=1,cursor.setUTCDate(cursor.getUTCDate()-1);return streak}catch(error){return 0}}();els.result.hidden=!1,els.resultAvatar.className="briefing-avatar "+factionClass(state.target),els.resultAvatar.textContent=initials(state.target.name),els.resultHeading.textContent="practice"===state.mode?"Practice dossier complete":"Dossier complete: "+state.target.name;const streakText="daily"===state.mode&&streak?" Current streak: "+streak+".":"";els.resultCopy.textContent=state.target.brief+" Solved in "+attempts+" "+(1===attempts?"attempt":"attempts")+"."+streakText,setResultLink(els.source, state.target.sourceUrl);
  setResultLink(els.watch, state.target.guideUrl || state.target.watchUrl);
}function setResultLink(link, url) {
  link.hidden = !url;
  if (url) link.href = url;
}
function render(){var message,value;renderRows(),renderResult(),message=state.solved?"Dossier status":"Attempts",value=state.solved?"Complete":String(state.guesses.length),els.status.innerHTML=escapeHtml(message)+"<strong>"+escapeHtml(value)+"</strong>",function(){const inactive=state.solved;els.input.disabled=inactive,els.submit.disabled=inactive||!state.selected,inactive&&(els.input.value="Dossier complete",hideSuggestions())}()}function hideSuggestions(){els.suggestions.hidden=!0,els.suggestions.innerHTML="",els.input.setAttribute("aria-expanded","false")}function showSuggestions(query){const normalized=query.trim().toLowerCase();if(!normalized||state.solved)return void hideSuggestions();const available=state.data.targets.filter(function(target){return[target.name].concat(target.aliases||[]).join(" ").toLowerCase().includes(normalized)&&!state.guesses.some(function(guess){return guess.id===target.id})}).slice(0,7);available.length?(state.selected&&available.some(function(target){return target.id===state.selected.id})||(state.selected=available[0]),els.suggestions.innerHTML=available.map(function(target){return function(target,active){return'<button type="button" class="briefing-suggestion" role="option" aria-selected="'+Boolean(active)+'" data-target-id="'+escapeHtml(target.id)+'"><span class="briefing-mini-dossier '+factionClass(target)+'">'+initials(target.name)+"</span><span>"+escapeHtml(target.name)+"</span><small>"+escapeHtml(target.faction)+"</small></button>"}(target,state.selected&&target.id===state.selected.id)}).join(""),els.suggestions.hidden=!1,els.input.setAttribute("aria-expanded","true")):hideSuggestions()}function submitSelection(){const guess=state.selected;!guess||state.solved||state.guesses.some(function(item){return item.id===guess.id})||(state.guesses.push(guess),state.selected=null,els.input.value="",guess.id===state.target.id&&(state.solved=!0,function(){if("daily"===state.mode)try{const days=new Set(JSON.parse(localStorage.getItem(solvedDaysKey())||"[]"));days.add(state.dateKey),localStorage.setItem(solvedDaysKey(),JSON.stringify(Array.from(days).sort().slice(-730)))}catch(error){}}()),saveDailyDossier(),state.revealLatest=!0,render(),window.setTimeout(function(){state.revealLatest=!1},1200))}function shareResult(){const text="Agent Briefing "+("daily"===state.mode?state.dateKey:"practice")+"\n"+state.guesses.map(function(guess){return guess.id===state.target.id?"🟧":"🟥"}).join("")+"\n"+state.guesses.length+" attempts · "+(state.solved?"dossier complete":"dossier open")+"\nhttps://raigulus.github.io/division-2/agent-briefing/";navigator.clipboard&&navigator.clipboard.writeText?navigator.clipboard.writeText(text).then(function(){els.share.textContent="Copied",window.setTimeout(function(){els.share.textContent="Share result"},1500)}).catch(function(){window.prompt("Copy your result",text)}):window.prompt("Copy your result",text)}function bindEvents(){els.form.addEventListener("submit",function(event){event.preventDefault(),submitSelection()}),els.input.addEventListener("input",function(){state.selected=null,els.submit.disabled=!0,showSuggestions(els.input.value)}),els.input.addEventListener("keydown",function(event){const buttons=Array.from(els.suggestions.querySelectorAll("[data-target-id]"));if(!buttons.length)return;const current=state.selected?buttons.findIndex(function(button){return button.dataset.targetId===state.selected.id}):0;if("ArrowDown"===event.key||"ArrowUp"===event.key){event.preventDefault();const next="ArrowDown"===event.key?(current+1)%buttons.length:(current-1+buttons.length)%buttons.length;state.selected=getTargetById(buttons[next].dataset.targetId),showSuggestions(els.input.value)}else"Enter"===event.key&&state.selected?(event.preventDefault(),submitSelection()):"Escape"===event.key&&hideSuggestions()}),els.suggestions.addEventListener("click",function(event){const button=event.target.closest("[data-target-id]");var target,fillInput;button&&(target=getTargetById(button.dataset.targetId),fillInput=!0,state.selected=target,fillInput&&(els.input.value=target.name),els.submit.disabled=state.solved,hideSuggestions(),submitSelection())}),document.addEventListener("click",function(event){event.target.closest(".briefing-search-wrap")||hideSuggestions()}),els.share.addEventListener("click",shareResult),els.practice.addEventListener("click",function(){"daily"===state.mode?function(){const candidates=state.data.targets.filter(function(target){return target.id!==state.target.id}),random=candidates[Math.floor(Math.random()*candidates.length)];els.input.value="",hideSuggestions(),state.mode="practice",state.target=random,state.guesses=[],state.solved=!1,state.selected=null,state.revealLatest=!1,els.date.textContent="Practice mode · daily progress saved",els.date.removeAttribute("datetime"),els.practice.textContent="Return to daily dossier",render(),els.input.focus()}():(els.input.value="",hideSuggestions(),state.mode="daily",state.dateKey=utcDateKey(),state.target=state.data.targets[stableIndex(state.dateKey,state.data.targets.length)],state.guesses=[],state.solved=!1,state.selected=null,state.revealLatest=!1,restoreDailyDossier(),els.date.textContent=humanDate(state.dateKey)+" · resets 00:00 UTC",els.date.dateTime=state.dateKey,els.practice.textContent="Open practice dossier",render(),els.input.focus())})}function start(data){state.data=data,state.dateKey=utcDateKey(),state.target=data.targets[stableIndex(state.dateKey,data.targets.length)],Object.assign(els,{date:byId("briefing-date"),status:byId("briefing-status"),form:byId("briefing-form"),input:byId("briefing-input"),submit:byId("briefing-submit"),suggestions:byId("briefing-suggestions"),rows:byId("briefing-rows"),empty:byId("briefing-empty"),result:byId("briefing-result"),resultAvatar:byId("briefing-result-avatar"),resultHeading:byId("briefing-result-heading"),resultCopy:byId("briefing-result-copy"),watch:byId("briefing-watch"),source:byId("briefing-source"),share:byId("briefing-share"),practice:byId("briefing-practice")}),els.date.textContent=humanDate(state.dateKey)+" · resets 00:00 UTC",els.date.dateTime=state.dateKey,restoreDailyDossier(),bindEvents(),render()}fetch("/assets/data/agent-intel.json",{cache:"no-cache"}).then(function(response){if(!response.ok)throw new Error("The dossier index is unavailable.");return response.json()}).then(function(data){if(!data.targets||!data.targets.length)throw new Error("The dossier index is empty.");start(data)}).catch(function(){const status=byId("briefing-status");status&&(status.innerHTML="Dossier status<strong>Unavailable</strong>");const empty=byId("briefing-empty");empty&&(empty.textContent="The dossier index could not be loaded. Please refresh and try again.")})}();