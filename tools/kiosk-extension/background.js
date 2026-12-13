// If an app page can't load (no internet, wrong address, server down), the
// browser shows its own error page, where the Home button can't appear.
// Instead, go straight back to the head unit's Apps screen with a message.
const HEAD_UNIT = "http://localhost:8080/";

chrome.webNavigation.onErrorOccurred.addListener((d) => {
  if (d.frameId !== 0) return;                       // only whole-page failures
  if (d.error === "net::ERR_ABORTED") return;        // user moved on, or a download
  let host = "";
  try { host = new URL(d.url).host; } catch (e) {}
  if (host === "localhost:8080" || host === "127.0.0.1:8080") return;
  const q = new URLSearchParams({ failed: host, why: d.error || "" });
  chrome.tabs.update(d.tabId, { url: `${HEAD_UNIT}?${q}#apps` });
});

// Video only in Park: pages ask here (the head unit's own address can't be
// fetched from a web page directly) whether video is allowed right now.
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  if (!msg || msg.q !== "drive") return;
  fetch(HEAD_UNIT + "api/drive", { cache: "no-store" })
    .then((r) => r.json()).then(reply)
    .catch(() => reply(null));            // head unit not answering: leave the page alone
  return true;                            // reply comes later
});
