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

  function updateMissionCards(list, missions, config) {
    if (!missions.length) {
      const empty = document.createElement("li");
      empty.className = "loot-board-empty";
      empty.textContent = "Waiting for the first source check.";
      list.replaceChildren(empty);
      return;
    }
    const cards = missions.map(function (item) {
      const mission = item.mission || "Mission";
      const loot = item.loot || "Pending";
      const key = mission.toLowerCase().replace(/&/g, " and ").replace(/\s+/g, " ").trim();
      const guide = Object.hasOwn(config.missions, key) ? config.missions[key] : null;
      const slot = loot.toLowerCase();
      const icon = Object.hasOwn(config.slots, slot) ? config.slots[slot] : "backpack";
      const card = document.createElement("li");
      card.className = "loot-mission-card";

      const art = document.createElement("div");
      art.className = "loot-card-art";
      if (guide && guide.image) {
        const image = new Image(320, 180);
        image.src = guide.image;
        image.alt = mission + " mission video preview";
        image.decoding = "async";
        art.append(image);
      }

      const content = document.createElement("div");
      content.className = "loot-card-content";
      const title = document.createElement("h3");
      title.textContent = mission;
      const target = document.createElement("p");
      target.className = "loot-card-target";
      const targetIcon = new Image(22, 22);
      targetIcon.src = "/assets/img/build-maker/empty-" + icon + ".png";
      targetIcon.alt = "";
      target.append(targetIcon, loot);
      content.append(title, target);
      if (guide) {
        const actions = document.createElement("div");
        actions.className = "loot-card-actions";
        const links = [[guide.url, guide.label]];
        if (guide.build_url) links.push([guide.build_url, "Open Bluescreen build"]);
        links.forEach(function ([url, label]) {
          const link = document.createElement("a");
          link.className = "loot-card-link";
          if (typeof url !== "string") return;
          const video = /^https:\/\/youtu\.be\/([\w-]{11})\?t=(\d{1,6})$/.exec(url);
          if (video) {
            const watch = new URL("https://youtu.be/");
            watch.pathname = video[1];
            watch.searchParams.set("t", video[2]);
            link.href = watch.href;
          } else if (/^\/division-2\/(?:videos\/[a-z0-9-]+\/|build-maker\/#[\w=-]+)$/.test(url)) {
            const local = new URL(window.location.origin);
            const [path, hash] = url.split("#");
            local.pathname = path;
            if (hash) local.hash = hash;
            link.href = local.href;
          } else {
            return;
          }
          link.setAttribute("aria-label", label + " for " + mission);
          const arrow = document.createElement("span");
          arrow.setAttribute("aria-hidden", "true");
          arrow.textContent = "â†’";
          link.append(label, " ", arrow);
          actions.append(link);
        });
        content.append(actions);
      }
      card.append(art, content);
      return card;
    });
    list.replaceChildren(...cards);
  }

  function refreshLoot() {
    fetchJson("/assets/data/escalation-target-loot.json").then(function (data) {
      if (data && Array.isArray(data.missions)) document.dispatchEvent(new CustomEvent("rg-loot", {detail:data}));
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
        const board = snapshot.querySelector("[data-loot-board-config]");
        const config = board ? JSON.parse(board.textContent) : null;
        const state = snapshot.querySelector("[data-loot-status]");
        if (state) state.dataset.lootStatus = status;
        const values = {
          date: data.date || "Current target loot date",
          rotation: data.rotation || "Weekly mission rotation",
          status: status,
          freshness: config ? (config.statuses[status] || config.statuses.pending) : status,
          last_checked: checked,
          last_updated: data.last_updated,
          next_expected_update: data.next_expected_update || "After 08:00 UTC, when the source publishes",
          snapshot_note: note
        };
        snapshot.querySelectorAll("[data-loot-field]").forEach(function (field) {
          const value = values[field.dataset.lootField];
          if (field.textContent !== (value || "")) field.textContent = value || "";
          const row = field.closest("tr");
          if (row) row.hidden = !value;
          else if (field.dataset.lootField === "snapshot_note") field.hidden = !value || status === "ok";
        });
        if (previousCheck === checked) return;
        const cards = snapshot.querySelector("[data-loot-mission-cards]");
        if (cards && config) updateMissionCards(cards, data.missions, config);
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
