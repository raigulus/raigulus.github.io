'use strict';
const eventZone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
const zones = new Set([eventZone, 'UTC', ...(Intl.supportedValuesOf?.('timeZone') || [
  'America/Los_Angeles','America/New_York','America/Sao_Paulo','Europe/London',
  'Europe/Berlin','Europe/Istanbul','Asia/Kolkata','Asia/Tokyo','Australia/Sydney'
])]);
for (const form of document.querySelectorAll('#alerts form[data-game]')) {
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
  const quiet = form.querySelector('.quiet');
  function update() {
    const daily = mode.value === 'daily';
    lead.disabled = quiet.disabled = daily;
    const time = new Intl.DateTimeFormat('en-GB',{timeZone:zone.value,hour:'2-digit',minute:'2-digit'}).format(new Date());
    clock.textContent = 'Now ' + time + ' · ' + (daily ? 'Daily preview at 09:00' : 'Quiet hours use this time zone');
  }
  zone.addEventListener('change', () => {
    try { localStorage.setItem(key, zone.value); } catch {}
    update();
  });
  setInterval(update, 30000);
  mode.addEventListener('change', update);
  update();
  form.addEventListener('submit', e => {
    const stop = e.submitter?.value === 'off';
    const topics = Array.from(form.querySelectorAll('input:checked'), el => el.value);
    if (!stop && !topics.length) {
      e.preventDefault();
      form.querySelector('output').textContent = 'Select at least one reminder.';
      return;
    }
    form.elements.targets.value = ['events',form.dataset.game,stop?'off':topics.join(','),lead.value,mode.value==='daily'?'none':quiet.value,mode.value,zone.value].join(':');
  });
  for (const button of form.querySelectorAll('button')) button.disabled = false;
}
