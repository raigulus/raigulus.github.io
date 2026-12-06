(function () {
  const panel = document.getElementById("stream-now");
  const link = document.getElementById("stream-watch");
  const maxAge = 3 * 60 * 60 * 1000;
  let validUntil = 0;

  function hide() {
    panel.hidden = true;
    link.removeAttribute("href");
  }

  function refresh() {
    fetch("/assets/data/live-stream-status.json", {cache: "no-cache"})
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
        link.href = "https://www.youtube.com/watch?v=" + data.video_id;
        validUntil = updated + maxAge;
        panel.hidden = false;
      })
      .catch(function () {
        if (Date.now() >= validUntil) hide();
      });
  }
  refresh();
  setInterval(refresh, 120000);
}());
