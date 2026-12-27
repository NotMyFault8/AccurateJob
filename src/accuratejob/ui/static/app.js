/* AccurateJob interface · plain JS single-page app (no build step, no external dependencies)
 * External text (job descriptions, resumes, model output) is always rendered with textContent; Markdown is escaped first, then given limited formatting.
 */
"use strict";

const TOKEN = document.querySelector('meta[name="accuratejob-token"]').content;
const $ = (sel, root = document) => root.querySelector(sel);
const state = { ws: null, ollama: null, tasksRunning: 0, dirty: false };

// ------------------------------------------------------------------ DOM / SVG / network
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "value") el.value = v;
    else if (k === "checked") el.checked = !!v;
    else if (k === "href") el.setAttribute("href", safeUrl(v));
    else el.setAttribute(k, v === true ? "" : v);
  }
  add(el, kids);
  return el;
}
function add(el, kids) {
  for (const c of (Array.isArray(kids) ? kids.flat(Infinity) : [kids])) {
    if (c === null || c === undefined || c === false) continue;
    el.appendChild(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}
const SVGNS = "http://www.w3.org/2000/svg";
function s(tag, attrs, ...kids) {
  const el = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) el.setAttribute(k, v);
  for (const c of kids.flat()) if (c !== null && c !== undefined) el.appendChild(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}
function safeUrl(u) {
  u = String(u || "");
  if (u.startsWith("#") || u.startsWith("/")) return u;
  try { const p = new URL(u); return ["http:", "https:", "mailto:"].includes(p.protocol) ? p.href : "#"; } catch { return "#"; }
}
function ext(href, label) { return h("a", { href, target: "_blank", rel: "noopener noreferrer" }, label || href); }

async function api(path, opts = {}) {
  const init = { method: opts.method || (opts.body !== undefined || opts.raw ? "POST" : "GET"), headers: { "X-AccurateJob-Token": TOKEN } };
  if (opts.raw) { init.body = opts.raw; init.headers["Content-Type"] = "application/octet-stream"; }
  else if (opts.body !== undefined) { init.body = JSON.stringify(opts.body); init.headers["Content-Type"] = "application/json"; }
  const r = await fetch(path, init);
  let data = null;
  try { data = await r.json(); } catch { data = { error: `HTTP ${r.status}` }; }
  if (r.status === 403 && /token/i.test(data.error || "")) {
    const b = $("#banner"); b.innerHTML = ""; add(b, ["The UI server restarted, so this page's access token expired.", h("button", { class: "ghost", onclick: () => location.reload() }, "Reload page")]);
  }
  if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
  return data;
}
function toast(msg, kind = "") {
  const t = h("div", { class: `toast ${kind}` }, msg);
  $("#toasts").appendChild(t);
  setTimeout(() => t.remove(), kind === "bad" ? 7000 : 3500);
}
async function act(fn, ok) {
  try { const r = await fn(); if (ok) toast(typeof ok === "function" ? ok(r) : ok, "good"); return r; }
  catch (e) { toast(e.message, "bad"); throw e; }
}
const fmt = {
  n: (v, d = 0) => (v === null || v === undefined || v === "" || Number.isNaN(v)) ? "—" : Number(v).toFixed(d),
  pct: v => (v === null || v === undefined) ? "—" : `${Math.round(v * 100)}%`,
  time: t => t ? new Date(t * 1000).toLocaleString(window.LANG === "en" ? "en-CA" : "zh-CN") : "—",
  ago: iso => { if (!iso) return "—"; const d = (Date.now() - new Date(iso).getTime()) / 1000; if (d < 90) return "just now"; if (d < 3600) return `${Math.round(d / 60)} min ago`; if (d < 86400) return `${Math.round(d / 3600)} h ago`; return `${Math.round(d / 86400)} d ago`; },
};
function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
// Your own words and the job's (names, titles, answers, stories): never put through the interface translation
const RAW = { class: "no-i18n" };
function raw(text) { return text === null || text === undefined || text === "" ? text : h("span", RAW, text); }
function badge(text, kind = "") { return h("span", { class: `badge ${kind}` }, text); }
function scoreBox(v) { return h("span", { class: `score s${v || 0}` }, v || "—"); }
const STATUS_LABEL = { new: "New", filtered_out: "Filtered", scored: "Below cutoff", deferred: "To tailor", tailored: "Ready", applied: "Applied",
  skipped: "Skipped", interview: "Interview", rejected: "Rejected", offer: "Offer", closed: "Closed" };
const STATUS_KIND = { filtered_out: "", scored: "", deferred: "warn", tailored: "info", applied: "info", interview: "good", offer: "good", rejected: "bad", skipped: "" };
function statusBadge(st) { return badge(STATUS_LABEL[st] || st, STATUS_KIND[st] || ""); }
// Background tasks and collection batches
const STATE_LABEL = { queued: "Queued", running: "Running", stopping: "Stopping", done: "Done", failed: "Failed", cancelled: "Stopped",
  complete: "Complete", partial: "Partial", ok: "OK", empty: "Empty", error: "Error", rate_limited: "Rate limited", skipped: "Skipped" };
function stateBadge(st, kind) {
  return badge(STATE_LABEL[st] || st, kind ?? (st === "done" || st === "complete" ? "good" : st === "failed" || st === "error" ? "bad" : st === "cancelled" || st === "partial" ? "warn" : "info"));
}
const FIELD_LABEL = { willing_to_relocate: "Willing to relocate", work_authorization: "Work authorization",
  requires_sponsorship: "Requires sponsorship", salary_expectation: "Salary expectation" };
const MODE_LABEL = { sample: "Sample", live: "Live", import: "Imported links" };
const TAG_LABEL = { technical_challenge: "Technical challenge", data_quality: "Data quality", modeling: "Modeling", debugging: "Debugging",
  communication: "Communication", teamwork: "Teamwork", ownership: "Ownership", learning: "Learning", failure: "Failure",
  leadership: "Leadership", internship: "Internship", proud_project: "Proud project" };
function card(title, right, ...body) {
  return h("div", { class: "card" }, title || right ? h("div", { class: "card-head" }, title ? h("h2", {}, title) : h("span"), right || null) : null, ...body);
}
function pageHead(title, desc, right) {
  return h("div", { class: "page-head" }, h("div", {}, h("h1", {}, title), desc ? h("p", {}, desc) : null), right || null);
}
function empty(msg, action) { return h("div", { class: "empty" }, h("div", {}, msg), action ? h("div", { style: { marginTop: "10px" } }, action) : null); }
// Raw data box: only fixed text written by the program is translated (filter reasons, check problems...); the rest stays as is
function jsonText(o) {
  const walk = v => typeof v === "string" ? tr(v) : Array.isArray(v) ? v.map(walk)
    : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [tr(k), walk(x)])) : v;
  return JSON.stringify(walk(o), null, 2);
}
function kv(obj) {
  return h("dl", { class: "kv" }, Object.entries(obj).map(([k, v]) => [h("dt", {}, k),
    h("dd", {}, v instanceof Node ? v : (typeof v === "object" && v !== null ? JSON.stringify(v) : String(v ?? "—")))]));
}

// ------------------------------------------------------------------ Markdown (safe subset)
function esc(t) { return String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function inline(t) {
  let x = esc(t);
  // a note after the text (<!-- ... -->) is the program's: shown quietly, not as markup
  x = x.replace(/\s*&lt;!--\s*([\s\S]*?)\s*--&gt;/g, (m, note) => note ? ` <span class="md-note">${note}</span>` : "");
  x = x.replace(/`([^`]+)`/g, "<code>$1</code>");
  x = x.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
  x = x.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, label, url) => {
    const u = safeUrl(url.replace(/&amp;/g, "&"));
    return u === "#" ? label : `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
  });
  return x;
}
// resume.md: the bullets are yours; only the note after a bullet (<!-- ... -->) is the program's
function resumeMd(text) {
  const el = md(text);
  el.querySelectorAll("li, p").forEach(x => {
    if (!x.querySelector(".md-note")) { if (x.tagName === "LI") x.classList.add("no-i18n"); return; }
    for (const n of [...x.childNodes]) {
      if (n.nodeType === 1 && n.classList.contains("md-note")) continue;
      const wrap = h("span", RAW); x.replaceChild(wrap, n); wrap.appendChild(n);
    }
  });
  return el;
}
function md(text) {
  const lines = String(text || "").split("\n");
  const out = []; let i = 0;
  while (i < lines.length) {
    const l = lines[i];
    if (/^```/.test(l)) { const buf = []; i++; while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++]); i++; out.push(`<pre class="console">${esc(buf.join("\n"))}</pre>`); continue; }
    if (/^<!--.*-->\s*$/.test(l)) { i++; continue; }
    const fold = l.match(/^<details><summary>([^<>]+)<\/summary>$/);
    if (fold) { out.push(`<details><summary>${esc(fold[1])}</summary>`); i++; continue; }
    if (l === "</details>") { out.push("</details>"); i++; continue; }
    const hm = l.match(/^(#{1,4})\s+(.*)/); if (hm) { out.push(`<h${hm[1].length}>${inline(hm[2])}</h${hm[1].length}>`); i++; continue; }
    if (/^\|/.test(l) && i + 1 < lines.length && /^\|[\s:|-]+\|?\s*$/.test(lines[i + 1])) {
      const row = r => r.replace(/^\||\|\s*$/g, "").split(/(?<!\\)\|/).map(c => c.trim());
      const head = row(l); i += 2; const body = [];
      while (i < lines.length && /^\|/.test(lines[i])) body.push(row(lines[i++]));
      out.push(`<div class="table-wrap"><table><thead><tr>${head.map(c => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>${body.map(r => `<tr>${r.map(c => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
      continue;
    }
    if (/^\s*[-*]\s+/.test(l)) { const buf = []; while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) buf.push(lines[i++].replace(/^\s*[-*]\s+/, "")); out.push(`<ul>${buf.map(b => `<li>${inline(b)}</li>`).join("")}</ul>`); continue; }
    if (/^>\s?/.test(l)) { const buf = []; while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^>\s?/, "")); out.push(`<blockquote>${buf.map(inline).join("<br>")}</blockquote>`); continue; }
    if (/^---+\s*$/.test(l)) { out.push("<hr>"); i++; continue; }
    if (!l.trim()) { i++; continue; }
    const buf = []; while (i < lines.length && lines[i].trim() && !/^(#|\||>|```|\s*[-*]\s)/.test(lines[i])) buf.push(lines[i++]);
    if (!buf.length) buf.push(lines[i++]);
    out.push(`<p>${buf.map(inline).join("<br>")}</p>`);
  }
  const div = h("div", { class: "md" }); div.innerHTML = out.join("\n"); return div;   // everything is escaped
}

// ------------------------------------------------------------------ charts (SVG)
const PALETTE = ["#2f6fed", "#12a150", "#c77700", "#7a5af8", "#d92d20", "#0e9384", "#dd2590", "#667085"];
function funnelChart(rows) {
  const max = Math.max(1, ...rows.map(r => r.n));
  return h("div", { class: "funnel" }, rows.map((r, i) => h("div", { class: "funnel-row" }, h("span", { class: "funnel-label" }, r.stage),
    h("div", { class: "funnel-track" }, h("i", { style: { width: `${Math.max(r.n ? 3 : 0, (r.n / max) * 100)}%`, opacity: String(1 - i * 0.13) } })),
    h("b", {}, r.n))));
}
function donut(entries, size = 150) {
  const total = entries.reduce((a, e) => a + e.value, 0) || 1, r = size / 2 - 12, c = size / 2, C = 2 * Math.PI * r;
  const svg = s("svg", { viewBox: `0 0 ${size} ${size}`, width: size, height: size });
  let off = 0;
  entries.forEach((e, i) => {
    const len = (e.value / total) * C;
    svg.append(s("circle", { cx: c, cy: c, r, fill: "none", stroke: e.color || PALETTE[i % PALETTE.length], "stroke-width": 20,
      "stroke-dasharray": `${len} ${C - len}`, "stroke-dashoffset": -off, transform: `rotate(-90 ${c} ${c})` }, s("title", {}, `${e.label}: ${e.value}`)));
    off += len;
  });
  svg.append(s("text", { x: c, y: c + 6, "text-anchor": "middle", "font-size": 20, "font-weight": 700, fill: "currentColor" }, entries.reduce((a, e) => a + e.value, 0)));
  return svg;
}
function barChart(rows, { max = null, height = 180, fmtv = v => v, colors = null } = {}) {
  const W = Math.max(320, rows.length * 70), H = height, m = Math.max(1e-9, max ?? Math.max(...rows.map(r => r.value || 0)));
  const svg = s("svg", { viewBox: `0 0 ${W} ${H + 40}`, width: "100%" });
  const bw = (W - 20) / rows.length;
  rows.forEach((r, i) => {
    const v = r.value || 0, bh = (v / m) * (H - 20), x = 10 + i * bw + bw * 0.2, y = H - bh;
    svg.append(s("rect", { x, y, width: bw * 0.6, height: Math.max(1, bh), rx: 4, fill: (colors && colors[i]) || r.color || PALETTE[0] }, s("title", {}, `${r.label}: ${fmtv(v)}`)));
    if (r.lo !== undefined && r.hi !== undefined) {
      const cx = x + bw * 0.3, y1 = H - (r.lo / m) * (H - 20), y2 = H - (r.hi / m) * (H - 20);
      svg.append(s("line", { x1: cx, x2: cx, y1, y2, stroke: "currentColor", "stroke-width": 1.5, opacity: .6 }),
        s("line", { x1: cx - 6, x2: cx + 6, y1: y2, y2, stroke: "currentColor", opacity: .6 }), s("line", { x1: cx - 6, x2: cx + 6, y1, y2: y1, stroke: "currentColor", opacity: .6 }));
    }
    svg.append(s("text", { x: x + bw * 0.3, y: y - 5, "text-anchor": "middle", "font-size": 11, fill: "currentColor" }, fmtv(v)),
      s("text", { x: x + bw * 0.3, y: H + 16, "text-anchor": "middle", "font-size": 11, fill: "currentColor", opacity: .7 }, r.label));
  });
  return svg;
}
function hbars(obj, { max = 1, fmtv = v => fmt.n(v, 2) } = {}) {
  return h("div", {}, Object.entries(obj || {}).map(([k, v]) => h("div", { class: "bar-row" }, h("span", {}, k),
    h("div", { class: "track" }, h("i", { style: { width: `${Math.max(0, Math.min(1, (v || 0) / max)) * 100}%` } })), h("b", {}, fmtv(v)))));
}
function progress(frac, good = false) { return h("div", { class: `progress ${good ? "good" : ""}` }, h("i", { style: { width: `${Math.round(Math.max(0, Math.min(1, frac)) * 100)}%` } })); }

// ------------------------------------------------------------------ task console
// What a pipeline run did, in one card under its log; a fallback to rules is shown first
function runSummary(r) {
  const n = k => r[k] ?? 0;
  return h("div", { class: "card tight", style: { marginTop: "10px" } },
    r.models?.notice ? h("div", { class: "hint-row warn" }, r.models.notice) : null,
    r.discovery_notice ? h("div", { class: "hint-row warn" }, r.discovery_notice) : null,
    n("unscored") ? h("div", { class: "hint-row warn" }, `${n("unscored")} job(s) were scored by rules for now, without a usable answer from a model. They are scored again on the next run with a model.`) : null,
    r.postings && (r.postings.closed.length || r.postings.expired.length) ? h("div", { class: "small muted" }, `Left the queue: ${r.postings.closed.length} closed postings · ${r.postings.expired.length} not seen for a long time`) : null,
    r.discovery_error ? h("div", { class: "hint-row warn" }, r.discovery_error) : null,
    h("div", {}, `Fetched ${n("scraped")} → new ${n("new")} → passed filters ${n("passed_filter")} → above cutoff ${n("above_threshold")} → tailored ${n("tailored")}`),
    h("div", { class: "btns", style: { marginTop: "6px" } }, h("span", { class: "muted small" }, `Review queue: ${n("queue_size")} job(s)`), h("a", { href: "#/queue" }, "Open review queue →")));
}
function taskConsole(taskId, { onDone, title } = {}) {
  const logEl = h("div", { class: "console" }, "");
  const stopBtn = h("button", { class: "ghost danger", onclick: async () => {
    stopBtn.disabled = true; stopBtn.textContent = "Stopping…";
    await act(() => api(`/api/tasks/${taskId}/cancel`, { body: {} }));
  } }, "Stop");
  const head = h("div", { class: "btns" }, h("span", { class: "spin" }), h("b", {}, title || "Task running"), h("span", { class: "muted small" }, taskId), stopBtn);
  const box = h("div", { class: "card tight", style: { marginTop: "12px" } }, head, h("div", { style: { marginTop: "8px" } }, logEl));
  let since = 0, stopped = false;
  const tick = async () => {
    if (stopped || !document.body.contains(box)) return;
    try {
      const t = await api(`/api/tasks/${taskId}?since=${since}`);
      for (const line of t.logs) logEl.append(h("div", { class: /WARNING/.test(line) ? "w" : /ERROR|Traceback|Error/.test(line) ? "e" : "" }, line));
      since += t.logs.length; logEl.scrollTop = logEl.scrollHeight;
      if (t.stopping) { stopBtn.disabled = true; stopBtn.textContent = "Stopping…"; }
      if (t.status === "done" || t.status === "failed" || t.status === "cancelled") {
        stopped = true; head.innerHTML = "";
        const label = { done: ["Done", "good"], failed: ["Failed", "bad"], cancelled: ["Stopped", "warn"] }[t.status];
        add(head, [badge(label[0], label[1]), h("b", {}, title || t.title), h("span", { class: "muted small" }, `${t.seconds} s`)]);
        if (t.error) logEl.append(h("div", { class: "e" }, t.error));
        refreshTopbar();
        onDone && onDone(t);
        return;
      }
    } catch (e) { logEl.append(h("div", { class: "e" }, e.message)); }
    setTimeout(tick, 700);
  };
  setTimeout(tick, 200);
  return box;
}
async function startTask(promise, container, opts = {}) {
  const r = await act(() => promise);
  container.innerHTML = "";
  container.append(taskConsole(r.task, opts));
  refreshTopbar();
  return r.task;
}

// ------------------------------------------------------------------ layout / routing
const NAV = [
  ["Start", [["overview", "Overview"], ["search", "Search & filters"], ["pipeline", "Pipeline & runs"]]],
  ["Your materials", [["profile", "Resume & profile"], ["answers", "Answer bank"], ["stories", "Story bank"], ["style", "Writing samples & style"]]],
  ["Applications", [["queue", "Review queue"], ["jobs", "Jobs"]]],
  ["Backend", [["discovery", "Data collection"], ["reports", "Reports & experiments"], ["system", "System & settings"]]],
];
const PAGES = {};
function renderNav(active) {
  const nav = $("#nav"); nav.innerHTML = "";
  for (const [sect, items] of NAV) {
    nav.append(h("div", { class: "sect" }, sect));
    for (const [id, label] of items) nav.append(h("a", { href: `#/${id}`, class: id === active ? "active" : "" }, h("span", {}, label)));
  }
}
let currentHash = location.hash;
async function route() {
  if (state.dirty && location.hash !== currentHash && !confirm("You have unsaved changes. Leave anyway?")) { history.replaceState(null, "", currentHash || "#/overview"); return; }
  state.dirty = false; currentHash = location.hash;
  const [, page = "overview", ...rest] = location.hash.replace(/^#/, "").split("/");
  const fn = PAGES[page] || PAGES.overview;
  renderNav(page === "job" ? "jobs" : page);
  const label = NAV.flatMap(([, it]) => it).find(([id]) => id === page);
  $("#crumb").textContent = label ? label[1] : page === "job" ? "Job details" : "Overview";
  const view = $("#view"); view.innerHTML = ""; view.append(h("div", { class: "muted" }, h("span", { class: "spin" }), " Loading…"));
  try { const el = await fn(...rest.map(decodeURIComponent)); view.innerHTML = ""; view.append(el); view.focus(); }
  catch (e) { view.innerHTML = ""; view.append(card("Something went wrong", null, h("pre", {}, e.message))); }
}
async function refreshTopbar() {
  try {
    const [ws, tasks] = await Promise.all([api("/api/workspace"), api("/api/tasks")]);
    state.ws = ws;
    const sel = $("#ws-select"); sel.innerHTML = "";
    for (const [k, v] of Object.entries(ws.workspaces)) sel.append(h("option", { value: k, selected: k === ws.name ? "selected" : null }, v));
    $("#banner").textContent = ws.readonly ? "Demo workspace: profile and config are read-only (fictional person Alex Demo). You can run the pipeline and browse all backend data; switch to “Main” to edit your own materials." : "";
    const running = tasks.tasks.filter(t => t.status === "running" || t.status === "queued");
    const pill = $("#task-pill");
    pill.classList.toggle("hidden", !running.length);
    pill.innerHTML = ""; add(pill, [h("i", { class: "dot run" }), `${running.length} task(s) running`]);
    pill.className = `pill clickable ${running.length ? "" : "hidden"}`; pill.onclick = () => location.hash = "#/system/tasks";
    const foot = $("#side-foot"); foot.innerHTML = "";
    foot.append(h("div", {}, "Settings file: ", h("code", {}, ws.config)), h("div", {}, "Data folder: ", h("code", {}, String(ws.data_dir).replace(/\/?$/, "/"))));
  } catch (e) { /* stay quiet when the server has stopped */ }
}
// A second Ollama, when the embeddings have an address of their own
function embeddingServer(o) {
  const e = (o.servers || []).find(x => x.use === "embeddings");
  return e ? { "Embeddings address": h("span", {}, e.host, " ", badge(e.running ? (e.missing.length ? "Model missing" : "Running") : "Not running", e.running && !e.missing.length ? "good" : "bad")) } : {};
}
async function refreshOllama() {
  try {
    const sys = await api("/api/system");
    const o = sys.ollama; state.ollama = o;
    const pill = $("#ollama-pill"); pill.innerHTML = "";
    add(pill, [h("i", { class: `dot ${o.running ? (o.missing.length ? "warn" : "ok") : "bad"}` }), o.running ? `Local model ${o.missing.length ? "missing models" : "ready"}` : "Local model not running"]);
    pill.className = "pill clickable"; pill.onclick = () => location.hash = "#/system";
  } catch { }
}
$("#ws-select").addEventListener("change", async e => {
  if (state.dirty && !confirm("You have unsaved changes. Switch workspace anyway?")) {
    e.target.value = state.ws.name;
    return;
  }
  await act(() => api("/api/workspace", { body: { name: e.target.value } }), "Workspace switched");
  await refreshTopbar(); route(); lookForUpdate();
});
window.addEventListener("hashchange", route);
window.addEventListener("beforeunload", e => { if (state.dirty) { e.preventDefault(); e.returnValue = ""; } });

// ================================================================== Overview
// Lists what is old first; deleting needs a second click and a yes.
function cleanCard() {
  const out = h("div", { style: { marginTop: "10px" } }), days = h("input", { type: "number", min: 1, max: 3650, value: 30, style: { width: "90px" }, oninput: () => { out.innerHTML = ""; }, "aria-label": "Days" });
  const label = { batches: "Raw collection batches", cache: "Cached model answers about postings", logs: "Logs", backups: "Backups of your files" };
  const mb = b => `${fmt.n(b / 1e6, 1)} MB`;
  const look = async () => {
    const body = { days: Number(days.value) }, r = await act(() => api("/api/cleanup", { body }));
    out.innerHTML = "";
    if (!r.items.length) return out.append(h("div", { class: "muted" }, "Nothing is that old."));
    add(out, [h("table", {}, h("tbody", {}, Object.entries(r.kinds).filter(([, x]) => x.count).map(([k, x]) => h("tr", {}, h("td", {}, label[k]), h("td", {}, x.count), h("td", {}, mb(x.bytes)))))),
      h("details", {}, h("summary", {}, "Show files"), h("pre", { class: "console no-i18n" }, r.items.map(x => x.path).join("\n"))),
      h("button", { class: "danger", style: { marginTop: "8px" }, disabled: state.ws?.readonly, onclick: async () => {
        if (!confirm(`Delete these files for good (${mb(r.bytes)})?`)) return;
        await act(() => api("/api/cleanup", { body: { ...body, apply: true } }), x => `Deleted, ${mb(x.bytes)} freed`); out.innerHTML = "";
      } }, "Delete")]);
  };
  return card("Clean up", null, h("p", { class: "small" }, "Raw batches, cached model answers, logs and backups grow with every run. The newest 5 batches and the newest 5 backups of each file always stay. Your materials, jobs and reports are never touched."),
    h("div", { class: "btns" }, "Older than", days, "days", h("button", { onclick: look }, "Show what can go")), out);
}
function nightResult(last) {
  if (!last?.started) return null;
  const label = { done: ["Done", "good"], failed: ["Failed", "bad"], waiting: ["Waiting for your profile", "warn"], running: ["Running or interrupted", "warn"] }[last.status] || [last.status, ""];
  return h("div", { style: { marginTop: "10px" } }, h("div", { class: "btns" }, h("b", {}, "Last night"), badge(label[0], label[1]), h("span", { class: "small muted no-i18n" }, last.started.replace("T", " "))),
    h("table", {}, h("tbody", {}, (last.steps || []).map(x => h("tr", {}, h("td", {}, { "local model": "Local model", "style profile": "Style profile", tuning: "Tuning", run: "Run", profile: "Profile" }[x.step] || x.step),
      h("td", {}, badge({ ok: "OK", failed: "Failed", skipped: "Skipped" }[x.status] || x.status, { ok: "good", failed: "bad" }[x.status] || "")), h("td", { class: "small" }, x.detail || ""))))));
}
function followUps(rows) {
  if (!rows?.length) return null;
  return card("Follow up", h("span", { class: "muted" }, `${rows.length} due`), h("div", { class: "table-wrap" }, h("table", {}, h("tbody", {}, rows.map(r =>
    h("tr", { class: "click", onclick: () => location.hash = `#/job/${r.id}` }, h("td", {}, h("b", RAW, r.company), h("div", RAW, r.title)), h("td", {}, statusBadge(r.status)),
      h("td", { class: "small muted" }, r.applied_at ? `Applied ${r.applied_at.slice(0, 10)}` : ""), h("td", { class: "small" }, `Due ${r.due}`)))))));
}
PAGES.overview = async () => {
  const d = await api("/api/overview");
  const done = d.checklist.filter(c => c.done).length;
  const checklist = card("Setup progress", h("span", { class: "muted" }, `${done}/${d.checklist.length}`),
    progress(done / d.checklist.length, done === d.checklist.length),
    h("div", { class: "check-list", style: { marginTop: "10px" } }, d.checklist.map(c =>
      h("div", { class: "check-item", onclick: () => location.hash = `#/${c.page}` },
        h("span", { class: `tick ${c.done ? "on" : ""}` }, c.done ? "✓" : ""), h("div", {}, h("div", {}, c.label), h("div", { class: "small muted" }, c.detail)),
        h("span", { class: "faint" }, "›")))));
  const counts = Object.entries(d.counts).map(([k, v], i) => ({ label: STATUS_LABEL[k] || k, value: v, color: PALETTE[i % PALETTE.length] }));
  const statusCard = card("Job status", null, counts.length ? h("div", { class: "btns", style: { alignItems: "center", gap: "18px" } }, donut(counts),
    h("div", { class: "legend", style: { flexDirection: "column", gap: "4px" } }, counts.map(c => h("span", {}, h("i", { style: { background: c.color } }), `${c.label} ${c.value}`))))
    : empty("No job data yet. Run the sample in “Pipeline & runs”.", h("button", { class: "primary", onclick: () => location.hash = "#/pipeline" }, "Go run it")));
  const lb = d.latest_bronze;
  const stats = h("div", { class: "grid g4" },
    card(null, null, h("div", { class: "stat" }, d.queue), h("div", { class: "stat-label" }, "To apply (ready / to tailor)"), h("a", { href: "#/queue" }, "Open queue ›")),
    card(null, null, h("div", { class: "stat" }, lb ? lb.clean_count : "—"), h("div", { class: "stat-label" }, lb ? `Latest batch: ${STATE_LABEL[lb.status] || lb.status} · ${MODE_LABEL[lb.mode] || lb.mode}` : "No collection batches yet"), h("a", { href: "#/discovery" }, "Data collection ›")),
    card(null, null, h("div", { class: "stat" }, d.boards), h("div", { class: "stat-label" }, "Companies read on each run"), h("a", { href: "#/discovery" }, "Data collection ›")),
    card(null, null, h("div", { class: "stat" }, d.schedule.installed ? "On" : "Off"), h("div", { class: "stat-label" }, `Nightly schedule ${d.schedule.time || ""}`), h("a", { href: "#/system" }, "System ›")));
  const tasks = card("Recent tasks", h("a", { href: "#/system/tasks" }, "All ›"), d.tasks.length ? h("table", {}, h("tbody", {}, d.tasks.map(t =>
    h("tr", {}, h("td", {}, stateBadge(t.status)), h("td", {}, t.title), h("td", { class: "muted" }, `${t.seconds}s`))))) : h("div", { class: "muted" }, "No tasks run since the UI started"));
  return h("div", {}, pageHead(`Hello${d.workspace.name === "demo" ? " (demo)" : ""}`, "Overnight it finds jobs, filters and scores them, and drafts each application from your own words; in the morning you only review and submit. The sidebar runs “Your materials → Applications → Backend”."),
    stats, d.follow_ups?.length ? h("div", { style: { marginTop: "16px" } }, followUps(d.follow_ups)) : null, h("div", { class: "grid g3", style: { marginTop: "16px" } }, checklist, card("Application funnel", null, d.funnel.some(f => f.n) ? funnelChart(d.funnel) : h("div", { class: "muted" }, "Shown after a run")), statusCard),
    h("div", { style: { marginTop: "16px" } }, tasks));
};

// ================================================================== Pipeline (architecture map + runs)
PAGES.pipeline = async () => {
  const [arch, samples, bronze, intern] = await Promise.all([api("/api/architecture"), api("/api/samples"), api("/api/bronze"), api("/api/settings/internships")]);
  const groups = [...new Set(arch.stages.map(x => x.group))];
  const detail = h("div", { class: "card", style: { marginTop: "14px" } }, h("div", { class: "muted" }, "Click any stage to see what it reads and writes and which settings it uses."));
  const stageEls = {};
  const wrap = h("div", { class: "arch" });
  for (const g of groups) {
    const col = h("div", { class: "arch-col" }, h("h4", {}, g));
    for (const st of arch.stages.filter(x => x.group === g)) {
      const el = h("div", { class: "stage", "data-id": st.id, onclick: () => {
        Object.values(stageEls).forEach(e => e.classList.remove("on")); el.classList.add("on");
        detail.innerHTML = ""; add(detail, [h("div", { class: "card-head" }, h("h2", {}, `${st.group} · ${st.name}`), h("code", {}, `src/accuratejob/${st.module}`)),
          h("p", {}, st.desc), kv({ "Current state": st.metric, ...Object.fromEntries(Object.entries(st.config || {}).map(([k, v]) => [k, typeof v === "object" ? JSON.stringify(v) : String(v)])) })]);
      } }, h("div", { class: "n" }, st.name), h("div", { class: "m" }, st.module), h("div", { class: "v" }, st.metric));
      stageEls[st.id] = el; col.append(el);
    }
    wrap.append(col);
  }
  const svg = s("svg", { class: "arch-lines" });
  svg.append(s("defs", {}, s("marker", { id: "arr", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" },
    s("path", { d: "M0,0 L10,5 L0,10 z", fill: "#98a2b3" }))));
  wrap.prepend(svg);
  const drawLines = () => {
    if (!document.body.contains(wrap)) return;
    [...svg.querySelectorAll("path.l")].forEach(p => p.remove());
    const base = wrap.getBoundingClientRect();
    svg.setAttribute("width", wrap.scrollWidth); svg.setAttribute("height", wrap.scrollHeight);
    for (const [a, b] of arch.edges) {
      const ea = stageEls[a], eb = stageEls[b]; if (!ea || !eb) continue;
      const ra = ea.getBoundingClientRect(), rb = eb.getBoundingClientRect();
      const x1 = ra.right - base.left + wrap.scrollLeft, y1 = ra.top + ra.height / 2 - base.top, x2 = rb.left - base.left + wrap.scrollLeft, y2 = rb.top + rb.height / 2 - base.top;
      const d = Math.abs(rb.left - ra.left) < 5
        ? `M${ra.left + ra.width / 2 - base.left + wrap.scrollLeft},${ra.bottom - base.top} L${rb.left + rb.width / 2 - base.left + wrap.scrollLeft},${rb.top - base.top}`
        : `M${x1},${y1} C${x1 + 18},${y1} ${x2 - 18},${y2} ${x2},${y2}`;
      svg.append(s("path", { class: "l", d, fill: "none", stroke: "#98a2b3", "stroke-width": 1.5, "marker-end": "url(#arr)" }));
    }
  };
  setTimeout(drawLines, 30); window.addEventListener("resize", debounce(drawLines, 100));

  // run panel
  const out = h("div", {});
  const PROFILES = ["auto", "local", "hybrid", "cloud"].filter(p => arch.profile_chips?.[p]);
  const demo = !!intern.readonly;       // sample jobs belong in the demo workspace: in Main they would sit among your real applications
  const f = { mode: demo ? "sample" : "live", sample: samples.samples[0] || "samples/jobs.json", bronze_run: bronze.runs[0]?.path || "",
    profile: PROFILES.includes(arch.active_profile) ? arch.active_profile : "auto", limit: "", no_tailor: false, rescore: false, refresh_llm: false, urls: "" };
  const MODES = { sample: ["Sample or imported jobs", "Jobs from a file; nothing is fetched"], bronze: ["Replay a batch", "A batch collected earlier; nothing is fetched"],
    urls: ["Job links", "Visits only the job pages you paste"], live: ["Live fetch", "Your companies and the company directory"] };
  const modeHint = h("span", { class: "hint" });
  const modeSel = h("select", { onchange: e => { f.mode = e.target.value; sync(); } }, Object.entries(MODES).map(([v, [label]]) => h("option", { value: v, selected: v === f.mode ? "selected" : null }, label)));
  const urlsBox = h("textarea", { rows: 4, placeholder: "One job link per line: Workday / Greenhouse / Lever / SuccessFactors / any job page with JSON-LD",
    oninput: e => f.urls = e.target.value });
  const urlsField = h("label", { class: "field span2" }, "Job links", urlsBox, h("span", { class: "hint" }, "Reads the structured data on each job page, saves it to output/imports/, then scores and tailors; tracking parameters are stripped"));
  const sampleSel = h("select", { onchange: e => f.sample = e.target.value }, samples.samples.map(x => h("option", { value: x }, x)));
  const bronzeSel = h("select", { onchange: e => f.bronze_run = e.target.value }, bronze.runs.map(r => h("option", { value: r.path }, `${r.run_id} · ${r.mode} · ${r.clean_count} rows`)));
  // model chips and a warning follow the profile picked here, so what you see is what this run will use
  const chipBox = h("div", { class: "chips" }), modelWarn = h("div", { class: "hint-row warn hidden" }), writeNote = h("div", { class: "hint-row info hidden" });
  const showModels = () => {
    const c = arch.profile_chips?.[f.profile] || {};
    chipBox.innerHTML = "";
    add(chipBox, [badge(`Scoring/checks: ${c.local || "None"}`, "info"), badge(`Writing: ${c.writing || "—"}`, "info"), badge(`Embeddings: ${c.embeddings || "—"}`, "info")]);
    writeNote.textContent = arch.profile_notes?.[f.profile] || "";
    writeNote.classList.toggle("hidden", !writeNote.textContent);
    const off = c.needs_local && !c.local_ok && c.writing === c.local;
    modelWarn.classList.toggle("hidden", !off && c.local_ok !== false);
    modelWarn.textContent = off ? "The local model isn't ready (not running, or not downloaded), so this run would fall back to rule scores and your own text. Set it up under System → Local model."
      : "The local model isn't ready (not running, or not downloaded): scoring and fact checks would use rules. Set it up under System → Local model.";
  };
  const profSel = h("select", { onchange: e => { f.profile = e.target.value; showModels(); } },
    PROFILES.map(p => h("option", { value: p, selected: p === f.profile }, p === "auto" ? "auto (recommended)" : p)));
  showModels();
  const sampleField = h("label", { class: "field" }, "Sample file", sampleSel), bronzeField = h("label", { class: "field" }, "Bronze batch", bronzeSel);
  const sync = () => { modeHint.textContent = MODES[f.mode][1]; sampleField.classList.toggle("hidden", f.mode !== "sample"); bronzeField.classList.toggle("hidden", f.mode !== "bronze");
    urlsField.classList.toggle("hidden", f.mode !== "urls"); };
  sync();
  const runBtn = h("button", { class: "primary", onclick: async () => {
    if (f.mode === "live" && !confirm("A live fetch visits company career pages and writes to the main database. Continue?")) return;
    const fictional = !demo && (f.mode === "sample" ? f.sample.startsWith("samples/") : f.mode === "bronze" && bronze.runs.find(r => r.path === f.bronze_run)?.mode === "sample");
    if (fictional && !confirm("These jobs come from a sample file and may be fictional. They would be saved among your real applications and can't be removed from the interface. To try the sample, switch to the demo workspace instead. Run them here anyway?")) return;
    await startTask(api("/api/run", { body: { ...f, allow_sample: fictional } }), out, { title: "Pipeline", onDone: t => {
      if (t.status !== "done") return toast(t.status === "failed" ? "The run failed; the reason is in the log above" : "Stopped; results already written are kept", t.status === "failed" ? "bad" : "warn");
      const r = t.result || {}, notice = r.models?.notice;
      out.append(runSummary(r));
      refreshStages();
      toast(notice ? "Done, but some models weren't used; see the notice under the log" : "Done: see the results in “Review queue”", notice ? "warn" : "good");
    } });
  } }, "▶ Run pipeline");
  const runCard = card("Run", h("div", { class: "btns" }, h("button", { onclick: async () => {
    if (!confirm("Fetch only: visits company career pages and writes a new Bronze batch. Continue?")) return;
    await startTask(api("/api/discover", { body: {} }), out, { title: "Fetch only" });
  } }, "Fetch only"), runBtn),
    h("div", { class: "form-grid" }, h("label", { class: "field" }, "Job source", modeSel, modeHint), sampleField, bronzeField, urlsField,
      h("label", { class: "field" }, "Model profile", profSel, h("span", { class: "hint" }, "auto uses every model you have: the local model, and Claude or OpenAI for writing if you set its API key and there is no style profile")),
      h("label", { class: "field" }, "Max jobs to tailor", h("input", { type: "number", min: 0, placeholder: "Config default", oninput: e => f.limit = e.target.value }))),
    h("div", { class: "btns", style: { marginTop: "10px" } },
      h("label", { class: "inline" }, h("input", { type: "checkbox", onchange: e => f.no_tailor = e.target.checked }), "Score only, no tailoring"),
      h("label", { class: "inline" }, h("input", { type: "checkbox", onchange: e => f.rescore = e.target.checked }), "Reprocess unfinished jobs"),
      h("label", { class: "inline" }, h("input", { type: "checkbox", onchange: e => f.refresh_llm = e.target.checked }), "Re-extract requirements and rescore")),
    h("div", { class: "btns", style: { marginTop: "6px" } },
      h("label", { class: "inline", title: "Unticked: jobs whose title or JD marks them as internship / co-op / student roles are dropped. Ticked: they're kept, but graduates are still filtered out of students-only roles." },
        h("input", { type: "checkbox", checked: intern.enabled, disabled: intern.readonly, onchange: async e => {
          const on = e.target.checked;
          try { await act(() => api("/api/settings/internships", { body: { enabled: on } }), on ? "On: internship / co-op jobs are kept" : "Off: internship / co-op jobs are dropped"); }
          catch { e.target.checked = !on; }
        } }), "Include internship / co-op jobs"),
      h("span", { class: "hint" }, "Changes the config file and applies from the next run; jobs already queued are re-filtered only when you tick “Reprocess unfinished jobs” or rerun")),
    writeNote, modelWarn, out);
  // after a run: new counts in the boxes without re-rendering the page (which would wipe the log)
  const refreshStages = async () => {
    const fresh = await api("/api/architecture").catch(() => null);
    for (const st of fresh?.stages || []) {
      const el = stageEls[st.id], old = arch.stages.find(x => x.id === st.id);
      if (el) el.querySelector(".v").textContent = st.metric;
      if (old) Object.assign(old, st);
    }
  };
  return h("div", {}, pageHead("Pipeline & runs", "Each box is a backend stage; the numbers are live data for this workspace. Click a box to see its code module and settings.", chipBox),
    card(null, null, wrap, h("div", { class: "loops" }, h("b", {}, "Feedback loops"), arch.loops.map(l => h("span", { class: "loop", onclick: () => stageEls[l.from].click() }, "↺ ", l.label)))),
    detail, h("div", { style: { marginTop: "16px" } }, runCard));
};

// ================================================================== Search & filters
// A form over the settings file: only fields you change are sent, and only their values are replaced in the file.
PAGES.search = async () => {
  const d = await api("/api/settings/search"), v = structuredClone(d.values), ro = d.readonly, touched = new Set();
  const mark = k => { touched.add(k); state.dirty = true; };
  const lines = (key, label, hint, ph) => h("label", { class: "field" }, label,
    (() => { const t = h("textarea", { rows: Math.min(10, Math.max(3, v[key].length + 1)), disabled: ro, placeholder: ph || "", oninput: e => { v[key] = e.target.value.split("\n").map(x => x.trim()).filter(Boolean); mark(key); } }); t.value = v[key].join("\n"); return t; })(),
    h("span", { class: "hint" }, hint));
  const num = (key, label, hint, min) => h("label", { class: "field" }, label, h("input", { type: "number", min, value: v[key], disabled: ro, oninput: e => { v[key] = e.target.value === "" ? null : Number(e.target.value); mark(key); } }), h("span", { class: "hint" }, hint));
  const tick = (key, label) => h("label", { class: "inline" }, h("input", { type: "checkbox", checked: v[key], disabled: ro, onchange: e => { v[key] = e.target.checked; mark(key); } }), label);

  const boards = h("div", {}), link = h("input", { placeholder: "https://boards.greenhouse.io/company", disabled: ro, "aria-label": "Careers page link" });
  const addBoard = () => { const x = link.value.trim(); if (!/^https?:\/\//.test(x)) return toast("Paste the link of a careers page", "bad"); v.boards.push({ link: x }); link.value = ""; mark("boards"); drawBoards(); };
  const drawBoards = () => { boards.innerHTML = ""; add(boards, [
    v.boards.length ? h("table", {}, h("tbody", {}, v.boards.map((b, i) => h("tr", {}, h("td", {}, badge(b.ats || "New", "info")), h("td", { class: "mono small no-i18n" }, b.link || b.board || b.url || (b.urls || []).join(" ")), h("td", RAW, b.company || ""),
      h("td", {}, h("button", { class: "ghost danger", disabled: ro, onclick: () => { v.boards.splice(i, 1); mark("boards"); drawBoards(); } }, "Remove")))))) : h("div", { class: "muted" }, "No companies added yet."),
    h("div", { class: "small muted", style: { marginTop: "8px" } }, `${d.directory} companies from the built-in directory are read too (Data collection lists them).`)]); };
  drawBoards();

  const save = h("button", { class: "primary", disabled: ro, onclick: async () => {
    if (!touched.size) return toast("Nothing changed");
    await act(() => api("/api/settings/search", { body: { changes: Object.fromEntries([...touched].map(k => [k, v[k]])) } }), r => `Saved; backup at ${r.backup}`);
    state.dirty = false; route();
  } }, "Save");
  return h("div", {}, pageHead("Search & filters", "Which jobs are collected and which are dropped before scoring. Changes apply from the next run.", save),
    card("Companies to follow", tick("ats_enabled", "Read company career pages"), boards,
      h("form", { class: "btns", style: { marginTop: "8px" }, onsubmit: e => { e.preventDefault(); addBoard(); } }, link, h("button", { type: "submit", disabled: ro }, "Add company")),
      h("div", { class: "hint" }, "Paste a careers page or job link on Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Workday, BambooHR or Personio."),
      h("div", { class: "form-grid", style: { marginTop: "12px" } }, lines("title_keywords", "Titles to read", "One per line. Only jobs whose title contains one of these are read; empty = all"),
        lines("locations_any", "Places to read", "One per line. Part of the location text is enough; empty = everywhere"))),
    h("div", { style: { marginTop: "16px" } }, card("Filters", null, h("div", { class: "form-grid" },
      lines("title_exclude", "Drop titles with these words", "One per line, whole words"), lines("title_include_any", "Keep only titles with", "One per line; empty = no restriction"),
      lines("company_blocklist", "Never show these companies", "One full company name per line"), num("max_years_required", "Most years of experience", "Jobs asking for more are dropped", 0)),
      tick("include_internships", "Include internship / co-op jobs"))),
    h("div", { class: "small muted", style: { marginTop: "12px" } }, "Saved in ", h("code", {}, d.path), ". Your place and relocation rules are under Resume & profile."));
};

// ================================================================== Resume & profile
PAGES.profile = async () => {
  const d = await api("/api/profile");
  let P = structuredClone(d.profile || {});
  const ro = d.readonly;
  const markDirty = () => { state.dirty = !ro; saveBtn.disabled = ro; };
  const parseOut = h("div", {});
  const resultBox = h("div", {});

  // ---------- upload
  let mode = "local";
  const fileIn = h("input", { type: "file", multiple: true, accept: ".pdf,.docx,.txt,.md,.html", class: "hidden", onchange: e => uploadAll([...e.target.files]) });
  const drop = h("div", { class: "drop", onclick: () => fileIn.click() }, h("div", { style: { fontSize: "26px" } }, "⬆"),
    h("div", {}, h("b", {}, "Drop resumes here or click to choose (multiple allowed)"), " · PDF / DOCX / TXT / MD"), h("div", { class: "small" }, "Files stay on this machine in data/resume/; parsing uses the local model and uploads nothing. Multiple versions merge into one profile"));
  drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", e => { e.preventDefault(); drop.classList.remove("over"); uploadAll([...e.dataTransfer.files]); });
  function upload(file, box) {
    return new Promise(async resolve => {
      const buf = await file.arrayBuffer();
      try {
        await startTask(api(`/api/resume/parse?filename=${encodeURIComponent(file.name)}&mode=${mode}`, { raw: buf }), box,
          { title: `Parse ${file.name}`, onDone: t => { if (t.status === "done") showParse(t.result); resolve(t); } });
      } catch (e) { resolve(null); }
    });
  }
  async function uploadAll(files) {
    if (!files.length) return;
    resultBox.innerHTML = ""; parseOut.innerHTML = "";
    for (const f of files) {                 // one after another: the local model handles one at a time
      const box = h("div", {}); parseOut.append(box);
      await upload(f, box);
    }
    await refreshLibrary();
    if (files.length > 1 && !ro) toast(`Parsed ${files.length}. Review each in “Resume library”, or click “Merge all into form”`);
  }
  // ---------- resume library
  const library = h("div", {});
  async function refreshLibrary() {
    const lib = await api("/api/resumes");
    library.innerHTML = "";
    if (!lib.resumes.length) return;
    const parsed = lib.resumes.filter(r => r.parsed);
    const mergeBtn = ro || !parsed.length ? null : h("button", { class: "primary", onclick: async () => {
      const r = await act(() => api("/api/resumes/merge", { body: {} }));
      if (!r) return;
      P = r.merged; markDirty(); renderForm();
      toast(`Merged ${r.sources.length} resumes into the form: ${r.counts.experience} roles, ${r.counts.projects} projects, ${r.counts.bullets} bullets. Check them, then click “Save profile”`);
      form.scrollIntoView({ behavior: "smooth" });
    } }, `Merge all ${parsed.length} into the form (not saved)`);
    const rows = lib.resumes.map(r => {
      const p = r.parsed;
      const view = p ? h("button", { class: "ghost", onclick: async () => {
        const rec = await act(() => api(`/api/resumes/record?name=${encodeURIComponent(r.name)}`));
        if (rec) showParse(rec, [r.name]);
      } }, "View") : null;
      return h("tr", {}, h("td", {}, raw(r.name), h("div", { class: "small faint" }, `${fmt.n(r.size / 1024, 0)} KB · modified ${r.modified.replace("T", " ")}`)),
        h("td", {}, p ? [badge(p.method === "local_model" ? "Local model" : "Rules", "info"), p.stale ? badge("File changed; parse again", "warn") : null] : badge("Not parsed", "")),
        h("td", {}, p ? h("div", { class: "chips" }, badge(`Verbatim ${p.summary.verbatim}`, "good"), p.summary.snapped ? badge(`Replaced ${p.summary.snapped}`, "info") : null,
          p.summary.missing ? badge(`Not found ${p.summary.missing}`, "bad") : null, p.warnings ? badge(`Structure notes ${p.warnings}`, "warn") : null) : "—"),
        h("td", { class: "small" }, p ? `Roles ${p.counts.experience} · Projects ${p.counts.projects} · Bullets ${p.counts.bullets} · Skills ${p.counts.skills}` : "—"),
        h("td", {}, view));
    });
    add(library, [card("Resume library", mergeBtn,
      h("div", { class: "small muted", style: { marginBottom: "8px" } }, "Each version's parse is kept in data/resume/.parsed/. Merging folds the same role or project (similar names count) into one entry, unions the bullets and keeps one of any near-identical sentences; each job's resume then picks the most relevant bullets, one wording per achievement."),
      h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "File"), h("th", {}, "Method"), h("th", {}, "Check"), h("th", {}, "Content"), h("th", {}, ""))),
        h("tbody", {}, rows))))]);
  }
  function showParse(r, fromLibrary) {
    resultBox.innerHTML = "";
    const st = { verbatim: ["Verbatim in source", "good"], snapped: ["Replaced with source", "info"], missing: ["Not in source", "bad"] };
    const checks = h("div", { class: "table-wrap", style: { maxHeight: "420px" } }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Field"), h("th", {}, "Value"), h("th", {}, "Check"))),
      h("tbody", {}, r.checks.map(c => h("tr", {}, h("td", { class: "mono small" }, c.path), h("td", {}, raw(c.value),
        c.model_text ? h("div", { class: "small faint" }, "Model wrote:", " ", raw(c.model_text)) : null, c.closest ? h("div", { class: "small faint" }, "Closest source text:", " ", raw(c.closest)) : null),
        h("td", {}, badge(st[c.status][0], st[c.status][1])))))));
    add(resultBox, [card(`Parse result · ${r.filename}`, h("div", { class: "chips" }, badge(r.method === "local_model" ? "Local model" : "Rule-based parse", "info"),
      badge(`Verbatim ${r.summary.verbatim}`, "good"), badge(`Replaced with source ${r.summary.snapped}`, "info"), badge(`Not found ${r.summary.missing}`, r.summary.missing ? "bad" : ""),
      (r.warnings || []).length ? badge(`Structure notes ${r.warnings.length}`, "warn") : badge("Structure check passed", "good")),
      h("div", { class: "callout" }, "The model only splits the structure; all content is checked against the resume text. Reworded bullets were swapped back to the original; fields not found in the source are not used by default. Rule fields such as work permit / relocation / salary keep your existing values."),
      (r.warnings || []).length ? h("div", { class: "callout warn", style: { marginTop: "8px" } },
        h("b", {}, "Structure notes:"), "A verbatim check only proves the sentence is in the source, not that it landed in the right field. Please compare these with the original:",
        h("ul", {}, r.warnings.map(w => h("li", {}, w)))) : null,
      h("div", { class: "split-wide", style: { marginTop: "12px" } }, h("div", {}, h("h3", {}, "Field-by-field check"), checks), h("div", {}, h("h3", {}, "Extracted text"), h("pre", { class: "resume-text" }, r.text))),
      ro ? null : h("div", { class: "btns", style: { marginTop: "12px" } }, h("button", { class: "primary", onclick: async () => {
        const merged = fromLibrary ? (await act(() => api("/api/resumes/merge", { body: { names: fromLibrary } })))?.merged : r.merged;
        if (!merged) return;
        P = merged; markDirty(); renderForm(); toast("Filled into the form below; check it, then click “Save profile”"); form.scrollIntoView({ behavior: "smooth" });
      } }, "Use in form (not saved)")))]);
    resultBox.scrollIntoView({ behavior: "smooth" });
  }

  // ---------- form
  const form = h("div", {});
  const get = (path) => path.split(".").reduce((o, k) => (o ?? {})[k], P);
  const set = (path, val) => { const ks = path.split("."); let o = P; ks.slice(0, -1).forEach(k => { if (typeof o[k] !== "object" || o[k] === null) o[k] = {}; o = o[k]; }); o[ks.at(-1)] = val; markDirty(); };
  const inp = (path, label, opts = {}) => h("label", { class: "field" }, label, h("input", { value: get(path) ?? "", type: opts.type || "text", placeholder: opts.ph || "", disabled: ro,
    oninput: e => set(path, opts.type === "number" ? (e.target.value === "" ? undefined : Number(e.target.value)) : e.target.value) }), opts.hint ? h("span", { class: "hint" }, opts.hint) : null);
  const sel = (path, label, options) => h("label", { class: "field" }, label, h("select", { disabled: ro, onchange: e => set(path, e.target.value === "true" ? true : e.target.value === "false" ? false : e.target.value === "" ? null : e.target.value) },
    options.map(([v, l]) => h("option", { value: String(v), selected: String(get(path)) === String(v) ? "selected" : null }, l))));
  function listEditor(key, title, fields, withBullets) {
    const arr = P[key] = Array.isArray(P[key]) ? P[key] : [];
    const box = h("div", {});
    arr.forEach((item, i) => {
      const bullets = h("textarea", { rows: Math.max(3, (item.bullets || []).length + 1), disabled: ro, placeholder: "One bullet per line (word for word as on the resume)",
        oninput: e => { item.bullets = e.target.value.split("\n").map(x => x.trim()).filter(Boolean); markDirty(); } });
      bullets.value = (item.bullets || []).join("\n");
      box.append(h("div", { class: "repeat" }, h("div", { class: "repeat-head" }, h("b", {}, `${title} ${i + 1}`),
        ro ? null : h("button", { class: "ghost danger", onclick: () => { arr.splice(i, 1); markDirty(); renderForm(); } }, "Delete")),
        h("div", { class: "form-grid" }, fields.map(([k, l, ph, kind]) => h("label", { class: "field" + (kind === "list" ? " span2" : "") }, l,
          h("input", { value: kind === "list" ? (item[k] || []).join(", ") : item[k] ?? "", placeholder: ph || "", disabled: ro,
            oninput: e => { item[k] = kind === "list" ? e.target.value.split(",").map(x => x.trim()).filter(Boolean) : e.target.value; markDirty(); } })))),
        withBullets ? h("label", { class: "field", style: { marginTop: "8px" } }, "Bullets", bullets) : null));
    });
    if (!ro) box.append(h("button", { onclick: () => { arr.push(withBullets ? { bullets: [] } : {}); markDirty(); renderForm(); } }, `+ Add ${title}`));
    return box;
  }
  function renderForm() {
    form.innerHTML = "";
    const skills = h("textarea", { rows: 6, disabled: ro, placeholder: "One group per line: main name, alias 1, alias 2\ne.g. sql, postgresql, mysql",
      oninput: e => { P.skills = e.target.value.split("\n").map(l => l.split(",").map(x => x.trim()).filter(Boolean)).filter(g => g.length); markDirty(); } });
    skills.value = (P.skills || []).map(g => (Array.isArray(g) ? g : [g]).join(", ")).join("\n");
    const roles = h("input", { value: (get("target.roles") || []).join(", "), disabled: ro, oninput: e => set("target.roles", e.target.value.split(",").map(x => x.trim()).filter(Boolean)) });
    add(form, [
      card("Basics", null, h("div", { class: "form-grid" }, inp("basics.first_name", "First name"), inp("basics.last_name", "Last name"), inp("basics.email", "Email"), inp("basics.phone", "Phone"),
        inp("basics.city", "City"), inp("basics.province", "Province / state"), inp("basics.country", "Country"), inp("basics.linkedin", "LinkedIn"), inp("basics.github", "GitHub"))),
      card("Education", null, listEditor("education", "Education", [["school", "School"], ["degree", "Degree", "BSc"], ["major", "Major"], ["graduated", "Graduated", "YYYY-MM"]], false)),
      card("Work / internship experience", h("span", { class: "muted small" }, "Bullets are reordered for each job but never reworded"),
        listEditor("experience", "Experience", [["title", "Job title"], ["company", "Company"], ["location", "Location"], ["start", "Start", "YYYY-MM"], ["end", "End", "YYYY-MM / present"]], true)),
      card("Projects", h("span", { class: "muted small" }, "Tech stack counts toward JD skill matching, like skills"),
        listEditor("projects", "Projects", [["name", "Project name"], ["tech", "Tech stack (comma-separated, as on the resume)", "e.g. Python, Apache Airflow, PostgreSQL", "list"]], true)),
      card("Skills (for JD skill matching)", null, skills, h("div", { class: "small muted", style: { marginTop: "6px" } }, "Put spellings of the same skill on one line; any one of them counts as a match. Tech listed under projects but not here still counts when scoring.")),
      card("Targets and rule fields (confirmed by you; the model never guesses)", null,
        h("div", { class: "form-grid" }, h("label", { class: "field" }, "Target roles (comma-separated)", roles), inp("target.years_of_experience", "Years of matching experience", { type: "number" }),
          sel("work_authorization.canada", "Canada work authorization", [["FILL_IN", "Not filled"], ["citizen", "Citizen"], ["permanent_resident", "Permanent resident"], ["open_work_permit", "Open work permit"], ["pgwp", "Post-graduation work permit (PGWP)"], ["employer_specific", "Employer-specific work permit"], ["none", "None"]]),
          sel("work_authorization.canada_requires_sponsorship", "Needs sponsorship in Canada", [["", "Not set"], [false, "No"], [true, "Yes"]]),
          sel("work_authorization.us", "US work authorization", [["FILL_IN", "Not filled"], ["citizen", "Citizen"], ["green_card", "Green card"], ["none", "None"]]),
          sel("work_authorization.us_requires_sponsorship", "Needs sponsorship in the US", [["", "Not set"], [true, "Yes"], [false, "No"]]),
          inp("work_authorization.last_verified", "Work permit info verified on", { type: "date" }),
          sel("relocation.rule", "Relocation range", [["all_canada", "Anywhere in Canada"], ["provinces", "Specific provinces"], ["cities", "Specific cities"], ["none", "Won't relocate"], ["ask", "Ask me each time"]]),
          sel("relocation.remote_ok", "Open to remote", [[true, "Yes"], [false, "No"]]),
          inp("relocation.last_verified", "Relocation preference verified on", { type: "date" }),
          inp("salary_expectation.default", "Default salary expectation", { ph: "e.g. 65,000 CAD" }), inp("stale_after_days", "Remind to update after (days)", { type: "number" })),
        d.stale.length ? h("div", { class: "hint-row warn" }, `Needs updating: ${d.stale.join("; ")}`) : null),
    ]);
  }
  renderForm();
  refreshLibrary();
  // ---------- GitHub projects: public README → candidate sentences → tick → fill the form (not saved). READMEs are external text, rendered only with h()/textContent.
  const github = h("div", {});
  async function refreshGithub() {
    const g = await api("/api/github");
    github.innerHTML = "";
    const userIn = h("input", { value: g.user || "", placeholder: "GitHub username or profile link", style: { maxWidth: "260px" } });
    const taskBox = h("div", {});
    const fetchBtn = ro ? null : h("button", { onclick: () => startTask(api("/api/github/fetch", { body: { user: userIn.value } }), taskBox,
      { title: "Read GitHub", onDone: t => { if (t.status === "done") refreshGithub(); } }) }, g.record ? "Read again" : "Read public repositories");
    const rec = g.record;
    const picks = [];
    const repos = (rec?.repos || []).filter(r => r.candidates.length).map(r => {
      const sel = h("select", {}, h("option", { value: "" }, `New project “${r.title || r.name}”`),
        ...g.projects.map(n => h("option", { value: n, selected: n === r.suggested_project }, `Merge into “${n}”`)));
      const boxes = r.candidates.map((c, i) => {
        const cb = h("input", { type: "checkbox", disabled: ro });
        picks.push({ repo: r.name, i, cb, sel });
        return h("label", { class: "small", style: { display: "flex", gap: "8px", alignItems: "flex-start", margin: "4px 0" } }, cb,
          h("span", RAW, c.text, c.section ? h("span", { class: "faint" }, ` · ${c.section}`) : null));
      });
      return h("div", { style: { margin: "12px 0", paddingTop: "8px", borderTop: "1px solid var(--line, #ddd)" } },
        h("div", {}, h("b", RAW, r.name), h("span", { class: "small muted" }, ` · ${r.language || "—"} · README ${r.readme_words} words`),
          r.suggested_project ? badge(`Possibly “${r.suggested_project}”`, "info") : null),
        r.description ? h("div", { class: "small muted no-i18n" }, r.description) : null,
        h("div", { style: { margin: "6px 0" } }, sel), ...boxes);
    });
    const mergeBtn = ro || !repos.length ? null : h("button", { class: "primary", onclick: async () => {
      const by = {};
      for (const p of picks) if (p.cb.checked) (by[p.repo] ||= { repo: p.repo, items: [], project: p.sel.value }).items.push(p.i);
      const r = await act(() => api("/api/github/merge", { body: { picks: Object.values(by) } }));
      if (!r) return;
      P = r.merged; markDirty(); renderForm();
      toast(`Merged ${r.added} sentence(s) into ${r.projects.join(", ")} (in the form, not saved). Check, then click “Save profile”`);
      form.scrollIntoView({ behavior: "smooth" });
    } }, "Fill ticked sentences into the form (not saved)");
    add(github, [card("GitHub projects", mergeBtn,
      h("div", { class: "small muted", style: { marginBottom: "8px" } },
        "Reads only the READMEs of your public repositories (api.github.com) and splits them into candidate sentences by rules, verbatim, with no model involved. Ticked sentences go into the form below and are written only when you click “Save profile”; letters use only sentences you saved."),
      h("div", { class: "btns" }, userIn, fetchBtn), taskBox,
      rec ? h("div", { class: "small faint", style: { marginTop: "6px" } }, `${rec.user} · read ${rec.fetched_at.replace("T", " ")} · ${rec.repos.length} repositories, ${repos.length} with usable sentences`) : null,
      ...repos)]);
  }
  refreshGithub();
  const saveBtn = h("button", { class: "primary", disabled: true, onclick: async () => {
    await act(() => api("/api/profile", { body: { profile: P } }), r => `Saved ${r.saved}` + (r.backup ? ` (previous version backed up at ${r.backup})` : ""));
    state.dirty = false; saveBtn.disabled = true;
  } }, "Save profile");
  const duplicates = h("div", { hidden: true });
  async function showDuplicates() {
    const { groups } = await act(() => api("/api/profile/duplicates", { body: { experience: P.experience, projects: P.projects } }));
    duplicates.replaceChildren();
    if (!groups.length) duplicates.append(empty("No duplicate groups at ≥ 90% similarity."));
    for (const g of groups) {
      const item = P[g.section][g.index];
      duplicates.append(card(raw(item.company || item.name || item.title), null, g.indices.map(i =>
        h("div", { class: "repeat" }, raw(item.bullets[i]), ro ? null : h("button", { class: "ghost danger", onclick: async () => {
          item.bullets.splice(i, 1); markDirty(); renderForm(); await showDuplicates();
        } }, "Remove this one")))));
    }
  }
  const toggleDuplicates = h("button", { onclick: async () => {
    if (duplicates.hidden) await showDuplicates();
    duplicates.hidden = !duplicates.hidden;
    form.hidden = !duplicates.hidden;
    toggleDuplicates.textContent = duplicates.hidden ? "Duplicates only" : "Back to full profile";
  } }, "Duplicates only");
  const modeSel = h("select", { onchange: e => mode = e.target.value }, h("option", { value: "local" }, "Parse with the local model"), h("option", { value: "rules" }, "Rule-based parse (no model, seconds)"));
  return h("div", {}, pageHead("Resume & profile", "Upload a resume and the local model splits it into structured data; every field is checked word for word against the source. This is the only source of facts for all application materials.",
    h("div", { class: "btns" }, d.is_example && !ro ? h("button", { onclick: async () => { await act(() => api("/api/init", { body: {} }), "Created the real file from the template"); route(); } }, "Create the real file from the template") : null, saveBtn)),
    d.is_example ? h("div", { class: "callout warn", style: { marginBottom: "14px" } }, `Showing the template ${d.path}. Saving writes the real profile.yaml.`) : null,
    h("div", { class: "grid g2" }, card("Upload resume", modeSel, drop, fileIn),
      card("Why check word for word", null, h("ul", { class: "small" }, h("li", {}, "When generating materials the model may only cite facts from here. A mistake at extraction would carry into every application."),
        h("li", {}, "Bullets the model reworded are swapped back to the resume sentence (similarity ≥ 0.80); anything without a source is marked red and not saved by default."),
        h("li", {}, "Rule fields (work permit, relocation, salary) are yours to fill; the system never guesses.")))),
    parseOut, library, github, resultBox, h("h3", { style: { marginTop: "22px" } }, "Profile"), toggleDuplicates, duplicates, form);
};

// ================================================================== Answer bank
PAGES.answers = async (focusId) => {
  const d = await api("/api/answers");
  const ro = d.readonly;
  // the template's placeholders ("(write it in your own words…)") are not answers: never listed, confirmed or saved
  let items = d.answers.filter(a => !(d.is_example && a._placeholder)).map(a => ({ ...a }));
  let cur = items.find(a => a.id === focusId) || items[0] || null;
  let filter = "";
  const listBox = h("div", { class: "list" }), editor = h("div", {});
  const saveBtn = h("button", { class: "primary", disabled: true, onclick: save }, "Save answer bank");
  const markDirty = () => { state.dirty = !ro; saveBtn.disabled = ro; };
  async function save() {
    const body = { answers: items.map(({ _original, _placeholder, _words, ...a }) => a) };
    await act(() => api("/api/answers", { body }), r => `Saved ${r.saved}` + (r.backup ? ` (backup ${r.backup})` : ""));
    state.dirty = false; saveBtn.disabled = true;
  }
  const coverage = () => {
    const c = {}; for (const t of Object.keys(d.types)) c[t] = items.filter(a => a.question_type === t && a.approved === true && a.id && a.question && a.answer?.trim() && !/^(?:\(|（|\.\.\.)/.test(a.answer.trim())).length;
    return c;
  };
  const covBox = h("div", {});
  function renderCoverage() {
    const c = coverage(); covBox.innerHTML = "";
    add(covBox, h("div", { class: "chips" }, Object.entries(d.types).map(([t, info]) => h("span", {
      class: `chip ${filter === t ? "on" : c[t] ? "done" : ""}`, title: info.tips.join("\n"),
      onclick: () => { filter = filter === t ? "" : t; renderCoverage(); renderList(); } }, `${c[t] ? "✓ " : ""}${info.label} ${c[t] || 0}`))));
  }
  function renderList() {
    listBox.innerHTML = "";
    const shown = items.filter(a => !filter || a.question_type === filter);
    if (!shown.length) listBox.append(h("div", { class: "muted small", style: { padding: "8px" } }, "No answer of this type yet. Start one from “Common questions” on the right."));
    for (const a of shown) listBox.append(h("div", { class: `list-item ${a === cur ? "active" : ""}`, onclick: () => { cur = a; renderList(); renderEditor(); } },
      h("div", { class: "t no-i18n" }, a.question || a.id), h("div", { class: "s" }, (d.types[a.question_type] || {}).label || a.question_type, " · ",
        `${(a.answer || "").split(/\s+/).filter(Boolean).length} words`, a.approved && !a._placeholder ? " · ✓ confirmed" : "", String(a.source || "").startsWith("learned") ? " · from a final" : "")));
  }
  function newAnswer(q, t) {
    let base = (t || "answer").replace(/[^\w]/g, "_"), id = base, i = 2;
    while (items.some(a => a.id === id)) id = `${base}_${i++}`;
    const a = { id, question: q || "", question_type: t || "other", approved: false, answer: "" };
    items.unshift(a); cur = a; markDirty(); renderList(); renderEditor(); renderCoverage();
  }
  const analyze = debounce(async (a, out) => {
    try {
      const r = await api("/api/answers/analyze", { body: { text: a.answer || "", question_type: a.question_type, story_ids: a.story_ids || [] } });
      out.innerHTML = "";
      const [lo, hi] = r.target;
      add(out, [h("div", { class: "btns small muted" }, `${r.words} words (suggested ${lo}–${hi})`, " · ", `${r.sentences} sentences`, " · ", `Avg sentence ${r.avg_sentence}`, " · ", `First person ${r.first_person}/100 words`),
        progress(Math.min(1, r.words / hi), r.words >= lo && r.words <= hi),
        r.hints.length ? r.hints.map(x => h("div", { class: `hint-row ${x.level}` }, x.msg)) : h("div", { class: "hint-row info" }, "No problems found.")]);
    } catch (e) { out.textContent = e.message; }
  }, 450);
  function renderEditor() {
    editor.innerHTML = "";
    if (!cur) { editor.append(card(null, null, empty("No answers yet. Start your first from the common questions on the right."))); return; }
    const a = cur, info = d.types[a.question_type] || d.types.other;
    const out = h("div", {});
    const ta = h("textarea", { rows: 14, disabled: ro, placeholder: "Write the way you normally write. The system makes minimal edits to this text, so the more it sounds like you, the more your applications will.",
      oninput: e => { a.answer = e.target.value; markDirty(); analyze(a, out); renderCoverage(); } });
    ta.value = a.answer || "";
    const typeSel = h("select", { disabled: ro, onchange: e => { a.question_type = e.target.value; markDirty(); renderEditor(); renderList(); renderCoverage(); } },
      Object.entries(d.types).map(([k, v]) => h("option", { value: k, selected: k === a.question_type ? "selected" : null }, v.label)));
    const storyChips = h("div", { class: "chips" }, d.stories.length ? d.stories.map(st => {
      const on = (a.story_ids || []).includes(st.id);
      return h("span", { class: `chip no-i18n ${on ? "on" : ""}`, title: st.id, onclick: () => { if (ro) return; a.story_ids = on ? a.story_ids.filter(x => x !== st.id) : [...(a.story_ids || []), st.id]; markDirty(); renderEditor(); } }, st.title || st.id);
    }) : h("span", { class: "muted small" }, "The story bank is empty"));
    add(editor, card(null, h("div", { class: "btns" }, ro ? null : h("button", { class: "ghost danger", onclick: () => {
      if (!confirm(`Delete “${a.question || a.id}”? Takes effect when saved (a backup is kept).`)) return;
      items = items.filter(x => x !== a); cur = items[0] || null; markDirty(); renderList(); renderEditor(); renderCoverage(); } }, "Delete")),
      h("div", { class: "form-grid" }, h("label", { class: "field" }, "ID", h("input", { value: a.id, disabled: ro, oninput: e => { a.id = e.target.value.trim(); markDirty(); } })),
        h("label", { class: "field" }, "Question type", typeSel),
        h("label", { class: "field", style: { gridColumn: "span 2" } }, "Question (as worded on the form)", h("input", { value: a.question || "", disabled: ro, oninput: e => { a.question = e.target.value; markDirty(); renderList(); renderCoverage(); } }))),
      h("label", { class: "field", style: { marginTop: "10px" } }, "Your answer", ta), out,
      h("h3", {}, "Linked stories (fact checks accept only these stories' facts)"), storyChips,
      h("div", { class: "btns", style: { marginTop: "12px" } }, h("label", { class: "inline" }, h("input", { type: "checkbox", checked: a.approved, disabled: ro, onchange: e => { a.approved = e.target.checked; markDirty(); renderList(); renderCoverage(); } }),
        "I confirm this is the version I'd submit (only confirmed answers are used as a base for rewriting)")),
      a.learned_job_id || String(a.source || "").startsWith("learned") ? h("div", { class: "hint-row info", style: { marginTop: "8px" } }, "From a final you edited. Once confirmed it can be the base for other jobs: the company and job title are swapped, and your own general text still comes first. It never counts as a sample of your writing style.") : null,
      h("div", { class: "callout", style: { marginTop: "12px" } }, h("b", {}, `Tips for “${info.label}”`), h("ul", { class: "small" }, info.tips.map(t => h("li", {}, t))))));
    analyze(a, out);
  }
  const common = card("Common questions", null, h("div", { class: "small muted", style: { marginBottom: "6px" } }, "Click to start a new answer with the type already set."),
    h("div", { class: "list", style: { maxHeight: "320px" } }, d.common.map(c => h("div", { class: "list-item", onclick: () => ro ? toast("Demo workspace is read-only", "bad") : newAnswer(c.q, c.t) },
      h("div", { class: "t" }, c.q), h("div", { class: "s" }, d.types[c.t].label)))));
  // ---------- import a prepared Q&A file: parse → check, correct, tick → into the list (not saved yet)
  const importBox = h("div", {});
  const importIn = h("input", { type: "file", accept: ".docx,.txt,.md,.markdown", class: "hidden", onchange: async e => {
    const file = e.target.files[0]; e.target.value = "";
    if (!file) return;
    const r = await act(async () => api("/api/answers/import?filename=" + encodeURIComponent(file.name), { raw: await file.arrayBuffer() }));
    if (r) renderImport(r);
  } });
  function renderImport(r) {
    importBox.innerHTML = "";
    let confirmed = false;
    const picks = r.items.map(x => ({ ...x, use: !x.issues.length && !x.duplicate }));
    const addBtn = h("button", { class: "primary", onclick: () => {
      const chosen = picks.filter(x => x.use && x.question.trim() && x.answer.trim());
      if (!chosen.length) return toast("Tick at least one entry with a question and an answer", "bad");
      if (d.is_example && items.some(a => a._placeholder)) items = items.filter(a => !a._placeholder);
      for (const x of chosen.reverse()) {
        newAnswer(x.question.trim(), x.question_type); cur.answer = x.answer.trim(); cur.approved = confirmed; cur.source = "file";
      }
      filter = ""; importBox.innerHTML = ""; renderCoverage(); renderList(); renderEditor();
      toast(`Added ${chosen.length} answers to the list. Check them, then click “Save answer bank”`);
    } }, "Add ticked answers (not saved)");
    const rows = picks.map(x => {
      const tick = h("input", { type: "checkbox", checked: x.use, onchange: e => x.use = e.target.checked });
      const text = h("textarea", { rows: 6, "aria-label": "Your answer", oninput: e => x.answer = e.target.value }); text.value = x.answer;
      return h("div", { class: "qa-import" }, tick, h("div", {},
        h("div", { class: "form-grid" }, h("label", { class: "field", style: { gridColumn: "span 2" } }, "Question", h("input", { value: x.question, oninput: e => x.question = e.target.value })),
          h("label", { class: "field" }, "Question type", h("select", { onchange: e => x.question_type = e.target.value },
            Object.entries(d.types).map(([k, v]) => h("option", { value: k, selected: k === x.question_type ? "selected" : null }, v.label))))),
        text, x.duplicate ? h("div", { class: "hint-row warn" }, "This question is already in your answer bank") : null,
        x.issues.map(t => h("div", { class: "hint-row warn" }, t))));
    });
    add(importBox, card("Check the imported answers", h("button", { class: "ghost", onclick: () => { importBox.innerHTML = ""; } }, "Cancel"),
      h("div", { class: "small muted" }, `Found ${picks.length} entries in`, " ", h("span", { class: "no-i18n" }, r.filename)),
      h("div", { class: "small muted" }, "The text is copied as written, without a model. Entries that may have been split wrongly are marked and not ticked. Correct them here before adding."),
      rows,
      r.ignored.length ? h("details", {}, h("summary", {}, `Text not assigned to any question: ${r.ignored.length}`), h("pre", {}, r.ignored.join("\n"))) : null,
      h("div", { class: "btns", style: { marginTop: "12px" } }, h("label", { class: "inline" }, h("input", { type: "checkbox", onchange: e => confirmed = e.target.checked }),
        "I wrote these answers and confirm them (otherwise confirm each one later)"), addBtn)));
    importBox.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  renderCoverage(); renderList(); renderEditor();
  return h("div", {}, pageHead("Answer bank", "Write one answer in your own words for each type of open question. The pipeline only makes minimal edits to these (retention, style and fact sources are all checked); questions with no matching answer are left for you to write.",
    h("div", { class: "btns" }, ro ? null : h("button", { title: "DOCX, TXT or Markdown. Save a PDF as DOCX first", onclick: () => importIn.click() }, "Import from file"), ro ? null : importIn,
      ro ? null : h("button", { onclick: () => newAnswer("", filter || "other") }, "+ New answer"), saveBtn)),
    importBox,
    d.is_example ? h("div", { class: "callout warn", style: { marginBottom: "14px" } }, `Showing the template ${d.path}; saving writes the real answer_bank.yaml.`) : null,
    card("Type coverage", h("span", { class: "muted small" }, "Green = you have an answer; click to filter"), covBox),
    h("div", { class: "split", style: { marginTop: "16px", gridTemplateColumns: "280px minmax(0,1fr) 280px" } }, card("Answers", null, listBox), editor, common));
};

// ================================================================== Story bank
PAGES.stories = async () => {
  const [d, source] = await Promise.all([api("/api/stories"), api("/api/profile")]);
  const ro = d.readonly;
  let items = (d.is_example ? [] : d.stories).map(x => ({ ...x })), cur = items[0] || null;
  const entries = source.is_example ? [] : ["experience", "projects"].flatMap(section =>
    (source.profile[section] || []).map((x, index) => ({ section, index, label: [x.company, x.title || x.name].filter(Boolean).join(" · ") })));
  const picker = h("select", { disabled: !entries.length }, entries.length ?
    entries.map((x, i) => h("option", { value: String(i), ...RAW }, x.label)) : h("option", {}, "Save a role or project first"));
  const draftBtn = h("button", { disabled: !entries.length, onclick: async () => {
    const { story } = await act(() => api("/api/stories/draft", { body: entries[picker.value] }));
    const base = story.id;
    for (let i = 2; items.some(x => x.id === story.id); i++) story.id = base + "_" + i;
    items.unshift(story); cur = story; markDirty(); renderList(); renderEditor();
  } }, "Draft a story from the profile");
  const listBox = h("div", { class: "list" }), editor = h("div", {});
  const saveBtn = h("button", { class: "primary", disabled: true, onclick: async () => {
    await act(() => api("/api/stories", { body: { stories: items.map(({ _used_by, _complete, ...x }) => x) } }), r => `Saved ${r.saved} stories`);
    state.dirty = false; saveBtn.disabled = true; } }, "Save story bank");
  const markDirty = () => { state.dirty = !ro; saveBtn.disabled = ro; };
  function renderList() {
    listBox.innerHTML = "";
    for (const x of items) listBox.append(h("div", { class: `list-item ${x === cur ? "active" : ""}`, onclick: () => { cur = x; renderList(); renderEditor(); } },
      h("div", { class: "t no-i18n" }, x.title || x.id), h("div", { class: "s" }, x.approved === false ? "To confirm · " : "", `${(x.facts || []).length} facts`, (x._used_by || []).length === 1 ? " · used by 1 answer" : (x._used_by || []).length ? ` · used by ${x._used_by.length} answers` : "")));
  }
  function renderEditor() {
    editor.innerHTML = "";
    if (!cur) { editor.append(card(null, null, empty("No stories yet."))); return; }
    const x = cur;
    const area = (k, label, ph) => { const t = h("textarea", { rows: 3, disabled: ro, placeholder: ph, oninput: e => { x[k] = e.target.value; markDirty(); } }); t.value = x[k] || ""; return h("label", { class: "field" }, label, t); };
    const facts = h("textarea", { rows: 5, disabled: ro, placeholder: "One citable fact per line; numbers must match the original material\ne.g. Cut a weekly reporting task from 3 hours to 20 minutes",
      oninput: e => { x.facts = e.target.value.split("\n").map(f => f.trim()).filter(Boolean); markDirty(); } });
    facts.value = (x.facts || []).join("\n");
    add(editor, card(null, ro ? null : h("button", { class: "ghost danger", onclick: () => { if (!confirm("Delete this story?")) return; items = items.filter(i => i !== x); cur = items[0] || null; markDirty(); renderList(); renderEditor(); } }, "Delete"),
      h("div", { class: "form-grid" }, h("label", { class: "field" }, "ID", h("input", { value: x.id, disabled: ro, oninput: e => { x.id = e.target.value.trim(); markDirty(); } })),
        h("label", { class: "field", style: { gridColumn: "span 2" } }, "Title", h("input", { value: x.title || "", disabled: ro, oninput: e => { x.title = e.target.value; markDirty(); renderList(); } }))),
      h("h3", {}, "Tags"), h("div", { class: "chips" }, d.tags.concat((x.tags || []).filter(t => !d.tags.includes(t))).map(t => {
        const on = (x.tags || []).includes(t);
        return h("span", { class: `chip ${on ? "on" : ""} ${TAG_LABEL[t] ? "" : "no-i18n"}`, title: t, onclick: () => { if (ro) return; x.tags = on ? x.tags.filter(y => y !== t) : [...(x.tags || []), t]; markDirty(); renderEditor(); } }, TAG_LABEL[t] || t);
      })),
      h("div", { class: "grid g2", style: { marginTop: "12px" } }, area("situation", "S · Situation", "What was going on"), area("task", "T · Task", "What you needed to solve"),
        area("action", "A · Action", "What you specifically did (your decisions, not the team's)"), area("result", "R · Result", "Outcome and numbers")),
      h("label", { class: "field", style: { marginTop: "10px" } }, "Facts (allow-list for fact checks)", facts),
      h("label", { class: "inline" }, h("input", { type: "checkbox", disabled: ro, checked: x.approved !== false,
        onchange: e => { x.approved = e.target.checked; markDirty(); renderList(); } }),
        "Actions, results and facts verified; allowed for matching and writing. Unconfirmed drafts are not used."),
      (x._used_by || []).length ? h("div", { class: "small muted", style: { marginTop: "8px" } }, "Used by these answers:", " ", raw(x._used_by.join(", "))) : null));
  }
  renderList(); renderEditor();
  return h("div", {}, pageHead("Story bank", "Real experiences in STAR form. Generated materials may only use numbers and facts written here (or in your profile); any other number is blocked by the fact check.",
    h("div", { class: "btns" }, ro ? null : h("button", { onclick: () => { const x = { id: `story_${items.length + 1}`, approved: false, title: "", tags: [], situation: "", task: "", action: "", result: "", facts: [] }; items.unshift(x); cur = x; markDirty(); renderList(); renderEditor(); } }, "+ New story"), saveBtn)),
    d.is_example ? h("div", { class: "callout warn", style: { marginBottom: "14px" } }, "The story bank isn't set up yet. Drafts copy source text only; check that actions and results match.") : null,
    ro ? null : h("div", { class: "btns" }, picker, draftBtn),
    h("div", { class: "split" }, card("Stories", null, listBox), editor));
};

// ================================================================== Writing samples & style
// After a build: reload the page, unless there is something to read first (a model that didn't answer, too few words)
function styleBuilt(out) {
  return t => {
    if (t.status !== "done") return;
    const notes = [t.result?.notice, t.result?.warning].filter(Boolean);
    if (!notes.length) { toast("Style profile built", "good"); setTimeout(route, 800); return; }
    out.append(h("div", { class: "card", style: { marginTop: "10px" } }, notes.map(n => h("div", { class: "hint-row warn" }, n)),
      h("div", { class: "btns", style: { marginTop: "8px" } }, h("button", { class: "primary", onclick: () => route() }, "Show the new profile"))));
  };
}
const STYLE_STAT = { words: ["Words", 0], sent_len_mean: ["Average sentence length (words)", 1], sent_len_std: ["Sentence length spread", 1],
  word_len_mean: ["Average word length (characters)", 1], type_token_ratio: ["Different words / all words", 2],
  first_person_rate: ["First person / 100 words", 1], contraction_rate: ["Contractions / 100 words", 1], comma_per100: ["Commas / 100 words", 1],
  dash_per100: ["Dashes / 100 words", 1], semicolon_per100: ["Semicolons / 100 words", 1], paren_per100: ["Parentheses / 100 words", 1],
  question_per100: ["Question marks / 100 words", 1] };
PAGES.style = async () => {
  const d = await api("/api/writing");
  const ro = d.readonly;
  const out = h("div", {});
  const name = h("input", { placeholder: "File name, e.g. blog_post_2025.txt" }), text = h("textarea", { rows: 8, placeholder: "Paste English you wrote yourself (emails, blog posts, coursework, old cover letters… not versions someone else edited)" });
  const st = d.style || {};
  const features = st.stats || {};
  return h("div", {}, pageHead("Writing samples & style", "The style profile measures sentence length, punctuation, your usual phrases and a cliché blacklist from your own writing; it constrains the model when rewriting and measures “does this sound like you” in checks.",
    h("div", { class: "btns" }, h("button", { disabled: ro, onclick: () => startTask(api("/api/style/build", { body: { offline: true } }), out, { title: "Build style profile (offline stats)", onDone: styleBuilt(out) }) }, "Build offline"),
      h("button", { class: "primary", disabled: ro, onclick: () => startTask(api("/api/style/build", { body: { offline: false } }), out, { title: "Build style profile (with local model description)", onDone: styleBuilt(out) }) }, "Build with local model"))),
    out,
    h("div", { class: "grid g2", style: { marginTop: "14px" } },
      card("Samples", h("span", { class: "muted" }, `${d.words} / ${d.target} words`), progress(d.words / d.target, d.words >= d.target),
        h("div", { style: { marginTop: "10px" } }, d.files.length ? h("table", {}, h("tbody", {}, d.files.map(f => h("tr", {}, h("td", {}, h("b", RAW, f.name), h("div", { class: "small muted no-i18n" }, f.preview.slice(0, 160) + "…")),
          h("td", { class: "muted" }, `${f.words} words`), h("td", {}, ro ? null : h("button", { class: "ghost danger", onclick: async () => { if (!confirm(`Remove ${f.name}? (moved to data/.backups)`)) return; await act(() => api(`/api/writing/${encodeURIComponent(f.name)}`, { method: "DELETE" }), "Removed"); route(); } }, "Remove"))))))
          : h("div", { class: "muted" }, st.corpus_docs ? `No sample files. The current profile was built from ${st.corpus_docs} texts you wrote in the answer bank.` : "No samples yet")),
        ro ? null : h("div", { style: { marginTop: "12px" } }, h("h3", {}, "Add sample"),
          h("label", {}, "Upload PDF, DOCX, TXT or Markdown; quotes and references are cleaned out automatically",
            h("input", { type: "file", accept: ".pdf,.docx,.txt,.md", onchange: async e => {
              const file = e.target.files[0];
              if (!file) return;
              const r = await act(async () => api("/api/writing/upload?filename=" + encodeURIComponent(file.name), {raw: await file.arrayBuffer()}));
              toast(["Saved " + r.saved, `Removed ${r.removed.header} header lines, ${r.removed.quotes} quotes, ${r.removed.citations} citations`,
                ...r.limitations, "Please rebuild the style profile"].join(" · "));
              route();
            }})), name, h("div", { style: { height: "6px" } }), text,
          h("button", { class: "primary", style: { marginTop: "8px" }, onclick: async () => { await act(() => api("/api/writing", { body: { name: name.value, text: text.value } }), "Added"); route(); } }, "Save sample"))),
      card("Current style profile", null, Object.keys(st).length ? h("div", {},
        d.card ? [h("h3", {}, "Writing habits card"), h("pre", {style: {whiteSpace: "pre-wrap"}}, d.card)] : null,
        d.limitations?.length ? h("div", {class: "hint-row warn"}, "Not learnable from this sample · " + d.limitations.join(" · ")) : null,
        st.description && !st.description.startsWith("(No LLM") ? h("div", { class: "callout no-i18n" }, st.description)
          : Object.keys(st).length ? h("div", { class: "muted small" }, "No description of your style yet: it needs the local model (“Build with local model”).") : null,
        st.warning ? h("div", { class: "hint-row warn" }, st.warning) : null,
        st.built_on ? h("div", { class: "small muted" }, `Built ${st.built_on} · ${st.corpus_docs} texts · ${st.corpus_words} words` + (st.description_model && st.description_model !== "none" ? ` · description from ${st.description_model}` : "")) : null, h("h3", {}, "Statistics"), kv(Object.fromEntries(Object.entries(features).map(([k, v]) => [(STYLE_STAT[k] || [k])[0], typeof v === "number" ? fmt.n(v, (STYLE_STAT[k] || [k, 2])[1]) : JSON.stringify(v)]))),
        st.signature_phrases ? [h("h3", {}, "Your usual phrases"), h("div", { class: "chips" }, st.signature_phrases.slice(0, 25).map(p => h("span", { class: "chip no-i18n" }, p)))] : null,
        h("h3", {}, "Cliché blacklist"), h("div", { class: "chips" }, (st.banned_phrases || []).map(p => h("span", { class: "chip no-i18n" }, p))))
        : empty("No style profile yet. Add at least 1,500 words of samples, then click “Build”."))));
};

// ================================================================== Review queue
function tierBadge(tier) {
  return badge({ focus: "Focus", quick: "Quick", skip: "Skip" }[tier] || "Untiered", tier === "focus" ? "good" : "");
}

function routeCard(plan) {
  if (!plan) return null;
  if (plan.tier === "skip") return card("Plan", tierBadge(plan.tier), plan.why);
  const resume = plan.resume_file || {};
  const others = (resume.others || []).map(o => o.file + " (" + fmt.n(o.score, 2) + ")").join(", ");
  return card("Plan", tierBadge(plan.tier),
    kv({ "Why this tier": plan.why, "Resume to send": raw(resume.file) || "Upload or choose a resume first", "Other candidates": raw(others) || "—",
      "Highlights": raw((plan.highlights || []).join(", ")) || "See resume order",
      "Cover letter": [plan.letter_state || (plan.write_letter ? "Not drafted" : "None"), plan.cover_letter?.why].filter(Boolean).join(" · "),
      "How to submit": plan.channel?.how || "You submit" }),
    h("h3", {}, "Review before submitting"),
    (plan.reminders || []).map(note => h("label", { class: "inline", style: { display: "flex", marginBottom: "8px" } },
      h("input", { type: "checkbox" }), note)));
}

PAGES.queue = async () => {
  const d = await api("/api/queue");
  const out = h("div", {});
  const check = h("button", { disabled: state.ws?.readonly, onclick: () => startTask(api("/api/queue/check-open", { body: {} }), out, { title: "Check open postings",
    onDone: t => { if (t.status === "done") toast(`Checked ${t.result.checked} · closed ${t.result.closed.length + t.result.expired.length + t.result.flagged.length}`, "good"); } }) }, "Check which are still open");
  return h("div", {}, pageHead("Review queue", "Jobs whose materials are ready (or waiting to be tailored), accumulated across days. Open a job to review its answers, submit on the company site yourself when happy, then set its status to “Applied”.", check), out,
    d.rows.length ? card(null, null, h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["Score", "Tier", "Company", "Job", "Resume to send", "Status", "Needs review", "Materials"].map(x => h("th", {}, x)))),
      h("tbody", {}, d.rows.map(r => h("tr", { class: "click", onclick: () => location.hash = `#/job/${r.id}` },
        h("td", {}, scoreBox(r.score)), h("td", {}, tierBadge(r.tier)), h("td", RAW, h("b", {}, r.company)), h("td", RAW, r.title, h("div", { class: "small muted" }, r.location || "")),
        h("td", {}, raw(r.resume_file) || "To choose"), h("td", {}, statusBadge(r.status), r.closed ? h("div", { class: "small" }, badge("Looks closed", "bad"), " ", r.closed) : null, r.status === "deferred" ?
          h("a", { href: "#/answers", onclick: e => e.stopPropagation() }, " Fill answer bank") : null), h("td", {}, r.needs_review ? badge(`${r.needs_review}`, "warn") : badge("None", "good")),
        h("td", { class: "small muted" }, r.dir || "Waiting to tailor")))))))
      : card(null, null, empty("The queue is empty. Run the pipeline in “Pipeline & runs”.", h("button", { class: "primary", onclick: () => location.hash = "#/pipeline" }, "Go run it"))));
};

// ================================================================== Job list / details
PAGES.jobs = async () => {
  let status = "", q = "";
  const body = h("div", {});
  const load = async () => {
    const d = await api(`/api/jobs?status=${encodeURIComponent(status)}&q=${encodeURIComponent(q)}`);
    body.innerHTML = "";
    const chips = h("div", { class: "chips", style: { marginBottom: "10px" } }, h("span", { class: `chip ${!status ? "on" : ""}`, onclick: () => { status = ""; load(); } }, `All ${Object.values(d.counts).reduce((a, b) => a + b, 0)}`),
      d.statuses.filter(s => d.counts[s]).map(s => h("span", { class: `chip ${status === s ? "on" : ""}`, onclick: () => { status = s; load(); } }, `${STATUS_LABEL[s] || s} ${d.counts[s]}`)));
    add(body, [followUps(d.follow_ups), chips, d.jobs.length ? h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["Score", "Company / title", "Location", "Source", "Status", "Skills / embedding / LLM", "First seen"].map(x => h("th", {}, x)))),
      h("tbody", {}, d.jobs.map(j => h("tr", { class: "click", onclick: () => location.hash = `#/job/${j.id}` },
        h("td", {}, scoreBox(j.score)), h("td", {}, h("b", RAW, j.company), h("div", RAW, j.title), Array.isArray(j.filter) && j.filter.length ? h("div", { class: "small faint" }, j.filter.join("; ")) : null),
        h("td", { class: "small no-i18n" }, j.location || "—"), h("td", { class: "small muted" }, j.site), h("td", {}, statusBadge(j.status)),
        h("td", { class: "small mono" }, j.components ? `${fmt.n(j.components.skills, 2)} / ${fmt.n(j.components.semantic, 2)} / ${fmt.n(j.components.llm, 2)}` : "—"),
        h("td", { class: "small muted" }, (j.first_seen || "").slice(0, 10)))))))
      : empty("No matching jobs.")]);
  };
  const search = h("input", { placeholder: "Search company, title, location", style: { maxWidth: "320px" }, oninput: debounce(e => { q = e.target.value; load(); }, 300) });
  await load();
  return h("div", {}, pageHead("Jobs", "Every job in the database, including filtered ones (with the reason) and those below the cutoff. Open one for its score breakdown, dedupe evidence and materials.", search), card(null, null, body));
};

// What happened to this application: steps with dates, notes, and when to follow up. Saved at once, in the local database.
function applicationRecord(j) {
  const url = `/api/jobs/${encodeURIComponent(j.id)}`, ro = j.readonly, today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const reload = () => { if (!state.dirty) route(); };
  const save = async (body, msg) => { await act(() => api(`${url}/history`, { body }), msg); reload(); };
  const rows = j.history.map(e => h("tr", {},
    h("td", {}, h("input", { type: "date", value: e.at.slice(0, 10), max: today, disabled: ro, style: { width: "150px" }, onchange: x => x.target.value && save({ event: e.id, at: x.target.value }, "Date saved") })),
    h("td", {}, e.status ? statusBadge(e.status) : badge("Note")), h("td", { class: "small no-i18n", style: { whiteSpace: "pre-wrap", width: "100%" } }, e.note || ""),
    h("td", {}, ro ? null : h("div", { class: "btns", style: { flexWrap: "nowrap", whiteSpace: "nowrap" } }, h("button", { class: "ghost", onclick: () => { const v = window.prompt("Note", e.note || ""); if (v != null) save({ event: e.id, note: v }, "Note saved"); } }, "Edit note"),
      h("button", { class: "ghost danger", onclick: () => confirm("Remove this entry? The job's current status stays as it is.") && save({ event: e.id, remove: true }, "Entry removed") }, "Remove")))));
  const day = h("input", { type: "date", value: today, max: today, disabled: ro, style: { width: "150px" } });
  const note = h("textarea", { rows: 2, disabled: ro, placeholder: "Who you spoke to, what they asked, what comes next" });
  const waiting = j.status === "applied" || j.status === "interview";
  const follow = async v => { await act(() => api(`${url}/follow-up`, { body: { day: v } }), v ? "Reminder saved" : v === "" ? "Reminder off" : "Back to the default reminder"); reload(); };
  return card("Application record", null,
    rows.length ? h("div", { class: "table-wrap" }, h("table", {}, h("tbody", {}, rows))) : h("div", { class: "muted small" }, "Nothing recorded yet. Set the status when you apply, and correct the date here if it was earlier."),
    ro ? null : h("div", { style: { marginTop: "10px" } }, note, h("div", { class: "btns", style: { marginTop: "8px" } }, day,
      h("button", { onclick: () => note.value.trim() ? save({ kind: "note", at: day.value, note: note.value }, "Note saved") : toast("Write a note first", "bad") }, "Add note"),
      h("button", { onclick: () => save({ kind: "interview", at: day.value, note: note.value }, "Interview recorded") }, "Add interview"))),
    waiting ? h("div", { class: "btns", style: { marginTop: "12px" } }, h("label", { class: "inline" }, "Follow up on", h("input", { type: "date", value: j.follow_up || "", disabled: ro, style: { width: "150px" }, onchange: e => follow(e.target.value) })),
      ro || !j.follow_up ? null : h("button", { class: "ghost", onclick: () => follow("") }, "No reminder"),
      ro || j.follow_up_at == null ? null : h("button", { class: "ghost", onclick: () => follow(null) }, "Use the default"),
      j.follow_up_at == null && j.follow_up ? h("span", { class: "hint" }, `Default: ${j.follow_up_days} days after applying`) : null) : null);
}

// Resume and letter as files. Saved next to the job's materials and downloaded; in the app window, "Show in Finder" finds them.
function exportCard(j) {
  const files = j.package?.files || {}, out = h("div", { style: { marginTop: "8px" } });
  const go = async (kind, format) => {
    if (state.dirty) return toast("Save your edits first", "bad");
    const r = await act(() => api(`/api/jobs/${encodeURIComponent(j.id)}/export`, { body: { kind, format } }));
    if (!window.pywebview) {          // a browser downloads it; the app window can't, so there the saved copy is the file
      const url = URL.createObjectURL(new Blob([Uint8Array.from(atob(r.data), c => c.charCodeAt(0))], { type: "application/octet-stream" }));
      const a = document.createElement("a"); a.href = url; a.download = r.name;
      document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 30000);
    }
    out.innerHTML = "";
    add(out, [h("div", { class: "small" }, "Saved:", " ", h("code", RAW, r.path)), r.notices.map(n => h("div", { class: "hint-row warn" }, n)),
      r.can_reveal ? h("button", { class: "ghost", onclick: () => act(() => api("/api/exports/reveal", { body: { path: r.path } })) }, "Show in Finder") : null]);
  };
  const pair = (label, kind) => h("div", { class: "btns", style: { marginBottom: "6px" } }, h("span", { style: { minWidth: "90px" } }, label),
    h("button", { onclick: () => go(kind, "docx") }, "Word"), h("button", { onclick: () => go(kind, "pdf") }, "PDF"));
  return card("Files to upload", null, "resume.md" in files ? pair("Resume", "resume") : null, "cover_letter.md" in files ? pair("Cover letter", "cover_letter") : null,
    h("div", { class: "hint" }, "Your own bullets in the order chosen for this job. Read the file before you send it."), out);
}

PAGES.job = async (id) => {
  const j = await api(`/api/jobs/${encodeURIComponent(id)}`);
  const pkg = j.package || {}, meta = pkg.meta || {};
  const comp = j.components || {};
  const match = j.match_detail || meta.match;
  const checklist = match?.requirements || [];
  const plan = (j.status === "deferred" && match?.route) || meta.route || match?.route;
  const statusSel = h("select", { disabled: j.readonly, onchange: async e => { await act(() => api(`/api/jobs/${id}/status`, { body: { status: e.target.value } }), `Status changed to ${STATUS_LABEL[e.target.value]}`); if (state.dirty) return; route(); } },
    Object.keys(STATUS_LABEL).map(s => h("option", { value: s, selected: s === j.status ? "selected" : null }, STATUS_LABEL[s])));
  const record = applicationRecord(j);
  const tabs = h("div", { class: "tabs" }), pane = h("div", {});
  const files = pkg.files || {};
  const drafts = { ...files };
  const updateDirty = () => { state.dirty = Object.keys(drafts).some(k => drafts[k] !== files[k]); };
  const FACTS_OF = { VERIFIED_DRAFT: "Every sentence confirmed", ORIGINAL: "Your own text", EXTRACTIVE: "Only what your own words prove", NEEDS_INPUT: "Nothing to hand over yet" };
  const T = [
    ["Materials", () => {
      if (!pkg.dir) return empty(j.status === "deferred" ? "This job is scheduled to be tailored tomorrow." : "No materials for this job (filtered or below cutoff).");
      const editable = name => {
        const ta = h("textarea", { class: "code", style: { minHeight: "360px" }, readOnly: j.readonly,
          oninput: () => { drafts[name] = ta.value; updateDirty(); } });
        ta.value = drafts[name] || "";
        if (j.readonly) return ta;
        const save = async () => {
          const text = ta.value;
          await act(() => api(`/api/jobs/${id}/file`, { body: { name, text } }), "Saved (previous version backed up)");
          files[name] = text;
          if (ta.isConnected) updateDirty();
        };
        return h("div", {}, ta, h("div", { class: "btns", style: { marginTop: "8px" } }, h("button", { class: "primary", onclick: save }, `Save ${name}`)));
      };
      return h("div", {}, h("div", { class: "callout", style: { marginBottom: "12px" } }, j.readonly ? "Materials in the demo workspace are read-only." : "Edit it into your final version here. After you submit, click “Learn from this final” and your edits flow back into the answer bank to improve the next rewrite."),
        h("div", { class: "grid g2" }, "answers.md" in files ? card("answers.md", null, editable("answers.md")) : card("Resume", null, files["resume.md"] ? resumeMd(files["resume.md"]) : empty("To generate")), card("cover_letter.md", null, "cover_letter.md" in files ? editable("cover_letter.md") : empty("No cover letter"))),
        "resume.md" in files || "cover_letter.md" in files ? h("div", { style: { marginTop: "12px" } }, exportCard(j)) : null,
        !("answers.md" in files || "cover_letter.md" in files) ? null : h("div", { class: "btns", style: { marginTop: "12px" } }, h("button", { disabled: j.readonly, onclick: async () => { if (state.dirty) return toast("Save your edits first", "bad"); const r = (await act(() => api(`/api/jobs/${id}/learn`, { body: {} }))).result || {};
          if (!r.edited_by_you) return toast("No edits found: edit the answers or letter above, save, then learn again", "warn");
          toast(`Edited answers learned: ${r.edited_by_you} · new in the answer bank: ${r.added_to_bank} (confirm them there)`, "good"); } }, "Learn from this final")));
    }],
    ["Checks", () => meta.answers ? h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["Question", "Base", "Retention / source trace", "Style", "Attempts", "Problems"].map(x => h("th", {}, x)))),
      h("tbody", {}, meta.answers.map(a => h("tr", {}, h("td", {}, raw(a.question) || a.question_type, a.needs_review ? h("div", {}, badge("Needs review", "warn")) : null, FACTS_OF[a.delivery_status] ? h("div", { class: "small muted" }, FACTS_OF[a.delivery_status]) : null), h("td", { class: "small mono" }, a.base_answer_id || "—"),
        h("td", {}, a.metrics?.grounded_claims != null ? "Sourced " + Math.round(a.metrics.grounded_claims * 100) + "%" : fmt.n(a.metrics?.retention, 2)), h("td", {}, a.metrics?.voice_score != null ? "Close to your writing " + fmt.n(a.metrics.voice_score, 2) : fmt.n(a.metrics?.style_similarity, 2)), h("td", {}, a.attempts ?? "—"),
        h("td", { class: "small" }, (a.problems || []).join("; ") || badge("Pass", "good"))))))) : empty("No check data")],
    ["Report", () => files["report.md"] ? md(files["report.md"]) : empty("No report")],
    ["Resume order", () => files["resume.md"] ? resumeMd(files["resume.md"]) : empty("No bullet ordering (only jobs with materials have one)")],
    ["Job description", () => h("pre", { class: "resume-text", style: { maxHeight: "none" } }, j.description || "(empty)")],
    ["Dedupe & sources", () => h("div", {}, h("h3", {}, "All sources"), j.observations.length ? h("table", {}, h("thead", {}, h("tr", {}, ["Site", "Link", "Batch · merge evidence"].map(x => h("th", {}, x)))),
      h("tbody", {}, j.observations.map(o => h("tr", {}, h("td", {}, o.site || "—"), h("td", { class: "small" }, o.url ? ext(o.url, o.url.slice(0, 80)) : "—"), h("td", { class: "small muted" }, `${o.run_id || ""}${o.match_reason ? " · " + o.match_reason : ""}`))))) : h("div", { class: "muted" }, "None"),
      h("h3", {}, "Possible duplicates (not enough evidence, not merged)"), j.possible_dups.length ? h("pre", { class: "console" }, jsonText(j.possible_dups)) : h("div", { class: "muted" }, "None"),
      h("h3", {}, "Raw fields"), h("pre", { class: "console" }, jsonText(Object.fromEntries(Object.entries(j).filter(([k]) => !["description", "package", "observations", "possible_dups"].includes(k))))))],
  ];
  const show = i => { [...tabs.children].forEach((b, k) => b.classList.toggle("on", k === i)); pane.innerHTML = ""; pane.append(T[i][1]()); };
  T.forEach(([label], i) => tabs.append(h("button", { onclick: () => show(i) }, label)));
  show(pkg.dir ? 0 : 4);
  const notices = [...new Set([...(meta.model_notice ? [meta.model_notice] : []), ...(match?.notes || []), ...(meta.warnings || [])])];
  const derived = Object.entries(meta.derived_fields || {});
  const scoreParts = { "Skill coverage": comp.skills, "Semantic similarity": comp.semantic, ...(comp.title != null ? { "Job title match": comp.title } : {}), ...(comp.llm != null ? { "LLM rating": comp.llm } : {}) };
  const closed = j.closed_at ? h("div", { class: "hint-row warn", style: { marginBottom: "12px" } }, j.closed_why || "Closed", ` · noticed ${j.closed_at.slice(0, 10)}`) : null;
  return h("div", {}, pageHead(raw(`${j.company} · ${j.title}`), [raw(j.location), j.location ? " · " : "", `${j.site || "—"} · first seen ${(j.first_seen || "").slice(0, 10)}`],
    h("div", { class: "btns" }, j.url ? ext(j.url, "Open original posting ↗") : null, h("label", { class: "ws" }, "Status", statusSel))), closed,
    h("div", { class: "grid g3" }, card("Score", null, h("div", { class: "btns" }, scoreBox(j.score), h("span", { class: "muted small" }, `Raw ${fmt.n(j.raw_score, 2)}`)),
      h("div", { style: { marginTop: "8px" } }, hbars(scoreParts))),
      card("Match notes", null, match ? (match.skill_rows?.length ? h("div", {}, skillCoverage(match.skill_rows), kv({ "Reasons": match.rationale || "—" }))
        : kv({ "Matched skills": raw((match.matched_skills || []).join(", ")) || "—", "Missing skills": raw((match.missing_skills || []).join(", ")) || "—", "Reasons": match.rationale || "—" })) : h("div", { class: "muted" }, "None")),
      card("Check before you apply", null, notices.map(w => h("div", { class: "hint-row warn" }, w)),
        derived.length ? h("div", { style: { marginTop: notices.length ? "10px" : "0" } }, h("h3", {}, "Form answers from your profile"),
          kv(Object.fromEntries(derived.map(([k, v]) => [FIELD_LABEL[k] || k, v === "Needs your confirmation" ? badge(v, "warn") : v])))) : null,
        !notices.length && !derived.length ? h("div", { class: "muted" }, "Nothing to check") : null)),
    routeCard(plan),
    checklist.length ? card("Requirements checklist", null, h("div", { class: "table-wrap requirements" }, h("table", {},
      h("thead", {}, h("tr", {}, ["Requirement", "Priority", "Type", "Result", "Profile source"].map(t => h("th", {}, t)))),
      h("tbody", {}, checklist.map(r => h("tr", {}, h("td", RAW, r.requirement),
        h("td", {}, r.priority === "must" ? "Required" : "Nice to have"),
        h("td", {}, { years: "Years (not scored)", degree: "Education", tool: "Skills", domain: "Experience", soft: "Soft skills (not scored)" }[r.kind] || "—"),
        h("td", {}, { met: "Met", partial: "Partly met", unmet: "Not shown" }[r.status]),
        h("td", {}, raw(r.evidence || "—"), r.via ? h("div", { class: "muted small no-i18n" }, r.via) : null))))))) : null,
    h("div", { style: { marginTop: "16px" } }, record),
    h("div", { class: "card", style: { marginTop: "16px" } }, tabs, pane));
};

// One JD skill with its best evidence: "machine learning ✓ ← XGBoost 0.85 (from project NYC Taxi)".
// Related evidence counts toward the score only; it is never written into a letter as a claim.
const TIER_MARK = { have: "✓", related: "~", gap: "✗" };
const FROM = { project: "from project", project_name: "from project", experience: "from", role: "from", story: "from story",
  education: "from education", skills: "from your skills list", text: "from your profile" };
function skillTrace(r) {
  const parts = [raw(r.term), ` ${TIER_MARK[r.tier] || ""}`];
  if (r.via) {
    const sec = ["project", "project_name"].includes(r.source) ? (r.section || "").replace(/^Project /, "")
      : ["experience", "role", "story"].includes(r.source) ? r.section : "";
    parts.push(" ← ", raw(r.via), ` ${fmt.n(r.weight, 2)} (`, h("span", {}, FROM[r.source] || "from your profile"), sec ? " " : "", raw(sec), ")");
  }
  if (r.priority === "nice") parts.push(" · ", h("span", { class: "muted" }, "Nice to have"));
  return h("div", { class: "small", title: r.weights_from ? `Weights: ${r.weights_from}` : "" }, ...parts);
}
function skillCoverage(rows) {
  const group = (tier, label) => {
    const list = rows.filter(r => r.tier === tier);
    return list.length ? h("div", { style: { marginBottom: "6px" } }, h("div", { class: "muted small" }, label), list.map(skillTrace)) : null;
  };
  return h("div", {}, group("have", "Have (weight ≥ 0.80)"), group("related", "Related (0.30–0.80): counts toward the score, never claimed in writing"),
    group("gap", "Gaps (< 0.30)"));
}

// ================================================================== Data collection
PAGES.discovery = async (runId) => {
  const [b, ats] = await Promise.all([api("/api/bronze"), api("/api/ats")]);
  const detail = h("div", {});
  const ST = { ok: ["good", "✓"], complete: ["good", "✓"], empty: ["", "0"], partial: ["warn", "½"], error: ["bad", "✗"], rate_limited: ["bad", "429"], skipped: ["warn", "Skip"], failed: ["bad", "✗"] };
  const sites = [...new Set(b.runs.flatMap(r => Object.keys(r.coverage || {})))];
  const heat = b.runs.length ? h("div", { class: "table-wrap" }, h("table", { class: "heat" }, h("thead", {}, h("tr", {}, h("th", {}, "Batch"), h("th", {}, "Mode"), h("th", {}, "Status"),
    sites.map(x => h("th", {}, x)), h("th", {}, "Raw / usable / quarantined / duplicate"))),
    h("tbody", {}, b.runs.map(r => h("tr", { class: "click", onclick: () => location.hash = `#/discovery/${r.run_id}` }, h("td", { class: "mono small" }, r.run_id), h("td", {}, MODE_LABEL[r.mode] || r.mode), h("td", {}, stateBadge(r.status, (ST[r.status] || [""])[0])),
      sites.map(x => { const c = (r.coverage || {})[x]; return h("td", { class: "cell" }, c ? h("div", {}, `${c.clean}/${c.raw}`, h("div", { class: "chips", style: { justifyContent: "center" } }, (c.search_statuses || []).map(ss => badge((ST[ss] || ["", ss])[1], (ST[ss] || [""])[0])))) : "—"); }),
      h("td", { class: "small" }, `${r.raw_count} / ${r.clean_count} / ${r.rejected_count} / ${r.duplicate_count}`)))))) : empty("No collection batches yet.");
  if (runId) {
    const d = await api(`/api/bronze/${encodeURIComponent(runId)}`);
    add(detail, card(`Batch ${runId}`, h("a", { href: "#/discovery" }, "Off"),
      h("div", { class: "grid g2" }, h("div", {}, h("h3", {}, "Per search"), h("table", {}, h("thead", {}, h("tr", {}, ["Source", "Search", "Status", "Rows", "Errors / warnings"].map(x => h("th", {}, x)))),
        h("tbody", {}, d.searches.map(x => h("tr", {}, h("td", {}, x.source), h("td", { class: "small mono" }, JSON.stringify(x.search)), h("td", {}, stateBadge(x.status, (ST[x.status] || [""])[0])), h("td", {}, x.returned_rows),
          h("td", { class: "small" }, [x.errors, x.warnings].filter(Boolean).map(v => JSON.stringify(v)).join(" ")))))) ),
        h("div", {}, h("h3", {}, "SHA-256 file checks"), kv(d.manifest.files || {}))),
      h("h3", {}, `Usable jobs ${d.jobs.length}`), h("div", { class: "table-wrap", style: { maxHeight: "360px" } }, h("table", {}, h("thead", {}, h("tr", {}, ["Source", "Company", "Job", "Location", "JD length", "Quality flags"].map(x => h("th", {}, x)))),
        h("tbody", {}, d.jobs.map(j => h("tr", {}, h("td", {}, j.source), h("td", RAW, j.company), h("td", RAW, j.listing_url ? ext(j.listing_url, j.title) : j.title), h("td", { class: "small no-i18n" }, j.location), h("td", {}, j.description_chars),
          h("td", { class: "small" }, (j.quality_flags || []).map(f => badge(f, "warn")))))))),
      d.rejected.length ? [h("h3", {}, `Quarantined ${d.rejected.length}`), h("pre", { class: "console" }, d.rejected.map(r => jsonText({ reasons: r.reasons || r.reject_reasons, title: r.title, company: r.company })).join("\n"))] : null));
  }
  const testOut = h("div", {});
  const atsSel = h("select", {}, ats.supported.map(x => h("option", { value: x }, x)));
  const boardIn = h("input", { placeholder: "Board name (e.g. stripe) or careers page URL" });
  const allChk = h("input", { type: "checkbox" });
  const atsCard = card("Company career pages (ATS direct)", badge(ats.enabled ? "Enabled" : "Disabled", ats.enabled ? "good" : ""),
    ats.boards.length ? h("div", { class: "table-wrap", style: { maxHeight: "260px" } }, h("table", {}, h("thead", {}, h("tr", {}, ["ATS", "board / URL", "Company", "Source"].map(x => h("th", {}, x)))),
      h("tbody", {}, ats.boards.map(x => h("tr", {}, h("td", {}, badge(x.ats, "info")), h("td", { class: "mono small" }, x.board), h("td", RAW, x.company || "—"), h("td", {}, x.source === "directory" ? badge("Directory", "info") : "Config")))))) : h("div", { class: "muted" }, "No companies yet. Add some under Search & filters."),
    ats.problems.map(p => h("div", { class: "hint-row warn" }, h("span", {}, p.error), h("span", { class: "mono small no-i18n" }, ` ${p.entry}`))),
    h("div", { class: "small muted", style: { margin: "8px 0" } }, `Title keywords: ${ats.title_keywords.join(", ") || "—"} · Locations: ${ats.locations_any.join(", ") || "any"}`),
    h("h3", {}, "Test-fetch one company (read-only, no database writes)"), h("div", { class: "form-grid" }, h("label", { class: "field" }, "ATS", atsSel), h("label", { class: "field", style: { gridColumn: "span 2" } }, "Board", boardIn)),
    h("div", { class: "btns", style: { marginTop: "8px" } }, h("label", { class: "inline" }, allChk, "Don't filter by keyword"), h("button", { class: "primary", onclick: () => {
      if (!boardIn.value.trim()) return toast("Enter a board name or URL", "bad");
      startTask(api("/api/ats/test", { body: { ats: atsSel.value, board: boardIn.value.trim(), all: allChk.checked, n: 10 } }), testOut, { title: "Test fetch", onDone: t => {
        if (t.status !== "done") return;
        testOut.append(h("div", { class: "table-wrap", style: { marginTop: "8px" } }, h("table", {}, h("thead", {}, h("tr", {}, ["Company", "Job", "Location", "JD length"].map(x => h("th", {}, x)))),
          h("tbody", {}, t.result.map(r => h("tr", {}, h("td", RAW, r.company), h("td", RAW, r.job_url ? ext(r.job_url, r.title) : r.title), h("td", { class: "small no-i18n" }, r.location), h("td", {}, r.jd_chars)))))));
        if (!t.result.length) testOut.append(h("div", { class: "muted" }, "No matching jobs."));
      } });
    } }, "Test fetch")), testOut);
  return h("div", {}, pageHead("Data collection", "A Bronze batch is the immutable raw record of each fetch: every job traces back to the search and raw row it came from. Below are each batch's results per source and the company career pages."),
    card("Collection batches (usable / raw)", h("span", { class: "legend" }, h("span", {}, "✓ OK"), h("span", {}, "0 empty"), h("span", {}, "429 rate-limited"), h("span", {}, "Skip · cooldown")), heat),
    detail.childNodes.length ? h("div", { style: { marginTop: "16px" } }, detail) : null,
    h("div", { style: { marginTop: "16px" } }, atsCard));
};

// ================================================================== Reports & experiments
PAGES.reports = async () => {
  const d = await api("/api/reports");
  const out = h("div", {});
  const tabs = h("div", { class: "tabs" }), pane = h("div", {});
  const ex = d.examples, exp = d.experiments, cal = d.calibration, m = d.metrics || {};
  const fileBtn = (path, label) => h("button", { class: "ghost", onclick: async () => { const f = await act(() => api(`/api/file?path=${encodeURIComponent(path)}`)); pane.innerHTML = ""; pane.append(card(f.path, h("button", { onclick: () => show(cur) }, "Back"), md(f.text))); } }, label || path);
  let cur = 0;
  const T = [
    ["Example runs", () => !ex ? empty("No example report yet. Run python scripts/run_examples.py") : h("div", {},
      h("div", { class: "grid g4" }, card(null, null, h("div", { class: "stat" }, ex.jobs.length), h("div", { class: "stat-label" }, "Jobs")),
        card(null, null, h("div", { class: "stat" }, ex.summary.tailored), h("div", { class: "stat-label" }, "Materials generated")),
        card(null, null, h("div", { class: "stat" }, `${ex.seconds}s`), h("div", { class: "stat-label" }, `profile ${ex.profile}`)),
        card(null, null, h("div", { class: "stat" }, Object.values(ex.summary.llm_usage || {}).reduce((a, b) => a + b, 0)), h("div", { class: "stat-label" }, "Model calls"))),
      h("div", { class: "grid g2", style: { marginTop: "14px" } },
        card("Score breakdown per job", null, h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["Score", "Company / title", "Skills", "Semantic", "LLM", "Status"].map(x => h("th", {}, x)))),
          h("tbody", {}, ex.jobs.map(j => h("tr", {}, h("td", {}, scoreBox(j.score)), h("td", {}, h("b", {}, j.company), h("div", { class: "small" }, j.title), j.filter_reasons ? h("div", { class: "small faint" }, j.filter_reasons.join("; ")) : null),
            h("td", {}, fmt.n(j.components?.skills, 2)), h("td", {}, fmt.n(j.components?.semantic, 2)), h("td", {}, fmt.n(j.components?.llm, 2)), h("td", {}, statusBadge(j.status)))))))),
        card("Model calls (by task)", null, barChart(Object.entries(ex.summary.llm_tasks || {}).map(([k, v]) => ({ label: k, value: v }))))),
      h("div", { class: "btns", style: { marginTop: "10px" } }, fileBtn("reports/examples/REPORT.md", "Open full REPORT.md"))) ],
    ["Model × min_retention", () => !exp ? empty("No experiment results yet.") : (() => {
      const runs = exp.runs.filter(r => !r.skipped);
      const label = r => r.min_retention == null ? r.profile : `${r.profile} · ${r.min_retention}`;
      const skipped = Object.entries(exp.profiles).filter(([, v]) => v.skipped).map(([k]) => k);
      return h("div", {}, skipped.length ? h("div", { class: "hint-row warn" }, `Skipped (unavailable): ${skipped.join(", ")}`) : null,
        runs.every(r => ["baseline", "offline"].includes(r.profile)) ? h("div", { class: "hint-row warn" }, "No model took part: these numbers are only the baseline, your own text unchanged. Tick local below and run it to compare.") : null,
        h("div", { class: "grid g2", style: { marginTop: "10px" } },
          card("Check pass rate", null, barChart(runs.map((r, i) => ({ label: label(r), value: r.pass_rate, color: PALETTE[["baseline", "local", "hybrid", "cloud"].indexOf(r.profile) % PALETTE.length] })), { max: 1, fmtv: fmt.pct })),
          card("Avg retention (higher = closer to your words)", null, barChart(runs.map(r => ({ label: label(r), value: r.mean_retention, color: PALETTE[["baseline", "local", "hybrid", "cloud"].indexOf(r.profile) % PALETTE.length] })), { max: 1, fmtv: v => fmt.n(v, 2) })),
          card("Style similarity", null, barChart(runs.map(r => ({ label: label(r), value: r.mean_style_similarity, color: PALETTE[3] })), { max: 1, fmtv: v => fmt.n(v, 2) })),
          card("Score comparison (each profile on the same jobs)", null, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Job"), Object.keys(exp.profiles).filter(p => !exp.profiles[p].skipped).map(p => h("th", {}, p)))),
            h("tbody", {}, (Object.values(exp.profiles).find(v => v.scoring)?.scoring.jobs || []).map(j => h("tr", {}, h("td", { class: "small" }, `${j.company} · ${j.title}`),
              Object.entries(exp.profiles).filter(([, v]) => !v.skipped).map(([, v]) => { const x = (v.scoring?.jobs || []).find(y => y.id === j.id); return h("td", {}, x ? scoreBox(x.score) : "—"); }))))))),
        card("Per run", null, h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["profile", "min_retention", "Answers", "Written by a model", "Pass rate", "Unsourced claims", "Needs review", "Retention", "Style", "Avg attempts", "Avg words", "Time"].map(x => h("th", {}, x)))),
          h("tbody", {}, runs.map(r => h("tr", {}, h("td", {}, r.profile), h("td", {}, r.min_retention ?? "any"), h("td", {}, r.answers), h("td", {}, r.written_by_model ?? "—"), h("td", {}, fmt.pct(r.pass_rate)), h("td", {}, r.unsourced_rate == null ? "—" : fmt.pct(r.unsourced_rate)), h("td", {}, fmt.pct(r.needs_review_rate)),
            h("td", {}, fmt.n(r.mean_retention, 3)), h("td", {}, fmt.n(r.mean_style_similarity, 3)), h("td", {}, fmt.n(r.mean_attempts, 2)), h("td", {}, fmt.n(r.mean_words, 0)), h("td", {}, `${r.seconds}s`))))))),
        h("div", { class: "btns", style: { marginTop: "10px" } }, fileBtn("reports/experiments/REPORT.md", "Open full REPORT.md"), d.experiment_runs.map(r => fileBtn(`${r.dir}/report.md`, `Run ${r.name}`))));
    })()],
    ["Score calibration", () => h("div", {}, cal ? h("div", { class: "grid g2" },
      card(`Interview rate by score (n = ${cal.n})`, null, barChart(cal.buckets.map(b => ({ label: `Score ${b.score} (${b.n})`, value: b.rate || 0, lo: b.ci95[0], hi: b.ci95[1] })), { max: 1, fmtv: fmt.pct }),
        h("div", { class: "small muted" }, "Bars = Wilson 95% interval; with few samples it is wide, so don't tune on it.")),
      card("Discrimination & suggestions", null, hbars(cal.auc, { fmtv: v => v == null ? "— (not enough samples)" : fmt.n(v, 2) }), h("div", { class: "small muted" }, "AUC 0.5 = random, 1.0 = perfect separation"),
        h("div", { style: { marginTop: "10px" } }, cal.suggestion.enough_data ? h("div", {}, kv({ "Suggested weights": cal.suggestion.weights || "—", "Suggested cutoff": cal.suggestion.min_score_to_tailor ?? "—" }),
            h("button", { style: { marginTop: "10px" }, disabled: state.ws?.readonly, onclick: async () => {
              const lines = [...Object.entries(cal.suggestion.weights || {}).map(([k, v]) => `matching.weights.${k}: ${cal.current.weights[k]} → ${v}`),
                ...(cal.suggestion.min_score_to_tailor ? [`routing.focus_min_score: ${cal.current.min_score_to_tailor} → ${cal.suggestion.min_score_to_tailor}`] : []),
                ...(cal.suggestion.min_score_to_tailor < cal.current.quick_min_score ? [`routing.quick_min_score: ${cal.current.quick_min_score} → ${cal.suggestion.min_score_to_tailor}`] : [])];
              if (!confirm("Write these values into your settings file? A backup is kept.\n" + lines.join("\n"))) return;
              await act(() => api("/api/calibrate/apply", { body: { suggestion: cal.suggestion } }), "Settings updated; they apply from the next run");
            } }, "Use these values"))
          : h("div", { class: "hint-row warn" }, `Not enough data: ${Object.entries(cal.suggestion.need || {}).filter(([, v]) => v).map(([k, v]) => `${k} needs ${v} more`).join(", ")}`))))
      : empty("No calibration results yet."), h("div", { class: "btns", style: { marginTop: "12px" } }, h("button", { class: "primary", onclick: () => startTask(api("/api/calibrate", { body: { ghost_days: 30 } }), out, { title: "Score calibration", onDone: () => setTimeout(route, 600) }) }, "Recalibrate"),
        h("span", { class: "small muted" }, "Setting a job to “Interview / Rejected” on its page builds calibration data. An interview counts even when a rejection follows; no reply 30 days after applying counts as a rejection.")))],
    ["Material quality", () => m.note ? empty(m.note) : h("div", { class: "grid g2" },
      card("Overall metrics", null, kv(Object.fromEntries(Object.entries(m).filter(([, v]) => typeof v !== "object").map(([k, v]) => [k, typeof v === "number" ? fmt.n(v, 3) : v])))),
      card("Other", null, h("pre", { class: "console" }, jsonText(Object.fromEntries(Object.entries(m).filter(([, v]) => typeof v === "object"))))))],
  ];
  const show = i => { cur = i; [...tabs.children].forEach((b, k) => b.classList.toggle("on", k === i)); pane.innerHTML = ""; pane.append(T[i][1]()); };
  T.forEach(([label], i) => tabs.append(h("button", { onclick: () => show(i) }, label)));
  show(0);
  const prof = { baseline: true, local: false }, ret = { "0.6": true, "0.7": true, "0.8": true };
  const runExp = card("Run comparison experiment", null, h("div", { class: "btns" }, h("span", { class: "muted small" }, "profile"), ["baseline", "local", "hybrid", "cloud"].map(p => h("label", { class: "inline" }, h("input", { type: "checkbox", checked: prof[p], onchange: e => prof[p] = e.target.checked }), p)),
    h("span", { class: "muted small", style: { marginLeft: "12px" } }, "min_retention"), Object.keys(ret).map(r => h("label", { class: "inline" }, h("input", { type: "checkbox", checked: ret[r], onchange: e => ret[r] = e.target.checked }), r)),
    h("button", { class: "primary", onclick: () => startTask(api("/api/experiment", { body: { profiles: Object.keys(prof).filter(k => prof[k]), retention: Object.keys(ret).filter(k => ret[k]).map(Number) } }), out, { title: "Comparison experiment", onDone: () => toast("Experiment done; results are in output/experiments/", "good") }) }, "Run")),
    h("div", { class: "small muted", style: { marginTop: "6px" } }, "Uses the sample jobs in samples/jobs.json; local takes about 1–2 min per grid cell."), out);
  return h("div", {}, pageHead("Reports & experiments", "This is the same data as the Markdown + JSON in reports/ for Codex / Claude Code."), h("div", { class: "card" }, tabs, pane), h("div", { style: { marginTop: "16px" } }, runExp));
};

// ================================================================== System & settings
// System → Local model: what this computer can run, a size to download, models already here, and a short guide.
// Every probe, download and install starts from a button here; nothing runs in the background.
async function localModelPane() {
  const d = await api("/api/local-model"), m = d.machine, ro = d.readonly;
  const out = h("div", {}), found = h("div", {}, h("div", { class: "muted" }, "Click “Detect” to list models in Ollama and in other local model programs."));
  const gb = v => v == null ? "—" : `${fmt.n(v, 1)} GB`;
  let pick = (d.options.find(o => o.recommended) || d.options[0]).model;
  const cur = d.current.backend === "none" ? "None" : `${d.current.model} (${d.current.backend === "ollama" ? "Ollama" : d.current.host})`;
  const useModel = async (body) => { await act(() => api("/api/local-model/use", { body }), r => `Saved: the local model is now ${body.model}` + (d.recommended.includes(body.model) ? "" : ". Quality is not guaranteed with this model") + (r.backup ? ` (settings backed up at ${r.backup})` : "")); route(); };
  const rows = d.options.map(o => h("tr", {},
    h("td", {}, h("input", { type: "radio", name: "lm-size", checked: o.model === pick, disabled: ro, onchange: () => pick = o.model })),
    h("td", {}, h("b", {}, o.label), " ", o.recommended ? badge(o.guaranteed ? "Recommended for this computer" : "Largest that fits this computer", o.guaranteed ? "good" : "warn") : !o.fits ? badge("Too big for this memory", "warn") : null),
    h("td", { class: "mono small" }, o.model), h("td", {}, `${fmt.n(o.download_gb, 1)} GB`), h("td", {}, o.min_ram_gb ? `${o.min_ram_gb} GB+` : "Any"),
    h("td", { class: "small" }, o.quality)));
  const ol = d.ollama;
  const ollamaCard = card("Ollama program", badge(ol.running ? "Running" : d.binary ? "Installed, not running" : "Not installed", ol.running ? "good" : "bad"),
    kv({ "Address": ol.host, "Program": d.binary || "—", "Downloaded models": (ol.models || []).join(", ") || "—", ...embeddingServer(ol) }),
    h("div", { class: "btns", style: { marginTop: "10px" } },
      !d.binary && d.can_install ? h("button", { class: "primary", disabled: ro, onclick: () => {
        if (!confirm("Download Ollama (about 1–2 GB) from its official GitHub releases into this app's .runtime folder? The file is checked against the release's SHA-256 list. Nothing else is installed.")) return;
        startTask(api("/api/local-model/install-ollama", { body: {} }), out, { title: "Install Ollama", onDone: t => { if (t.status === "done") { toast("Ollama installed", "good"); setTimeout(route, 1500); } } });
      } }, "Install Ollama") : null,
      d.binary && !ol.running && ol.can_start ? h("button", { onclick: async () => { await act(() => api("/api/ollama/start", { body: {} }), r => r.running ? "Ollama started" : "Startup timed out; see output/logs/ollama_ui.log"); route(); } }, "Start Ollama") : null,
      !d.binary && !d.can_install ? h("span", { class: "muted small" }, "Install Ollama from ollama.com/download, start it, then click “Detect”") : null));
  const detect = async () => {
    const r = await act(() => api("/api/local-model/detect", { body: {} }));
    found.innerHTML = "";
    const useBtn = (body, ask) => h("button", { class: "ghost", disabled: ro, onclick: () => useModel(ask ? { ...body, read_style: confirm("May this program also read your writing samples and style profile? OK: yes. Cancel: use it without them. AccurateJob can't check whether a program other than Ollama keeps them on this computer.") } : body) }, "Use this");
    const STATE = { ready: ["Ready", "good"], down: ["Doesn't answer", "bad"], elsewhere: ["Not on this computer", "bad"], unidentified: ["Couldn't be checked", "warn"] };
    const chat = r.ollama.models.filter(x => x.chat);
    const [word, tone] = STATE[r.current?.state] || [];
    add(found, [
      word ? h("p", {}, "Local model now", ": ", raw(cur), " ", badge(word, tone), r.current.why ? h("span", { class: "muted small" }, " ", r.current.why) : null) : null,
      h("h3", {}, "In Ollama"), r.ollama.running ? (chat.length ? h("table", {}, h("tbody", {}, chat.map(x => h("tr", {},
        h("td", { class: "mono small" }, x.name), h("td", { class: "small" }, [x.params, x.quant, x.size_gb ? `${x.size_gb} GB` : ""].filter(Boolean).join(" · ")),
        h("td", {}, useBtn({ backend: "ollama", model: x.name, host: r.ollama.host })))))) : h("div", { class: "muted" }, "Running, but no chat model is downloaded yet"))
        : h("div", { class: "muted" }, "Not running at " + r.ollama.host),
      h("h3", {}, "Other model programs on this computer"),
      r.servers.length ? r.servers.map(sv => h("div", {}, h("b", {}, sv.name), h("span", { class: "muted small" }, ` ${sv.host}`),
        h("table", {}, h("tbody", {}, sv.models.filter(x => x.chat).map(x => h("tr", {}, h("td", { class: "mono small" }, x.name),
          h("td", {}, useBtn({ backend: "openai_local", model: x.name, host: sv.host }, true)))))))) : h("div", { class: "muted" }, "None found (LM Studio, llama.cpp, Jan and vLLM are checked on their usual ports)")]);
  };
  return h("div", {},
    h("div", { class: "callout", style: { marginBottom: "14px" } }, "A local model keeps your materials on this computer and costs nothing per use. Without one, runs fall back to rule scores and your own text."),
    h("div", { class: "hint-row warn", style: { marginBottom: "14px" } }, d.other_notice),
    h("div", { class: "grid g2" },
      card("This computer", null, kv({ "Memory": gb(m.ram_gb), "Free now": gb(m.free_ram_gb), "Free disk": gb(m.free_disk_gb), "Chip": m.apple_silicon ? "Apple silicon (uses its GPU)" : `${m.system} ${m.arch}`, "CPU cores": m.cpus ?? "—", "Local model now": raw(cur) })),
      ollamaCard),
    card("Choose a model size", null, d.tight ? h("div", { class: "hint-row warn", style: { marginBottom: "10px" } }, d.tight) : null, h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["", "Size", "Ollama tag", "Download", "Memory", "Quality"].map(x => h("th", {}, x)))), h("tbody", {}, rows))),
      h("div", { class: "btns", style: { marginTop: "10px" } },
        h("button", { class: "primary", disabled: ro, onclick: () => startTask(api("/api/local-model/pull", { body: { model: pick } }), out, { title: "Download model", onDone: t => { if (t.status === "done") { toast(`Ready: ${t.result.model}`, "good"); setTimeout(route, 1500); } } }) }, "Download and use"),
        h("span", { class: "hint" }, `Also downloads the embedding model ${d.embed_model.model} (${fmt.n(d.embed_model.download_gb, 1)} GB). Smaller sizes run on more computers but check requirements less reliably.`)), out),
    card("Models already on this computer", h("button", { onclick: detect }, "Detect"), found),
    card("Guide: other models", null, h("ol", { class: "small" },
      h("li", {}, "Any Ollama model: run ", h("code", {}, "ollama pull NAME"), " (names on ollama.com/library), click “Detect”, then “Use this”. Models of 7–9B with instruction tuning work best."),
      h("li", {}, "LM Studio: load a model, start the local server (Developer → Start server, port 1234), then “Detect”."),
      h("li", {}, "llama.cpp: run ", h("code", {}, "llama-server -m MODEL.gguf --port 8080"), ", then “Detect”."),
      h("li", {}, "Only programs on this computer (localhost) are used. Embeddings still come from Ollama's nomic-embed-text when it is there, otherwise TF-IDF."),
      h("li", {}, "In a terminal: ", h("code", {}, "accuratejob setup-model"), " shows the same information and can download, install and switch."))));
}
// System → Cloud writing: your own API key, what it costs, what is sent. The key itself is only ever read from .env.
async function cloudModelPane() {
  const d = await api("/api/cloud-model"), ro = d.readonly;
  const KEY_PAGE = { anthropic: "https://platform.claude.com", openai: "https://platform.openai.com/api-keys" };
  let pick = d.current.backend in KEY_PAGE ? d.current.backend : "anthropic";
  const same = b => d.current.backend === b;
  const model = h("input", { type: "text", disabled: ro }), strong = h("input", { type: "text", disabled: ro });
  const fill = () => { const s = d.services.find(x => x.backend === pick);
    model.value = same(pick) && d.current.model || s.model; strong.value = same(pick) && d.current.escalate_model || s.escalate_model; };
  fill();
  const save = async () => { await act(() => api("/api/cloud-model/use", { body: { backend: pick, model: model.value.trim(), escalate_model: strong.value.trim() } }),
    r => (r.writes_in_cloud ? "Saved" : "Saved, but not in use: the current model profile writes nothing in the cloud") + (r.backup ? ` (settings backed up at ${r.backup})` : "")); route(); };
  return h("div", {},
    h("div", { class: "callout", style: { marginBottom: "14px" } }, "Cloud writing is optional. It uses your own API key, and the provider bills you for each use. AccurateJob has no account or server of its own."),
    d.style_private ? h("div", { class: "hint-row info", style: { marginBottom: "14px" } }, "You have a style profile, which never leaves this computer, so your local model writes everything and no cloud model is used.") : null,
    !d.writes_in_cloud ? h("div", { class: "hint-row info", style: { marginBottom: "14px" } }, "Nothing is written in the cloud now: the model profile in use has no cloud service. What you save here counts for the profiles auto, hybrid and cloud.") : null,
    card("Who writes", null,
      h("table", {}, h("tbody", {}, d.services.map(s => h("tr", {},
        h("td", {}, h("input", { type: "radio", name: "cloud-svc", checked: s.backend === pick, disabled: ro, onchange: () => { pick = s.backend; fill(); } })),
        h("td", {}, h("b", {}, raw(s.label))), h("td", { class: "mono small" }, raw(s.key)),
        h("td", {}, s.missing === "key" ? badge("No key", "warn") : s.missing === "package" ? badge("Key set, package missing", "warn") : badge("Key set", "good")),
        h("td", {}, h("a", { href: KEY_PAGE[s.backend], target: "_blank", rel: "noreferrer" }, "Get a key")))))),
      h("label", { class: "field" }, "Model for the first draft", model),
      h("label", { class: "field" }, "Stronger model, used when checks fail", strong),
      h("div", { class: "btns", style: { marginTop: "10px" } }, h("button", { class: "primary", disabled: ro, onclick: save }, "Save"))),
    card("Set your key", null, h("ol", { class: "small" },
      h("li", {}, "Create an API key on the provider's page and add billing there. A Claude, ChatGPT or Codex subscription is not an API key: the API is billed separately."),
      h("li", {}, "Put it in this file, one line per key, for example OPENAI_API_KEY=…:", " ", h("code", {}, raw(d.env_file))),
      h("li", {}, "Restart AccurateJob. The key is never shown here, saved in the settings or written to logs."))),
    card("What is sent", null, h("ul", { class: "small" },
      h("li", {}, "Sent to the provider you chose: the job posting, the one answer, or the resume bullets and education, that a draft is based on, and the stories you linked to that answer."),
      h("li", {}, "Never sent: your other answers, your profile, your style profile and writing samples. Scoring, fact checks and resume reading always use your local model. When a cloud call fails, that draft stays on this computer."),
      h("li", {}, "Keep your local model running: it checks what the cloud model wrote. Without it, most cloud drafts are replaced by your own text."),
      h("li", {}, "Nothing is sent under the local profile, or when no key is set."))));
}
PAGES.system = async (sub) => {
  const tabs = h("div", { class: "tabs" }), pane = h("div", {});
  const T = [
    ["Status", "status", async () => {
      const [s, u] = await Promise.all([api("/api/system"), api("/api/updates")]), o = s.ollama;
      const out = h("div", {});
      return h("div", {}, h("div", { class: "grid g2" },
        card("Local model (Ollama)", badge(o.running ? "Running" : "Not running", o.running ? "good" : "bad"),
          kv({ "Address": o.host, "Installed models": o.models.join(", ") || "—", "Missing": o.missing.join(", ") || "None", ...embeddingServer(o), ...(o.error ? { "Error": o.error } : {}) }),
          h("div", { class: "btns", style: { marginTop: "10px" } }, !o.running && o.can_start ? h("button", { class: "primary", onclick: async () => { await act(() => api("/api/ollama/start", { body: {} }), r => r.running ? "Ollama started" : "Startup timed out; see output/logs/ollama_ui.log"); refreshOllama(); route(); } }, "Start Ollama") : null,
            o.started_by_ui ? h("button", { onclick: async () => { await act(() => api("/api/ollama/stop", { body: {} }), "Stopped"); refreshOllama(); route(); } }, "Stop") : null,
            h("button", { onclick: async () => { const r = await act(() => api("/api/models/check")); out.innerHTML = ""; out.append(h("pre", { class: "console" }, jsonText(r))); } }, "Check profile availability")), out),
        card("Environment", null, kv({ Python: s.python, "Platform": s.platform, "Project folder": s.root, ...Object.fromEntries(Object.entries(s.cloud_keys).map(([k, v]) => [k, v ? "Set" : "Not set"])),
          "Dependencies": h("div", { class: "chips" }, Object.entries(s.packages).map(([k, v]) => badge(k, v ? "good" : "bad"))) })),
        card("Model profile", s.active_profile ? badge(`Current: ${s.active_profile}`, "info") : badge("Current: from llm config", ""), h("table", {}, h("thead", {}, h("tr", {}, ["profile", "Chat model", "Writing tier", "Embeddings", "Notes"].map(x => h("th", {}, x)))),
          h("tbody", {}, Object.entries(s.profiles).map(([k, v]) => h("tr", {}, h("td", {}, h("b", {}, k)), h("td", { class: "mono small" }, v.chat), h("td", {}, v.writing || "—"), h("td", {}, v.embeddings || "—"), h("td", { class: "small" }, v.description)))))),
        card("Nightly schedule", badge(s.schedule.installed ? "Enabled" : "Disabled", s.schedule.installed ? "warn" : ""),
          h("p", { class: "small" }, "The schedule runs the pipeline daily at 02:17. The UI doesn't toggle it (it's a system setting); when needed, run in a terminal:"),
          h("pre", { class: "console" }, s.schedule.installed ? s.schedule.remove : s.schedule.install || "python scripts/schedule.py install"), nightResult(s.schedule.last)), updateCard(u), cleanCard()));
    }],
    ["Local model", "local", localModelPane],
    ["Cloud writing", "cloud", cloudModelPane],
    ["Config files", "config", async () => {
      const c = await api("/api/config");
      const ta = h("textarea", { class: "code", disabled: c.readonly, oninput: () => state.dirty = true }); ta.value = c.text;
      return card(c.path, c.readonly ? badge("Read-only", "warn") : h("button", { class: "primary", onclick: async () => { await act(() => api("/api/config", { body: { text: ta.value } }), r => `Saved; backup at ${r.backup}`); state.dirty = false; } }, "Validate and save"),
        h("div", { class: "small muted", style: { marginBottom: "8px" } }, "Before saving, the loader fully validates it (YAML syntax, required fields, model profiles); nothing is written on failure."), ta);
    }],
    ["Tasks", "tasks", async () => {
      const [t, l] = await Promise.all([api("/api/tasks"), api("/api/logs")]);
      const out = h("div", {});
      return h("div", {}, card("Tasks since the UI started", null, t.tasks.length ? h("table", {}, h("thead", {}, h("tr", {}, ["Status", "Tasks", "Start", "Time", ""].map(x => h("th", {}, x)))),
        h("tbody", {}, t.tasks.map(x => h("tr", {}, h("td", {}, stateBadge(x.stopping ? "stopping" : x.status)), h("td", {}, x.title, x.error ? h("div", { class: "small", style: { color: "var(--bad)" } }, x.error) : null),
          h("td", { class: "small muted" }, fmt.time(x.started)), h("td", {}, `${x.seconds}s`), h("td", {}, h("div", { class: "btns" }, h("button", { class: "ghost", onclick: () => { out.innerHTML = ""; out.append(taskConsole(x.id, { title: x.title })); } }, "Log"),
            (x.status === "running" || x.status === "queued") ? h("button", { class: "ghost danger", disabled: x.stopping, onclick: async (e) => {
              e.target.disabled = true; e.target.textContent = "Stopping…";
              await act(() => api(`/api/tasks/${x.id}/cancel`, { body: {} }));
              out.innerHTML = ""; out.append(taskConsole(x.id, { title: x.title }));
            } }, x.stopping ? "Stopping…" : "Stop") : null)))))) : h("div", { class: "muted" }, "None"), out),
        h("div", { class: "grid g2", style: { marginTop: "16px" } }, card("Task history (summaries kept across restarts)", null, h("div", { class: "table-wrap", style: { maxHeight: "360px" } }, h("table", {}, h("tbody", {}, l.history.map(x => h("tr", {}, h("td", {}, stateBadge(x.status, x.status === "done" ? "good" : "bad")), h("td", {}, x.title), h("td", { class: "small muted" }, fmt.time(x.started)), h("td", {}, `${x.seconds}s`))))))),
          card("Log files", null, l.files.length ? l.files.map(f => h("div", {}, h("button", { class: "ghost", onclick: async () => { const r = await act(() => api(`/api/file?path=${encodeURIComponent(f.path)}`)); out.innerHTML = ""; out.append(card(r.path, null, h("pre", { class: "console", style: { maxHeight: "500px" } }, r.text.slice(-60000)))); } }, f.path), h("span", { class: "small muted" }, ` ${(f.size / 1024).toFixed(1)} KB`))) : h("div", { class: "muted" }, "None"))));
    }],
  ];
  const idx = Math.max(0, T.findIndex(x => x[1] === sub));
  T.forEach(([label, key], i) => tabs.append(h("button", { class: i === idx ? "on" : "", onclick: () => location.hash = `#/system/${key}` }, label)));
  pane.append(await T[idx][2]());
  return h("div", {}, pageHead("System & settings", "Models, dependencies, config files and background tasks."), tabs, pane);
};

// ------------------------------------------------------------------ newer versions
const ASKS_GITHUB = "Once a day AccurateJob asks GitHub (api.github.com) whether there is a newer version. GitHub sees your IP address and the version you use, nothing about you or your materials. Nothing is downloaded or installed by itself.";
function updateNote(u) {
  const box = $("#update-note"), set = body => act(() => api("/api/updates", { body }));
  box.innerHTML = "";
  const note = (text, ...buttons) => box.append(h("div", { class: "callout" }, h("div", {}, text), h("div", { class: "btns" }, buttons)));
  if (!u.on) return;
  if (!u.told) return note(ASKS_GITHUB,
    h("button", { class: "primary", onclick: async () => { await set({ on: true }); lookForUpdate(); } }, "OK, go ahead"),
    h("button", { onclick: async () => { await set({ on: false }); box.innerHTML = ""; toast("Off: AccurateJob won't look for new versions. You can turn it on under System & settings", "good"); } }, "Turn off"));
  if (u.newer) note(`Version ${u.newer.version} is available; you have ${u.current}. Install it yourself when it suits you.`,
    h("a", { class: "btn primary", href: u.newer.url, target: "_blank", rel: "noopener noreferrer" }, "Open the download page"),
    h("button", { onclick: async () => { await set({ hide: u.newer.tag }); box.innerHTML = ""; } }, "Hide this version"));
}
// Quiet when it fails: being offline is nothing to report
async function lookForUpdate() {
  try {
    const u = await api("/api/updates");
    updateNote(u);
    if (u.on && u.told) updateNote(await api("/api/updates/check", { body: {} }));
  } catch { }
}
function updateCard(u) {
  const box = h("input", { type: "checkbox", checked: u.on, disabled: u.readonly, onchange: async e => {
    const on = e.target.checked;
    try { await act(() => api("/api/updates", { body: { on } }), on ? "On: AccurateJob looks for a new version once a day" : "Off: AccurateJob won't look for new versions"); await lookForUpdate(); route(); }
    catch { e.target.checked = !on; }
  } });
  return card("New versions", u.newer ? badge(`${u.newer.version} is available`, "info") : null, kv({ "This version": u.current }),
    h("label", { class: "inline", style: { marginTop: "8px" } }, box, "Look for a new version once a day"), h("p", { class: "small" }, ASKS_GITHUB),
    u.readonly ? h("p", { class: "small muted" }, "The demo never looks for new versions.") : null);
}

// ------------------------------------------------------------------ start
refreshTopbar(); refreshOllama(); route(); lookForUpdate();
setInterval(refreshTopbar, 4000); setInterval(refreshOllama, 20000);
