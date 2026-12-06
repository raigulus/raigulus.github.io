(function () {
  const timers = document.querySelectorAll("[data-special-vendor]");
  if (!timers.length) return;

  const hour = 60 * 60 * 1000;
  const monday = Date.UTC(2026, 11, 7);
  const cycle = 56 * hour;
  const localTime = new Intl.DateTimeFormat(undefined, {
    weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZoneName: "short"
  });

  function update() {
    const now = Date.now();
    const elapsed = ((now - monday) % cycle + cycle) % cycle;
    const open = elapsed < 24 * hour;
    const next = new Date(now - elapsed + (open ? 24 * hour : cycle));
    const seconds = Math.ceil((next - now) / 1000);
    const countdown = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
      .map(value => String(value).padStart(2, "0")).join(":");
    for (const timer of timers) {
      timer.dateTime = next.toISOString();
      timer.textContent = `${open ? "Open, closes in" : "Closed, opens in"} ${countdown} · ${localTime.format(next)}`;
      timer.hidden = false;
    }
  }

  update();
  setInterval(update, 1000);
}());
