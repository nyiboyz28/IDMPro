const I18N = {
  en: {}, // English text is already in the HTML
  my: {
    nav_download: "ဒေါင်းလုဒ်", nav_queue: "ဒေါင်းလုဒ်များ", nav_library: "ဖိုင်များ",
    nav_guide: "လမ်းညွှန်", nav_settings: "ဆက်တင်", logout: "ထွက်ရန်",
    noncommercial: "ကိုယ်ပိုင်အသုံးပြုရန်သာ · စီးပွားဖြစ် မသုံးရ",
    eyebrow: "ချိတ်ဆက်မှုများစွာဖြင့် မြန်ဆန်စွာ ဒေါင်းလုဒ်လုပ်ရန်",
    hero_title: "လင့်ခ်ထည့်ပါ။ အမြန်ဆုံး ဒေါင်းလုဒ်လုပ်ပါ။",
    hero_sub: "Telegram public/private ဗီဒီယို၊ RedNote၊ YouTube၊ TikTok နှင့် တိုက်ရိုက်လင့်ခ်များ — ရပ်နား/ဆက်လုပ်နိုင်ပြီး ချိတ်ဆက်မှုများစွာ သုံးသည်။",
    tg_optional_title: "Telegram login မဖြစ်မနေ မလိုပါ။",
    tg_optional_body: "Public Telegram ဗီဒီယိုများကို login မလိုဘဲ ဒေါင်းလုဒ်လုပ်နိုင်သည်။ Private ဗီဒီယိုများအတွက်သာ တစ်ကြိမ် setup လိုပြီး နောက်မှလည်း လုပ်နိုင်သည်။",
    open_guide: "Setup လမ်းညွှန်ဖွင့်ရန်", setup_later: "နောက်မှ setup လုပ်မည်",
    paste_links: "ဗီဒီယိုလင့်ခ်များ (batch အတွက် တစ်ကြောင်းတစ်ခု)",
    paste: "Paste", import_txt: ".txt ထည့်ရန်", analyze: "လင့်ခ်စစ်ရန်",
    drop_hint: "သို့မဟုတ် လင့်ခ်များကို ဒီနေရာသို့ ဆွဲချပါ",
    quality: "အရည်အသွေး", subtitles: "စာတန်းထိုး", playlist: "Playlist တစ်ခုလုံး",
    thumbnail: "Thumbnail သိမ်းရန်", notify: "ပြီးရင် အသိပေးရန်",
    download_now: "ယခု ဒေါင်းလုဒ်လုပ်ရန်",
    stat_active: "လုပ်နေဆဲ", stat_queued: "စောင့်နေဆဲ", stat_files: "ဖိုင်များ", stat_storage: "သိုလှောင်မှု",
    downloads_title: "ဒေါင်းလုဒ်များ", clear_finished: "ပြီးသည်များ ရှင်းရန်",
    filter_all: "အားလုံး", filter_active: "လုပ်နေဆဲ", filter_paused: "ရပ်ထားသည်",
    filter_finished: "ပြီးပြီ", filter_error: "မအောင်မြင်",
    library_title: "ဖိုင်များ", open_folder: "Folder ဖွင့်ရန်",
    guide_title: "လမ်းညွှန်", guide_sub: "Setup မဖြစ်မနေ မလိုပါ။ Public ဗီဒီယိုများ ချက်ချင်း ရသည်။",
    guide_tg: "Public channel ဗီဒီယိုများကို login မလိုဘဲ ဒေါင်းလုဒ်လုပ်နိုင်သည်။ Private ဗီဒီယိုများအတွက် api_id/api_hash အခမဲ့ တစ်ကြိမ်ရယူပြီး QR login လုပ်ပါ။",
    guide_rednote: "Desktop app တွင် RedNote Login နှိပ်ပြီး app အတွင်း QR code ကို scan ပါ။ Login သိမ်းထားပြီး browser အပို မလိုပါ။",
    guide_speed_title: "အမြန်နှုန်း အကြံပြုချက်",
    guide_speed: "အကောင်းဆုံးမြန်နှုန်းအတွက် တစ်ပြိုင်နက် ၂–၃ ခုသာ ဒေါင်းလုဒ်လုပ်ပါ။ ရပ်ပြီး ဆက်လုပ်လျှင် ပြီးပြီးသား အပိုင်းများ မပျောက်ပါ။",
    guide_server_title: "ဖုန်း / Server mode",
    guide_server: "App ကို Server mode ဖြင့် စပြီး ပြထားသော Wi-Fi လိပ်စာကို ဖုန်းတွင် ဖွင့်ကာ login ဝင်ပါ။",
    settings_title: "ဆက်တင်", settings_sub: "ဤစက်တွင် သိမ်းထားသည်။ ဒေါင်းလုဒ်အသစ်များအတွက် သက်ရောက်သည်။",
    set_concurrent: "တစ်ပြိုင်နက် ဒေါင်းလုဒ် အရေအတွက်", set_speed: "အမြန်နှုန်း ကန့်သတ်ချက်",
    set_quality: "မူလ အရည်အသွေး", save_settings: "ဆက်တင် သိမ်းရန်", saved: "သိမ်းပြီးပြီ ✓"
  }
};
const originalText = {};
document.querySelectorAll("[data-i18n]").forEach(el => {
  originalText[el.dataset.i18n] = el.textContent;
});
let lang = localStorage.getItem("idmpro-lang") || "en";
let theme = localStorage.getItem("idmpro-theme") || "dark";
let jobFilter = "all";
let expandedJobs = {};
let lastStatuses = {};
let lastData = {jobs: {}, files: [], stats: {}};

function applyLang() {
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const key = el.dataset.i18n;
    el.textContent = (lang === "my" && I18N.my[key]) ? I18N.my[key] : originalText[key];
  });
  document.documentElement.lang = lang === "my" ? "my" : "en";
}
function applyTheme() {
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]').content =
    theme === "light" ? "#eef3ff" : "#0b1020";
}
document.getElementById("lang-btn").addEventListener("click", () => {
  lang = lang === "en" ? "my" : "en";
  localStorage.setItem("idmpro-lang", lang);
  applyLang();
});
document.getElementById("theme-btn").addEventListener("click", () => {
  theme = theme === "dark" ? "light" : "dark";
  localStorage.setItem("idmpro-theme", theme);
  applyTheme();
});
applyLang(); applyTheme();

document.querySelectorAll(".nav-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.getElementById(btn.dataset.target)
      .scrollIntoView({behavior: "smooth", block: "start"});
    document.querySelectorAll(".nav-btn").forEach(b =>
      b.classList.toggle("active", b.dataset.target === btn.dataset.target));
  });
});
document.querySelectorAll(".filter-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    jobFilter = btn.dataset.filter;
    document.querySelectorAll(".filter-btn").forEach(b =>
      b.classList.toggle("active", b === btn));
    renderJobs();
  });
});
document.getElementById("library-search").addEventListener("input", renderFiles);
document.getElementById("library-sort").addEventListener("change", renderFiles);
document.getElementById("import-file").addEventListener("change", async event => {
  const file = event.target.files[0];
  if (!file) return;
  const text = await file.text();
  const urls = text.match(/https?:\/\/[^\s"'<>]+/g) || [];
  const box = document.getElementById("urls");
  box.value = [box.value.trim(), ...urls].filter(Boolean).join("\n");
  toast(urls.length ? `${urls.length} link(s) imported` : "No links found in that file");
  event.target.value = "";
});
const dropZone = document.getElementById("drop-zone");
["dragenter", "dragover"].forEach(name => dropZone.addEventListener(name, e => {
  e.preventDefault(); dropZone.classList.add("dragging");
}));
["dragleave", "drop"].forEach(name => dropZone.addEventListener(name, e => {
  e.preventDefault(); dropZone.classList.remove("dragging");
}));
dropZone.addEventListener("drop", async e => {
  const text = e.dataTransfer.getData("text") || "";
  const urls = text.match(/https?:\/\/[^\s"'<>]+/g) || [];
  if (e.dataTransfer.files.length) {
    const fileText = await e.dataTransfer.files[0].text();
    urls.push(...(fileText.match(/https?:\/\/[^\s"'<>]+/g) || []));
  }
  if (!urls.length) return;
  const box = document.getElementById("urls");
  box.value = [box.value.trim(), ...urls].filter(Boolean).join("\n");
  toast(`${urls.length} link(s) added`);
});

function toast(message) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.hidden = false;
  clearTimeout(el._timer);
  el._timer = setTimeout(() => { el.hidden = true; }, 3200);
}
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}
function formatBytes(bytes) {
  if (!bytes) return "0 MB";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes, i = 0;
  while (value >= 1024 && i < units.length - 1) { value /= 1024; i++; }
  return `${value.toFixed(value >= 100 ? 0 : 1)} ${units[i]}`;
}
function formatDuration(seconds) {
  if (!seconds) return "";
  seconds = Math.round(seconds);
  const h = Math.floor(seconds / 3600), m = Math.floor(seconds % 3600 / 60), s = seconds % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
           : `${m}:${String(s).padStart(2, "0")}`;
}

async function pasteFromClipboard() {
  try {
    const text = await navigator.clipboard.readText();
    if (!text.trim()) { toast("Clipboard is empty"); return; }
    const box = document.getElementById("urls");
    box.value = [box.value.trim(), text.trim()].filter(Boolean).join("\n");
    toast("Pasted from clipboard");
  } catch (e) {
    toast("Clipboard blocked here — long-press / Ctrl+V in the box");
    document.getElementById("urls").focus();
  }
}

async function analyzeFirst() {
  const url = document.getElementById("urls").value.split("\n")
    .map(u => u.trim()).find(Boolean);
  if (!url) { toast("Paste a link first"); return; }
  const card = document.getElementById("analyze-card");
  card.hidden = false;
  document.getElementById("analyze-title").textContent = "Analyzing...";
  document.getElementById("analyze-meta").textContent = "";
  document.getElementById("analyze-note").textContent = "";
  document.getElementById("analyze-thumb").hidden = true;
  try {
    const res = await fetch("/api/analyze", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({url})
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Analyze failed");
    document.getElementById("analyze-title").textContent = data.title || "Link ready";
    const meta = [data.uploader, data.extractor,
      formatDuration(data.duration),
      data.filesize ? formatBytes(data.filesize) : "",
      data.playlist_count ? `${data.playlist_count} items` : "",
      data.heights && data.heights.length ? data.heights.map(h => h + "p").join(" · ") : ""
    ].filter(Boolean).join("  ·  ");
    document.getElementById("analyze-meta").textContent = meta;
    document.getElementById("analyze-note").textContent = data.note || "";
    if (data.thumbnail) {
      const img = document.getElementById("analyze-thumb");
      img.src = data.thumbnail;
      img.hidden = false;
    }
  } catch (e) {
    document.getElementById("analyze-title").textContent = "Could not analyze";
    document.getElementById("analyze-note").textContent = e.message;
  }
}

async function startDownload() {
  const urls = document.getElementById("urls").value.split("\n")
    .map(u => u.trim()).filter(Boolean);
  if (!urls.length) { toast("Paste at least one link"); return; }
  if (document.getElementById("opt-notify").checked &&
      "Notification" in window && Notification.permission === "default") {
    Notification.requestPermission();
  }
  const res = await fetch("/api/download", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      urls,
      quality: document.getElementById("quality").value,
      subtitles: document.getElementById("opt-subtitles").checked,
      playlist: document.getElementById("opt-playlist").checked,
      thumbnail: document.getElementById("opt-thumbnail").checked
    })
  });
  if (!res.ok) { toast("Could not start download"); return; }
  document.getElementById("urls").value = "";
  document.getElementById("analyze-card").hidden = true;
  toast(`${urls.length} download(s) added`);
  document.getElementById("downloads").scrollIntoView({behavior: "smooth"});
  updateUI();
}

async function jobAction(path) {
  await fetch(path, {method: "POST"});
  updateUI();
}
function pauseJob(id) { jobAction(`/api/pause/${id}`); }
function resumeJob(id) { jobAction(`/api/resume/${id}`); }
function retryJob(id) { jobAction(`/api/retry/${id}`); }
function cancelJob(id) {
  if (confirm("Cancel and remove this download?")) jobAction(`/api/cancel/${id}`);
}
async function clearFinished() {
  const res = await fetch("/api/clear_finished", {method: "POST"});
  const data = await res.json();
  toast(data.removed ? `${data.removed} item(s) cleared` : "Nothing to clear");
  updateUI();
}
async function openFolder() {
  await fetch("/api/open_folder", {method: "POST"});
  toast("Downloads folder opened on the PC");
}
async function deleteFile(filename) {
  if (!confirm(`Delete ${filename}?`)) return;
  await fetch("/api/delete", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({filename})
  });
  updateUI();
}
async function renameFile(oldName) {
  const newName = prompt("Rename file:", oldName);
  if (!newName || newName === oldName) return;
  await fetch("/api/rename", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({old_name: oldName, new_name: newName})
  });
  updateUI();
}
function toggleDetails(id) {
  expandedJobs[id] = !expandedJobs[id];
  renderJobs();
}
function dismissTelegramBanner() {
  sessionStorage.setItem("telegramBannerDismissed", "1");
  document.getElementById("telegram-setup-banner").hidden = true;
}
async function checkTelegramSetup() {
  try {
    if (sessionStorage.getItem("telegramBannerDismissed")) return;
    const res = await fetch("/api/telegram_status");
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById("telegram-setup-banner").hidden = !!data.configured;
  } catch (e) { /* banner is optional */ }
}

async function loadSettings() {
  try {
    const res = await fetch("/api/settings");
    if (!res.ok) return;
    const {settings} = await res.json();
    document.getElementById("set-max-concurrent").value = String(settings.max_concurrent);
    document.getElementById("set-speed-limit").value = String(settings.speed_limit_kbps);
    document.getElementById("set-quality").value = settings.quality;
    document.getElementById("set-subtitles").checked = !!settings.subtitles;
    document.getElementById("set-playlist").checked = !!settings.playlist;
    document.getElementById("quality").value = settings.quality;
    document.getElementById("opt-subtitles").checked = !!settings.subtitles;
    document.getElementById("opt-playlist").checked = !!settings.playlist;
    document.getElementById("opt-thumbnail").checked = !!settings.thumbnail;
  } catch (e) { /* defaults stay */ }
}
async function saveSettings() {
  const settings = {
    max_concurrent: Number(document.getElementById("set-max-concurrent").value),
    speed_limit_kbps: Number(document.getElementById("set-speed-limit").value),
    quality: document.getElementById("set-quality").value,
    subtitles: document.getElementById("set-subtitles").checked,
    playlist: document.getElementById("set-playlist").checked,
    thumbnail: document.getElementById("opt-thumbnail").checked
  };
  const res = await fetch("/api/settings", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(settings)
  });
  if (!res.ok) { toast("Could not save settings"); return; }
  document.getElementById("quality").value = settings.quality;
  document.getElementById("opt-subtitles").checked = settings.subtitles;
  document.getElementById("opt-playlist").checked = settings.playlist;
  const saved = document.getElementById("settings-saved");
  saved.hidden = false;
  setTimeout(() => { saved.hidden = true; }, 2500);
  toast("Settings saved");
}
async function loadServerInfo() {
  try {
    const res = await fetch("/api/server_info");
    if (!res.ok) return;
    const data = await res.json();
    if (data.server_mode && data.lan_url) {
      document.getElementById("server-info-text").textContent =
        "Server mode is ON. Scan this QR code with your phone (same Wi-Fi), then log in.";
      document.getElementById("server-url").textContent = data.lan_url;
      if (data.qr_png_base64) {
        const img = document.getElementById("server-qr");
        img.src = "data:image/png;base64," + data.qr_png_base64;
        img.hidden = false;
      }
    }
  } catch (e) { /* guide text stays */ }
}

function jobMatches(job) {
  if (jobFilter === "all") return true;
  if (jobFilter === "active")
    return ["downloading", "starting", "queued"].includes(job.status);
  return job.status === jobFilter;
}
function renderJobs() {
  const entries = Object.entries(lastData.jobs || {})
    .sort((a, b) => (b[1].created || 0) - (a[1].created || 0));
  const visible = entries.filter(([, job]) => jobMatches(job));
  const stats = lastData.stats || {};
  document.getElementById("jobs-status-line").textContent =
    `${entries.length} job(s) · ${stats.active || 0} active · ${stats.queued || 0} queued · ${stats.finished || 0} finished`;
  const badge = document.getElementById("nav-active-count");
  const activeCount = (stats.active || 0) + (stats.queued || 0);
  badge.hidden = !activeCount;
  badge.textContent = activeCount;

  if (!visible.length) {
    document.getElementById("active-jobs").innerHTML =
      `<div class="empty"><strong>Nothing here yet</strong>Paste a link above and press Download now.</div>`;
    return;
  }
  document.getElementById("active-jobs").innerHTML = visible.map(([id, job]) => {
    const percent = Math.min(100, Math.max(0, parseFloat(job.percent) || 0));
    const actions = [];
    if (["downloading", "starting", "queued"].includes(job.status))
      actions.push(`<button class="icon-btn warn" title="Pause" onclick="pauseJob('${id}')">❚❚</button>`);
    if (job.status === "paused")
      actions.push(`<button class="icon-btn good" title="Resume" onclick="resumeJob('${id}')">▶</button>`);
    if (job.status === "error")
      actions.push(`<button class="icon-btn good" title="Retry" onclick="retryJob('${id}')">↻</button>`);
    actions.push(`<button class="icon-btn danger" title="Remove" onclick="cancelJob('${id}')">✕</button>`);
    const logs = expandedJobs[id]
      ? `<div class="log-window">${esc((job.logs || []).join("\n") || "No logs yet.")}</div>` : "";
    return `<article class="job-card">
      <div class="job-top">
        <span class="source-badge">${esc(job.source || "Link")}</span>
        <div style="min-width:0;flex:1">
          <div class="job-title">${esc(job.title || "Initializing...")}</div>
          <div class="job-meta">${esc(job.url || "")}</div>
        </div>
        <div class="job-actions">${actions.join("")}</div>
      </div>
      <div class="progress"><i style="width:${percent}%"></i></div>
      <div class="job-numbers">
        <span class="status-pill status-${esc(job.status)}">${esc(job.status)}</span>
        <span>${esc(job.percent || "0%")}</span>
        <span>${esc(job.speed || "N/A")}</span>
        <span>ETA ${esc(job.eta || "N/A")}</span>
        <span>${esc(job.quality || "best")}</span>
      </div>
      <button class="log-toggle" onclick="toggleDetails('${id}')">${expandedJobs[id] ? "Hide details" : "Show details"}</button>
      ${logs}
    </article>`;
  }).join("");
}
function renderFiles() {
  const query = document.getElementById("library-search").value.trim().toLowerCase();
  const sort = document.getElementById("library-sort").value;
  let files = [...(lastData.files || [])]
    .filter(f => !query || f.name.toLowerCase().includes(query));
  if (sort === "oldest") files.sort((a, b) => a.modified - b.modified);
  else if (sort === "largest") files.sort((a, b) => b.size_bytes - a.size_bytes);
  else if (sort === "name") files.sort((a, b) => a.name.localeCompare(b.name));
  else files.sort((a, b) => b.modified - a.modified);
  document.getElementById("library-status-line").textContent =
    `${files.length} file(s) shown · newest first by default`;
  if (!files.length) {
    document.getElementById("completed-files").innerHTML =
      `<div class="empty"><strong>Library is empty</strong>Finished downloads will appear here.</div>`;
    return;
  }
  document.getElementById("completed-files").innerHTML = files.map(file => {
    const safe = esc(file.name);
    const encoded = encodeURIComponent(file.name);
    const date = file.modified
      ? new Date(file.modified * 1000).toLocaleDateString() : "";
    return `<article class="file-card">
      <div class="file-ext">${esc(file.ext || "file")}</div>
      <div class="file-info">
        <div class="file-name" title="${safe}">${safe}</div>
        <div class="file-meta">${esc(file.size)}${date ? " · " + date : ""}</div>
        <div class="file-actions">
          <a class="icon-btn good" title="Play / open" target="_blank" href="/play/${encoded}">▶</a>
          <a class="icon-btn" title="Save to this device" href="/download-file/${encoded}">⬇</a>
          <button class="icon-btn" title="Rename" data-rename="${safe}">✎</button>
          <button class="icon-btn danger" title="Delete" data-delete="${safe}">🗑</button>
        </div>
      </div>
    </article>`;
  }).join("");
  document.querySelectorAll("[data-rename]").forEach(btn =>
    btn.addEventListener("click", () => renameFile(btn.dataset.rename)));
  document.querySelectorAll("[data-delete]").forEach(btn =>
    btn.addEventListener("click", () => deleteFile(btn.dataset.delete)));
}
function renderStats() {
  const stats = lastData.stats || {};
  document.getElementById("stat-active").textContent = stats.active || 0;
  document.getElementById("stat-queued").textContent = stats.queued || 0;
  document.getElementById("stat-files").textContent = stats.files || 0;
  document.getElementById("stat-size").textContent = formatBytes(stats.total_bytes || 0);
}
function notifyFinished(jobs) {
  for (const [id, job] of Object.entries(jobs)) {
    if (lastStatuses[id] && lastStatuses[id] !== "finished" &&
        job.status === "finished") {
      toast(`Finished: ${job.title || "download"}`);
      if (document.getElementById("opt-notify").checked &&
          "Notification" in window && Notification.permission === "granted") {
        new Notification("IDM Pro by Nyiboyz", {
          body: `Download finished: ${job.title || ""}`});
      }
    }
    lastStatuses[id] = job.status;
  }
}
async function updateUI() {
  try {
    const res = await fetch("/api/status");
    if (res.status === 401) { window.location.href = "/login"; return; }
    if (!res.ok) return;
    lastData = await res.json();
    notifyFinished(lastData.jobs || {});
    renderStats();
    renderJobs();
    renderFiles();
  } catch (e) { /* next poll retries */ }
}
checkTelegramSetup();
loadSettings();
loadServerInfo();
updateUI();
setInterval(updateUI, 1000);
