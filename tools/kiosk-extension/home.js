// A round chrome Home button in the bottom-left corner of every app page,
// so YouTube, Teams and the rest always have a way back to the head unit.
(() => {
  if (window.top !== window || document.getElementById("d2-home")) return;
  if (/^(localhost|127\.0\.0\.1):8080$/.test(location.host)) return;  // the head unit itself
  const host = document.createElement("div");
  host.id = "d2-home";
  const root = host.attachShadow({ mode: "closed" });
  root.innerHTML = `
    <style>
      button { position: fixed; left: 18px; bottom: 18px; z-index: 2147483647; width: 76px; height: 76px;
        border-radius: 50%; border: 0; padding: 4px; cursor: pointer;
        background: linear-gradient(180deg,#f5f7f9 0%,#c3cad2 34%,#4a5058 50%,#c3cad2 66%,#f5f7f9 100%);
        box-shadow: 0 10px 24px #000000b3; }
      span { display: grid; place-items: center; width: 100%; height: 100%; border-radius: 50%;
        background: #0e0f12; color: #f1ead9; }
      svg { width: 34px; height: 34px; fill: none; stroke: currentColor; stroke-width: 2;
        stroke-linecap: round; stroke-linejoin: round; }
      button:active span { background: #23262c; }
    </style>
    <button aria-label="Home"><span><svg viewBox="0 0 24 24">
      <path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/></svg></span></button>`;
  root.querySelector("button").addEventListener("click", () => {
    location.href = "http://localhost:8080/#apps";
  });
  document.documentElement.appendChild(host);
})();

// Home Assistant: keep the left sidebar hidden so dashboards fill the screen,
// like a wall tablet. This uses Home Assistant's own "always hidden" sidebar
// setting for this browser only; your tablets and other devices are unchanged.
// A small menu button stays in the header if you ever need the sidebar.
(() => {
  if (window.top !== window) return;
  let tries = 0;
  const t = setInterval(() => {
    if (document.querySelector("home-assistant")) {
      clearInterval(t);
      let current = null;
      try { current = localStorage.getItem("dockedSidebar"); } catch (e) { return; }
      if (current !== '"always_hidden"') {
        localStorage.setItem("dockedSidebar", '"always_hidden"');
        location.reload();
      }
    } else if (++tries > 20) {
      clearInterval(t);   // not a Home Assistant page
    }
  }, 500);
})();

// Video only in Park: on a video app (YouTube, Netflix, Plex, Teams), check
// every 2 seconds and go back to the head unit if video isn't allowed now.
(() => {
  if (window.top !== window) return;
  if (/^(localhost|127\.0\.0\.1):8080$/.test(location.host)) return;
  const check = () => {
    try {
      chrome.runtime.sendMessage({ q: "drive" }, (d) => {
        if (chrome.runtime.lastError || !d || !d.locked) return;
        const host = location.hostname;
        const isVideo = (d.video_hosts || []).some((h) => { const base = h.replace(/^www\./, ""); return host === h || host === base || host.endsWith("." + base); });
        if (isVideo) {
          const q = new URLSearchParams({ blocked: d.reason || "locked" });
          location.href = `http://localhost:8080/?${q}#apps`;
        }
      });
    } catch (e) { /* extension reloaded */ }
  };
  check();
  setInterval(check, 2000);
})();
