'use strict';
const eventZone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
const zones = new Set([eventZone, 'UTC', ...(Intl.supportedValuesOf?.('timeZone') || [
  'America/Los_Angeles','America/New_York','America/Sao_Paulo','Europe/London',
  'Europe/Berlin','Asia/Kolkata','Asia/Tokyo','Australia/Sydney'
])]);
for (const form of document.querySelectorAll('#alerts form[data-game]')) {
  const division = form.dataset.game === 'division';
  const output = form.querySelector('output');
  if (division) {
    const list = form.querySelector('.targets');
    fetch('/assets/data/rotation-history.json').then(r=>r.json()).then(data=>{
      const names = [...new Set(Object.values(data.loot).flat(2))].filter(n=>n && n!=='Pending').sort();
      if (!names.length) throw Error();
      list.replaceChildren();
      for (const name of names) {
        const label=document.createElement('label');
        label.className='pick';
        const box=document.createElement('input');
        box.type='checkbox';
        box.value=name;
        label.append(box,name);
        list.append(label);
      }
      list.addEventListener('change',()=>{
        const count=list.querySelectorAll(':checked').length;
        form.querySelector('.count').textContent=count ? count+'/25 selected. Saving replaces your list.' : 'No targets selected. Saving keeps your existing list.';
      });
    }).catch(()=>{list.textContent='Could not load targets. Try Loot Today below.'});
  }
  const zone = form.querySelector('.zone');
  const clock = form.querySelector('.clock');
  const key = 'edi.zone.' + form.dataset.game;
  for (const name of zones) {
    zone.add(new Option(name.replaceAll('_',' ') + (name === eventZone ? ' (device)' : ''), name));
  }
  try {
    const saved = localStorage.getItem(key);
    if (zones.has(saved)) zone.value = saved;
  } catch {}
  const mode = form.querySelector('.mode');
  const lead = form.querySelector('.lead');
  const timing = form.querySelector('.timing');
  timing.insertAdjacentHTML('beforeend',`
    <label>Daily time<input type="time" class="daily" value="09:00"></label>
    <label>Quiet hours<select class="quiet"><option value="none">Off</option><option value="custom">Custom</option></select></label>
    <label>From<input type="time" class="from" value="22:00"></label>
    <label>Until<input type="time" class="until" value="08:00"></label>`);
  const [dailyTime,from,until]=timing.querySelectorAll('input');
  const quiet=timing.querySelector('.quiet');
  function update() {
    const daily = mode.value === 'daily';
    if (lead) lead.parentElement.hidden = daily;
    dailyTime.parentElement.hidden = !daily;
    from.parentElement.hidden = until.parentElement.hidden = quiet.value==='none';
    const time = new Intl.DateTimeFormat('en-GB',{timeZone:zone.value,hour:'2-digit',minute:'2-digit'}).format(new Date());
    clock.textContent = 'Now ' + time + ' · All times below are local';
  }
  zone.addEventListener('change', () => {
    try { localStorage.setItem(key, zone.value); } catch {}
    update();
  });
  setInterval(update, 30000);
  form.addEventListener('change',()=>{output.textContent='';update()});
  update();
  form.addEventListener('submit', e => {
    const stop = e.submitter?.value === 'off';
    const topics = Array.from(form.querySelectorAll('input:checked'), el => el.value);
    if (!stop && !division && !topics.length) {
      e.preventDefault();
      form.querySelector('output').textContent = 'Select at least one reminder.';
      return;
    }
    const fail=message=>{e.preventDefault();output.textContent=message};
    const custom=!stop && quiet.value==='custom';
    const daily=!stop && mode.value==='daily';
    const [a,b,t]=[from,until,dailyTime].map(el=>el.value.replace(':',''));
    if (custom && (!a||!b||a===b)) return fail('Choose different start and end times.');
    if (daily && !t) return fail('Choose a daily time.');
    if (daily && custom && (a<b ? t>=a && t<b : t>=a || t<b)) return fail('Choose a daily time outside quiet hours.');
    if (!stop && topics.length>25) return fail('Select up to 25 targets.');
    const q=custom?a+'-'+b:'none';
    const delivery=daily?'daily@'+t:'now';
    form.elements.targets.value=division ?
      (stop?'off':['division',zone.value,q,delivery,form.querySelector('.weekly').value,topics.join('|')].join(':')) :
      ['events',form.dataset.game,stop?'off':topics.join(','),lead.value,q,delivery,zone.value].join(':');
    form.elements.namedItem('action').value=division && stop?'off':'save';
  });
  for (const button of form.querySelectorAll('button')) button.disabled = false;
}
const weeklyForm=document.getElementById('week-form');
if(weeklyForm){
  weeklyForm.addEventListener('change',()=>{weeklyForm.querySelector('output').textContent='';});
  const zone=document.getElementById('week-zone');
  for(const name of zones)zone.add(new Option(name.replaceAll('_',' '),name));
  zone.value=eventZone;
  weeklyForm.addEventListener('submit',e=>{
    const off=e.submitter?.value==='off';
    const choices=Array.from(weeklyForm.querySelectorAll('input:checked'),x=>x.value);
    const clock=document.getElementById('week-time').value.replace(':','');
    const day=document.getElementById('week-day').value;
    if(!off&&(!choices.length||clock.length!==4||!zone.value)){
      e.preventDefault();
      weeklyForm.querySelector('output').textContent='Choose a topic, delivery time and time zone.';
      return;
    }
    weeklyForm.elements.targets.value=off?'brief:off':['brief',day,clock,zone.value,choices.join(',')].join(':');
  });
  weeklyForm.querySelectorAll('button').forEach(b=>b.disabled=false);
}
