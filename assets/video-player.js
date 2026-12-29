(() => {
  "use strict";
  document.querySelectorAll(".video-facade[data-video-id]").forEach(facade => {
    const button = facade.querySelector(".video-facade-button");
    const id = facade.dataset.videoId || "";
    if (!button || !/^[A-Za-z0-9_-]{11}$/.test(id)) return;

    button.addEventListener("click", () => {
      // Cross-origin frames can fire load even for blocked pages. Always offer
      // the direct link after a play request, outside the clipped video box.
      const help = document.createElement("p");
      help.className = "video-playback-help";
      const link = document.createElement("a");
      link.className = "tag-chip";
      link.href = "https://www.youtube.com/watch?v=" + id;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Watch on YouTube ↗";
      link.setAttribute("aria-label", "Watch on YouTube (opens in a new tab)");
      help.append("Video not playing? ", link);
      facade.after(help);

      const iframe = document.createElement("iframe");
      iframe.className = "video-facade-player";
      iframe.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&rel=0";
      iframe.title = facade.dataset.videoTitle || "YouTube video player";
      iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
      iframe.referrerPolicy = "strict-origin-when-cross-origin";
      iframe.allowFullscreen = true;
      facade.replaceChildren(iframe);
      iframe.focus();
    }, { once: true });
  });
})();
