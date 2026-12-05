(function () {
  const timers = document.querySelectorAll("[data-reset-hour]");
  const localTime = new Intl.DateTimeFormat(undefined, {
    weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZoneName: "short"
  });

  function nextReset(now, hour, weekday) {
    const reset = new Date(now);
    reset.setUTCHours(hour, 0, 0, 0);
    if (weekday === undefined) {
      if (reset <= now) reset.setUTCDate(reset.getUTCDate() + 1);
    } else {
      const days = (Number(weekday) - reset.getUTCDay() + 7) % 7;
      reset.setUTCDate(reset.getUTCDate() + (days === 0 && reset <= now ? 7 : days));
    }
    return reset;
  }

  function countdown(ms) {
    const total = Math.ceil(ms / 1000);
    const days = Math.floor(total / 86400);
    const units = [Math.floor(total / 3600) % 24, Math.floor(total / 60) % 60, total % 60];
    return (days ? days + "d " : "") + units.map(function (unit) {
      return String(unit).padStart(2, "0");
    }).join(":");
  }

  function tick() {
    const now = new Date();
    for (const timer of timers) {
      const reset = nextReset(now, Number(timer.dataset.resetHour), timer.dataset.resetWeekday);
      const timestamp = reset.toISOString();
      if (timer.dateTime !== timestamp) timer.dateTime = timestamp;
      timer.textContent = countdown(reset - now) + " · " + localTime.format(reset);
      timer.hidden = false;
    }
  }

  tick();
  setInterval(tick, 1000);
}());
