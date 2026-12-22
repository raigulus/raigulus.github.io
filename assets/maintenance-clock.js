(() => {
  const box = document.getElementById('return-time');
  fetch('/assets/data/division-2-maintenance.json',{cache:'no-store'})
    .then(r => r.ok ? r.json() : null).then(data => {
      const end = Date.parse(data?.end_utc);
      if (!Number.isFinite(end) || end <= Date.now()) return;
      function tick() {
        const minutes = Math.ceil((end-Date.now())/60000);
        if (minutes <= 0) {
          box.textContent = 'The scheduled window has ended. Check platform status for confirmation.';
          return;
        }
        box.textContent = 'Scheduled end in your time zone · '+new Date(end).toLocaleString()+' · '+Math.floor(minutes/60)+'h '+minutes%60+'m left';
        setTimeout(tick, Math.min(60000,end-Date.now()));
      }
      tick();
    }).catch(() => {});
})();
