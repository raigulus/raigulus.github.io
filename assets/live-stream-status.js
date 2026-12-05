(function () {
  const panel = document.getElementById("stream-now");
  const link = document.getElementById("stream-watch");
  function refresh() {
    fetch("/assets/data/live-stream-status.json", {cache: "no-cache"})
      .then(function (response) {
        if (!response.ok) throw new Error("Stream status unavailable");
        return response.json();
      })
      .then(function (data) {
        const updated = Date.parse(data.updated_at);
        const fresh = Number.isFinite(updated) && Date.now() - updated < 3 * 60 * 60 * 1000;
        if (!fresh || typeof data.video_id !== "string" || !/^[\w-]{11}$/.test(data.video_id)) {
          panel.hidden = true;
          link.removeAttribute("href");
          return;
        }
        link.href = "https://www.youtube.com/watch?v=" + data.video_id;
        panel.hidden = false;
      })
      .catch(function () {});
  }
  refresh();
  setInterval(refresh, 120000);
}());
