"use strict";
/* IG Research frontend. Vanilla JS, inline SVG icons only. */

const ICONS = {
  feed: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
  hook: '<path d="M12 3v10a4 4 0 1 1-4-4"/><path d="M8 5l4-2 4 2"/>',
  rehook: '<path d="M3 12a9 9 0 0 1 15.5-6.2L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-15.5 6.2L3 16"/><path d="M3 21v-5h5"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7"/><path d="M18 14.5a6.5 6.5 0 0 1 3.5 5.5"/>',
  star: '<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
  starFill: '<path fill="currentColor" d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>',
  left: '<path d="M15 18l-6-6 6-6"/>',
  right: '<path d="M9 18l6-6-6-6"/>',
  ext: '<path d="M14 4h6v6"/><path d="M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14.9-3"/><path d="M4 4v4h4"/><path d="M4 13a8 8 0 0 0 14.9 3"/><path d="M20 20v-4h-4"/>',
  spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 17l.8 2.2L22 20l-2.2.8L19 23l-.8-2.2L16 20l2.2-.8z"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M6 7l1 13h10l1-13"/>',
  pause: '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
  play: '<path d="M7 4l13 8-13 8z"/>',
  trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
  warn: '<path d="M12 3l10 18H2z"/><path d="M12 10v5"/><path d="M12 18v.01"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  check: '<path d="M5 12l5 5L20 7"/>',
};
function icon(n, cls = "") { return `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`; }

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const view = () => $("#view");

const state = { listIds: [], backHash: "#/feed", counts: {}, demo: false, jobs: null, prevRunning: false };

/* ---------- api ---------- */
async function api(path, opts = {}) {
  const o = { method: opts.method || "GET", headers: {} };
  if (opts.body !== undefined) { o.body = JSON.stringify(opts.body); o.headers["Content-Type"] = "application/json"; if (!opts.method) o.method = "POST"; }
  const r = await fetch("/api/" + path, o);
  let data = {};
  try { data = await r.json(); } catch { /* empty */ }
  if (!r.ok) { const e = new Error(data.error || r.statusText); e.status = r.status; e.data = data; throw e; }
  return data;
}

/* ---------- format ---------- */
function fmtNum(n) {
  if (n == null) return "n/a";
  if (n >= 1e6) return (n / 1e6).toFixed(n >= 1e7 ? 0 : 1).replace(/\.0$/, "") + "M";
  if (n >= 1e3) return (n / 1e3).toFixed(n >= 1e4 ? 0 : 1).replace(/\.0$/, "") + "K";
  return String(Math.round(n));
}
function fmtTime(t) { t = Math.max(0, Math.round(t || 0)); return String(Math.floor(t / 60)).padStart(2, "0") + ":" + String(t % 60).padStart(2, "0"); }
function ago(iso) {
  if (!iso) return "";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 3600) return Math.max(1, Math.round(s / 60)) + "m ago";
  if (s < 86400) return Math.round(s / 3600) + "h ago";
  const d = s / 86400;
  if (d < 14) return Math.round(d) + "d ago";
  if (d < 60) return Math.round(d / 7) + "w ago";
  if (d < 365) return Math.round(d / 30) + "mo ago";
  return (d / 365).toFixed(1) + "y ago";
}
const fmtEr = (e) => (e == null ? "n/a" : (e * 100).toFixed(1) + "%");
const fmtUsd = (n) => (n == null ? "n/a" : "$" + Number(n).toFixed(n < 1 ? 4 : 2));
function bracket(t) { return esc(t).replace(/\[([^\]]+)\]/g, '<span class="var">[$1]</span>'); }

function outlierBadge(o, approx, inline = false) {
  if (o == null) return `<span class="badge o1 ${inline ? "inline-badge" : ""}" title="Needs at least 5 Reels on this account">n/a</span>`;
  const cls = o >= 5 ? "o4" : o >= 2 ? "o3" : o >= 1 ? "o2" : "o1";
  return `<span class="badge ${cls} ${inline ? "inline-badge" : ""}" title="${approx ? "Approximate: fewer than 5 prior Reels in the 90 days, used the account's overall median" : "Views vs this account's median in the 90 days before"}">${o.toFixed(1)}x${approx ? " <small>approx</small>" : ""}</span>`;
}

function toast(msg, ms = 2600) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), ms);
}
async function copyText(text, label = "Copied") {
  try { await navigator.clipboard.writeText(text); }
  catch { const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
  toast(label);
}
function store(key, val) { try { if (val === undefined) { const v = localStorage.getItem(key); return v ? JSON.parse(v) : null; } localStorage.setItem(key, JSON.stringify(val)); } catch { return null; } }

/* ---------- glare ---------- */
(function glare() {
  let cur = null;
  const reset = (el) => { if (el) { el.style.removeProperty("--gx"); el.style.removeProperty("--gy"); } };
  document.addEventListener("pointermove", (e) => {
    const host = e.target.closest ? e.target.closest(".glare-host") : null;
    if (host !== cur) { reset(cur); cur = host; }
    if (!host) return;
    const r = host.getBoundingClientRect();
    const px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
    host.style.setProperty("--gx", ((1 - px) * 100).toFixed(1) + "%");
    host.style.setProperty("--gy", (py * 100).toFixed(1) + "%");
  });
  document.addEventListener("pointerleave", () => { reset(cur); cur = null; }, true);
})();

/* ---------- layout ---------- */
const NAV = [
  ["feed", "Feed", "feed", "#/feed"], ["hooks", "Hooks", "hook", "#/hooks"], ["rehooks", "Rehooks", "rehook", "#/rehooks"],
  ["accounts", "Accounts", "users", "#/accounts"], ["shortlist", "Shortlist", "star", "#/shortlist"], ["settings", "Settings", "gear", "#/settings"],
];
function renderNav(active) {
  $("#nav").innerHTML = NAV.map(([k, label, ic, href]) => {
    const c = k === "shortlist" ? state.counts.shortlist : null;
    return `<a href="${href}" class="${k === active ? "on" : ""}">${icon(ic)}<span>${label}</span>${c ? `<span class="count">${c}</span>` : ""}</a>`;
  }).join("");
}
$("#brandMark").innerHTML = icon("trend", "lg");

function setJobPill(j) {
  const pill = $("#jobPill"); const parts = [];
  if (j.refresh.running) parts.push("Refreshing: " + j.refresh.message);
  if (j.transcribe.running) parts.push(`Transcribing ${j.transcribe.done}/${j.transcribe.total}`);
  if (j.breakdown.running) parts.push(`Breaking down ${j.breakdown.done}/${j.breakdown.total}`);
  pill.hidden = !parts.length;
  pill.innerHTML = parts.length ? `<span class="spin"></span><span>${esc(parts.join("  |  "))}</span>` : "";
}
async function pollJobs() {
  let delay = 8000;
  try {
    const j = await api("jobs"); state.jobs = j; setJobPill(j);
    const running = j.refresh.running || j.transcribe.running || j.breakdown.running;
    if (running) delay = 2500;
    if (state.prevRunning && !running) {
      if (j.refresh.error) toast("Refresh failed: " + j.refresh.error, 6000);
      else if (j.refresh.result && state.prevRefresh) toast(`Refresh done: ${j.refresh.result.items} Reels, ${fmtUsd(j.refresh.result.cost_usd)}`, 5000);
      onJobsFinished();
    }
    state.prevRunning = running; state.prevRefresh = j.refresh.running || (state.prevRefresh && running);
    if (running && state.liveView) state.liveView(j);
  } catch { /* server busy */ }
  setTimeout(pollJobs, delay);
}
function onJobsFinished() { const h = location.hash; if (/^#\/(feed|reel|accounts|hooks|rehooks|shortlist)/.test(h) && !document.activeElement?.matches("input,textarea")) route(true); }

/* ---------- first-run setup ---------- */
function setupBanner(page) {
  let b = $("#setupBanner");
  if (!b) { b = document.createElement("div"); b.id = "setupBanner"; $(".view").before(b); }
  const su = state.setup;
  if (!su || state.demo || page === "settings" || (su.apify && su.ai)) { b.innerHTML = ""; return; }
  const step = !su.apify ? "Step 1: add your free Apify key so the app can pull Reels."
    : "Optional: add a Claude key to unlock AI breakdowns of hooks, rehooks and editing.";
  b.innerHTML = `<div class="alert ${su.apify ? "" : "bad"} setup"><span>${step}</span><a class="btn sm primary" href="#/settings">Open Settings</a></div>`;
}

/* ---------- router ---------- */
async function route(soft = false) {
  state.liveView = null;
  const h = location.hash || "#/feed";
  const [, page, arg] = h.split("/");
  try { const s = await api("state"); state.counts = { ...s.counts }; state.demo = s.demo; $("#demoBadge").hidden = !s.demo; state.setup = s.setup; state.counts.shortlist = (await api("reels?shortlist=1&limit=1")).total; } catch { /* ignore */ }
  renderNav(page === "reel" ? "feed" : page);
  setupBanner(page);
  $("#crumb").textContent = "";
  const v = view();
  if (!soft) v.innerHTML = "";
  try {
    if (page === "feed") await pageFeed(false);
    else if (page === "shortlist") await pageFeed(true);
    else if (page === "reel") await pageDetail(parseInt(arg, 10), soft);
    else if (page === "hooks") await pageHooks();
    else if (page === "rehooks") await pageRehooks();
    else if (page === "accounts") await pageAccounts();
    else if (page === "settings") await pageSettings();
    else location.hash = "#/feed";
  } catch (e) { v.innerHTML = `<div class="alert bad">${esc(e.message)}</div>`; }
}
window.addEventListener("hashchange", () => route());

/* ---------- reel card ---------- */
function reelCard(r) {
  const chips = [];
  if (r.transcribed) chips.push('<span class="chip tx">Transcribed</span>');
  else if (r.tx_status === "link_expired") chips.push('<span class="chip ex" title="Next refresh brings fresh links">Link expired</span>');
  if (r.broken_down) chips.push('<span class="chip bd">Broken down</span>');
  if (r.shortlisted) chips.push(`<span class="chip sl">${icon("starFill")} Shortlisted</span>`);
  if (r.brand_deal) chips.push('<span class="chip br">Brand deal</span>');
  return `<a class="card glare-host" href="#/reel/${r.id}" data-id="${r.id}">
    <div class="thumb"><img loading="lazy" src="/thumbs/${esc(r.shortcode)}.jpg" alt="">
      <span class="badge-pos">${outlierBadge(r.outlier, r.approx)}</span>
      ${r.duration ? `<span class="dur">${fmtTime(r.duration)}</span>` : ""}</div>
    <div class="card-body">
      <div class="card-top"><span class="handle">@${esc(r.handle)}</span><span class="muted small">${ago(r.posted_at)}</span></div>
      <div class="stats"><span><b>${fmtNum(r.views)}</b> views</span><span>ER <b>${fmtEr(r.er)}</b></span></div>
      <div class="chips">${chips.join("")}</div>
    </div></a>`;
}

/* ---------- feed ---------- */
const DEFAULT_FILTERS = { accounts: [], omin: "", omax: "", vmin: "", ermin: "", recentN: "", recentUnit: "days", status: [], nobrand: false, q: "", sort: "outlier" };
function filterParams(f) {
  const p = new URLSearchParams();
  if (f.accounts.length) p.set("accounts", f.accounts.join(","));
  for (const k of ["omin", "omax", "vmin", "ermin", "q"]) if (f[k] !== "" && f[k] != null) p.set(k, f[k]);
  if (f.recentN) p.set("days", String(Number(f.recentN) * ({ days: 1, weeks: 7, months: 30 }[f.recentUnit] || 1)));
  if (f.status.length) p.set("status", f.status.join(","));
  if (f.nobrand) p.set("nobrand", "1");
  p.set("sort", f.sort); p.set("limit", "1000");
  return p;
}
async function pageFeed(shortlistOnly) {
  const v = view();
  const accts = (await api("accounts")).accounts;
  let f = { ...DEFAULT_FILTERS, ...(store("igr.filters") || {}) };
  if (shortlistOnly) f = { ...DEFAULT_FILTERS, sort: "outlier" };
  f.accounts = f.accounts.filter((a) => accts.some((x) => x.handle === a));
  const title = shortlistOnly ? "Shortlist" : "Feed";
  v.innerHTML = `<div class="page-head"><div><h1>${title}</h1><p>${shortlistOnly ? "Reels you starred to remake or study." : "Reels from your tracked accounts, ranked by how far they beat the account's usual views."}</p></div></div>
  <div class="feed">
    ${shortlistOnly ? "<div></div>" : `<aside class="filters" id="filters">
      <label class="f">Search caption and transcript<input type="search" id="fq" placeholder="keyword" value="${esc(f.q)}"></label>
      <label class="f">Sort by<select id="fsort">${[["outlier", "Outlier score"], ["views", "Views"], ["er", "Engagement rate"], ["newest", "Newest"]].map(([k, l]) => `<option value="${k}" ${f.sort === k ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <div><div class="label" style="margin-bottom:6px">Accounts</div><div class="acct-list">${accts.length ? accts.map((a) => `<label class="chk"><input type="checkbox" class="facct" value="${esc(a.handle)}" ${f.accounts.includes(a.handle) ? "checked" : ""}>@${esc(a.handle)}</label>`).join("") : '<span class="muted small">No accounts yet</span>'}</div></div>
      <div class="row2"><label class="f">Outlier min<input type="number" step="0.1" id="fomin" value="${esc(f.omin)}"></label><label class="f">Outlier max<input type="number" step="0.1" id="fomax" value="${esc(f.omax)}"></label></div>
      <div class="row2"><label class="f">Min views<input type="number" id="fvmin" value="${esc(f.vmin)}"></label><label class="f">Min ER %<input type="number" step="0.1" id="fermin" value="${esc(f.ermin)}"></label></div>
      <div class="row3"><label class="f">Posted in last<input type="number" min="1" id="frn" value="${esc(f.recentN)}"></label><label class="f">&nbsp;<select id="fru">${["days", "weeks", "months"].map((u) => `<option ${f.recentUnit === u ? "selected" : ""}>${u}</option>`).join("")}</select></label></div>
      <div><div class="label" style="margin-bottom:6px">Status</div>
        ${[["transcribed", "Transcribed"], ["broken", "Broken down"], ["shortlisted", "Shortlisted"]].map(([k, l]) => `<label class="chk"><input type="checkbox" class="fstat" value="${k}" ${f.status.includes(k) ? "checked" : ""}>${l}</label>`).join("")}
        <label class="chk" style="margin-top:4px"><input type="checkbox" id="fnobrand" ${f.nobrand ? "checked" : ""}>Exclude brand deals</label></div>
      <button class="btn sm" id="fclear">${icon("x")} Clear filters</button>
    </aside>`}
    <section><div class="count-line" id="countLine"></div><div class="grid" id="grid"></div></section>
  </div>`;
  const load = async () => {
    const q = shortlistOnly ? "reels?shortlist=1&sort=outlier&limit=1000" : "reels?" + filterParams(f).toString();
    const data = await api(q);
    state.listIds = data.ids; state.backHash = location.hash;
    $("#countLine").innerHTML = `<span>Showing ${data.reels.length} of ${data.total}</span>`;
    if (!data.reels.length) {
      const none = !accts.length;
      $("#grid").innerHTML = "";
      $("#grid").insertAdjacentHTML("beforebegin", "");
      $("#grid").innerHTML = `<div class="empty" style="grid-column:1/-1"><h2>${none ? "Add your accounts to start" : shortlistOnly ? "Nothing shortlisted yet" : "No Reels match"}</h2>
        <div>${none ? "Track about 20 Instagram accounts, then refresh to pull their Reels." : shortlistOnly ? "Press S on any Reel to shortlist it." : "Loosen the filters or refresh your accounts."}</div>
        ${none ? '<a class="btn primary" href="#/accounts">' + icon("users") + " Go to Accounts</a>" : ""}</div>`;
    } else $("#grid").innerHTML = data.reels.map(reelCard).join("");
  };
  const save = () => { if (!shortlistOnly) store("igr.filters", f); };
  const read = () => {
    f.q = $("#fq").value.trim(); f.sort = $("#fsort").value;
    f.accounts = $$(".facct:checked").map((x) => x.value);
    f.omin = $("#fomin").value; f.omax = $("#fomax").value; f.vmin = $("#fvmin").value; f.ermin = $("#fermin").value;
    f.recentN = $("#frn").value; f.recentUnit = $("#fru").value;
    f.status = $$(".fstat:checked").map((x) => x.value); f.nobrand = $("#fnobrand").checked;
    save(); load();
  };
  if (!shortlistOnly) {
    let t; $("#filters").addEventListener("input", () => { clearTimeout(t); t = setTimeout(read, 250); });
    $("#filters").addEventListener("change", () => { clearTimeout(t); read(); });
    $("#fclear").onclick = () => { f = { ...DEFAULT_FILTERS }; save(); pageFeed(false); };
  }
  await load();
}

/* ---------- detail ---------- */
let D = null; // current detail
async function ensureListIds() {
  if (state.listIds.length) return;
  const f = { ...DEFAULT_FILTERS, ...(store("igr.filters") || {}) };
  state.listIds = (await api("reels?" + filterParams(f).toString())).ids;
}
async function pageDetail(id, soft) {
  const keepTab = soft && D && D.id === id ? D.tab : "breakdown";
  const r = await api("reels/" + id);
  D = { id, r, tab: keepTab, sel: -1 };
  await ensureListIds();
  $("#crumb").innerHTML = `<a href="${esc(state.backHash)}">${icon("left")} Back</a>`;
  drawDetail();
  state.liveView = (j) => { if (j.breakdown.running || j.transcribe.running) { /* refreshed by onJobsFinished */ } };
}
function idx() { return state.listIds.indexOf(D.id); }
function go(delta) {
  const i = idx(); const n = state.listIds[i + delta];
  if (n != null) location.hash = "#/reel/" + n; else toast(delta > 0 ? "Last Reel in this list" : "First Reel in this list");
}
function drawDetail() {
  const r = D.r; const bd = r.breakdown;
  const tabs = [["breakdown", "Breakdown"], ["transcript", "Transcript"], ["comments", `Comments (${r.comments_list.length})`], ["notes", "My Notes"], ["actions", "Actions"]];
  const i = idx();
  view().innerHTML = `
  <div class="detail-nav">
    <button class="btn sm" id="prevBtn" ${i <= 0 ? "disabled" : ""}>${icon("left")} Prev <kbd>&larr;</kbd></button>
    <button class="btn sm" id="nextBtn" ${i < 0 || i >= state.listIds.length - 1 ? "disabled" : ""}>Next ${icon("right")} <kbd>&rarr;</kbd></button>
    <span class="muted small">${i >= 0 ? `${i + 1} of ${state.listIds.length}` : ""}</span><span class="sp"></span>
    <button class="btn sm ${r.shortlisted ? "on" : ""}" id="slBtn">${icon(r.shortlisted ? "starFill" : "star")} ${r.shortlisted ? "Shortlisted" : "Shortlist"} <kbd>S</kbd></button>
  </div>
  <div class="detail">
    <div class="detail-left">
      <div class="embed-wrap glare-host"><iframe src="https://www.instagram.com/reel/${esc(r.shortcode)}/embed/" loading="lazy" allowfullscreen title="Instagram embed"></iframe>
        <div class="embed-fallback"><span>Embed blank or blocked?</span><a class="btn sm" href="${esc(r.url)}" target="_blank" rel="noopener">${icon("ext")} Open on Instagram</a></div></div>
      <div class="panel" style="padding:12px 14px"><div class="card-top"><b>@${esc(r.handle)}</b>${outlierBadge(r.outlier, r.approx, true)}</div>
        <div class="muted small">${esc(r.owner_full_name || "")} &middot; posted ${ago(r.posted_at)} &middot; ${fmtTime(r.duration)}</div>
        ${r.brand_deal ? '<div class="chips" style="margin-top:6px"><span class="chip br">Brand deal</span></div>' : ""}</div>
      <div class="stat-grid">
        <div class="stat"><div class="k">Views</div><div class="v">${fmtNum(r.views)}</div></div>
        <div class="stat"><div class="k">Likes</div><div class="v">${fmtNum(r.likes)}</div></div>
        <div class="stat"><div class="k">Comments</div><div class="v">${fmtNum(r.comments)}</div></div>
        <div class="stat"><div class="k">ER</div><div class="v">${fmtEr(r.er)}</div></div>
        <div class="stat"><div class="k">Play count</div><div class="v">${fmtNum(r.view_fields.play)}</div></div>
        <div class="stat"><div class="k">View count</div><div class="v">${fmtNum(r.view_fields.view)}</div></div>
      </div>
      ${editPanel(r)}
    </div>
    <div>
      <div class="tabs" role="tablist">${tabs.map(([k, l]) => `<button class="tab ${D.tab === k ? "on" : ""}" data-tab="${k}">${l}</button>`).join("")}</div>
      <div id="tabBody"></div>
    </div>
  </div>`;
  $("#prevBtn").onclick = () => go(-1); $("#nextBtn").onclick = () => go(1); $("#slBtn").onclick = toggleShortlist;
  $$(".tab").forEach((b) => (b.onclick = () => { D.tab = b.dataset.tab; $$(".tab").forEach((x) => x.classList.toggle("on", x === b)); drawTab(); }));
  drawTab();
}
function editPanel(r) {
  const e = r.editing;
  if (!e) return `<div class="panel" style="padding:12px 14px"><h2 style="margin-bottom:4px">Editing</h2><div class="muted small">Cut detection runs with the transcript.</div></div>`;
  const dur = r.duration || 1;
  const ticks = e.cuts.map((t) => `<i style="left:${Math.min(100, (t / dur) * 100)}%" title="${t.toFixed(1)}s"></i>`).join("");
  return `<div class="panel" style="padding:12px 14px"><div class="card-top"><h2 style="margin:0">Editing</h2><span class="chip">${esc(e.pace || "")}</span></div>
    <div class="cutbar" title="Each line is a cut">${ticks}</div>
    <div class="stat-grid" style="margin-top:8px">
      <div class="stat"><div class="k">Cuts</div><div class="v">${e.cut_count}</div></div>
      <div class="stat"><div class="k">Avg shot</div><div class="v">${e.avg_shot == null ? "n/a" : e.avg_shot + "s"}</div></div>
      <div class="stat"><div class="k">Cuts / min</div><div class="v">${e.cuts_per_min ?? "n/a"}</div></div>
    </div>
    <div class="muted small" style="margin-top:6px">${e.first_cut == null ? "One continuous shot." : `First cut at ${e.first_cut.toFixed(1)}s.`} Auto-detected hard cuts; zooms and text pops are not counted.</div></div>`;
}
function drawTab() { const f = { breakdown: tabBreakdown, transcript: tabTranscript, comments: tabComments, notes: tabNotes, actions: tabActions }[D.tab]; f($("#tabBody")); }

function emptyBreakdown(el) {
  const r = D.r;
  const can = r.transcribed && r.can_act;
  el.innerHTML = `<div class="empty"><h2>No breakdown yet</h2>
    <div>${r.transcribed ? "Run the AI breakdown to get the hook, rehooks, structure and takeaways." : r.tx_status === "link_expired" ? "The video link expired. Refresh the account, then transcribe." : "This Reel needs a transcript first."}</div>
    <button class="btn primary" id="bdGo" ${can ? "" : "disabled"}>${icon("spark")} Break down <kbd>B</kbd></button>
    ${!r.can_act ? '<div class="small">Demo mode: breakdowns are disabled.</div>' : ""}</div>`;
  const b = $("#bdGo"); if (b) b.onclick = runBreakdown;
}
function tabBreakdown(el) {
  const r = D.r, b = r.breakdown;
  if (!b) return emptyBreakdown(el);
  const dur = r.duration || r.transcript.segments.at(-1)?.end || 1;
  const h = b.spoken_hook;
  const pos = (t) => Math.min(100, Math.max(0, (t / dur) * 100));
  const mk = [`<button class="mk hook" style="left:${pos(h.start)}%" title="Hook ${fmtTime(h.start)}"></button>`]
    .concat(b.rehooks.map((x, i) => `<button class="mk" data-i="${i}" style="left:${pos(x.time)}%" title="${fmtTime(x.time)} ${esc(x.technique)}"></button>`))
    .concat(b.cta?.text ? [`<button class="mk cta" style="left:${pos(b.cta.time)}%" title="CTA ${fmtTime(b.cta.time)}"></button>`] : []);
  const hues = [210, 262, 330, 24, 150, 190];
  const secs = b.structure.sections;
  el.innerHTML = `
  <div class="panel" style="margin-bottom:14px"><div class="label">Summary</div><p style="margin:6px 0 0">${esc(b.summary)}</p>
    <div class="cols2" style="margin-top:12px"><div><div class="label">Topic</div>${esc(b.topic)}</div><div><div class="label">Angle</div>${esc(b.angle)}</div>
    <div><div class="label">Idea seed</div>${esc(b.seed)}</div><div><div class="label">Format</div>${esc(b.structure.format_category)}${b.structure.format_type ? " / " + esc(b.structure.format_type) : ""}</div></div></div>
  <div class="hook-card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><span class="tag">${esc(h.category)}</span><span class="muted small">${fmtTime(h.start)} to ${fmtTime(h.end)}</span></div>
    <div class="quote">&ldquo;${esc(h.text)}&rdquo;</div>
    <div><div class="label" style="margin-bottom:4px">Template</div><div class="tmpl">${bracket(h.template)}</div></div>
    <div class="muted">${esc(h.why_it_works)}</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn sm" id="cpTmpl">${icon("copy")} Copy template</button><button class="btn sm" id="cpHook">${icon("copy")} Copy spoken hook</button></div>
    ${b.hook_alignment ? `<div><div class="label">Hook alignment</div>${esc(b.hook_alignment)}</div>` : ""}
  </div>
  <div class="panel" style="margin-top:14px"><h2>Rehook timeline</h2>
    <div class="timeline"><div class="bar"></div>${mk.join("")}<div class="ends"><span>00:00</span><span>${fmtTime(dur)}</span></div></div>
    <div class="legend"><span><i style="background:var(--accent)"></i>Hook</span><span><i style="background:var(--hot)"></i>Rehook</span><span><i style="background:var(--good)"></i>CTA</span></div>
    ${b.rehooks.length ? b.rehooks.map((x, i) => `<div class="rh-item" data-i="${i}"><div><span class="t">${fmtTime(x.time)}</span> <span class="muted small">(${Math.round(pos(x.time))}% in)</span> &middot; <b class="tech-title">${esc(x.technique)}</b></div><div>&ldquo;${esc(x.line)}&rdquo;</div><div class="muted small">${esc(x.purpose)}</div></div>`).join("") : '<div class="muted">No rehooks found.</div>'}
  </div>
  <div class="panel"><h2>Structure</h2>
    ${secs.length ? `<div class="seg-bar">${secs.map((s, i) => `<div style="width:${Math.max(4, ((s.end - s.start) / dur) * 100)}%;background:hsl(${hues[i % hues.length]},55%,45%)" title="${esc(s.name)}">${esc(s.name)}</div>`).join("")}</div>` : ""}
    ${secs.map((s) => `<div class="sec-row"><div class="t">${fmtTime(s.start)}-${fmtTime(s.end)}</div><div><b>${esc(s.name)}</b><div class="muted">${esc(s.summary)}</div></div></div>`).join("")}
  </div>
  ${b.common_belief || b.contrarian_reality ? `<div class="panel"><h2>Belief vs reality</h2><div class="vs"><div class="a"><div class="label">Common belief</div>${esc(b.common_belief) || "-"}</div><div class="b"><div class="label">Contrarian reality</div>${esc(b.contrarian_reality) || "-"}</div></div>
    ${b.supporting_evidence.length ? `<div class="label" style="margin-top:10px">Supporting evidence</div><ul style="margin:4px 0 0;padding-left:18px">${b.supporting_evidence.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}</div>` : ""}
  ${b.editing_read ? `<div class="panel"><h2>Editing style</h2><p style="margin:0">${esc(b.editing_read)}</p></div>` : ""}
  <div class="panel"><h2>CTA</h2>${b.cta.text ? `<div><span class="tag">${esc(b.cta.type || "CTA")}</span> <span class="muted small">at ${fmtTime(b.cta.time)}</span></div><p style="margin:8px 0 0">&ldquo;${esc(b.cta.text)}&rdquo;</p>` : '<div class="muted">No CTA.</div>'}</div>
  <div class="panel"><h2>Takeaways for you</h2>${b.takeaways.map((t, i) => `<div class="takeaway"><span class="n">${i + 1}</span><span>${esc(t)}</span></div>`).join("")}</div>`;
  $("#cpTmpl").onclick = () => copyText(h.template, "Template copied");
  $("#cpHook").onclick = () => copyText(h.text, "Hook copied");
  const sel = (i) => { $$(".rh-item").forEach((e) => e.classList.toggle("sel", +e.dataset.i === i)); $$(".timeline .mk[data-i]").forEach((e) => e.classList.toggle("sel", +e.dataset.i === i)); };
  $$(".timeline .mk[data-i]").forEach((m) => (m.onclick = () => { const i = +m.dataset.i; sel(i); $(`.rh-item[data-i="${i}"]`).scrollIntoView({ block: "nearest", behavior: "smooth" }); }));
  $$(".rh-item").forEach((m) => (m.onclick = () => sel(+m.dataset.i)));
}

function tabTranscript(el) {
  const r = D.r, t = r.transcript, b = r.breakdown;
  if (t.status !== "done") {
    el.innerHTML = `<div class="empty"><h2>${t.status === "link_expired" ? "Video link expired" : t.status === "failed" ? "Transcription failed" : "Not transcribed yet"}</h2>
      <div>${t.status === "link_expired" ? "Refresh this account to get fresh links, then transcribe again." : esc(t.error || "The background queue handles this, highest outlier first.")}</div>
      <button class="btn primary" id="reTx" ${r.can_act ? "" : "disabled"}>${icon("mic")} Transcribe now</button></div>`;
    $("#reTx").onclick = retranscribe; return;
  }
  const segs = t.segments; const hook = b?.spoken_hook;
  const isHook = (s) => hook && s.start < hook.end - 0.05 && s.end > hook.start + 0.05;
  const rhFor = (s) => b?.rehooks.find((x) => x.time >= s.start - 0.6 && x.time < s.end);
  el.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px;flex-wrap:wrap">
      <span class="muted small">${segs.length} lines &middot; ${esc(t.language || "")} &middot; ${t.words.length} words${b ? " &middot; hook and rehook lines highlighted" : ""}</span>
      <button class="btn sm" id="cpTr">${icon("copy")} Copy transcript</button></div>
    <div class="panel" style="padding:10px">${segs.map((s) => { const rh = rhFor(s); const hk = isHook(s);
      return `<div class="tr-line ${hk ? "hk" : rh ? "rh" : ""}"><span class="t">${fmtTime(s.start)}</span><span>${esc(s.text)}</span>${hk ? '<span class="why" style="color:var(--accent)">Hook</span>' : rh ? `<span class="why" style="color:var(--hot)">Rehook: ${esc(rh.technique)}</span>` : ""}</div>`; }).join("")}</div>`;
  $("#cpTr").onclick = () => copyText(segs.map((s) => `[${fmtTime(s.start)}] ${s.text}`).join("\n"), "Transcript copied");
}
function tabComments(el) {
  const c = D.r.comments_list;
  el.innerHTML = c.length ? `<div class="panel">${c.map((x) => `<div class="cm"><div><b>@${esc(x.user || "user")}</b> ${x.likes ? `<span class="muted small">${x.likes} likes</span>` : ""}</div><div>${esc(x.text)}</div></div>`).join("")}</div>`
    : '<div class="empty"><h2>No comments stored</h2><div>Apify returns the latest few comments per Reel.</div></div>';
}
function tabNotes(el) {
  const n = D.r.notes;
  const fields = [["visual_hook", "Visual hook", "What do you see in the first 2 seconds?"], ["onscreen_text", "On-screen text hook", "Words on screen at the start"], ["editing", "Editing and b-roll", "Cuts, zooms, b-roll, sound effects"], ["other", "Other", "Anything else worth stealing"]];
  el.innerHTML = `<div class="panel"><div style="display:flex;justify-content:space-between"><h2>Visual analysis (yours)</h2><span class="saved" id="saved"></span></div>
    <div style="display:grid;gap:12px">${fields.map(([k, l, p]) => `<label class="f">${l}<textarea data-k="${k}" placeholder="${p}">${esc(n[k])}</textarea></label>`).join("")}</div></div>`;
  let t;
  $$("#tabBody textarea").forEach((ta) => ta.addEventListener("input", () => {
    $("#saved").textContent = "Typing..."; clearTimeout(t);
    t = setTimeout(async () => {
      const body = {}; $$("#tabBody textarea").forEach((x) => (body[x.dataset.k] = x.value)); Object.assign(D.r.notes, body);
      try { await api("reels/" + D.id + "/notes", { body }); $("#saved").textContent = "Saved"; } catch (e) { $("#saved").textContent = "Save failed: " + e.message; }
    }, 600);
  }));
}
function tabActions(el) {
  const r = D.r;
  el.innerHTML = `<div class="panel"><div class="action-grid">
    <button class="btn primary" id="aBd" ${r.transcribed && r.can_act ? "" : "disabled"}>${icon("spark")} ${r.broken_down ? "Re-run breakdown" : "Break down"} <kbd>B</kbd></button>
    <button class="btn" id="aTx" ${r.can_act ? "" : "disabled"}>${icon("mic")} Re-transcribe</button>
    <button class="btn ${r.shortlisted ? "on" : ""}" id="aSl">${icon(r.shortlisted ? "starFill" : "star")} ${r.shortlisted ? "Remove from shortlist" : "Shortlist"} <kbd>S</kbd></button>
    <button class="btn" id="aHook" ${r.breakdown ? "" : "disabled"}>${icon("copy")} Copy hook</button>
    <a class="btn" href="${esc(r.url)}" target="_blank" rel="noopener">${icon("ext")} Open on Instagram</a></div>
    <div class="kbd-list"><div class="label">Keyboard</div>
      <div><kbd>&larr;</kbd> <kbd>&rarr;</kbd> previous / next Reel in the list</div><div><kbd>S</kbd> shortlist &nbsp; <kbd>B</kbd> break down &nbsp; <kbd>Esc</kbd> back to the list</div></div>
    ${!r.can_act ? '<div class="alert" style="margin-top:12px">Demo mode: transcription and breakdown are disabled.</div>' : ""}</div>`;
  $("#aBd").onclick = runBreakdown; $("#aTx").onclick = retranscribe; $("#aSl").onclick = toggleShortlist;
  $("#aHook").onclick = () => copyText(r.breakdown.spoken_hook.template, "Hook template copied");
}

async function toggleShortlist() {
  const v = !D.r.shortlisted;
  try { await api(`reels/${D.id}/shortlist`, { body: { value: v } }); D.r.shortlisted = v; toast(v ? "Shortlisted" : "Removed from shortlist"); drawDetail(); }
  catch (e) { toast(e.message); }
}
async function runBreakdown() {
  if (!D.r.transcribed) return toast("Transcribe this Reel first");
  try { await api(`reels/${D.id}/breakdown`, { body: {} }); toast("Breakdown started. This takes about a minute."); pollJobsSoon(); } catch (e) { toast(e.message, 4500); }
}
async function retranscribe() {
  try { await api(`reels/${D.id}/retranscribe`, { body: {} }); toast("Re-transcribing"); pollJobsSoon(); } catch (e) { toast(e.message, 4500); }
}
function pollJobsSoon() { setTimeout(async () => { try { const j = await api("jobs"); setJobPill(j); state.prevRunning = true; } catch { /* */ } }, 400); }

document.addEventListener("keydown", (e) => {
  if (!/^#\/reel\//.test(location.hash) || !D) return;
  if ((e.target.matches && e.target.matches("input,textarea,select")) || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "ArrowLeft") { e.preventDefault(); go(-1); }
  else if (e.key === "ArrowRight") { e.preventDefault(); go(1); }
  else if (e.key.toLowerCase() === "s") { e.preventDefault(); toggleShortlist(); }
  else if (e.key.toLowerCase() === "b") { e.preventDefault(); runBreakdown(); }
  else if (e.key === "Escape") { location.hash = state.backHash || "#/feed"; }
});

/* ---------- hooks ---------- */
async function pageHooks() {
  const data = await api("hooks"); const v = view();
  let cat = "All", q = "", sort = "outlier";
  v.innerHTML = `<div class="page-head"><div><h1>Hooks</h1><p>Spoken hooks pulled from your breakdowns. Copy the template, swap the brackets.</p></div>
    <div style="display:flex;gap:8px"><input type="search" id="hq" placeholder="Search hooks" style="width:240px"><select id="hs" style="width:150px"><option value="outlier">Outlier</option><option value="views">Views</option></select></div></div>
    <div class="cat-chips" id="cats"></div><div class="lib-grid" id="lib"></div>`;
  const draw = () => {
    const cats = ["All", ...Object.keys(data.categories)];
    $("#cats").innerHTML = cats.map((c) => `<button class="btn sm ${c === cat ? "on" : ""}" data-c="${esc(c)}">${esc(c)}${c === "All" ? ` (${data.hooks.length})` : ` (${data.categories[c]})`}</button>`).join("");
    $$("#cats .btn").forEach((b) => (b.onclick = () => { cat = b.dataset.c; draw(); }));
    let items = data.hooks.filter((h) => (cat === "All" || h.category === cat) && (!q || (h.text + " " + h.template + " " + h.handle).toLowerCase().includes(q)));
    items.sort((a, b) => sort === "views" ? (b.views || 0) - (a.views || 0) : (b.outlier ?? -1) - (a.outlier ?? -1));
    $("#lib").innerHTML = items.length ? items.map((h, i) => `<div class="lib-card glare-host"><div style="display:flex;justify-content:space-between;align-items:center"><span class="tag">${esc(h.category)}</span>${outlierBadge(h.outlier, h.approx, true)}</div>
      <div class="tmpl">${bracket(h.template)}</div><div class="muted">&ldquo;${esc(h.text)}&rdquo;</div><div class="muted small">@${esc(h.handle)} &middot; ${fmtNum(h.views)} views</div>
      <div style="display:flex;gap:6px"><button class="btn sm" data-i="${i}" data-w="t">${icon("copy")} Copy template</button><button class="btn sm" data-i="${i}" data-w="o">${icon("copy")} Original</button><a class="btn sm" href="#/reel/${h.reel_id}">Open</a></div></div>`).join("")
      : `<div class="empty" style="grid-column:1/-1"><h2>${data.hooks.length ? "No hooks match" : "No hooks yet"}</h2><div>${data.hooks.length ? "Try another category or search." : "Break down a Reel to add its hook here."}</div></div>`;
    $$("#lib [data-w]").forEach((b) => (b.onclick = () => { const h = items[+b.dataset.i]; copyText(b.dataset.w === "t" ? h.template : h.text, "Copied"); }));
  };
  $("#hq").oninput = (e) => { q = e.target.value.toLowerCase(); draw(); };
  $("#hs").onchange = (e) => { sort = e.target.value; draw(); };
  draw();
}

/* ---------- rehooks ---------- */
async function pageRehooks() {
  const d = await api("rehooks"); const v = view();
  const techs = Object.keys(d.groups);
  const maxHi = Math.max(1, ...d.hi.techniques.map((t) => t[1]));
  v.innerHTML = `<div class="page-head"><div><h1>Rehooks</h1><p>The lines that pull viewers back in mid-video, grouped by technique.</p></div></div>
  <div class="stat-cards">
    <div class="stat"><div class="k">Rehooks logged</div><div class="v">${d.total}</div></div>
    <div class="stat"><div class="k">Average position</div><div class="v">${d.avg_pct == null ? "n/a" : d.avg_pct.toFixed(0) + "% in"}</div></div>
    <div class="stat"><div class="k">Reels at 2x or more</div><div class="v">${d.hi.reels}</div></div>
    <div class="stat"><div class="k">Avg position at 2x+</div><div class="v">${d.hi.avg_pct == null ? "n/a" : d.hi.avg_pct.toFixed(0) + "% in"}</div></div></div>
  ${d.hi.techniques.length ? `<div class="panel" style="margin-bottom:18px"><h2>Most common techniques in Reels at 2x or more</h2>${d.hi.techniques.slice(0, 8).map(([t, n]) => `<div class="bar-row"><span class="tech-title">${esc(t)}</span><div class="meter"><div style="width:${(n / maxHi) * 100}%"></div></div><b>${n}</b></div>`).join("")}</div>` : ""}
  ${techs.length ? techs.map((t) => `<div class="panel"><h2 class="tech-title">${esc(t)} <span class="muted small">(${d.groups[t].length})</span></h2>
    ${d.groups[t].map((x) => `<div class="rh-item"><div><span class="t">${fmtTime(x.time)}</span> <span class="muted small">${x.pct == null ? "" : Math.round(x.pct) + "% in"} &middot; @${esc(x.handle)}</span> ${outlierBadge(x.outlier, x.approx, true)}</div><div>&ldquo;${esc(x.line)}&rdquo;</div><div class="muted small">${esc(x.purpose)} &middot; <a href="#/reel/${x.reel_id}">Open Reel</a></div></div>`).join("")}</div>`).join("")
    : '<div class="empty"><h2>No rehooks yet</h2><div>Rehooks appear after you break down a Reel.</div></div>'}`;
}

/* ---------- accounts ---------- */
async function pageAccounts() {
  const v = view();
  const [{ accounts }, est] = await Promise.all([api("accounts"), api("refresh/estimate")]);
  const u = est.usage;
  const used = u.used, lim = u.limit || 5;
  v.innerHTML = `<div class="page-head"><div><h1>Accounts</h1><p>Track about 20 Instagram creators. Their Reels feed the outlier scores.</p></div>
    <button class="btn primary" id="refBtn" ${accounts.length ? "" : "disabled"}>${icon("refresh")} Refresh</button></div>
  <div class="cols2" style="margin-bottom:14px">
    <div class="panel"><h2>Add accounts</h2><div style="display:flex;gap:8px"><input type="text" id="addIn" placeholder="@handle or instagram.com/profile (paste several)"><button class="btn primary" id="addBtn">${icon("plus")} Add</button></div>
      <div class="muted small" style="margin-top:8px">New accounts pull ${est.plan.groups.find((g) => g.kind === "backfill")?.limit || 40} Reels once. Later refreshes pull ${est.plan.groups.find((g) => g.kind === "refresh")?.limit || 15} per account.</div></div>
    <div class="panel"><h2>Apify credit (this month)</h2>
      ${used == null ? `<div class="muted">${state.demo ? "Demo mode: no Apify calls." : esc(u.error || "Usage unavailable.")}</div>` : `<div class="kv"><span>Used</span><b>${fmtUsd(used)} of ${fmtUsd(lim)}</b></div><div class="meter ${used / lim > .8 ? "warn" : ""}" style="margin:10px 0"><div style="width:${Math.min(100, (used / lim) * 100)}%"></div></div><div class="muted small">Remaining ${fmtUsd(u.remaining)}. Next refresh est. ${fmtUsd(est.plan.estimate.usd)}.</div>`}
    </div></div>
  ${accounts.length ? `<div class="panel" style="padding:0;overflow:auto"><table><thead><tr><th>Account</th><th class="num">Reels tracked</th><th class="num">90-day median</th><th class="num">Best outlier</th><th>Editing pace</th><th>Last refreshed</th><th></th></tr></thead><tbody>
    ${accounts.map((a) => `<tr><td><b>@${esc(a.handle)}</b>${a.full_name ? `<div class="muted small">${esc(a.full_name)}</div>` : ""}${!a.active ? ' <span class="chip">Paused</span>' : ""}${!a.backfilled ? ' <span class="chip sl">New</span>' : ""}</td>
      <td class="num">${a.reels}</td><td class="num">${fmtNum(a.median90)}</td><td class="num">${a.best_outlier == null ? "n/a" : outlierBadge(a.best_outlier, false, true)}</td><td>${a.avg_shot == null ? '<span class="muted">n/a</span>' : `${esc(a.pace)}<div class="muted small">${a.avg_shot}s per shot</div>`}</td><td>${a.last_refreshed ? ago(a.last_refreshed) : "never"}</td>
      <td><div class="row-actions"><button class="btn sm" data-pause="${esc(a.handle)}" data-act="${a.active ? 0 : 1}">${icon(a.active ? "pause" : "play")} ${a.active ? "Pause" : "Resume"}</button><button class="btn sm danger" data-rm="${esc(a.handle)}" data-n="${a.reels}">${icon("trash")} Remove</button></div></td></tr>`).join("")}</tbody></table></div>`
    : `<div class="empty"><h2>Add your accounts to start</h2><div>Paste @handles or profile links above. Then hit Refresh to pull their Reels.</div></div>`}`;
  const add = async () => {
    const val = $("#addIn").value; if (!val.trim()) return;
    const r = await api("accounts", { body: { input: val } });
    toast(`Added ${r.added.length}` + (r.existing.length ? `, ${r.existing.length} already tracked` : "") + (r.invalid.length ? `, skipped: ${r.invalid.join(" ")}` : ""), 4000);
    pageAccounts();
  };
  $("#addBtn").onclick = add; $("#addIn").onkeydown = (e) => { if (e.key === "Enter") add(); };
  $$("[data-pause]").forEach((b) => (b.onclick = async () => { await api(`accounts/${b.dataset.pause}/pause`, { body: { active: b.dataset.act === "1" } }); pageAccounts(); }));
  $$("[data-rm]").forEach((b) => (b.onclick = () => confirmModal(`Remove @${b.dataset.rm}?`, `This deletes its ${b.dataset.n} Reels, transcripts, breakdowns and notes from the app. Pause it instead to keep the data.`, "Remove", async () => { await api("accounts/" + b.dataset.rm, { method: "DELETE" }); pageAccounts(); })));
  $("#refBtn").onclick = () => refreshModal(est);
}
function modal(html) { const m = $("#modal"); $("#modalBody").innerHTML = html; if (!m.open) m.showModal(); return m; }
function closeModal() { $("#modal").close(); }
function confirmModal(title, body, okLabel, fn) {
  modal(`<h2>${esc(title)}</h2><p>${esc(body)}</p><div class="modal-actions"><button class="btn" id="mNo">Cancel</button><button class="btn primary" id="mYes">${esc(okLabel)}</button></div>`);
  $("#mNo").onclick = closeModal; $("#mYes").onclick = async () => { closeModal(); await fn(); };
}
function refreshModal(est) {
  const p = est.plan, u = est.usage;
  const over = est.over_budget;
  modal(`<h2>Refresh accounts</h2>
    ${p.groups.map((g) => `<div class="kv"><span>${g.kind === "backfill" ? "New accounts" : "Existing accounts"} (${g.handles.length}) x ${g.limit} Reels</span><b>${g.handles.length * g.limit}</b></div>`).join("")}
    <div class="kv"><span>Apify runs</span><b>${p.estimate.runs}</b></div>
    <div class="kv"><span>Up to</span><b>${p.estimate.reels} Reels</b></div>
    <div class="kv"><span>Estimated cost</span><b>${fmtUsd(p.estimate.usd)}</b></div>
    <div class="kv"><span>Month-to-date usage</span><b>${u.used == null ? "unknown" : fmtUsd(u.used) + " of " + fmtUsd(u.limit)}</b></div>
    <div class="kv"><span>Remaining free credit</span><b>${u.remaining == null ? "unknown" : fmtUsd(u.remaining)}</b></div>
    ${!est.has_token ? '<div class="alert bad">No Apify key yet. Add it on the <a href="#/settings">Settings</a> page first.</div>' : ""}
    ${u.error && est.has_token ? `<div class="alert bad">${esc(u.error)}</div>` : ""}
    ${over ? '<div class="alert">This is more than your remaining free credit. You would be billed beyond the free $5.</div>' : ""}
    <div class="muted small">Estimate is the maximum. Accounts with fewer Reels cost less. Shares, transcript and video download add-ons stay off.</div>
    <div class="modal-actions"><button class="btn" id="mNo">Cancel</button><button class="btn ${over ? "danger" : "primary"}" id="mYes" ${est.has_token && !state.demo ? "" : "disabled"}>${over ? "Run anyway" : "Run refresh"}</button></div>`);
  $("#mNo").onclick = closeModal;
  $("#mYes").onclick = async () => {
    try { await api("refresh", { body: { confirm: over } }); closeModal(); toast("Refresh started"); state.prevRunning = true; state.prevRefresh = true; pollJobsSoon(); }
    catch (e) { toast(e.message, 5000); }
  };
}

/* ---------- settings ---------- */
async function pageSettings() {
  const s = await api("settings"); const c = s.config; const v = view();
  const jobs = state.jobs || (await api("jobs"));
  const ok = (b) => b ? '<span class="chip ok">Connected</span>' : '<span class="chip bad">Not set</span>';
  v.innerHTML = `<div class="page-head"><div><h1>Settings</h1><p>Changes save when you press Save. Port changes need an app restart.</p></div><button class="btn primary" id="saveBtn">${icon("check")} Save settings</button></div>
  <div class="panel" id="keysPanel"><h2>Your keys</h2>
    <p class="muted" style="margin-top:0">Keys are like passwords that let this app use other services for you. They stay in a file on this computer and are never shown again after you save.</p>
    <div class="key-row"><div><b>1. Apify key</b> ${ok(s.has_token)} <span class="muted small">(required: pulls the Reels)</span>
      <ol class="small muted steps"><li>Make a free account at <a href="https://console.apify.com/sign-up" target="_blank" rel="noopener">apify.com</a> (free plan gives $5 of credit every month).</li>
      <li>Open <a href="https://console.apify.com/settings/integrations" target="_blank" rel="noopener">Settings &rarr; API &amp; Integrations</a>.</li>
      <li>Click the copy button next to your <b>Personal API token</b> and paste it here.</li></ol></div>
      <input type="password" id="kApify" placeholder="${s.has_token ? "Saved. Paste a new one to replace it" : "Paste your Apify key (starts with apify_api_)"}" autocomplete="off"></div>
    <div class="key-row"><div><b>2. Anthropic (Claude) key</b> ${ok(s.ai_backend)} <span class="muted small">(optional: AI breakdowns of hooks, rehooks and editing. About 2 to 5 cents per Reel)</span>
      <ol class="small muted steps"><li>Make an account at <a href="https://console.anthropic.com/" target="_blank" rel="noopener">console.anthropic.com</a> and add a few dollars under <b>Billing</b> ($5 lasts a long time).</li>
      <li>Go to <a href="https://console.anthropic.com/settings/keys" target="_blank" rel="noopener">API Keys</a> and click <b>Create Key</b>.</li>
      <li>Copy it right away (it is only shown once) and paste it here.</li></ol>
      ${s.ai_backend === "cli" && !s.has_anthropic_key ? '<div class="muted small">Using the Claude Code app on this computer instead. No key needed.</div>' : ""}</div>
      <input type="password" id="kAnth" placeholder="${s.has_anthropic_key ? "Saved. Paste a new one to replace it" : "Paste your Anthropic key (starts with sk-ant-)"}" autocomplete="off"></div>
    <button class="btn primary" id="keysBtn">${icon("check")} Save keys</button></div>
  <div class="panel"><h2>Transcription</h2><div class="form-grid">
    <label class="f">Whisper model<select id="sWm">${s.whisper_models.map((m) => `<option ${c.whisper_model === m ? "selected" : ""}>${m}</option>`).join("")}</select></label>
    <label class="f">Port<input type="number" id="sPort" value="${c.port}"></label>
    <label class="f">AI model (sonnet, opus or haiku)<input type="text" id="sBm" value="${esc(c.breakdown_model)}"></label>
    <label class="chk" style="align-self:end"><input type="checkbox" id="sAuto" ${c.auto_transcribe ? "checked" : ""}>Transcribe automatically after a refresh</label></div>
    <div class="muted small" style="margin-top:10px">Transcriber: <b>${s.whisper_installed ? "installed" : "NOT installed (run the start file again)"}</b></div>
    <div id="queueBox" style="margin-top:14px"></div></div>
  <div class="panel"><h2>Apify prices and limits</h2><div class="form-grid">
    <label class="f">Price per Reel (USD)<input type="number" step="0.0001" id="sPr" value="${c.prices.reel}"></label>
    <label class="f">Price per run start (USD)<input type="number" step="0.0001" id="sPs" value="${c.prices.run_start}"></label>
    <label class="f">Free credit per month (USD)<input type="number" step="0.5" id="sFree" value="${c.free_credit_usd}"></label>
    <label class="f">Reels per new account<input type="number" id="sBl" value="${c.backfill_limit}"></label>
    <label class="f">Reels per existing account<input type="number" id="sRl" value="${c.refresh_limit}"></label></div></div>
  <div class="panel"><h2>Persona</h2><p class="muted" style="margin-top:0">Fed to every breakdown so takeaways fit your niche and voice. Stored in <code>${esc(s.notes_dir)}</code>.</p><textarea id="sPersona" style="min-height:260px">${esc(s.persona)}</textarea></div>`;
  const drawQueue = (j) => {
    const t = j.transcribe;
    $("#queueBox").innerHTML = `<div class="kv"><span>Queue</span><b>${t.running ? `Running: ${t.done} of ${t.total} done` : `${t.pending} waiting`}</b></div>
      ${t.errors ? `<div class="alert bad">${t.errors} failed. ${esc(t.last_error || "")}</div>` : ""}${t.expired ? `<div class="alert">${t.expired} links expired. A refresh brings fresh ones.</div>` : ""}
      <div style="display:flex;gap:8px;margin-top:10px"><button class="btn" id="qStart" ${t.running || state.demo ? "disabled" : ""}>${icon("play")} Start queue</button><button class="btn" id="qPause" ${t.running ? "" : "disabled"}>${icon("pause")} Pause</button></div>
      <div class="muted small" style="margin-top:8px">Highest outlier first. Videos stream to a temp folder and are deleted right after.</div>`;
    $("#qStart").onclick = async () => { try { await api("transcribe/start", { body: {} }); pollJobsSoon(); } catch (e) { toast(e.message, 5000); } };
    $("#qPause").onclick = async () => { await api("transcribe/pause", { body: {} }); toast("Pausing after the current Reel"); };
  };
  drawQueue(jobs); state.liveView = drawQueue;
  $("#keysBtn").onclick = async () => {
    const body = { apify_token: $("#kApify").value.trim(), anthropic_key: $("#kAnth").value.trim() };
    if (!body.apify_token && !body.anthropic_key) { toast("Paste a key first"); return; }
    try { await api("keys", { body }); toast("Keys saved"); route(); } catch (e) { toast(e.message, 6000); }
  };
  $("#saveBtn").onclick = async () => {
    try {
      const r = await api("settings", { body: { whisper_model: $("#sWm").value, port: +$("#sPort").value, breakdown_model: $("#sBm").value, auto_transcribe: $("#sAuto").checked,
        prices: { reel: +$("#sPr").value, run_start: +$("#sPs").value }, free_credit_usd: +$("#sFree").value, backfill_limit: +$("#sBl").value, refresh_limit: +$("#sRl").value, persona: $("#sPersona").value } });
      toast(r.restart_needed ? "Saved. Restart the app to use the new port." : "Saved");
    } catch (e) { toast(e.message, 5000); }
  };
}

/* ---------- boot ---------- */
route();
pollJobs();
