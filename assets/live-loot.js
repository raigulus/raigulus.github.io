(function () {
  "use strict";

  function fetchJson(url) {
    return fetch(url, { cache: "no-cache" }).then(function (response) {
      if (!response.ok) throw new Error("Data unavailable");
      return response.json();
    });
  }

  const snapshots = document.querySelectorAll("[data-live-loot-hub]");

  function updateRows(table, rows, left, right, fallback) {
    if (!table || !Array.isArray(rows)) return;
    const items = rows.length ? rows : [fallback];
    table.replaceChildren(...items.map(function (item) {
      const row = document.createElement("tr");
      const heading = document.createElement("th");
      const cell = document.createElement("td");
      heading.textContent = item[left] || fallback[left];
      cell.textContent = (item[right] || fallback[right]) + (item.note ? " - " + item.note : "");
      row.append(heading, cell);
      return row;
    }));
  }

  function refreshLoot() {
    fetchJson("/assets/data/escalation-target-loot.json").then(function (data) {
      const checked = data.last_checked || data.last_updated || data.fetched_at;
      if (!checked || !Array.isArray(data.missions)) return;
      const activeRotation = new Date(Date.now() - 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
      let status = data.status || "pending";
      let note = data.snapshot_note;
      if (status === "ok" && data.date && data.date < activeRotation) {
        status = "pending";
        note = "The game has reset. The table shows the last available rotation.";
      }
      snapshots.forEach(function (snapshot) {
        const previousCheck = snapshot.dataset.liveLootChecked;
        const values = {
          date: data.date || "Current target loot date",
          rotation: data.rotation || "Weekly mission rotation",
          status: status,
          last_checked: checked,
          last_updated: data.last_updated,
          next_expected_update: data.next_expected_update || "After 08:00 UTC, when the source publishes",
          snapshot_note: note
        };
        snapshot.querySelectorAll("[data-loot-field]").forEach(function (field) {
          const value = values[field.dataset.lootField];
          field.textContent = value || "";
          field.closest("tr").hidden = !value;
        });
        if (previousCheck === checked) return;
        updateRows(snapshot.querySelector("[data-loot-missions]"), data.missions, "mission", "loot", {
          mission: "Snapshot", loot: "Waiting for the first automated source check."
        });
        updateRows(snapshot.querySelector("[data-loot-caches]"), data.vendor_caches || [], "type", "item", {
          type: "Vendor Caches", item: "Waiting for the first automated source check."
        });
        const highlights = snapshot.querySelector("[data-loot-highlights]");
        if (highlights) {
          const vendors = data.vendor_highlights || [];
          highlights.hidden = !vendors.length;
          if (vendors.length) updateRows(highlights.querySelector("tbody"), vendors, "vendor", "item", {
            vendor: "Vendor", item: "Pending"
          });
        }
        snapshot.dataset.liveLootChecked = checked;
      });
    }).catch(function () { /* Keep the last available snapshot. */ });
  }

  if (snapshots.length) {
    refreshLoot();
    window.setInterval(function () { if (!document.hidden) refreshLoot(); }, 300000);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) refreshLoot(); });
  }

  const runLinks = document.querySelectorAll("[data-run-link]");
  if (runLinks.length) {
    fetchJson("/assets/data/videos.json").then(function (videos) {
      runLinks.forEach(function (entry) {
        const words = entry.dataset.runKeywords.split("|");
        const match = videos.find(function (video) {
          const description = [video.title, video.mission, video.summary].join(" ").toLowerCase().replace(/dcd hq\b/g, "dcd headquarters").replace(/\btier[- ]+4\b/g, "tier 4");
          return words.every(function (word) { return description.includes(word); });
        });
        if (!match) return;
        const url = new URL(match.url, location.origin);
        if (url.origin !== location.origin && url.origin !== "https://raigulus.github.io") return;
        entry.querySelector("a").href = url.pathname;
        entry.hidden = false;
      });
    }).catch(function () { /* The run link appears when the public archive includes it. */ });
  }
}());
