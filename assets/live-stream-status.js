(function () {
  const panel = document.getElementById("stream-now");
  const link = document.getElementById("stream-watch");
  const maxAge = 3 * 60 * 60 * 1000;
  let validUntil = 0;

  const screen = document.getElementById("live-screen");
  let current = "", dismissed = "";
  function play(twitch) {
    const frame = document.createElement("iframe");
    frame.title = "Raigulus live on " + (twitch ? "Twitch" : "YouTube");
    frame.allow = "autoplay; fullscreen; picture-in-picture";
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    frame.className = twitch ? "twitch" : "youtube";
    frame.src = twitch
      ? "https://player.twitch.tv/?channel=raigulus&parent=" + location.hostname + "&autoplay=true&muted=true"
      : "https://www.youtube-nocookie.com/embed/" + current + "?autoplay=1&mute=1&playsinline=1";
    screen.replaceChildren(frame);
    document.getElementById("live-switch").textContent = twitch ? "Back to YouTube" : "Watch here on Twitch";
  }
  if (screen) {
    try { dismissed = sessionStorage.getItem("rg-live-closed"); } catch {}
    document.getElementById("live-close").onclick = function () {
      dismissed = current;
      try { sessionStorage.setItem("rg-live-closed", current); } catch {}
      hide();
    };
    document.getElementById("live-switch").onclick = function () {
      if (screen.clientWidth >= 400) play(!screen.querySelector(".twitch"));
    };
    new ResizeObserver(function () {
      if (screen.clientWidth < 400 && screen.querySelector(".twitch")) play(false);
    }).observe(screen);
  }

  function hide() {
    current = "";
    if (screen) screen.replaceChildren();
    panel.hidden = true;
    link.removeAttribute("href");
  }

  function refresh() {
    fetch("/assets/data/live-stream-status.json", {cache: "no-cache", signal: AbortSignal.timeout(15000)})
      .then(function (response) {
        if (!response.ok) throw new Error("Stream status unavailable");
        return response.json();
      })
      .then(function (data) {
        const updated = Date.parse(data.updated_at);
        const now = Date.now();
        const fresh = Number.isFinite(updated) && now >= updated && now - updated < maxAge;
        if (!fresh || typeof data.video_id !== "string" || !/^[\w-]{11}$/.test(data.video_id)) {
          validUntil = 0;
          hide();
          return;
        }
        if (screen && dismissed === data.video_id) return hide();
        link.href = "https://www.youtube.com/watch?v=" + data.video_id;
        validUntil = updated + maxAge;
        panel.hidden = false;
        if (screen && current !== data.video_id) {
          current = data.video_id;
          const consent = document.createElement("button");
          consent.type = "button";
          consent.textContent = "Play live on YouTube · This loads an external player and may set cookies.";
          consent.onclick = () => play(false);
          screen.replaceChildren(consent);
        }
      })
      .catch(function () {
        if (Date.now() >= validUntil) hide();
      });
  }
  refresh();
  setInterval(refresh, 120000);
}());
