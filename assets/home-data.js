fetch("/assets/data/landing-data.json", { cache: "no-store" })
  .then(function (response) {
    if (!response.ok) throw new Error("Landing data unavailable");
    return response.json();
  })
  .then(function (data) {
    function setText(field, value) {
      document.querySelectorAll('[data-dynamic="' + field + '"]').forEach(function (element) {
        element.textContent = value;
      });
    }

    var dot = document.getElementById("home-status-dot");
    if (dot && !data.server.operational) dot.classList.add("down");
    setText("version", data.latest_patch.version || "Y8S4");
    setText("guide-count", String(data.stats.patches).padStart(2, "0"));
    setText("exotics-count", String(data.stats.exotics));
    setText("total-guides", String(data.stats.total_guides));

    var activeRotation = new Date(Date.now() - 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
    if (data.loot.active && data.loot.date === activeRotation) {
      setText("loot-status", "Loot today: " + data.loot.mission_count + " missions · " + data.loot.vendor_count + " vendor");
      var lootStatus = document.querySelector('[data-dynamic="loot-status"]');
      if (lootStatus) lootStatus.classList.add("is-live");

      var nextCheck = Date.parse(data.next_reset_utc);
      if (Number.isFinite(nextCheck) && nextCheck > Date.now()) {
        var time = new Intl.DateTimeFormat("en", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "UTC" });
        setText("loot-next", "Daily game reset at " + time.format(nextCheck) + " UTC");
      }
    }

    if (data.discord_members > 0) setText("discord-members", data.discord_members.toLocaleString() + " members");
  })
  .catch(function () {});
