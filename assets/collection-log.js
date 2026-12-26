(() => {
  const get = id => document.getElementById('log-' + id);
  const key = 'raigulus.lore.recordings.v1';
  const groups = [...document.querySelectorAll('.log-set')].map(el => ({
    el, title: el.querySelector('summary').firstChild.textContent.toLowerCase(),
    inputs: [...el.querySelectorAll('[data-record]')]
  }));
  const inputs = groups.flatMap(g => g.inputs);
  const unavailable = () => get('status').textContent = 'Storage unavailable. Changes will only last until this page closes.';
  function load() {
    try {
      const saved = new Set(JSON.parse(localStorage.getItem(key) || '[]'));
      inputs.forEach(box => box.checked = saved.has(box.dataset.record));
    } catch { unavailable(); }
  }
  function openCollection() {
    const group = groups.find(g => g.el.id === location.hash.slice(1));
    if (!group) return;
    get('game').value = get('state').value = get('query').value = '';
    render();
    group.el.open = true;
    group.el.scrollIntoView({block:'start'});
  }
  const normalize = text => text.toLowerCase().replace(/[’']/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
  function render() {
    let total = 0, found = 0, shown = 0;
    const query = normalize(get('query').value);
    const state = get('state').value;
    for (const {el, title, inputs} of groups) {
      const game = get('game').value;
      const active = !game || el.dataset.game === game;
      let count = 0, matches = 0;
      for (const box of inputs) {
        const label = box.parentElement;
        if (box.checked) count++;
        label.hidden = !(normalize(title + " " + label.textContent).includes(query)) ||
          (state === 'done' && !box.checked) || (state === 'missing' && box.checked);
        if (!label.hidden) matches++;
      }
      el.querySelector('small').textContent = count + ' / ' + inputs.length;
      el.hidden = !active || !matches;
      if (query) el.open = !el.hidden;
      if (active) { total += inputs.length; found += count; shown += matches; }
    }
    get('count').textContent = found + ' / ' + total + ' collected \u00b7 ' + shown + ' matching';
    get('bar').max = total;
    get('bar').value = found;
  }
  load();
  inputs.forEach(box => {
    box.disabled = false;
    box.addEventListener('change', () => {
      try { localStorage.setItem(key, JSON.stringify(inputs.filter(b => b.checked).map(b => b.dataset.record))); }
      catch { unavailable(); }
      render();
    });
  });
  for (const id of ['query','game','state']) get(id).addEventListener('input', render);
  window.addEventListener('storage', e => { if (e.key === key) { load(); render(); } });
  render();
  openCollection();
  window.addEventListener('hashchange', openCollection);
})();
