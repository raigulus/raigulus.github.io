'use strict';
const eventZone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
document.getElementById('zone').textContent = 'Reminder time zone · ' + eventZone;
for (const form of document.querySelectorAll('#alerts form[data-game]')) {
  const mode = form.querySelector('.mode');
  const lead = form.querySelector('.lead');
  const quiet = form.querySelector('.quiet');
  function update() {
    lead.disabled = quiet.disabled = mode.value === 'daily';
  }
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
    form.elements.targets.value = ['events',form.dataset.game,stop?'off':topics.join(','),lead.value,quiet.value,mode.value,eventZone].join(':');
  });
  for (const button of form.querySelectorAll('button')) button.disabled = false;
}
