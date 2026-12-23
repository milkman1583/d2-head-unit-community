// Head unit interface. Plain JavaScript, no build step: edit and reload.
const $ = (id) => document.getElementById(id);

// Fit the 1280x720 layout on smaller screens (the 7-inch is 1024x600): shrink
// everything evenly instead of cutting off the right side. Bigger screens stay 1:1.
function fitScreen() {
  const z = Math.min(1, innerWidth / 1280, innerHeight / 720);
  document.documentElement.style.zoom = z < 0.99 ? String(z) : "";
  const app = $("app");
  if (app) app.style.height = z < 0.99 ? `${innerHeight / z}px` : "";
}
fitScreen();
addEventListener("resize", fitScreen);
const api = async (path, opts = {}) => {
  const r = await fetch(path, opts);
  if (!r.ok) throw new Error(`${r.status} ${path}`);
  return r.headers.get("content-type")?.includes("json") ? r.json() : r;
};
const post = (path, body) => api(path, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: body ? JSON.stringify(body) : undefined,
});
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtTime = (s) => {
  s = Math.max(0, Math.floor(s || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
};
const khz = (r) => (r / 1000).toFixed(r % 1000 ? 1 : 0) + " kHz";
const artUrl = (file) => "/api/art?file=" + encodeURIComponent(file);

// ---------------------------------------------------------------- startup
// Grille bars light up, then the owner's emblem fades in. The screen stays at
// least boot.min_seconds, then fades to the interface.
const bootStarted = performance.now();
(async function startup() {
  // Only on a real start, not when coming back from an app.
  try {
    if (sessionStorage.getItem("d2-booted")) { $("boot").remove(); return; }
    sessionStorage.setItem("d2-booted", "1");
  } catch (e) { /* storage unavailable: just show it */ }
  let boot = { min_seconds: 2.6, has_emblem: false, remove_white_edges: true };
  let name = "Head Unit";
  try {
    const cfg = await api("/api/config");
    boot = { ...boot, ...(cfg.boot || {}) };
    name = cfg.name || name;
  } catch (e) { /* backend not up yet: show the name */ }

  let shown = false;
  if (boot.has_emblem) {
    try { await drawEmblem($("boot-emblem"), "/api/emblem?t=" + Date.now(), boot.remove_white_edges); shown = true; }
    catch (e) { console.warn("Emblem image could not be loaded", e); }
  }
  if (shown) $("boot-emblem").classList.remove("hidden");
  else { $("boot-name").textContent = name; $("boot-name").classList.remove("hidden"); }

  const wait = Math.max(0, boot.min_seconds * 1000 - (performance.now() - bootStarted));
  setTimeout(() => {
    $("boot").classList.add("done");
    setTimeout(() => $("boot").remove(), 600);
  }, wait);
})();

// Draws the image onto a canvas. With removeEdges, white that touches the
// picture's outer edge becomes transparent (a flood fill from the border), so a
// logo saved on a white background sits cleanly on black. White areas inside
// the emblem aren't connected to the edge, so they stay.
function drawEmblem(canvas, url, removeEdges) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(1, 1200 / Math.max(img.naturalWidth, img.naturalHeight));
      const w = Math.max(1, Math.round(img.naturalWidth * scale));
      const h = Math.max(1, Math.round(img.naturalHeight * scale));
      canvas.width = w; canvas.height = h;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, w, h);
      if (removeEdges) {
        const data = ctx.getImageData(0, 0, w, h), px = data.data;
        const light = (i) => px[i + 3] > 0 && px[i] > 228 && px[i + 1] > 228 && px[i + 2] > 228;
        const seen = new Uint8Array(w * h), stack = [];
        const push = (x, y) => {
          if (x < 0 || y < 0 || x >= w || y >= h) return;
          const p = y * w + x;
          if (seen[p]) return;
          seen[p] = 1;
          if (light(p * 4)) stack.push(p);
        };
        for (let x = 0; x < w; x++) { push(x, 0); push(x, h - 1); }
        for (let y = 0; y < h; y++) { push(0, y); push(w - 1, y); }
        while (stack.length) {
          const p = stack.pop(), x = p % w, y = (p / w) | 0;
          px[p * 4 + 3] = 0;
          push(x + 1, y); push(x - 1, y); push(x, y + 1); push(x, y - 1);
        }
        // Soften the light fringe left next to removed areas.
        for (let p = 0; p < w * h; p++) {
          const i = p * 4;
          if (px[i + 3] === 0) continue;
          const x = p % w, y = (p / w) | 0;
          const nearGone = (x > 0 && px[i - 1] === 0) || (x < w - 1 && px[i + 7] === 0) ||
            (y > 0 && px[i - w * 4 + 3] === 0) || (y < h - 1 && px[i + w * 4 + 3] === 0);
          if (nearGone) {
            const lum = (px[i] + px[i + 1] + px[i + 2]) / 3;
            if (lum > 180) px[i + 3] = Math.round(px[i + 3] * (255 - lum) / 75);
          }
        }
        ctx.putImageData(data, 0, 0);
      }
      resolve();
    };
    img.onerror = reject;
    img.src = url;
  });
}

// ---------------------------------------------------------------- views
let currentView = "now";
function showView(name) {
  if (name === currentView) {
    if (name === "library") libraryHome();
    return;
  }
  if (currentView === "cameras") stopCameras();
  currentView = name;
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + name));
  document.querySelectorAll(".dock-btn").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  if (name === "library" && !libStack.length) libraryHome();
  if (name === "cameras") startCameras();
}
document.querySelectorAll(".dock-btn").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));
$("clim-chip").addEventListener("click", () => showView("climate"));

// ---------------------------------------------------------------- clock
function tickClock() {
  $("clock").textContent = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}
setInterval(tickClock, 5000); tickClock();

// ---------------------------------------------------------------- now playing
let status = null, statusAt = 0, dragging = false, lastArt = null;

async function pollStatus() {
  try {
    status = await api("/api/status");
    statusAt = performance.now();
    renderStatus();
  } catch (e) {
    setConn("Head unit service offline");
  }
}
setInterval(pollStatus, 1000); pollStatus();

function setConn(text) {
  $("conn-text").textContent = text || "";
  $("conn").classList.toggle("hidden", !text);
}

function renderStatus() {
  const s = status;
  if (!s.connected) { setConn("Music player not running"); $("fmt").classList.add("hidden"); return; }
  setConn("");

  const song = s.song;
  const lib = !s.source || s.source === "library";
  $("np-source").textContent = lib ? "" : " · " + s.source_label;
  $("np-title").textContent = song ? song.title : "Nothing playing";
  $("np-artist").textContent = song ? song.artist : "Pick an album in Library";
  $("np-album").textContent = song ? song.album : "";

  const img = $("np-art"), empty = $("np-art-empty");
  const artSrc = song ? (lib ? artUrl(song.file) : song.art) : null;
  if (song && !artSrc && lastArt !== song.file) {
    lastArt = song.file; img.classList.add("hidden"); empty.classList.remove("hidden");
  } else if (song && artSrc && song.file !== lastArt) {
    lastArt = song.file;
    img.onload = () => { img.classList.remove("hidden"); empty.classList.add("hidden"); };
    img.onerror = () => { img.classList.add("hidden"); empty.classList.remove("hidden"); };
    img.src = artSrc;
  } else if (!song && lastArt !== null) {
    lastArt = null; img.classList.add("hidden"); empty.classList.remove("hidden");
  }

  const playing = s.state === "play";
  $("ico-play").classList.toggle("hidden", playing);
  $("ico-pause").classList.toggle("hidden", !playing);
  $("btn-random").classList.toggle("on", s.random);
  $("btn-repeat").classList.toggle("on", s.repeat);
  // Only the library uses shuffle/repeat here; skip and seek where the source allows it.
  $("btn-random").classList.toggle("hidden", !lib);
  $("btn-repeat").classList.toggle("hidden", !lib);
  document.querySelectorAll('[data-act="next"],[data-act="prev"]').forEach((b) =>
    b.classList.toggle("hidden", !(lib || s.can_skip)));

  // Signal path: what the file is, and what the sound card is really running at.
  const src = s.source_format, out = lib ? s.output_format : null, active = src && s.state !== "stop";
  const lampClass = s.bit_perfect === true ? "is-green" : s.bit_perfect === false ? "is-amber" : "";
  $("fmt").classList.toggle("hidden", !active);
  if (active) {
    $("fmt").querySelector(".lamp").className = "lamp " + (lampClass || "is-green");
    $("fmt-text").textContent = `${khz(src.rate)} · ${src.bits}-bit`;
  }
  let html = "";
  if (active) {
    html += `<div class="readout"><span class="lamp is-green"></span>Source <b>${khz(src.rate)} / ${src.bits}-bit</b>${s.bitrate_kbps ? " · " + s.bitrate_kbps + " kbps" : ""}</div>`;
    if (!lib) {
      html += `<div class="readout"><span class="lamp"></span>Playing through ${esc(s.source_label)}</div>`;
    } else if (out) {
      html += `<div class="readout"><span class="lamp ${lampClass}"></span>Output <b>${esc(out.card)}</b> ${esc(out.format)} ${khz(out.rate)} · ` +
        (s.bit_perfect ? `<span class="good">Bit-perfect</span>` : `<span class="warn">Converted</span>`) + `</div>`;
    } else {
      html += `<div class="readout"><span class="lamp"></span>Output format shows on the Pi (not readable in the VM)</div>`;
    }
  }
  $("np-signal").innerHTML = html;
}

function animateProgress() {
  if (status && status.connected && !dragging) {
    let el = status.elapsed;
    if (status.state === "play") el += (performance.now() - statusAt) / 1000;
    const dur = status.duration || 0;
    setProgress(dur ? Math.min(el, dur) : el, dur);
  }
  requestAnimationFrame(animateProgress);
}
function setProgress(el, dur) {
  const pct = dur ? (el / dur) * 100 : 0;
  $("np-trail").style.width = pct + "%";
  $("np-needle").style.left = pct + "%";
  $("np-elapsed").textContent = fmtTime(el);
  $("np-remaining").textContent = "-" + fmtTime(Math.max(0, dur - el));
}
requestAnimationFrame(animateProgress);

// drag anywhere on the gauge to seek
(() => {
  const bar = $("np-bar");
  const posFrom = (e) => {
    const r = bar.getBoundingClientRect();
    return Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
  };
  bar.addEventListener("pointerdown", (e) => {
    if (!status?.duration) return;
    if (status.source && status.source !== "library" && !status.can_seek) return;
    dragging = true; bar.setPointerCapture(e.pointerId);
    setProgress(posFrom(e) * status.duration, status.duration);
  });
  bar.addEventListener("pointermove", (e) => {
    if (dragging) setProgress(posFrom(e) * status.duration, status.duration);
  });
  bar.addEventListener("pointerup", async (e) => {
    if (!dragging) return;
    const t = posFrom(e) * status.duration;
    status.elapsed = t; statusAt = performance.now();
    await post("/api/seek", { seconds: t }).catch(() => {});
    dragging = false;
  });
})();

document.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", async () => {
  try { status = await post("/api/player/" + b.dataset.act); statusAt = performance.now(); renderStatus(); }
  catch (e) { /* next poll shows the state */ }
}));

// ---------------------------------------------------------------- library
const libStack = [];
const body = () => $("lib-body");

function libSetHeader(title) {
  $("lib-title").textContent = title;
  $("lib-back").classList.toggle("hidden", libStack.length <= 1);
}
$("lib-back").addEventListener("click", () => {
  if (libStack.length > 1) { libStack.pop(); libStack[libStack.length - 1].render(); }
});
$("lib-refresh").addEventListener("click", async () => {
  await post("/api/library/update").catch(() => {});
  $("lib-refresh").textContent = "Scanning…";
  setTimeout(() => { $("lib-refresh").textContent = "Rescan"; libraryHome(); }, 4000);
});

function libraryHome() {
  libStack.length = 0;
  libStack.push({ render: renderArtists });
  renderArtists();
}

async function renderArtists() {
  libSetHeader("Artists");
  body().innerHTML = "";
  let artists = [];
  try { artists = await api("/api/library/artists"); } catch (e) {}
  if (!artists.length) {
    body().innerHTML = `<div class="empty">No music found yet.<br>Check the music folder in the setup, then tap <b>Rescan</b>.</div>`;
    return;
  }
  let html = `<div class="artist-list">`, letter = "";
  for (const a of artists) {
    const l = (a.replace(/^the\s+/i, "")[0] || "#").toUpperCase();
    const L = /[A-Z]/.test(l) ? l : "#";
    if (L !== letter) { letter = L; html += `<div class="letter label">${L}</div>`; }
    html += `<button class="artist" data-artist="${esc(a)}">${esc(a)}</button>`;
  }
  body().innerHTML = html + "</div>";
  body().scrollTop = 0;
  body().querySelectorAll(".artist").forEach((b) => b.addEventListener("click", () => {
    const artist = b.dataset.artist;
    const view = { render: () => renderAlbums(artist) };
    libStack.push(view); view.render();
  }));
}

async function renderAlbums(artist) {
  libSetHeader(artist);
  body().innerHTML = "";
  const albums = await api("/api/library/albums?artist=" + encodeURIComponent(artist));
  body().innerHTML = `<div class="album-grid">` + albums.map((a, i) => `
    <button class="album" data-i="${i}">
      <div class="bezel slim"><div class="well"><div class="cover" style="background-image:url('${artUrl(a.art_file)}')"></div></div></div>
      <div class="name">${esc(a.album)}</div>
      <div class="meta">${esc(a.year || "")}${a.year ? " · " : ""}${a.tracks} tracks</div>
    </button>`).join("") + `</div>`;
  body().scrollTop = 0;
  body().querySelectorAll(".album").forEach((b) => b.addEventListener("click", () => {
    const a = albums[+b.dataset.i];
    const view = { render: () => renderTracks(artist, a) };
    libStack.push(view); view.render();
  }));
}

async function renderTracks(artist, album) {
  libSetHeader(album.album);
  body().innerHTML = "";
  const tracks = await api(`/api/library/tracks?artist=${encodeURIComponent(artist)}&album=${encodeURIComponent(album.album)}`);
  const multiDisc = new Set(tracks.map((t) => t.disc)).size > 1;
  body().innerHTML = `
    <div class="album-top">
      <div class="bezel"><div class="well"><div class="cover" style="background-image:url('${artUrl(album.art_file)}')"></div></div></div>
      <div><div class="dim" style="font-size:20px;margin-bottom:14px">${esc(artist)}${album.year ? " · " + esc(album.year) : ""}</div>
      <button class="play-all"><span>Play album</span></button></div>
    </div>` + tracks.map((t, i) => {
      const playing = status?.song?.file === t.file;
      return `<button class="track${playing ? " playing" : ""}" data-i="${i}">
        <span class="no">${playing ? '<span class="lamp is-accent"></span>' : (multiDisc ? t.disc + "-" : "") + (t.track || i + 1)}</span>
        <span class="t">${esc(t.title)}</span>
        <span class="d">${fmtTime(t.duration)}</span>
      </button>`;
    }).join("");
  body().scrollTop = 0;
  const play = async (start) => {
    await post("/api/library/play", { artist, album: album.album, start });
    pollStatus(); showView("now");
  };
  body().querySelector(".play-all").addEventListener("click", () => play(0));
  body().querySelectorAll(".track").forEach((b) => b.addEventListener("click", () => play(+b.dataset.i)));
}

// ---------------------------------------------------------------- cameras
let single = null;
async function startCameras() {
  const grid = $("cam-grid");
  let cams = [];
  try { cams = await api("/api/cameras"); } catch (e) {}
  if (!cams.length) { grid.innerHTML = `<div class="empty">No cameras set up in config.json.</div>`; return; }
  const shown = single ? cams.filter((c) => c.id === single) : cams;
  grid.classList.toggle("single", !!single);
  grid.innerHTML = shown.map((c) => `
    <div class="cam bezel slim" data-id="${esc(c.id)}"><div class="well">
      <div class="msg">Connecting to ${esc(c.name)}…</div>
      <img alt="">
      <span class="plate label">${esc(c.name)}</span>
    </div></div>`).join("");
  grid.querySelectorAll(".cam").forEach((el) => {
    const img = el.querySelector("img"), msg = el.querySelector(".msg");
    img.onload = () => msg.classList.add("hidden");
    img.onerror = async () => {
      const info = (await api("/api/cameras").catch(() => [])).find((c) => c.id === el.dataset.id);
      msg.textContent = info?.error ? `No signal: ${info.error}` : "No signal";
      msg.classList.remove("hidden");
    };
    img.src = `/api/cameras/${encodeURIComponent(el.dataset.id)}/stream?t=${Date.now()}`;
    el.addEventListener("click", () => { single = single ? null : el.dataset.id; stopCameras(); startCameras(); });
  });
}
function stopCameras() {
  // Dropping the image source closes the stream, so ffmpeg stops when nobody watches.
  document.querySelectorAll("#cam-grid img").forEach((img) => { img.src = ""; img.removeAttribute("src"); });
}

// ---------------------------------------------------------------- climate
// Mirrors the A/C kit's two knobs: temperature (0 = full cold, 100 = full hot)
// and fan speed (0-4). Not wired to hardware yet; the backend keeps the setting.
let climate = { temp: 35, fan: 2 };
const tempWord = (t) => t < 15 ? "Cold" : t < 40 ? "Cool" : t < 60 ? "Mild" : t < 85 ? "Warm" : "Hot";

(function buildDial() {
  const svg = $("dial-svg"), cx = 130, cy = 130, rOut = 108, rIn = 94, n = 26;
  let h = "";
  for (let i = 0; i < n; i++) {
    const f = i / (n - 1), a = (135 + 270 * f) * Math.PI / 180, major = i % 5 === 0;
    const r1 = rIn - (major ? 8 : 0);
    const cls = f < 0.4 ? "cool" : f > 0.6 ? "hot" : "mid";
    h += `<line class="tk ${cls}${major ? " maj" : ""}" x1="${(cx + r1 * Math.cos(a)).toFixed(1)}" y1="${(cy + r1 * Math.sin(a)).toFixed(1)}" x2="${(cx + rOut * Math.cos(a)).toFixed(1)}" y2="${(cy + rOut * Math.sin(a)).toFixed(1)}"/>`;
  }
  // The needle is drawn pointing at full cold (135°) and rotated from there.
  const a0 = 135 * Math.PI / 180;
  h += `<text class="end" x="46" y="214">C</text><text class="end" x="214" y="214">H</text>`;
  h += `<line id="dial-needle" class="dneedle" x1="${cx}" y1="${cy}" x2="${(cx + (rIn - 4) * Math.cos(a0)).toFixed(1)}" y2="${(cy + (rIn - 4) * Math.sin(a0)).toFixed(1)}" style="transform-origin:130px 130px"/>`;
  h += `<circle class="hubdot" cx="${cx}" cy="${cy}" r="9"/>`;
  svg.innerHTML = h;
})();

function renderClimate() {
  const t = climate.temp, f = climate.fan, word = tempWord(t);
  $("dial-needle").style.transform = `rotate(${(270 * t / 100).toFixed(1)}deg)`;
  $("dial-word").textContent = word;
  $("fan-val").textContent = f ? f : "Off";
  document.querySelectorAll("#fan-bars i").forEach((b, i) => b.classList.toggle("on", i < f));
  $("clim-line").textContent = f ? `${word}, fan on ${f}` : `${word}, fan off`;
  $("clim-word").textContent = word;
  $("clim-fan").textContent = f ? f : "off";
}
let climSend = null;
function setClimate(change) {
  climate = { ...climate, ...change };
  climate.temp = Math.max(0, Math.min(100, Math.round(climate.temp)));
  climate.fan = Math.max(0, Math.min(4, climate.fan));
  renderClimate();
  clearTimeout(climSend);
  climSend = setTimeout(() => post("/api/climate", climate).catch(() => {}), 150);
}
$("temp-down").addEventListener("click", () => setClimate({ temp: climate.temp - 5 }));
$("temp-up").addEventListener("click", () => setClimate({ temp: climate.temp + 5 }));
$("fan-down").addEventListener("click", () => setClimate({ fan: climate.fan - 1 }));
$("fan-up").addEventListener("click", () => setClimate({ fan: climate.fan + 1 }));
$("fan-bars").addEventListener("click", (e) => {
  const bars = [...document.querySelectorAll("#fan-bars i")];
  const i = bars.indexOf(e.target);
  if (i >= 0) setClimate({ fan: climate.fan === i + 1 ? i : i + 1 });
});
// drag around the dial
(() => {
  const dial = document.querySelector(".dial");
  let down = false;
  const fromEvent = (e) => {
    const r = dial.getBoundingClientRect();
    let deg = Math.atan2(e.clientY - (r.top + r.height / 2), e.clientX - (r.left + r.width / 2)) * 180 / Math.PI;
    deg = (deg - 135 + 360) % 360;              // 0 at full cold, clockwise
    if (deg > 270) deg = deg > 315 ? 0 : 270;   // the gap at the bottom snaps to the nearest end
    setClimate({ temp: deg / 270 * 100 });
  };
  dial.addEventListener("pointerdown", (e) => { down = true; dial.setPointerCapture(e.pointerId); fromEvent(e); });
  dial.addEventListener("pointermove", (e) => { if (down) fromEvent(e); });
  dial.addEventListener("pointerup", () => { down = false; });
})();
api("/api/climate").then((c) => { climate = { ...climate, ...c }; renderClimate(); }).catch(() => renderClimate());
renderClimate();

// ---------------------------------------------------------------- radio
let rf = { freq: 101.1, presets: [], min: 87.5, max: 108, playing: false, live: false };
const fmPct = (f) => (f - rf.min) / (rf.max - rf.min) * 100;

(function buildBand() {
  let ticks = "", scale = "";
  for (let f = 88; f <= 108.001; f += 0.5) {
    const major = Math.abs(f % 2) < 0.01;
    ticks += `<i class="${major ? "maj" : ""}" style="left:${fmPct(f)}%"></i>`;
    if (Math.abs(f % 4) < 0.01) scale += `<span style="left:${fmPct(f)}%">${f}</span>`;
  }
  $("rf-band").querySelector(".rf-ticks").innerHTML = ticks;
  $("rf-scale").innerHTML = scale;
})();

function renderRadio() {
  $("rf-freq").textContent = rf.freq.toFixed(1);
  $("rf-needle").style.left = fmPct(rf.freq) + "%";
  $("rf-ico-play").classList.toggle("hidden", rf.playing);
  $("rf-ico-stop").classList.toggle("hidden", !rf.playing);
  const lamp = $("rf-status").querySelector(".lamp");
  if (rf.live) {
    lamp.className = "lamp " + (rf.error ? "is-amber" : rf.playing ? "is-green" : "");
    $("rf-status-text").textContent = rf.error ? `Tuner: ${rf.error}` : rf.playing ? "Live tuner · playing" : "Tuner connected";
  } else {
    lamp.className = "lamp is-amber";
    $("rf-status-text").textContent = "Demo: plug in the USB radio stick to listen";
  }
  $("rf-presets").innerHTML = rf.presets.map((p, i) =>
    `<button class="preset${p && Math.abs(p - rf.freq) < 0.05 ? " on" : ""}" data-slot="${i}">${p ? p.toFixed(1) : "—"}</button>`).join("");
  $("rf-presets").querySelectorAll(".preset").forEach(bindPreset);
}
function bindPreset(btn) {
  let timer = null, held = false;
  btn.addEventListener("pointerdown", () => {
    held = false;
    timer = setTimeout(async () => { held = true; rf = await post("/api/radio/preset", { slot: +btn.dataset.slot }); renderRadio(); }, 700);
  });
  const cancel = () => clearTimeout(timer);
  btn.addEventListener("pointerleave", cancel);
  btn.addEventListener("pointerup", async () => {
    cancel();
    if (held) return;
    const p = rf.presets[+btn.dataset.slot];
    if (p) { rf = await post("/api/radio/tune", { freq: p }); renderRadio(); }
  });
}
async function tuneTo(freq) {
  rf.freq = Math.round(Math.max(rf.min, Math.min(rf.max, freq)) * 10) / 10;
  renderRadio();
  clearTimeout(tuneTo.t);
  tuneTo.t = setTimeout(async () => { rf = await post("/api/radio/tune", { freq: rf.freq }).catch(() => rf); renderRadio(); }, 250);
}
$("rf-seek-down").addEventListener("click", () => tuneTo(rf.freq - 0.2));
$("rf-seek-up").addEventListener("click", () => tuneTo(rf.freq + 0.2));
$("rf-play").addEventListener("click", async () => {
  rf = await post(rf.playing ? "/api/radio/stop" : "/api/radio/play").catch(() => rf);
  renderRadio(); pollStatus();
});
// drag along the dial to tune
(() => {
  const band = $("rf-band");
  let down = false;
  const fromEvent = (e) => {
    const r = band.getBoundingClientRect();
    const f = rf.min + Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * (rf.max - rf.min);
    tuneTo(f);
  };
  band.addEventListener("pointerdown", (e) => { down = true; band.setPointerCapture(e.pointerId); fromEvent(e); });
  band.addEventListener("pointermove", (e) => { if (down) fromEvent(e); });
  band.addEventListener("pointerup", () => { down = false; });
})();
async function loadRadio() { try { rf = await api("/api/radio"); } catch (e) {} renderRadio(); }
setInterval(() => { if (currentView === "radio") loadRadio(); }, 3000);
loadRadio();

// ---------------------------------------------------------------- apps and CarPlay
async function renderApps() {
  let data = { apps: [], carplay: { dongle: false, installed: false } };
  try { data = await api("/api/apps"); } catch (e) {}
  const cp = data.carplay;
  const cpText = cp.dongle ? (cp.installed ? "Dongle connected" : "Dongle connected · LIVI not installed") : "Dongle not connected";
  let html = `<button class="app-tile bezel" data-carplay="1"><div class="well">
      <div class="app-mark accent">C</div>
      <div><div class="app-name">CarPlay</div>
      <div class="app-sub readout"><span class="lamp ${cp.dongle ? "is-green" : "is-amber"}"></span>${cpText}</div></div>
    </div></button>`;
  html += `<button class="app-tile bezel" data-view="engine"><div class="well">
      <div class="app-mark accent">E</div>
      <div><div class="app-name">Engine</div><div class="app-sub dim">Live gauges and trouble codes</div></div>
    </div></button>`;
  const dr = data.drive || { locked: false };
  html += data.apps.map((a) => {
    const lockedNow = a.video && dr.locked;
    const sub = lockedNow ? `<span class="lamp is-amber"></span>Video: Park only` : `Opens full screen`;
    return `<button class="app-tile bezel${lockedNow ? " locked" : ""}" data-url="${esc(a.url)}" data-name="${esc(a.name)}" data-video="${a.video ? 1 : 0}" data-quiet="${a.pauses_music === false ? 0 : 1}"><div class="well">
      <div class="app-mark">${esc(a.name[0])}</div>
      <div><div class="app-name">${esc(a.name)}</div><div class="app-sub ${lockedNow ? "readout" : "dim"}">${sub}</div></div>
    </div></button>`;
  }).join("");
  html += `<button class="app-tile bezel" data-view="switches"><div class="well">
      <div class="app-mark accent">L</div>
      <div><div class="app-name">Switches</div><div class="app-sub dim">Lights and exhaust valve</div></div>
    </div></button>`;
  html += `<button class="app-tile bezel" data-view="settings"><div class="well">
      <div class="app-mark">S</div>
      <div><div class="app-name">Settings</div><div class="app-sub dim">Name, emblem, safety, addresses</div></div>
    </div></button>`;
  $("apps-grid").innerHTML = html;
  $("apps-note").textContent = "Inside an app, tap the round chrome Home button in the bottom-left corner to come back.";
  $("apps-grid").querySelectorAll("[data-url]").forEach((b) => b.addEventListener("click", async () => {
    if (b.classList.contains("busy")) return;
    if (b.dataset.video === "1") {
      const d = await api("/api/drive").catch(() => null);
      if (d && d.locked) {
        $("apps-note").innerHTML = `<span class="warn">${esc(b.dataset.name)} is locked.</span> ${esc(d.message)}`;
        return;
      }
    }
    b.classList.add("busy");
    $("apps-note").textContent = `Opening ${b.dataset.name}…`;
    // Check first, so a dead address never leaves you stuck on an error page.
    const r = await api("/api/apps/reach?url=" + encodeURIComponent(b.dataset.url)).catch(() => ({ ok: true }));
    if (!r.ok) {
      b.classList.remove("busy");
      $("apps-note").innerHTML = `<span class="warn">Couldn't open ${esc(b.dataset.name)}.</span> ${esc(r.why)}`;
      return;
    }
    // Video and meeting apps quiet the music first; Plexamp and Home Assistant don't.
    if (b.dataset.quiet === "1") await post("/api/focus/app", { name: b.dataset.name }).catch(() => {});
    location.href = b.dataset.url;
  }));
  if (appsNotice) { $("apps-note").innerHTML = appsNotice; appsNotice = ""; }
  $("apps-grid").querySelector('[data-view="engine"]').addEventListener("click", () => showView("engine"));
  $("apps-grid").querySelector('[data-view="settings"]').addEventListener("click", () => showView("settings"));
  $("apps-grid").querySelector('[data-view="switches"]').addEventListener("click", () => showView("switches"));
  $("apps-grid").querySelector("[data-carplay]").addEventListener("click", async () => {
    const r = await post("/api/carplay/launch").catch(() => ({ message: "Couldn't reach the head unit service" }));
    $("apps-note").textContent = r.message;
  });
}

// Coming back because an app page failed to load (sent by the kiosk extension).
let appsNotice = "";
{
  const q = new URLSearchParams(location.search);
  if (q.get("blocked") !== null) {
    appsNotice = q.get("blocked") === "moving"
      ? `<span class="warn">Video closed.</span> Video apps only play while the truck is stopped.`
      : `<span class="warn">Video locked.</span> Video apps only play in Park.`;
    history.replaceState(null, "", "/" + location.hash);
  } else if (q.get("failed") !== null) {
    const host = q.get("failed") || "that app", why = q.get("why") || "";
    const plain = /NAME_NOT_RESOLVED|INTERNET_DISCONNECTED|NETWORK_CHANGED/.test(why) ? "No internet, or the address can't be found."
      : /CONNECTION_REFUSED|CONNECTION_TIMED_OUT|ADDRESS_UNREACHABLE|TIMED_OUT/.test(why) ? "It isn't answering."
      : "The page didn't load.";
    appsNotice = `<span class="warn">Couldn't load ${esc(host)}.</span> ${esc(plain)}`;
    history.replaceState(null, "", "/" + location.hash);
  }
}
// Open the right screen when coming back from an app (…/#apps).
const _show = showView;
showView = function (name) { _show(name); if (name === "apps") renderApps(); };
if (location.hash === "#apps") { showView("apps"); history.replaceState(null, "", "/"); }
// Back on the head unit screen: any web app that was open has closed.
post("/api/focus/home").catch(() => {});

// ---------------------------------------------------------------- engine
// Live numbers from the LS engine computer (OBD-II through an OBDLink).
// Opened from the Engine tile on Apps; the dock always leads back out.
function buildEngineGauge(svgId, { min, max, major, minor, labelEvery, label = (v) => v, cls = () => "" }) {
  const svg = $(svgId), cx = 130, cy = 130, rOut = 112, rIn = 100;
  let h = "";
  for (let v = min; v <= max + 1e-9; v += minor) {
    const f = (v - min) / (max - min), a = (135 + 270 * f) * Math.PI / 180;
    const isMaj = Math.abs((v - min) % major) < 1e-6 || Math.abs(((v - min) % major) - major) < 1e-6;
    const r1 = rIn - (isMaj ? 10 : 0);
    h += `<line class="tk ${isMaj ? "maj " : ""}${cls(v)}" x1="${(cx + r1 * Math.cos(a)).toFixed(1)}" y1="${(cy + r1 * Math.sin(a)).toFixed(1)}" x2="${(cx + rOut * Math.cos(a)).toFixed(1)}" y2="${(cy + rOut * Math.sin(a)).toFixed(1)}"/>`;
    if (Math.abs((v - min) % labelEvery) < 1e-6) {
      const rl = rIn - 26;
      h += `<text class="num-lbl" x="${(cx + rl * Math.cos(a)).toFixed(1)}" y="${(cy + rl * Math.sin(a)).toFixed(1)}">${label(v)}</text>`;
    }
  }
  const a0 = 135 * Math.PI / 180;
  h += `<line class="eneedle" id="${svgId}-needle" x1="${cx}" y1="${cy}" x2="${(cx + (rIn - 6) * Math.cos(a0)).toFixed(1)}" y2="${(cy + (rIn - 6) * Math.sin(a0)).toFixed(1)}" style="transform-origin:130px 130px"/>`;
  h += `<circle class="hubdot" cx="${cx}" cy="${cy}" r="10"/>`;
  svg.innerHTML = h;
}
const TACH = { min: 0, max: 7000, major: 1000, minor: 250, labelEvery: 1000, label: (v) => v / 1000, cls: (v) => v >= 5750 ? "hot" : "" };
const WATER = { min: 100, max: 260, major: 40, minor: 10, labelEvery: 40, cls: (v) => v >= 230 ? "hot" : v < 160 ? "cool" : "" };
buildEngineGauge("tach-svg", TACH);
buildEngineGauge("temp-svg", WATER);
function setNeedle(id, g, v) {
  const f = Math.max(0, Math.min(1, ((v ?? g.min) - g.min) / (g.max - g.min)));
  $(id).style.transform = `rotate(${270 * f}deg)`;
}

const ENG_TILES = [
  ["volts", "Battery", "V", 1], ["throttle", "Throttle", "%", 0], ["map", "Manifold pressure", "kPa", 0],
  ["timing", "Spark timing", "°", 1], ["iat", "Intake air", "°F", 0], ["load", "Engine load", "%", 0],
  ["trim1", "Fuel trim, left bank", "%", 1], ["trim2", "Fuel trim, right bank", "%", 1],
  ["maf", "Airflow (MAF)", "g/s", 1], ["speed", "Speed (PCM)", "mph", 0],
];
$("eng-tiles").innerHTML = ENG_TILES.map(([k, name]) =>
  `<div class="eng-tile" id="et-${k}"><div class="label dim">${name}</div><div><span class="v num">--</span><span class="u"></span></div></div>`).join("");

let engTimer = null;
async function pollEngine() {
  let e;
  try { e = await api("/api/engine"); } catch (err) { return; }
  const v = e.values || {};
  const lamp = $("eng-lamp");
  lamp.className = "lamp " + (e.mode === "live" ? "is-green" : "is-amber");
  $("eng-msg").textContent = e.message;
  // Check engine lamp: red when the engine computer has the light on.
  const n = e.dtc_count ?? 0;
  $("eng-mil").classList.toggle("hidden", !e.mil && !n);
  $("eng-mil-text").textContent = e.mil ? `Check engine · ${n} code${n === 1 ? "" : "s"}` : `${n} stored code${n === 1 ? "" : "s"}`;
  $("eng-codes-btn").textContent = n ? `Trouble codes (${n})` : "Trouble codes";
  $("eng-rpm").textContent = v.rpm ?? "--";
  $("eng-coolant").textContent = v.coolant ?? "--";
  $("eng-coolant").classList.toggle("hot", (v.coolant ?? 0) >= 230);
  setNeedle("tach-svg-needle", TACH, v.rpm);
  setNeedle("temp-svg-needle", WATER, v.coolant);
  // Fuel trims: short-term plus long-term is the total correction the computer is making.
  const trim = (s, l) => (s == null && l == null) ? null : Math.round(((s || 0) + (l || 0)) * 10) / 10;
  v.trim1 = trim(v.stft1, v.ltft1); v.trim2 = trim(v.stft2, v.ltft2);
  for (const [k, , unit, dec] of ENG_TILES) {
    const el = $("et-" + k), val = v[k];
    el.classList.toggle("na", val == null);
    el.querySelector(".v").textContent = val == null ? "--" : (k.startsWith("trim") && val > 0 ? "+" : "") + Number(val).toFixed(dec);
    el.querySelector(".u").textContent = val == null ? "" : unit;
  }
}

// trouble codes
async function loadCodes() {
  $("eng-codes").classList.remove("hidden");
  $("eng-clear").classList.add("hidden"); $("eng-clear-confirm").classList.add("hidden");
  $("eng-codes-body").innerHTML = `<div class="dim">Asking the engine computer…</div>`;
  const r = await api("/api/engine/codes").catch(() => ({ ok: false, message: "Couldn't reach the head unit service" }));
  if (!r.ok) { $("eng-codes-body").innerHTML = `<div class="dim">${esc(r.message)}</div>`; return; }
  const demo = r.demo ? `<div class="dim">Demo mode: this is a pretend code so you can try clearing it.</div>` : "";
  const mil = demo + r.mil ? `<div class="warn">Check engine light is ON.</div>` : `<div class="dim">Check engine light is off.</div>`;
  $("eng-codes-body").innerHTML = mil + (r.codes.length
    ? r.codes.map((c) => `<div class="eng-code"><b>${esc(c.code)}</b><span>${esc(c.text || "No description")}</span></div>`).join("")
    : `<div class="eng-code"><span>No stored codes.</span></div>`);
  $("eng-clear").classList.toggle("hidden", !r.codes.length && !r.mil);
}
$("eng-codes-btn").addEventListener("click", loadCodes);
$("eng-mil").addEventListener("click", loadCodes);
$("eng-codes-close").addEventListener("click", () => $("eng-codes").classList.add("hidden"));
$("eng-clear").addEventListener("click", () => { $("eng-clear").classList.add("hidden"); $("eng-clear-confirm").classList.remove("hidden"); });
$("eng-clear-no").addEventListener("click", () => { $("eng-clear-confirm").classList.add("hidden"); $("eng-clear").classList.remove("hidden"); });
$("eng-clear-yes").addEventListener("click", async () => {
  const r = await post("/api/engine/codes/clear").catch(() => ({ message: "Couldn't reach the head unit service" }));
  $("eng-codes-body").innerHTML = `<div>${esc(r.message)}</div>`;
  $("eng-clear-confirm").classList.add("hidden");
  setTimeout(loadCodes, 2500);
});

// Poll only while the Engine screen is open (Class 2 is slow; don't waste it).
{
  const _showEng = showView;
  showView = function (name) {
    _showEng(name);
    clearInterval(engTimer); engTimer = null;
    if (name === "engine") { pollEngine(); engTimer = setInterval(pollEngine, 400); }
    else $("eng-codes").classList.add("hidden");
  };
}

// ---------------------------------------------------------------- key off: goodbye
// When the truck is switched off the screen shows the grille and emblem, the
// emblem fades, the grille bars go dark from the top down, then black while
// the computer goes to sleep. When the key comes back on, the startup plays.
(async function prepareGoodbye() {
  try {
    const cfg = await api("/api/config");
    const boot = cfg.boot || {};
    if (boot.has_emblem) {
      await drawEmblem($("bye-emblem"), "/api/emblem?t=" + Date.now(), boot.remove_white_edges !== false);
      $("bye-emblem").classList.remove("hidden");
      return;
    }
    $("bye-name").textContent = cfg.name || "Head Unit";
  } catch (e) {
    $("bye-name").textContent = "Head Unit";
  }
  $("bye-name").classList.remove("hidden");
})();

let powerState = "on";
function playGoodbye() {
  const el = $("bye");
  el.classList.remove("hidden", "fading", "dark");
  void el.offsetWidth;                 // restart the transitions
  el.classList.add("show");
  setTimeout(() => el.classList.add("fading"), 1400);
  setTimeout(() => el.classList.add("dark"), 3700);
}
async function pollPower() {
  let p;
  try { p = await api("/api/power"); } catch (e) { return; }
  if (p.state === "goodbye" && powerState !== "goodbye") playGoodbye();
  if (p.state === "on" && powerState === "goodbye") {
    // Key back on (or the computer woke up): play the startup again.
    try { sessionStorage.removeItem("d2-booted"); } catch (e) {}
    location.replace("/");
  }
  powerState = p.state;
}
setInterval(pollPower, 700); pollPower();

// Test without the ignition wire: hold the clock for 3 seconds.
(() => {
  let t = null;
  const clock = $("clock");
  clock.addEventListener("pointerdown", () => {
    t = setTimeout(() => post("/api/power/key-off?test=1").then(pollPower).catch(() => {}), 3000);
  });
  ["pointerup", "pointerleave", "pointercancel"].forEach((ev) => clock.addEventListener(ev, () => clearTimeout(t)));
})();

// ---------------------------------------------------------------- settings
let settings = null;
async function loadSettings() {
  try { settings = await api("/api/settings"); } catch (e) { $("set-msg").textContent = "Couldn't reach the head unit service"; return; }
  $("set-name").textContent = settings.name;
  $("set-ha").textContent = settings.homeassistant_url || "Not set";
  $("set-video").setAttribute("aria-checked", settings.video_lock ? "true" : "false");
  $("set-video-confirm").classList.add("hidden");
  $("set-emblem-remove").classList.toggle("hidden", !settings.has_emblem);
  const cv = $("set-emblem-preview");
  if (settings.has_emblem) {
    drawEmblem(cv, "/api/emblem?t=" + Date.now(), true).then(() => cv.classList.remove("hidden")).catch(() => cv.classList.add("hidden"));
  } else cv.classList.add("hidden");
}
async function saveSettings(changes, done) {
  try {
    settings = await post("/api/settings", changes);
    $("set-msg").textContent = done || "Saved.";
  } catch (e) { $("set-msg").innerHTML = `<span class="warn">Couldn't save.</span> ${esc(e.message)}`; }
  loadSettings();
}

// Safety lock: turning it on is one tap; turning it off asks first.
$("set-video").addEventListener("click", () => {
  if (settings && settings.video_lock) $("set-video-confirm").classList.remove("hidden");
  else saveSettings({ video_lock: true }, "Video only in Park is on.");
});
$("set-video-off").addEventListener("click", () => saveSettings({ video_lock: false }, "Video lock is off. You're responsible for safe use."));
$("set-video-keep").addEventListener("click", () => $("set-video-confirm").classList.add("hidden"));

// Emblem picture
$("set-emblem-file").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  $("set-msg").textContent = "Saving picture…";
  try {
    const r = await fetch("/api/settings/emblem", { method: "POST", headers: { "Content-Type": f.type }, body: f });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.status);
    $("set-msg").textContent = "Emblem saved. You'll see it on the next startup.";
  } catch (err) { $("set-msg").innerHTML = `<span class="warn">Couldn't save the picture.</span> ${esc(err.message)}`; }
  e.target.value = "";
  loadSettings();
});
$("set-emblem-remove").addEventListener("click", async () => {
  await api("/api/settings/emblem", { method: "DELETE" }).catch(() => {});
  $("set-msg").textContent = "Emblem removed. The startup screen shows the truck name.";
  loadSettings();
});

// Touch keyboard for the text settings
const KB_ROWS = [
  "1234567890".split(""), "qwertyuiop".split(""), "asdfghjkl".split(""),
  ["⇧", ..."zxcvbnm".split(""), "⌫"], ["-", "_", ".", ":", "/", "␣", "Cancel", "Save"],
];
let kb = { field: null, text: "", shift: false };
function renderKb() {
  $("kb-text").textContent = kb.text;
  $("kb-keys").innerHTML = KB_ROWS.map((row) => `<div class="kb-row">${row.map((k) => {
    const label = k.length === 1 && kb.shift ? k.toUpperCase() : k;
    const cls = k === "Save" ? "wide go" : (k === "␣" || k === "Cancel") ? "wide" : "";
    return `<button class="${cls}" data-k="${esc(k)}">${esc(label)}</button>`;
  }).join("")}</div>`).join("");
}
$("kb-keys").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  const k = b.dataset.k;
  if (k === "⌫") kb.text = kb.text.slice(0, -1);
  else if (k === "⇧") kb.shift = !kb.shift;
  else if (k === "␣") kb.text += " ";
  else if (k === "Cancel") { $("kb").classList.add("hidden"); return; }
  else if (k === "Save") { $("kb").classList.add("hidden"); saveSettings({ [kb.field]: kb.text }); return; }
  else { kb.text += kb.shift ? k.toUpperCase() : k; kb.shift = false; }
  renderKb();
});
document.querySelectorAll(".set-value").forEach((b) => b.addEventListener("click", () => {
  kb.field = b.dataset.field;
  kb.text = b.dataset.field === "name" ? (settings?.name || "") : (settings?.homeassistant_url || "");
  kb.shift = false;
  $("kb-label").textContent = b.dataset.field === "name" ? "Truck name" : "Home Assistant address";
  $("kb").classList.remove("hidden");
  renderKb();
}));
{
  const _showSet = showView;
  showView = function (name) {
    _showSet(name);
    if (name === "settings") { $("set-msg").textContent = ""; loadSettings(); }
    else $("kb").classList.add("hidden");
  };
}

// ---------------------------------------------------------------- switches
// Lights and the exhaust valve, through the relay board (demo without one).
let swTimer = null;
function renderSwitches(d) {
  $("sw-lamp").className = "lamp " + (d.mode === "live" ? "is-green" : "is-amber");
  $("sw-msg").textContent = d.message;
  $("sw-grid").innerHTML = d.switches.map((s) => {
    if (s.kind === "valve") {
      const [closedLabel, openLabel] = s.labels || ["Closed", "Open"];
      const moving = s.state === "moving";
      const sub = moving ? "Moving…" : s.state === "unknown" ? "Position not known yet" : (s.state === "open" ? openLabel : closedLabel);
      return `<div class="sw-tile bezel"><div class="well">
        <div><div class="sw-name">${esc(s.name)}</div><div class="sw-sub dim">${esc(sub)}</div></div>
        <div class="sw-seg">
          <button data-sw="${esc(s.id)}" data-to="closed" class="${s.state === "closed" ? "on" : ""}" ${moving ? "disabled" : ""}>${esc(closedLabel)}</button>
          <button data-sw="${esc(s.id)}" data-to="open" class="${s.state === "open" ? "on" : ""}" ${moving ? "disabled" : ""}>${esc(openLabel)}</button>
        </div></div></div>`;
    }
    const on = s.state === "on";
    return `<div class="sw-tile bezel"><div class="well">
      <div><div class="sw-name">${esc(s.name)}</div><div class="sw-sub dim">${on ? "On" : "Off"}</div></div>
      <button class="toggle" role="switch" aria-checked="${on}" data-sw="${esc(s.id)}" data-to="${on ? "off" : "on"}"><span></span></button>
    </div></div>`;
  }).join("");
}
async function pollSwitches() {
  try { renderSwitches(await api("/api/switches")); } catch (e) {}
}
$("sw-grid").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-sw]"); if (!b || b.disabled) return;
  try { renderSwitches(await post("/api/switches/" + encodeURIComponent(b.dataset.sw), { state: b.dataset.to })); }
  catch (err) { $("sw-msg").textContent = "The relay board didn't answer."; }
});
{
  const _showSw = showView;
  showView = function (name) {
    _showSw(name);
    clearInterval(swTimer); swTimer = null;
    if (name === "switches") { pollSwitches(); swTimer = setInterval(pollSwitches, 1000); }
  };
}

// ---------------------------------------------------------------- software updates
async function loadUpdates() {
  let u;
  try { u = await api("/api/updates"); } catch (e) { return; }
  const v = u.version || {};
  $("upd-version").textContent = !v.git ? "This copy wasn't installed from GitHub, so it can't update itself."
    : v.commit ? `Version ${v.commit}, ${v.date}: ${v.subject}` : "Version unknown";
  $("upd-check").classList.toggle("hidden", !v.git);
  $("upd-install").classList.add("hidden");
  const last = u.last || {};
  const box = $("upd-box");
  if (last.result && last.result !== "installing" && Date.now() / 1000 - (last.time || 0) < 24 * 3600) {
    box.classList.remove("hidden");
    $("upd-text").innerHTML = last.result === "ok" ? esc(last.message) : `<span class="warn">${esc(last.message)}</span>`;
  } else box.classList.add("hidden");
  $("upd-back").classList.toggle("hidden", !v.previous);
  if (v.previous) box.classList.remove("hidden");
}
$("upd-check").addEventListener("click", async () => {
  $("upd-box").classList.remove("hidden");
  $("upd-text").textContent = "Checking GitHub…";
  const r = await post("/api/updates/check").catch(() => ({ ok: false, message: "Couldn't reach the head unit service" }));
  if (!r.ok) { $("upd-text").innerHTML = `<span class="warn">${esc(r.message)}</span>`; return; }
  $("upd-text").innerHTML = esc(r.message) + (r.changes && r.changes.length
    ? "<ul class='upd-list'>" + r.changes.map((c) => `<li>${esc(c.subject)} <span class="dim">(${esc(c.date)})</span></li>`).join("") + "</ul>" : "");
  $("upd-install").classList.toggle("hidden", !r.count);
});
async function startUpdate(url) {
  const r = await post(url).catch(() => ({ ok: false, message: "Couldn't reach the head unit service" }));
  $("upd-box").classList.remove("hidden");
  $("upd-text").innerHTML = r.ok ? esc(r.message) : `<span class="warn">${esc(r.message)}</span>`;
  if (!r.ok) return;
  $("upd-install").classList.add("hidden"); $("upd-check").classList.add("hidden");
  // When the new version is running (or was rolled back), reload so the screen
  // shows the new look too, not just the new back end.
  const started = Date.now() / 1000 - 5;
  const timer = setInterval(async () => {
    try {
      const last = (await api("/api/updates")).last || {};
      if (last.result && last.result !== "installing" && (last.time || 0) >= started) {
        clearInterval(timer); location.reload();
      }
    } catch (e) { /* restarting */ }
  }, 3000);
  setTimeout(() => clearInterval(timer), 5 * 60 * 1000);
}
$("upd-install").addEventListener("click", () => startUpdate("/api/updates/install"));
$("upd-back").addEventListener("click", () => startUpdate("/api/updates/previous"));
{
  const _showUpd = showView;
  showView = function (name) { _showUpd(name); if (name === "settings") loadUpdates(); };
}
