/* AccurateJob 界面 · 原生 JS 单页应用（无构建、无外部依赖）
 * 外部文本（职位描述、简历、模型输出）一律用 textContent 渲染；Markdown 先转义再做有限的格式化。
 */
"use strict";

const TOKEN = document.querySelector('meta[name="accuratejob-token"]').content;
const $ = (sel, root = document) => root.querySelector(sel);
const state = { ws: null, ollama: null, tasksRunning: 0, dirty: false };

// ------------------------------------------------------------------ DOM / SVG / 网络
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
  if (r.status === 403 && /令牌/.test(data.error || "")) {
    const b = $("#banner"); b.innerHTML = ""; add(b, ["界面服务已重启，这个页面的访问令牌失效了。", h("button", { class: "ghost", onclick: () => location.reload() }, "刷新页面")]);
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
  ago: iso => { if (!iso) return "—"; const d = (Date.now() - new Date(iso).getTime()) / 1000; if (d < 90) return "刚刚"; if (d < 3600) return `${Math.round(d / 60)} 分钟前`; if (d < 86400) return `${Math.round(d / 3600)} 小时前`; return `${Math.round(d / 86400)} 天前`; },
};
function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }
function badge(text, kind = "") { return h("span", { class: `badge ${kind}` }, text); }
function scoreBox(v) { return h("span", { class: `score s${v || 0}` }, v || "—"); }
const STATUS_LABEL = { new: "新", filtered_out: "已过滤", scored: "低于分数线", deferred: "待定制", tailored: "材料就绪", applied: "已投递",
  skipped: "跳过", interview: "面试", rejected: "拒绝", offer: "offer" };
const STATUS_KIND = { filtered_out: "", scored: "", deferred: "warn", tailored: "info", applied: "info", interview: "good", offer: "good", rejected: "bad", skipped: "" };
function statusBadge(st) { return badge(STATUS_LABEL[st] || st, STATUS_KIND[st] || ""); }
function card(title, right, ...body) {
  return h("div", { class: "card" }, title || right ? h("div", { class: "card-head" }, title ? h("h2", {}, title) : h("span"), right || null) : null, ...body);
}
function pageHead(title, desc, right) {
  return h("div", { class: "page-head" }, h("div", {}, h("h1", {}, title), desc ? h("p", {}, desc) : null), right || null);
}
function empty(msg, action) { return h("div", { class: "empty" }, h("div", {}, msg), action ? h("div", { style: { marginTop: "10px" } }, action) : null); }
// 原始数据框：只翻译程序写的固定文字（过滤原因、自检问题等），其余原样
function jsonText(o) {
  const walk = v => typeof v === "string" ? tr(v) : Array.isArray(v) ? v.map(walk)
    : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [tr(k), walk(x)])) : v;
  return JSON.stringify(walk(o), null, 2);
}
function kv(obj) {
  return h("dl", { class: "kv" }, Object.entries(obj).map(([k, v]) => [h("dt", {}, k),
    h("dd", {}, v instanceof Node ? v : (typeof v === "object" && v !== null ? JSON.stringify(v) : String(v ?? "—")))]));
}

// ------------------------------------------------------------------ Markdown（安全子集）
function esc(t) { return String(t ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function inline(t) {
  let x = esc(t);
  x = x.replace(/`([^`]+)`/g, "<code>$1</code>");
  x = x.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
  x = x.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, label, url) => {
    const u = safeUrl(url.replace(/&amp;/g, "&"));
    return u === "#" ? label : `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
  });
  return x;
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
  const div = h("div", { class: "md" }); div.innerHTML = out.join("\n"); return div;   // 已全部转义
}

// ------------------------------------------------------------------ 图表（SVG）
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

// ------------------------------------------------------------------ 任务控制台
function taskConsole(taskId, { onDone, title } = {}) {
  const logEl = h("div", { class: "console" }, "");
  const stopBtn = h("button", { class: "ghost danger", onclick: async () => {
    stopBtn.disabled = true; stopBtn.textContent = "正在停止…";
    await act(() => api(`/api/tasks/${taskId}/cancel`, { body: {} }));
  } }, "停止");
  const head = h("div", { class: "btns" }, h("span", { class: "spin" }), h("b", {}, title || "任务运行中"), h("span", { class: "muted small" }, taskId), stopBtn);
  const box = h("div", { class: "card tight", style: { marginTop: "12px" } }, head, h("div", { style: { marginTop: "8px" } }, logEl));
  let since = 0, stopped = false;
  const tick = async () => {
    if (stopped || !document.body.contains(box)) return;
    try {
      const t = await api(`/api/tasks/${taskId}?since=${since}`);
      for (const line of t.logs) logEl.append(h("div", { class: /WARNING/.test(line) ? "w" : /ERROR|Traceback|Error/.test(line) ? "e" : "" }, line));
      since += t.logs.length; logEl.scrollTop = logEl.scrollHeight;
      if (t.stopping) { stopBtn.disabled = true; stopBtn.textContent = "正在停止…"; }
      if (t.status === "done" || t.status === "failed" || t.status === "cancelled") {
        stopped = true; head.innerHTML = "";
        const label = { done: ["完成", "good"], failed: ["失败", "bad"], cancelled: ["已停止", "warn"] }[t.status];
        add(head, [badge(label[0], label[1]), h("b", {}, title || t.title), h("span", { class: "muted small" }, `${t.seconds} 秒`)]);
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

// ------------------------------------------------------------------ 布局 / 路由
const NAV = [
  ["开始", [["overview", "总览"], ["pipeline", "流水线与运行"]]],
  ["你的资料", [["profile", "简历与资料"], ["answers", "答案库"], ["stories", "故事库"], ["style", "写作样本与风格"]]],
  ["申请", [["queue", "待投递队列"], ["jobs", "职位"]]],
  ["后台", [["discovery", "数据采集"], ["reports", "报告与实验"], ["system", "系统与设置"]]],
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
  if (state.dirty && location.hash !== currentHash && !confirm("有未保存的修改，确定离开？")) { history.replaceState(null, "", currentHash || "#/overview"); return; }
  state.dirty = false; currentHash = location.hash;
  const [, page = "overview", ...rest] = location.hash.replace(/^#/, "").split("/");
  const fn = PAGES[page] || PAGES.overview;
  renderNav(page === "job" ? "jobs" : page);
  const label = NAV.flatMap(([, it]) => it).find(([id]) => id === page);
  $("#crumb").textContent = label ? label[1] : page === "job" ? "职位详情" : "总览";
  const view = $("#view"); view.innerHTML = ""; view.append(h("div", { class: "muted" }, h("span", { class: "spin" }), " 加载中…"));
  try { const el = await fn(...rest.map(decodeURIComponent)); view.innerHTML = ""; view.append(el); view.focus(); }
  catch (e) { view.innerHTML = ""; view.append(card("出错了", null, h("pre", {}, e.message))); }
}
async function refreshTopbar() {
  try {
    const [ws, tasks] = await Promise.all([api("/api/workspace"), api("/api/tasks")]);
    state.ws = ws;
    const sel = $("#ws-select"); sel.innerHTML = "";
    for (const [k, v] of Object.entries(ws.workspaces)) sel.append(h("option", { value: k, selected: k === ws.name ? "selected" : null }, v));
    $("#banner").textContent = ws.readonly ? "演示工作区：资料与配置只读（虚构人物 Alex Demo）。可以运行流水线、查看所有后台数据；要编辑自己的资料请切换到“正式”。" : "";
    const running = tasks.tasks.filter(t => t.status === "running" || t.status === "queued");
    const pill = $("#task-pill");
    pill.classList.toggle("hidden", !running.length);
    pill.innerHTML = ""; add(pill, [h("i", { class: "dot run" }), `${running.length} 个任务运行中`]);
    pill.className = `pill clickable ${running.length ? "" : "hidden"}`; pill.onclick = () => location.hash = "#/system/tasks";
    $("#side-foot").textContent = `配置 ${ws.config} · 数据 ${ws.data_dir}`;
  } catch (e) { /* 服务停止时保持安静 */ }
}
async function refreshOllama() {
  try {
    const sys = await api("/api/system");
    const o = sys.ollama; state.ollama = o;
    const pill = $("#ollama-pill"); pill.innerHTML = "";
    add(pill, [h("i", { class: `dot ${o.running ? (o.missing.length ? "warn" : "ok") : "bad"}` }), o.running ? `本地模型 ${o.missing.length ? "缺模型" : "就绪"}` : "本地模型未启动"]);
    pill.className = "pill clickable"; pill.onclick = () => location.hash = "#/system";
  } catch { }
}
$("#ws-select").addEventListener("change", async e => {
  if (state.dirty && !confirm("有未保存的修改，确定切换工作区？")) {
    e.target.value = state.ws.name;
    return;
  }
  await act(() => api("/api/workspace", { body: { name: e.target.value } }), "已切换工作区");
  await refreshTopbar(); route();
});
window.addEventListener("hashchange", route);
window.addEventListener("beforeunload", e => { if (state.dirty) { e.preventDefault(); e.returnValue = ""; } });

// ================================================================== 总览
PAGES.overview = async () => {
  const d = await api("/api/overview");
  const done = d.checklist.filter(c => c.done).length;
  const checklist = card("上手进度", h("span", { class: "muted" }, `${done}/${d.checklist.length}`),
    progress(done / d.checklist.length, done === d.checklist.length),
    h("div", { class: "check-list", style: { marginTop: "10px" } }, d.checklist.map(c =>
      h("div", { class: "check-item", onclick: () => location.hash = `#/${c.page}` },
        h("span", { class: `tick ${c.done ? "on" : ""}` }, c.done ? "✓" : ""), h("div", {}, h("div", {}, c.label), h("div", { class: "small muted" }, c.detail)),
        h("span", { class: "faint" }, "›")))));
  const counts = Object.entries(d.counts).map(([k, v], i) => ({ label: STATUS_LABEL[k] || k, value: v, color: PALETTE[i % PALETTE.length] }));
  const statusCard = card("职位状态", null, counts.length ? h("div", { class: "btns", style: { alignItems: "center", gap: "18px" } }, donut(counts),
    h("div", { class: "legend", style: { flexDirection: "column", gap: "4px" } }, counts.map(c => h("span", {}, h("i", { style: { background: c.color } }), `${c.label} ${c.value}`))))
    : empty("还没有职位数据。到“流水线与运行”跑一次样例。", h("button", { class: "primary", onclick: () => location.hash = "#/pipeline" }, "去运行")));
  const lb = d.latest_bronze;
  const cooling = Object.entries(d.rate_limit.state || {}).filter(([, v]) => v.cooling);
  const stats = h("div", { class: "grid g4" },
    card(null, null, h("div", { class: "stat" }, d.queue), h("div", { class: "stat-label" }, "待投递（材料就绪 / 待定制）"), h("a", { href: "#/queue" }, "打开队列 ›")),
    card(null, null, h("div", { class: "stat" }, lb ? lb.clean_count : "—"), h("div", { class: "stat-label" }, lb ? `最新批次 ${lb.status} · ${lb.mode}` : "还没有采集批次"), h("a", { href: "#/discovery" }, "数据采集 ›")),
    card(null, null, h("div", { class: "stat" }, cooling.length ? cooling.map(([k]) => k).join(", ") : "无"), h("div", { class: "stat-label" }, "冷却中的站点（限流保护）"), h("a", { href: "#/discovery" }, "限流状态 ›")),
    card(null, null, h("div", { class: "stat" }, d.schedule.installed ? "开启" : "关闭"), h("div", { class: "stat-label" }, `夜间定时任务 ${d.schedule.time || ""}`), h("a", { href: "#/system" }, "系统 ›")));
  const tasks = card("最近任务", h("a", { href: "#/system/tasks" }, "全部 ›"), d.tasks.length ? h("table", {}, h("tbody", {}, d.tasks.map(t =>
    h("tr", {}, h("td", {}, badge(t.status, t.status === "done" ? "good" : t.status === "failed" ? "bad" : "info")), h("td", {}, t.title), h("td", { class: "muted" }, `${t.seconds}s`))))) : h("div", { class: "muted" }, "本次启动还没有运行任务"));
  return h("div", {}, pageHead(`你好${d.workspace.name === "demo" ? "（演示）" : ""}`, "夜里找职位、筛选打分、在你的原话上写好每份申请；早上只需要审核和提交。左侧按“你的资料 → 申请 → 后台”组织。"),
    stats, h("div", { class: "grid g3", style: { marginTop: "16px" } }, checklist, card("申请漏斗", null, d.funnel.some(f => f.n) ? funnelChart(d.funnel) : h("div", { class: "muted" }, "运行后显示")), statusCard),
    h("div", { style: { marginTop: "16px" } }, tasks));
};

// ================================================================== 流水线（架构图 + 运行）
PAGES.pipeline = async () => {
  const [arch, samples, bronze, intern] = await Promise.all([api("/api/architecture"), api("/api/samples"), api("/api/bronze"), api("/api/settings/internships")]);
  const groups = [...new Set(arch.stages.map(x => x.group))];
  const detail = h("div", { class: "card", style: { marginTop: "14px" } }, h("div", { class: "muted" }, "点击任意环节查看它读写什么、用哪些配置。"));
  const stageEls = {};
  const wrap = h("div", { class: "arch" });
  for (const g of groups) {
    const col = h("div", { class: "arch-col" }, h("h4", {}, g));
    for (const st of arch.stages.filter(x => x.group === g)) {
      const el = h("div", { class: "stage", "data-id": st.id, onclick: () => {
        Object.values(stageEls).forEach(e => e.classList.remove("on")); el.classList.add("on");
        detail.innerHTML = ""; add(detail, [h("div", { class: "card-head" }, h("h2", {}, `${st.group} · ${st.name}`), h("code", {}, `src/accuratejob/${st.module}`)),
          h("p", {}, st.desc), kv({ "当前情况": st.metric, ...Object.fromEntries(Object.entries(st.config || {}).map(([k, v]) => [k, typeof v === "object" ? JSON.stringify(v) : String(v)])) })]);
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

  // 运行面板
  const out = h("div", {});
  const f = { mode: "sample", sample: samples.samples[0] || "samples/jobs.json", bronze_run: bronze.runs[0]?.path || "", profile: "offline", limit: "", no_tailor: false, rescore: false, refresh_llm: false, urls: "" };
  const modeSel = h("select", { onchange: e => { f.mode = e.target.value; sync(); } },
    h("option", { value: "sample" }, "样例 / 已导入的职位（不联网）"), h("option", { value: "bronze" }, "重放已采集批次（不联网）"),
    h("option", { value: "urls" }, "按链接导入（只访问这些职位页）"), h("option", { value: "live" }, "实时抓取 LinkedIn / Indeed / ATS"));
  const urlsBox = h("textarea", { rows: 4, placeholder: "每行一个职位链接：Workday / Greenhouse / Lever / SuccessFactors / 任何带 JSON-LD 的职位页",
    oninput: e => f.urls = e.target.value });
  const urlsField = h("label", { class: "field span2" }, "职位链接", urlsBox, h("span", { class: "hint" }, "读职位页里的结构化数据，存到 output/imports/，再打分和定制；跟踪参数会自动去掉"));
  const sampleSel = h("select", { onchange: e => f.sample = e.target.value }, samples.samples.map(x => h("option", { value: x }, x)));
  const bronzeSel = h("select", { onchange: e => f.bronze_run = e.target.value }, bronze.runs.map(r => h("option", { value: r.path }, `${r.run_id} · ${r.mode} · ${r.clean_count} 条`)));
  const profSel = h("select", { onchange: e => f.profile = e.target.value }, ["offline", "local", "hybrid", "cloud"].map(p => h("option", { value: p }, p)));
  const sampleField = h("label", { class: "field" }, "样例文件", sampleSel), bronzeField = h("label", { class: "field" }, "Bronze 批次", bronzeSel);
  const sync = () => { sampleField.classList.toggle("hidden", f.mode !== "sample"); bronzeField.classList.toggle("hidden", f.mode !== "bronze");
    urlsField.classList.toggle("hidden", f.mode !== "urls"); };
  sync();
  const runBtn = h("button", { class: "primary", onclick: async () => {
    if (f.mode === "live" && !confirm("实时抓取会访问 LinkedIn / Indeed 和公司招聘页（带节流），并写入正式数据库。继续？")) return;
    await startTask(api("/api/run", { body: f }), out, { title: "流水线", onDone: () => toast("完成：到“待投递队列”查看结果", "good") });
  } }, "▶ 运行流水线");
  const runCard = card("运行", h("div", { class: "btns" }, h("button", { onclick: async () => {
    if (!confirm("只抓取：访问 LinkedIn / Indeed 和已配置的公司招聘页，写入一个新的 Bronze 批次。继续？")) return;
    await startTask(api("/api/discover", { body: {} }), out, { title: "只抓取" });
  } }, "只抓取"), runBtn),
    h("div", { class: "form-grid" }, h("label", { class: "field" }, "职位来源", modeSel), sampleField, bronzeField, urlsField,
      h("label", { class: "field" }, "模型 profile", profSel, h("span", { class: "hint" }, "offline 秒级完成；local 用本地 qwen3:8b")),
      h("label", { class: "field" }, "最多定制几个", h("input", { type: "number", min: 0, placeholder: "默认按配置", oninput: e => f.limit = e.target.value }))),
    h("div", { class: "btns", style: { marginTop: "10px" } },
      h("label", { class: "inline" }, h("input", { type: "checkbox", onchange: e => f.no_tailor = e.target.checked }), "只打分不定制"),
      h("label", { class: "inline" }, h("input", { type: "checkbox", onchange: e => f.rescore = e.target.checked }), "重新处理未完成职位"),
      h("label", { class: "inline" }, h("input", { type: "checkbox", onchange: e => f.refresh_llm = e.target.checked }), "重新提取岗位要求并重评")),
    h("div", { class: "btns", style: { marginTop: "6px" } },
      h("label", { class: "inline", title: "不勾选：标题或 JD 写明是 Internship / Co-op / 学生岗的职位直接剔除。勾选后保留，但已毕业的人仍会被“仅限在读学生”的岗位过滤。" },
        h("input", { type: "checkbox", checked: intern.enabled, disabled: intern.readonly, onchange: async e => {
          const on = e.target.checked;
          try { await act(() => api("/api/settings/internships", { body: { enabled: on } }), on ? "已开启：保留 Internship / Co-op 岗位" : "已关闭：剔除 Internship / Co-op 岗位"); }
          catch { e.target.checked = !on; }
        } }), "包含 Internship / Co-op 岗位"),
      h("span", { class: "hint" }, "改的是配置文件，下次运行生效；已在队列里的职位勾“重新处理未完成职位”或重跑才会重新过滤")),
    out);
  const m = arch.models;
  return h("div", {}, pageHead("流水线与运行", "每个方框是一个后台环节，下面的数字是当前工作区的实时数据。点击方框查看它对应的代码模块和配置。",
    h("div", { class: "chips" }, badge(`打分/核查：${m.local}`, "info"), badge(`写作：${arch.writing_model}`, "info"), badge(`向量：${m.embeddings}`, "info"))),
    card(null, null, wrap, h("div", { class: "loops" }, h("b", {}, "反馈回路"), arch.loops.map(l => h("span", { class: "loop", onclick: () => stageEls[l.from].click() }, "↺ ", l.label)))),
    arch.writing_note ? h("div", { class: "hint-row warn" }, arch.writing_note) : null,
    detail, h("div", { style: { marginTop: "16px" } }, runCard));
};

// ================================================================== 简历与资料
PAGES.profile = async () => {
  const d = await api("/api/profile");
  let P = structuredClone(d.profile || {});
  const ro = d.readonly;
  const markDirty = () => { state.dirty = !ro; saveBtn.disabled = ro; };
  const parseOut = h("div", {});
  const resultBox = h("div", {});

  // ---------- 上传
  let mode = "local";
  const fileIn = h("input", { type: "file", multiple: true, accept: ".pdf,.docx,.txt,.md,.html", class: "hidden", onchange: e => uploadAll([...e.target.files]) });
  const drop = h("div", { class: "drop", onclick: () => fileIn.click() }, h("div", { style: { fontSize: "26px" } }, "⬆"),
    h("div", {}, h("b", {}, "拖入简历或点击选择（可多选）"), " · PDF / DOCX / TXT / MD"), h("div", { class: "small" }, "文件只保存在本机 data/resume/；解析用本地模型，不上传任何地方。多个版本会合并成一份资料"));
  drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", e => { e.preventDefault(); drop.classList.remove("over"); uploadAll([...e.dataTransfer.files]); });
  function upload(file, box) {
    return new Promise(async resolve => {
      const buf = await file.arrayBuffer();
      try {
        await startTask(api(`/api/resume/parse?filename=${encodeURIComponent(file.name)}&mode=${mode}`, { raw: buf }), box,
          { title: `解析 ${file.name}`, onDone: t => { if (t.status === "done") showParse(t.result); resolve(t); } });
      } catch (e) { resolve(null); }
    });
  }
  async function uploadAll(files) {
    if (!files.length) return;
    resultBox.innerHTML = ""; parseOut.innerHTML = "";
    for (const f of files) {                 // 依次解析：本地模型一次只跑一份
      const box = h("div", {}); parseOut.append(box);
      await upload(f, box);
    }
    await refreshLibrary();
    if (files.length > 1 && !ro) toast(`已解析 ${files.length} 份。可在“简历库”里逐份查看，或点“合并全部到表单”`);
  }
  // ---------- 简历库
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
      toast(`已把 ${r.sources.length} 份简历合并进表单：经历 ${r.counts.experience} 段、项目 ${r.counts.projects} 个、bullet ${r.counts.bullets} 条。确认后点“保存资料”`);
      form.scrollIntoView({ behavior: "smooth" });
    } }, `合并全部 ${parsed.length} 份到表单（未保存）`);
    const rows = lib.resumes.map(r => {
      const p = r.parsed;
      const view = p ? h("button", { class: "ghost", onclick: async () => {
        const rec = await act(() => api(`/api/resumes/record?name=${encodeURIComponent(r.name)}`));
        if (rec) showParse(rec, [r.name]);
      } }, "查看") : null;
      return h("tr", {}, h("td", {}, r.name, h("div", { class: "small faint" }, `${fmt.n(r.size / 1024, 0)} KB · 修改于 ${r.modified.replace("T", " ")}`)),
        h("td", {}, p ? [badge(p.method === "local_model" ? "本地模型" : "规则", "info"), p.stale ? badge("文件已变，需重新解析", "warn") : null] : badge("未解析", "")),
        h("td", {}, p ? h("div", { class: "chips" }, badge(`逐字 ${p.summary.verbatim}`, "good"), p.summary.snapped ? badge(`替换 ${p.summary.snapped}`, "info") : null,
          p.summary.missing ? badge(`找不到 ${p.summary.missing}`, "bad") : null, p.warnings ? badge(`结构提示 ${p.warnings}`, "warn") : null) : "—"),
        h("td", { class: "small" }, p ? `经历 ${p.counts.experience} · 项目 ${p.counts.projects} · bullet ${p.counts.bullets} · 技能 ${p.counts.skills}` : "—"),
        h("td", {}, view));
    });
    add(library, [card("简历库", mergeBtn,
      h("div", { class: "small muted", style: { marginBottom: "8px" } }, "每个版本的解析结果都保存在 data/resume/.parsed/。合并时同一段经历、同一个项目（名字相近也算）合成一条，bullet 取并集，几乎相同的句子只留一句；生成简历时每个职位会从中挑最相关的几条，同一件事的不同写法只选一条。"),
      h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "文件"), h("th", {}, "方法"), h("th", {}, "核对"), h("th", {}, "内容"), h("th", {}, ""))),
        h("tbody", {}, rows))))]);
  }
  function showParse(r, fromLibrary) {
    resultBox.innerHTML = "";
    const st = { verbatim: ["原文逐字", "good"], snapped: ["已替换回原文", "info"], missing: ["原文找不到", "bad"] };
    const checks = h("div", { class: "table-wrap", style: { maxHeight: "420px" } }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "字段"), h("th", {}, "值"), h("th", {}, "核对"))),
      h("tbody", {}, r.checks.map(c => h("tr", {}, h("td", { class: "mono small" }, c.path), h("td", {}, c.value,
        c.model_text ? h("div", { class: "small faint" }, `模型原写：${c.model_text}`) : null, c.closest ? h("div", { class: "small faint" }, `最接近的原文：${c.closest}`) : null),
        h("td", {}, badge(st[c.status][0], st[c.status][1])))))));
    add(resultBox, [card(`解析结果 · ${r.filename}`, h("div", { class: "chips" }, badge(r.method === "local_model" ? "本地模型" : "规则解析", "info"),
      badge(`逐字 ${r.summary.verbatim}`, "good"), badge(`替换回原文 ${r.summary.snapped}`, "info"), badge(`找不到 ${r.summary.missing}`, r.summary.missing ? "bad" : ""),
      (r.warnings || []).length ? badge(`结构提示 ${r.warnings.length}`, "warn") : badge("结构检查通过", "good")),
      h("div", { class: "callout" }, "模型只负责拆结构，内容都回到简历原文里核对：改过措辞的 bullet 已换回原句；原文里找不到的字段默认不采用。“工作许可 / 搬迁 / 薪资”等规则字段保留你原来的值。"),
      (r.warnings || []).length ? h("div", { class: "callout warn", style: { marginTop: "8px" } },
        h("b", {}, "结构提示："), "逐字核对只能证明原文里有这句话，查不出它是否放对了字段。下面几处请对照原文看一眼：",
        h("ul", {}, r.warnings.map(w => h("li", {}, w)))) : null,
      h("div", { class: "split-wide", style: { marginTop: "12px" } }, h("div", {}, h("h3", {}, "逐字段核对"), checks), h("div", {}, h("h3", {}, "抽取的原文"), h("pre", { class: "resume-text" }, r.text))),
      ro ? null : h("div", { class: "btns", style: { marginTop: "12px" } }, h("button", { class: "primary", onclick: async () => {
        const merged = fromLibrary ? (await act(() => api("/api/resumes/merge", { body: { names: fromLibrary } })))?.merged : r.merged;
        if (!merged) return;
        P = merged; markDirty(); renderForm(); toast("已填入下方表单，确认后点“保存资料”"); form.scrollIntoView({ behavior: "smooth" });
      } }, "采用到表单（未保存）")))]);
    resultBox.scrollIntoView({ behavior: "smooth" });
  }

  // ---------- 表单
  const form = h("div", {});
  const get = (path) => path.split(".").reduce((o, k) => (o ?? {})[k], P);
  const set = (path, val) => { const ks = path.split("."); let o = P; ks.slice(0, -1).forEach(k => { if (typeof o[k] !== "object" || o[k] === null) o[k] = {}; o = o[k]; }); o[ks.at(-1)] = val; markDirty(); };
  const inp = (path, label, opts = {}) => h("label", { class: "field" }, label, h("input", { value: get(path) ?? "", type: opts.type || "text", placeholder: opts.ph || "", disabled: ro,
    oninput: e => set(path, opts.type === "number" ? Number(e.target.value) : e.target.value) }), opts.hint ? h("span", { class: "hint" }, opts.hint) : null);
  const sel = (path, label, options) => h("label", { class: "field" }, label, h("select", { disabled: ro, onchange: e => set(path, e.target.value === "true" ? true : e.target.value === "false" ? false : e.target.value) },
    options.map(([v, l]) => h("option", { value: String(v), selected: String(get(path)) === String(v) ? "selected" : null }, l))));
  function listEditor(key, title, fields, withBullets) {
    const arr = P[key] = Array.isArray(P[key]) ? P[key] : [];
    const box = h("div", {});
    arr.forEach((item, i) => {
      const bullets = h("textarea", { rows: Math.max(3, (item.bullets || []).length + 1), disabled: ro, placeholder: "每行一条 bullet（与简历逐字一致）",
        oninput: e => { item.bullets = e.target.value.split("\n").map(x => x.trim()).filter(Boolean); markDirty(); } });
      bullets.value = (item.bullets || []).join("\n");
      box.append(h("div", { class: "repeat" }, h("div", { class: "repeat-head" }, h("b", {}, `${title} ${i + 1}`),
        ro ? null : h("button", { class: "ghost danger", onclick: () => { arr.splice(i, 1); markDirty(); renderForm(); } }, "删除")),
        h("div", { class: "form-grid" }, fields.map(([k, l, ph, kind]) => h("label", { class: "field" + (kind === "list" ? " span2" : "") }, l,
          h("input", { value: kind === "list" ? (item[k] || []).join(", ") : item[k] ?? "", placeholder: ph || "", disabled: ro,
            oninput: e => { item[k] = kind === "list" ? e.target.value.split(",").map(x => x.trim()).filter(Boolean) : e.target.value; markDirty(); } })))),
        withBullets ? h("label", { class: "field", style: { marginTop: "8px" } }, "Bullets", bullets) : null));
    });
    if (!ro) box.append(h("button", { onclick: () => { arr.push(withBullets ? { bullets: [] } : {}); markDirty(); renderForm(); } }, `+ 添加${title}`));
    return box;
  }
  function renderForm() {
    form.innerHTML = "";
    const skills = h("textarea", { rows: 6, disabled: ro, placeholder: "每行一组：主名称, 别名1, 别名2\n例：sql, postgresql, mysql",
      oninput: e => { P.skills = e.target.value.split("\n").map(l => l.split(",").map(x => x.trim()).filter(Boolean)).filter(g => g.length); markDirty(); } });
    skills.value = (P.skills || []).map(g => (Array.isArray(g) ? g : [g]).join(", ")).join("\n");
    const roles = h("input", { value: (get("target.roles") || []).join(", "), disabled: ro, oninput: e => set("target.roles", e.target.value.split(",").map(x => x.trim()).filter(Boolean)) });
    add(form, [
      card("基本信息", null, h("div", { class: "form-grid" }, inp("basics.first_name", "名"), inp("basics.last_name", "姓"), inp("basics.email", "邮箱"), inp("basics.phone", "电话"),
        inp("basics.city", "城市"), inp("basics.province", "省 / 州"), inp("basics.country", "国家"), inp("basics.linkedin", "LinkedIn"), inp("basics.github", "GitHub"))),
      card("教育", null, listEditor("education", "教育经历", [["school", "学校"], ["degree", "学位", "BSc"], ["major", "专业"], ["graduated", "毕业", "YYYY-MM"]], false)),
      card("工作 / 实习经历", h("span", { class: "muted small" }, "bullet 会按每个职位重新排序，但永远不改字"),
        listEditor("experience", "经历", [["title", "职位"], ["company", "公司"], ["location", "地点"], ["start", "开始", "YYYY-MM"], ["end", "结束", "YYYY-MM / present"]], true)),
      card("项目", h("span", { class: "muted small" }, "技术栈和技能一样参与 JD 技能匹配"),
        listEditor("projects", "项目", [["name", "项目名"], ["tech", "技术栈（逗号分隔，与简历一致）", "例：Python, Apache Airflow, PostgreSQL", "list"]], true)),
      card("技能（用于 JD 技能匹配）", null, skills, h("div", { class: "small muted", style: { marginTop: "6px" } }, "同一技能的不同写法放一行，匹配时任意一个命中都算。项目技术栈里有、这里没有的，打分时也会算进去。")),
      card("求职目标与规则字段（由你确认，不让模型猜）", null,
        h("div", { class: "form-grid" }, h("label", { class: "field" }, "目标岗位（逗号分隔）", roles), inp("target.years_of_experience", "可对上的年限", { type: "number" }),
          sel("work_authorization.canada", "加拿大工作许可", [["FILL_IN", "未填写"], ["citizen", "公民"], ["permanent_resident", "永久居民"], ["open_work_permit", "开放工签"], ["pgwp", "毕业工签 PGWP"], ["employer_specific", "雇主指定工签"], ["none", "无"]]),
          sel("work_authorization.canada_requires_sponsorship", "加拿大需要担保", [[false, "否"], [true, "是"]]),
          sel("work_authorization.us", "美国工作许可", [["FILL_IN", "未填写"], ["citizen", "公民"], ["green_card", "绿卡"], ["none", "无"]]),
          sel("work_authorization.us_requires_sponsorship", "美国需要担保", [[true, "是"], [false, "否"]]),
          inp("work_authorization.last_verified", "工签信息核实日期", { type: "date" }),
          sel("relocation.rule", "可搬迁范围", [["all_canada", "加拿大全境"], ["provinces", "指定省份"], ["cities", "指定城市"], ["none", "不搬迁"]]),
          sel("relocation.remote_ok", "接受远程", [[true, "是"], [false, "否"]]),
          inp("relocation.last_verified", "搬迁偏好核实日期", { type: "date" }),
          inp("salary_expectation.default", "默认期望薪资", { ph: "例：65,000 CAD" }), inp("stale_after_days", "多少天后提醒更新", { type: "number" })),
        d.stale.length ? h("div", { class: "hint-row warn" }, `需要更新：${d.stale.join("；")}`) : null),
    ]);
  }
  renderForm();
  refreshLibrary();
  // ---------- GitHub 项目：公开 README → 候选句 → 勾选 → 填进表单（未保存）。README 是外部文本，只用 h()/textContent 渲染。
  const github = h("div", {});
  async function refreshGithub() {
    const g = await api("/api/github");
    github.innerHTML = "";
    const userIn = h("input", { value: g.user || "", placeholder: "GitHub 用户名或主页链接", style: { maxWidth: "260px" } });
    const taskBox = h("div", {});
    const fetchBtn = ro ? null : h("button", { onclick: () => startTask(api("/api/github/fetch", { body: { user: userIn.value } }), taskBox,
      { title: "读取 GitHub", onDone: t => { if (t.status === "done") refreshGithub(); } }) }, g.record ? "重新读取" : "读取公开仓库");
    const rec = g.record;
    const picks = [];
    const repos = (rec?.repos || []).filter(r => r.candidates.length).map(r => {
      const sel = h("select", {}, h("option", { value: "" }, "作为新项目：" + (r.title || r.name)),
        ...g.projects.map(n => h("option", { value: n, selected: n === r.suggested_project }, "并进：" + n)));
      const boxes = r.candidates.map((c, i) => {
        const cb = h("input", { type: "checkbox", disabled: ro });
        picks.push({ repo: r.name, i, cb, sel });
        return h("label", { class: "small", style: { display: "flex", gap: "8px", alignItems: "flex-start", margin: "4px 0" } }, cb,
          h("span", {}, c.text, c.section ? h("span", { class: "faint" }, ` · ${c.section}`) : null));
      });
      return h("div", { style: { margin: "12px 0", paddingTop: "8px", borderTop: "1px solid var(--line, #ddd)" } },
        h("div", {}, h("b", {}, r.name), h("span", { class: "small muted" }, ` · ${r.language || "—"} · README ${r.readme_words} 词`),
          r.suggested_project ? badge("可能是：" + r.suggested_project, "info") : null),
        r.description ? h("div", { class: "small muted" }, r.description) : null,
        h("div", { style: { margin: "6px 0" } }, sel), ...boxes);
    });
    const mergeBtn = ro || !repos.length ? null : h("button", { class: "primary", onclick: async () => {
      const by = {};
      for (const p of picks) if (p.cb.checked) (by[p.repo] ||= { repo: p.repo, items: [], project: p.sel.value }).items.push(p.i);
      const r = await act(() => api("/api/github/merge", { body: { picks: Object.values(by) } }));
      if (!r) return;
      P = r.merged; markDirty(); renderForm();
      toast(`已把 ${r.added} 句并进 ${r.projects.join("、")}（表单里，未保存）。确认后点“保存资料”`);
      form.scrollIntoView({ behavior: "smooth" });
    } }, "把勾选的句子填进表单（未保存）");
    add(github, [card("GitHub 项目", mergeBtn,
      h("div", { class: "small muted", style: { marginBottom: "8px" } },
        "只读取你公开仓库的 README（api.github.com），按规则拆成候选句，原文照录、不经过模型。勾选后填进下方表单，点“保存资料”才会写入；写信时只会用你保存过的句子。"),
      h("div", { class: "btns" }, userIn, fetchBtn), taskBox,
      rec ? h("div", { class: "small faint", style: { marginTop: "6px" } }, `${rec.user} · 读取于 ${rec.fetched_at.replace("T", " ")} · ${rec.repos.length} 个仓库，${repos.length} 个有可用句子`) : null,
      ...repos)]);
  }
  refreshGithub();
  const saveBtn = h("button", { class: "primary", disabled: true, onclick: async () => {
    await act(() => api("/api/profile", { body: { profile: P } }), r => `已保存 ${r.saved}` + (r.backup ? `（旧版本备份在 ${r.backup}）` : ""));
    state.dirty = false; saveBtn.disabled = true;
  } }, "保存资料");
  const duplicates = h("div", { hidden: true });
  async function showDuplicates() {
    const { groups } = await act(() => api("/api/profile/duplicates", { body: { experience: P.experience, projects: P.projects } }));
    duplicates.replaceChildren();
    if (!groups.length) duplicates.append(empty("没有相似度达到 90% 的重复组。"));
    for (const g of groups) {
      const item = P[g.section][g.index];
      duplicates.append(card(item.company || item.name || item.title, null, g.indices.map(i =>
        h("div", { class: "repeat" }, item.bullets[i], ro ? null : h("button", { class: "ghost danger", onclick: async () => {
          item.bullets.splice(i, 1); markDirty(); renderForm(); await showDuplicates();
        } }, "移除这一条")))));
    }
  }
  const toggleDuplicates = h("button", { onclick: async () => {
    if (duplicates.hidden) await showDuplicates();
    duplicates.hidden = !duplicates.hidden;
    form.hidden = !duplicates.hidden;
    toggleDuplicates.textContent = duplicates.hidden ? "只看重复组" : "返回全部资料";
  } }, "只看重复组");
  const modeSel = h("select", { onchange: e => mode = e.target.value }, h("option", { value: "local" }, "本地模型解析（qwen3:8b）"), h("option", { value: "rules" }, "规则解析（不用模型，秒级）"));
  return h("div", {}, pageHead("简历与资料", "上传简历，本地模型把它拆成结构化资料；每个字段都会回到原文逐字核对。这里的内容是所有申请材料唯一的事实来源。",
    h("div", { class: "btns" }, d.is_example && !ro ? h("button", { onclick: async () => { await act(() => api("/api/init", { body: {} }), "已从模板创建正式文件"); route(); } }, "从模板创建正式文件") : null, saveBtn)),
    d.is_example ? h("div", { class: "callout warn", style: { marginBottom: "14px" } }, `当前显示的是模板 ${d.path}。保存后会写入正式的 profile.yaml。`) : null,
    h("div", { class: "grid g2" }, card("上传简历", modeSel, drop, fileIn),
      card("为什么要逐字核对", null, h("ul", { class: "small" }, h("li", {}, "生成材料时，模型只能引用这里的事实。抽取阶段一旦写错，后面的所有申请都会带着错误。"),
        h("li", {}, "模型改写过的 bullet 会被替换回简历原句（相似度 ≥ 0.80）；找不到出处的会标红、默认不保存。"),
        h("li", {}, "规则字段（工签、搬迁、薪资）只能你自己填，系统不会猜。")))),
    parseOut, library, github, resultBox, h("h3", { style: { marginTop: "22px" } }, "资料"), toggleDuplicates, duplicates, form);
};

// ================================================================== 答案库
PAGES.answers = async (focusId) => {
  const d = await api("/api/answers");
  const ro = d.readonly;
  let items = d.answers.map(a => ({ ...a }));
  let cur = items.find(a => a.id === focusId) || items[0] || null;
  let filter = "";
  const listBox = h("div", { class: "list" }), editor = h("div", {});
  const saveBtn = h("button", { class: "primary", disabled: true, onclick: save }, "保存答案库");
  const markDirty = () => { state.dirty = !ro; saveBtn.disabled = ro; };
  async function save() {
    const body = { answers: items.map(({ _original, _placeholder, _words, ...a }) => a) };
    await act(() => api("/api/answers", { body }), r => `已保存 ${r.saved} 条` + (r.backup ? `（备份 ${r.backup}）` : ""));
    state.dirty = false; saveBtn.disabled = true;
  }
  const coverage = () => {
    const c = {}; for (const t of Object.keys(d.types)) c[t] = items.filter(a => a.question_type === t && a.approved === true && a.id && a.question && !a.learned_job_id &&
      !String(a.source || "").startsWith("learned") && a.answer?.trim() && !/^(?:\(|（|\.\.\.)/.test(a.answer.trim())).length;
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
    if (!shown.length) listBox.append(h("div", { class: "muted small", style: { padding: "8px" } }, "这一类还没有回答。用右侧“常见问题”新建一条。"));
    for (const a of shown) listBox.append(h("div", { class: `list-item ${a === cur ? "active" : ""}`, onclick: () => { cur = a; renderList(); renderEditor(); } },
      h("div", { class: "t" }, a.question || a.id), h("div", { class: "s" }, (d.types[a.question_type] || {}).label || a.question_type, " · ",
        `${(a.answer || "").split(/\s+/).filter(Boolean).length} 词`, a.approved ? " · ✓ 已确认" : "", String(a.source || "").startsWith("learned") ? " · 来自终稿" : "")));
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
      add(out, [h("div", { class: "btns small muted" }, `${r.words} 词（建议 ${lo}–${hi}）`, " · ", `${r.sentences} 句`, " · ", `平均句长 ${r.avg_sentence}`, " · ", `第一人称 ${r.first_person}/100 词`),
        progress(Math.min(1, r.words / hi), r.words >= lo && r.words <= hi),
        r.hints.length ? r.hints.map(x => h("div", { class: `hint-row ${x.level}` }, x.msg)) : h("div", { class: "hint-row info" }, "没有发现问题。")]);
    } catch (e) { out.textContent = e.message; }
  }, 450);
  function renderEditor() {
    editor.innerHTML = "";
    if (!cur) { editor.append(card(null, null, empty("还没有回答。从右侧常见问题开始写第一条。"))); return; }
    const a = cur, info = d.types[a.question_type] || d.types.other;
    const out = h("div", {});
    const ta = h("textarea", { rows: 14, disabled: ro, placeholder: "用你自己平时的话写。系统会在这段文字上做最小改写，所以它越像你，生成的申请就越像你。",
      oninput: e => { a.answer = e.target.value; markDirty(); analyze(a, out); renderCoverage(); } });
    ta.value = a.answer || "";
    const typeSel = h("select", { disabled: ro, onchange: e => { a.question_type = e.target.value; markDirty(); renderEditor(); renderList(); renderCoverage(); } },
      Object.entries(d.types).map(([k, v]) => h("option", { value: k, selected: k === a.question_type ? "selected" : null }, v.label)));
    const storyChips = h("div", { class: "chips" }, d.stories.length ? d.stories.map(st => {
      const on = (a.story_ids || []).includes(st.id);
      return h("span", { class: `chip ${on ? "on" : ""}`, title: st.id, onclick: () => { if (ro) return; a.story_ids = on ? a.story_ids.filter(x => x !== st.id) : [...(a.story_ids || []), st.id]; markDirty(); renderEditor(); } }, st.title || st.id);
    }) : h("span", { class: "muted small" }, "故事库还是空的"));
    add(editor, card(null, h("div", { class: "btns" }, ro ? null : h("button", { class: "ghost danger", onclick: () => {
      if (!confirm(`删除“${a.question || a.id}”？保存后生效（会留备份）。`)) return;
      items = items.filter(x => x !== a); cur = items[0] || null; markDirty(); renderList(); renderEditor(); renderCoverage(); } }, "删除")),
      h("div", { class: "form-grid" }, h("label", { class: "field" }, "ID", h("input", { value: a.id, disabled: ro, oninput: e => { a.id = e.target.value.trim(); markDirty(); } })),
        h("label", { class: "field" }, "题型", typeSel),
        h("label", { class: "field", style: { gridColumn: "span 2" } }, "题目（表单里的原题）", h("input", { value: a.question || "", disabled: ro, oninput: e => { a.question = e.target.value; markDirty(); renderList(); renderCoverage(); } }))),
      h("label", { class: "field", style: { marginTop: "10px" } }, "你的回答", ta), out,
      h("h3", {}, "关联故事（事实核查时只认这些故事的 facts）"), storyChips,
      h("div", { class: "btns", style: { marginTop: "12px" } }, h("label", { class: "inline" }, h("input", { type: "checkbox", checked: a.approved, disabled: ro, onchange: e => { a.approved = e.target.checked; markDirty(); renderList(); renderCoverage(); } }),
        "我确认这是我会交出去的版本（只有确认过的回答才会作为改写的底稿）")),
      h("div", { class: "callout", style: { marginTop: "12px" } }, h("b", {}, `写“${info.label}”的提示`), h("ul", { class: "small" }, info.tips.map(t => h("li", {}, t))))));
    analyze(a, out);
  }
  const common = card("常见问题", null, h("div", { class: "small muted", style: { marginBottom: "6px" } }, "点一下就新建一条，题型自动设好。"),
    h("div", { class: "list", style: { maxHeight: "320px" } }, d.common.map(c => h("div", { class: "list-item", onclick: () => ro ? toast("演示工作区只读", "bad") : newAnswer(c.q, c.t) },
      h("div", { class: "t" }, c.q), h("div", { class: "s" }, d.types[c.t].label)))));
  renderCoverage(); renderList(); renderEditor();
  return h("div", {}, pageHead("答案库", "每类开放题写一条你亲笔的回答。流水线只会在这些原话上做最小改写（保留率、风格、事实出处都会自检）；没有同类原话的题会留给你手写。",
    h("div", { class: "btns" }, ro ? null : h("button", { onclick: () => newAnswer("", filter || "other") }, "+ 新回答"), saveBtn)),
    d.is_example ? h("div", { class: "callout warn", style: { marginBottom: "14px" } }, `当前显示的是模板 ${d.path}，保存后写入正式 answer_bank.yaml。`) : null,
    card("题型覆盖", h("span", { class: "muted small" }, "绿色 = 已有亲笔回答；点击筛选"), covBox),
    h("div", { class: "split", style: { marginTop: "16px", gridTemplateColumns: "280px minmax(0,1fr) 280px" } }, card("回答", null, listBox), editor, common));
};

// ================================================================== 故事库
PAGES.stories = async () => {
  const [d, source] = await Promise.all([api("/api/stories"), api("/api/profile")]);
  const ro = d.readonly;
  let items = (d.is_example ? [] : d.stories).map(x => ({ ...x })), cur = items[0] || null;
  const entries = source.is_example ? [] : ["experience", "projects"].flatMap(section =>
    (source.profile[section] || []).map((x, index) => ({ section, index, label: [x.company, x.title || x.name].filter(Boolean).join(" · ") })));
  const picker = h("select", { disabled: !entries.length }, entries.length ?
    entries.map((x, i) => h("option", { value: String(i) }, x.label)) : h("option", {}, "请先保存经历或项目"));
  const draftBtn = h("button", { disabled: !entries.length, onclick: async () => {
    const { story } = await act(() => api("/api/stories/draft", { body: entries[picker.value] }));
    const base = story.id;
    for (let i = 2; items.some(x => x.id === story.id); i++) story.id = base + "_" + i;
    items.unshift(story); cur = story; markDirty(); renderList(); renderEditor();
  } }, "从资料起草故事");
  const listBox = h("div", { class: "list" }), editor = h("div", {});
  const saveBtn = h("button", { class: "primary", disabled: true, onclick: async () => {
    await act(() => api("/api/stories", { body: { stories: items.map(({ _used_by, _complete, ...x }) => x) } }), r => `已保存 ${r.saved} 个故事`);
    state.dirty = false; saveBtn.disabled = true; } }, "保存故事库");
  const markDirty = () => { state.dirty = !ro; saveBtn.disabled = ro; };
  function renderList() {
    listBox.innerHTML = "";
    for (const x of items) listBox.append(h("div", { class: `list-item ${x === cur ? "active" : ""}`, onclick: () => { cur = x; renderList(); renderEditor(); } },
      h("div", { class: "t" }, x.title || x.id), h("div", { class: "s" }, x.approved === false ? "待确认 · " : "", `${(x.facts || []).length} 条事实`, (x._used_by || []).length ? ` · 被 ${x._used_by.length} 条回答引用` : "")));
  }
  function renderEditor() {
    editor.innerHTML = "";
    if (!cur) { editor.append(card(null, null, empty("还没有故事。"))); return; }
    const x = cur;
    const area = (k, label, ph) => { const t = h("textarea", { rows: 3, disabled: ro, placeholder: ph, oninput: e => { x[k] = e.target.value; markDirty(); } }); t.value = x[k] || ""; return h("label", { class: "field" }, label, t); };
    const facts = h("textarea", { rows: 5, disabled: ro, placeholder: "每行一条可以被引用的事实，数字要和原始材料一致\n例：Cut a weekly reporting task from 3 hours to 20 minutes",
      oninput: e => { x.facts = e.target.value.split("\n").map(f => f.trim()).filter(Boolean); markDirty(); } });
    facts.value = (x.facts || []).join("\n");
    add(editor, card(null, ro ? null : h("button", { class: "ghost danger", onclick: () => { if (!confirm("删除这个故事？")) return; items = items.filter(i => i !== x); cur = items[0] || null; markDirty(); renderList(); renderEditor(); } }, "删除"),
      h("div", { class: "form-grid" }, h("label", { class: "field" }, "ID", h("input", { value: x.id, disabled: ro, oninput: e => { x.id = e.target.value.trim(); markDirty(); } })),
        h("label", { class: "field", style: { gridColumn: "span 2" } }, "标题", h("input", { value: x.title || "", disabled: ro, oninput: e => { x.title = e.target.value; markDirty(); renderList(); } }))),
      h("h3", {}, "标签"), h("div", { class: "chips" }, d.tags.concat((x.tags || []).filter(t => !d.tags.includes(t))).map(t => {
        const on = (x.tags || []).includes(t);
        return h("span", { class: `chip ${on ? "on" : ""}`, onclick: () => { if (ro) return; x.tags = on ? x.tags.filter(y => y !== t) : [...(x.tags || []), t]; markDirty(); renderEditor(); } }, t);
      })),
      h("div", { class: "grid g2", style: { marginTop: "12px" } }, area("situation", "S · 情境", "当时是什么情况"), area("task", "T · 任务", "你要解决什么"),
        area("action", "A · 行动", "你具体做了什么（写你的决定，不写团队的）"), area("result", "R · 结果", "结果和数字")),
      h("label", { class: "field", style: { marginTop: "10px" } }, "Facts（事实核查的白名单）", facts),
      h("label", { class: "inline" }, h("input", { type: "checkbox", disabled: ro, checked: x.approved !== false,
        onchange: e => { x.approved = e.target.checked; markDirty(); renderList(); } }),
        "已核实行动、结果和事实，允许用于匹配与写作。未确认的草稿不会使用。"),
      (x._used_by || []).length ? h("div", { class: "small muted", style: { marginTop: "8px" } }, `被这些回答引用：${x._used_by.join("，")}`) : null));
  }
  renderList(); renderEditor();
  return h("div", {}, pageHead("故事库", "STAR 结构的真实经历。生成材料时，只有写在这里（或资料里）的数字和事实才允许出现；其他数字一律被事实核查拦下。",
    h("div", { class: "btns" }, ro ? null : h("button", { onclick: () => { const x = { id: `story_${items.length + 1}`, approved: false, title: "", tags: [], situation: "", task: "", action: "", result: "", facts: [] }; items.unshift(x); cur = x; markDirty(); renderList(); renderEditor(); } }, "+ 新故事"), saveBtn)),
    d.is_example ? h("div", { class: "callout warn", style: { marginBottom: "14px" } }, "故事库尚未建立。草稿只复制原文，请核实行动与结果的对应关系。") : null,
    ro ? null : h("div", { class: "btns" }, picker, draftBtn),
    h("div", { class: "split" }, card("故事", null, listBox), editor));
};

// ================================================================== 写作样本与风格
PAGES.style = async () => {
  const d = await api("/api/writing");
  const ro = d.readonly;
  const out = h("div", {});
  const name = h("input", { placeholder: "文件名，例如 blog_post_2025.txt" }), text = h("textarea", { rows: 8, placeholder: "粘贴一段你自己写的英文（邮件、博客、课程作业、旧求职信……不要粘别人改过的版本）" });
  const st = d.style || {};
  const features = st.stats || {};
  return h("div", {}, pageHead("写作样本与风格", "风格档案从你自己的文字里统计句长、标点、常用说法和套话黑名单；改写时用它约束模型，自检时用它衡量“像不像你”。",
    h("div", { class: "btns" }, h("button", { disabled: ro, onclick: () => startTask(api("/api/style/build", { body: { offline: true } }), out, { title: "构建风格档案（离线统计）", onDone: () => setTimeout(route, 800) }) }, "离线构建"),
      h("button", { class: "primary", disabled: ro, onclick: () => startTask(api("/api/style/build", { body: { offline: false } }), out, { title: "构建风格档案（含本地模型描述）", onDone: () => setTimeout(route, 800) }) }, "用本地模型构建"))),
    out,
    h("div", { class: "grid g2", style: { marginTop: "14px" } },
      card("样本", h("span", { class: "muted" }, `${d.words} / ${d.target} 词`), progress(d.words / d.target, d.words >= d.target),
        h("div", { style: { marginTop: "10px" } }, d.files.length ? h("table", {}, h("tbody", {}, d.files.map(f => h("tr", {}, h("td", {}, h("b", {}, f.name), h("div", { class: "small muted" }, f.preview.slice(0, 160) + "…")),
          h("td", { class: "muted" }, `${f.words} 词`), h("td", {}, ro ? null : h("button", { class: "ghost danger", onclick: async () => { if (!confirm(`移除 ${f.name}？（移到 data/.backups）`)) return; await act(() => api(`/api/writing/${encodeURIComponent(f.name)}`, { method: "DELETE" }), "已移除"); route(); } }, "移除")))))) : h("div", { class: "muted" }, "还没有样本")),
        ro ? null : h("div", { style: { marginTop: "12px" } }, h("h3", {}, "添加样本"),
          h("label", {}, "上传 PDF、DOCX、TXT 或 Markdown，自动清理引文和参考文献",
            h("input", { type: "file", accept: ".pdf,.docx,.txt,.md", onchange: async e => {
              const file = e.target.files[0];
              if (!file) return;
              const r = await act(async () => api("/api/writing/upload?filename=" + encodeURIComponent(file.name), {raw: await file.arrayBuffer()}));
              toast(["已保存 " + r.saved, "移除抬头 " + r.removed.header + " 行、引语 " + r.removed.quotes + " 段、引文 " + r.removed.citations + " 处",
                ...r.limitations, "请重新构建风格档案"].join(" · "));
              route();
            }})), name, h("div", { style: { height: "6px" } }), text,
          h("button", { class: "primary", style: { marginTop: "8px" }, onclick: async () => { await act(() => api("/api/writing", { body: { name: name.value, text: text.value } }), "已添加"); route(); } }, "保存样本"))),
      card("当前风格档案", null, Object.keys(st).length ? h("div", {},
        d.card ? [h("h3", {}, "写作习惯卡"), h("pre", {style: {whiteSpace: "pre-wrap"}}, d.card)] : null,
        d.limitations?.length ? h("div", {class: "hint-row warn"}, "这篇样本学不到的 · " + d.limitations.join(" · ")) : null,
        st.description ? h("div", { class: "callout" }, st.description) : null,
        st.warning ? h("div", { class: "hint-row warn" }, st.warning) : null,
        st.built_on ? h("div", { class: "small muted" }, `构建于 ${st.built_on} · ${st.corpus_docs} 篇 · ${st.corpus_words} 词 · 描述来自 ${st.description_model || "无模型"}`) : null, h("h3", {}, "统计特征"), kv(Object.fromEntries(Object.entries(features).map(([k, v]) => [k, typeof v === "number" ? fmt.n(v, 2) : JSON.stringify(v)]))),
        st.signature_phrases ? [h("h3", {}, "你的常用说法"), h("div", { class: "chips" }, st.signature_phrases.slice(0, 25).map(p => h("span", { class: "chip" }, p)))] : null,
        h("h3", {}, "套话黑名单"), h("div", { class: "chips" }, (st.banned_phrases || []).map(p => h("span", { class: "chip" }, p))))
        : empty("还没有风格档案。先放 1500 词以上的样本，再点“构建”。"))));
};

// ================================================================== 待投递队列
function tierBadge(tier) {
  return badge({ focus: "精投", quick: "快投", skip: "不投" }[tier] || "待分档", tier === "focus" ? "good" : "");
}

function routeCard(plan) {
  if (!plan) return null;
  if (plan.tier === "skip") return card("投递方案", tierBadge(plan.tier), plan.why);
  const resume = plan.resume_file || {};
  const others = (resume.others || []).map(o => o.file + " (" + fmt.n(o.score, 2) + ")").join("、");
  return card("投递方案", tierBadge(plan.tier),
    kv({ 分档原因: plan.why, 投哪份简历: resume.file || "请先上传或选择简历", 其他候选: others || "—",
      突出内容: (plan.highlights || []).join("、") || "见简历顺序",
      求职信: [plan.letter_state || (plan.write_letter ? "尚未拟稿" : "不写"), plan.cover_letter?.why].filter(Boolean).join(" · "),
      提交方式: plan.channel?.how || "由本人提交" }),
    h("h3", {}, "提交前人工审查"),
    (plan.reminders || []).map(note => h("label", { class: "inline", style: { display: "flex", marginBottom: "8px" } },
      h("input", { type: "checkbox" }), note)));
}

PAGES.queue = async () => {
  const d = await api("/api/queue");
  return h("div", {}, pageHead("待投递队列", "所有材料已生成（或还在等定制）的职位，跨天累计。打开一个职位审核回答，满意后自己去官网提交，再把状态改成“已投递”。"),
    d.rows.length ? card(null, null, h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["分数", "档位", "公司", "职位", "投哪份简历", "状态", "需人工", "材料"].map(x => h("th", {}, x)))),
      h("tbody", {}, d.rows.map(r => h("tr", { class: "click", onclick: () => location.hash = `#/job/${r.id}` },
        h("td", {}, scoreBox(r.score)), h("td", {}, tierBadge(r.tier)), h("td", {}, h("b", {}, r.company)), h("td", {}, r.title, h("div", { class: "small muted" }, r.location || "")),
        h("td", {}, r.resume_file || "待选择"), h("td", {}, statusBadge(r.status), r.status === "deferred" ?
          h("a", { href: "#/answers", onclick: e => e.stopPropagation() }, " 填写答案库") : null), h("td", {}, r.needs_review ? badge(`${r.needs_review} 条`, "warn") : badge("无", "good")),
        h("td", { class: "small muted" }, r.dir || "等待定制")))))))
      : card(null, null, empty("队列是空的。到“流水线与运行”跑一次。", h("button", { class: "primary", onclick: () => location.hash = "#/pipeline" }, "去运行"))));
};

// ================================================================== 职位列表 / 详情
PAGES.jobs = async () => {
  let status = "", q = "";
  const body = h("div", {});
  const load = async () => {
    const d = await api(`/api/jobs?status=${encodeURIComponent(status)}&q=${encodeURIComponent(q)}`);
    body.innerHTML = "";
    const chips = h("div", { class: "chips", style: { marginBottom: "10px" } }, h("span", { class: `chip ${!status ? "on" : ""}`, onclick: () => { status = ""; load(); } }, `全部 ${Object.values(d.counts).reduce((a, b) => a + b, 0)}`),
      d.statuses.filter(s => d.counts[s]).map(s => h("span", { class: `chip ${status === s ? "on" : ""}`, onclick: () => { status = s; load(); } }, `${STATUS_LABEL[s] || s} ${d.counts[s]}`)));
    add(body, [chips, d.jobs.length ? h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["分数", "公司 / 职位", "地点", "来源", "状态", "技能 / 向量 / LLM", "首次发现"].map(x => h("th", {}, x)))),
      h("tbody", {}, d.jobs.map(j => h("tr", { class: "click", onclick: () => location.hash = `#/job/${j.id}` },
        h("td", {}, scoreBox(j.score)), h("td", {}, h("b", {}, j.company), h("div", {}, j.title), Array.isArray(j.filter) && j.filter.length ? h("div", { class: "small faint" }, j.filter.join("；")) : null),
        h("td", { class: "small" }, j.location || "—"), h("td", { class: "small muted" }, j.site), h("td", {}, statusBadge(j.status)),
        h("td", { class: "small mono" }, j.components ? `${fmt.n(j.components.skills, 2)} / ${fmt.n(j.components.semantic, 2)} / ${fmt.n(j.components.llm, 2)}` : "—"),
        h("td", { class: "small muted" }, (j.first_seen || "").slice(0, 10)))))))
      : empty("没有符合条件的职位。")]);
  };
  const search = h("input", { placeholder: "搜索公司、职位、地点", style: { maxWidth: "320px" }, oninput: debounce(e => { q = e.target.value; load(); }, 300) });
  await load();
  return h("div", {}, pageHead("职位", "数据库里所有职位：包括被过滤掉的（显示原因）和低于分数线的。点开查看打分拆解、去重证据和材料。", search), card(null, null, body));
};

PAGES.job = async (id) => {
  const j = await api(`/api/jobs/${encodeURIComponent(id)}`);
  const pkg = j.package || {}, meta = pkg.meta || {};
  const comp = j.components || {};
  const match = j.match_detail || meta.match;
  const checklist = match?.requirements || [];
  const plan = (j.status === "deferred" && match?.route) || meta.route || match?.route;
  const statusSel = h("select", { disabled: j.readonly, onchange: async e => { await act(() => api(`/api/jobs/${id}/status`, { body: { status: e.target.value } }), `状态改为 ${STATUS_LABEL[e.target.value]}`); } },
    Object.keys(STATUS_LABEL).map(s => h("option", { value: s, selected: s === j.status ? "selected" : null }, STATUS_LABEL[s])));
  const tabs = h("div", { class: "tabs" }), pane = h("div", {});
  const files = pkg.files || {};
  const drafts = { ...files };
  const updateDirty = () => { state.dirty = Object.keys(drafts).some(k => drafts[k] !== files[k]); };
  const T = [
    ["材料", () => {
      if (!pkg.dir) return empty(j.status === "deferred" ? "这个职位排在明天定制。" : "这个职位没有生成材料（被过滤或低于分数线）。");
      const editable = name => {
        const ta = h("textarea", { class: "code", style: { minHeight: "360px" }, readOnly: j.readonly,
          oninput: () => { drafts[name] = ta.value; updateDirty(); } });
        ta.value = drafts[name] || "";
        if (j.readonly) return ta;
        const save = async () => {
          const text = ta.value;
          await act(() => api(`/api/jobs/${id}/file`, { body: { name, text } }), "已保存（旧版本已备份）");
          files[name] = text;
          if (ta.isConnected) updateDirty();
        };
        return h("div", {}, ta, h("div", { class: "btns", style: { marginTop: "8px" } }, h("button", { class: "primary", onclick: save }, `保存 ${name}`)));
      };
      return h("div", {}, h("div", { class: "callout", style: { marginBottom: "12px" } }, j.readonly ? "演示工作区的材料只读。" : "直接在这里改成终稿。提交申请后点“学习这份终稿”，你的修改会回流到答案库，用来改进下一次改写。"),
        h("div", { class: "grid g2" }, "answers.md" in files ? card("answers.md", null, editable("answers.md")) : card("简历", null, md(files["resume.md"] || "待生成")), card("cover_letter.md", null, "cover_letter.md" in files ? editable("cover_letter.md") : empty("没有求职信"))),
        !("answers.md" in files || "cover_letter.md" in files) ? null : h("div", { class: "btns", style: { marginTop: "12px" } }, h("button", { disabled: j.readonly, onclick: async () => { if (state.dirty) return toast("请先保存修改后的材料", "bad"); const r = await act(() => api(`/api/jobs/${id}/learn`, { body: {} })); toast(`已学习：${JSON.stringify(r.result)}`, "good"); } }, "学习这份终稿")));
    }],
    ["自检", () => meta.answers ? h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["题目", "底稿", "保留率 / 原稿溯源", "风格", "尝试", "问题"].map(x => h("th", {}, x)))),
      h("tbody", {}, meta.answers.map(a => h("tr", {}, h("td", {}, a.question || a.question_type, a.needs_review ? h("div", {}, badge("需人工", "warn")) : null), h("td", { class: "small mono" }, a.base_answer_id || "—"),
        h("td", {}, a.metrics?.grounded_claims != null ? "有出处 " + Math.round(a.metrics.grounded_claims * 100) + "%" : fmt.n(a.metrics?.retention, 2)), h("td", {}, a.metrics?.voice_score != null ? "贴近你的写法 " + fmt.n(a.metrics.voice_score, 2) : fmt.n(a.metrics?.style_similarity, 2)), h("td", {}, a.attempts ?? "—"),
        h("td", { class: "small" }, (a.problems || []).join("；") || badge("通过", "good"))))))) : empty("没有自检数据")],
    ["报告", () => files["report.md"] ? md(files["report.md"]) : empty("没有报告")],
    ["简历顺序", () => files["resume.md"] ? md(files["resume.md"]) : empty("没有 bullet 排序（只有生成材料的职位才有）")],
    ["职位描述", () => h("pre", { class: "resume-text", style: { maxHeight: "none" } }, j.description || "（空）")],
    ["去重与来源", () => h("div", {}, h("h3", {}, "所有来源"), j.observations.length ? h("table", {}, h("thead", {}, h("tr", {}, ["站点", "链接", "批次 · 合并依据"].map(x => h("th", {}, x)))),
      h("tbody", {}, j.observations.map(o => h("tr", {}, h("td", {}, o.site || "—"), h("td", { class: "small" }, o.url ? ext(o.url, o.url.slice(0, 80)) : "—"), h("td", { class: "small muted" }, `${o.run_id || ""}${o.match_reason ? " · " + o.match_reason : ""}`))))) : h("div", { class: "muted" }, "无"),
      h("h3", {}, "可能重复（证据不足，没有合并）"), j.possible_dups.length ? h("pre", { class: "console" }, jsonText(j.possible_dups)) : h("div", { class: "muted" }, "无"),
      h("h3", {}, "原始字段"), h("pre", { class: "console" }, jsonText(Object.fromEntries(Object.entries(j).filter(([k]) => !["description", "package", "observations", "possible_dups"].includes(k))))))],
  ];
  const show = i => { [...tabs.children].forEach((b, k) => b.classList.toggle("on", k === i)); pane.innerHTML = ""; pane.append(T[i][1]()); };
  T.forEach(([label], i) => tabs.append(h("button", { onclick: () => show(i) }, label)));
  show(pkg.dir ? 0 : 4);
  const notices = [...new Set([...(match?.notes || []), ...(meta.warnings || [])])];
  const scoreParts = { 技能覆盖: comp.skills, 语义相似: comp.semantic, ...(comp.llm != null ? { "LLM 评分": comp.llm } : {}) };
  return h("div", {}, pageHead(`${j.company} · ${j.title}`, `${j.location || ""} · ${j.site || ""} · 首次发现 ${(j.first_seen || "").slice(0, 10)}`,
    h("div", { class: "btns" }, j.url ? ext(j.url, "打开原职位 ↗") : null, h("label", { class: "ws" }, "状态", statusSel))),
    h("div", { class: "grid g3" }, card("得分", null, h("div", { class: "btns" }, scoreBox(j.score), h("span", { class: "muted small" }, `原始 ${fmt.n(j.raw_score, 2)}`)),
      h("div", { style: { marginTop: "8px" } }, hbars(scoreParts))),
      card("匹配说明", null, match ? kv({ 命中技能: (match.matched_skills || []).join(", ") || "—", 缺少技能: (match.missing_skills || []).join(", ") || "—", 理由: match.rationale || "—" }) : h("div", { class: "muted" }, "无")),
      card("需要你确认", null, notices.length ? notices.map(w => h("div", { class: "hint-row warn" }, w)) : h("div", { class: "muted" }, "无"),
        meta.derived_fields ? h("div", { style: { marginTop: "8px" } }, kv(meta.derived_fields)) : null)),
    routeCard(plan),
    checklist.length ? card("岗位要求核对表", null, h("div", { class: "table-wrap requirements" }, h("table", {},
      h("thead", {}, h("tr", {}, ["要求", "优先级", "类型", "核对结果", "资料原文"].map(t => h("th", {}, t)))),
      h("tbody", {}, checklist.map(r => h("tr", {}, h("td", {}, r.requirement),
        h("td", {}, r.priority === "must" ? "必要" : "加分"),
        h("td", {}, { years: "年限（不计分）", degree: "学历", tool: "技能", domain: "经验", soft: "软技能（不计分）" }[r.kind] || "—"),
        h("td", {}, { met: "满足", partial: "部分满足", unmet: "未证实" }[r.status]),
        h("td", {}, r.evidence || "—"))))))) : null,
    h("div", { class: "card", style: { marginTop: "16px" } }, tabs, pane));
};

// ================================================================== 数据采集
PAGES.discovery = async (runId) => {
  const [b, rl, ats] = await Promise.all([api("/api/bronze"), api("/api/ratelimit"), api("/api/ats")]);
  const detail = h("div", {});
  const ST = { ok: ["good", "✓"], complete: ["good", "✓"], empty: ["", "0"], partial: ["warn", "½"], error: ["bad", "✗"], rate_limited: ["bad", "429"], skipped: ["warn", "跳"], failed: ["bad", "✗"] };
  const sites = [...new Set(b.runs.flatMap(r => Object.keys(r.coverage || {})))];
  const heat = b.runs.length ? h("div", { class: "table-wrap" }, h("table", { class: "heat" }, h("thead", {}, h("tr", {}, h("th", {}, "批次"), h("th", {}, "模式"), h("th", {}, "状态"),
    sites.map(x => h("th", {}, x)), h("th", {}, "原始 / 可用 / 隔离 / 重复"))),
    h("tbody", {}, b.runs.map(r => h("tr", { class: "click", onclick: () => location.hash = `#/discovery/${r.run_id}` }, h("td", { class: "mono small" }, r.run_id), h("td", {}, r.mode), h("td", {}, badge(r.status, (ST[r.status] || [""])[0])),
      sites.map(x => { const c = (r.coverage || {})[x]; return h("td", { class: "cell" }, c ? h("div", {}, `${c.clean}/${c.raw}`, h("div", { class: "chips", style: { justifyContent: "center" } }, (c.search_statuses || []).map(ss => badge((ST[ss] || ["", ss])[1], (ST[ss] || [""])[0])))) : "—"); }),
      h("td", { class: "small" }, `${r.raw_count} / ${r.clean_count} / ${r.rejected_count} / ${r.duplicate_count}`)))))) : empty("还没有采集批次。");
  if (runId) {
    const d = await api(`/api/bronze/${encodeURIComponent(runId)}`);
    add(detail, card(`批次 ${runId}`, h("a", { href: "#/discovery" }, "关闭"),
      h("div", { class: "grid g2" }, h("div", {}, h("h3", {}, "每次搜索"), h("table", {}, h("thead", {}, h("tr", {}, ["来源", "搜索", "状态", "行数", "错误 / 警告"].map(x => h("th", {}, x)))),
        h("tbody", {}, d.searches.map(x => h("tr", {}, h("td", {}, x.source), h("td", { class: "small mono" }, JSON.stringify(x.search)), h("td", {}, badge(x.status, (ST[x.status] || [""])[0])), h("td", {}, x.returned_rows),
          h("td", { class: "small" }, [x.errors, x.warnings].filter(Boolean).map(v => JSON.stringify(v)).join(" ")))))) ),
        h("div", {}, h("h3", {}, "SHA-256 文件校验"), kv(d.manifest.files || {}))),
      h("h3", {}, `可用职位 ${d.jobs.length}`), h("div", { class: "table-wrap", style: { maxHeight: "360px" } }, h("table", {}, h("thead", {}, h("tr", {}, ["来源", "公司", "职位", "地点", "JD 字数", "质量标记"].map(x => h("th", {}, x)))),
        h("tbody", {}, d.jobs.map(j => h("tr", {}, h("td", {}, j.source), h("td", {}, j.company), h("td", {}, j.listing_url ? ext(j.listing_url, j.title) : j.title), h("td", { class: "small" }, j.location), h("td", {}, j.description_chars),
          h("td", { class: "small" }, (j.quality_flags || []).map(f => badge(f, "warn")))))))),
      d.rejected.length ? [h("h3", {}, `隔离 ${d.rejected.length}`), h("pre", { class: "console" }, d.rejected.map(r => jsonText({ reasons: r.reasons || r.reject_reasons, title: r.title, company: r.company })).join("\n"))] : null));
  }
  const now = Date.now() / 1000;
  const policy = card("站点节流与冷却", null, h("table", {}, h("thead", {}, h("tr", {}, ["站点", "每次结果", "最小间隔", "随机抖动", "单次搜索上限", "冷却时长", "状态"].map(x => h("th", {}, x)))),
    h("tbody", {}, Object.entries(rl.policies).map(([site, p]) => { const st = rl.state[site] || {};
      return h("tr", {}, h("td", {}, h("b", {}, site)), h("td", {}, p.results_per_search), h("td", {}, `${p.min_interval_s}s`), h("td", {}, `${p.jitter_s}s`), h("td", {}, p.max_searches), h("td", {}, `${p.cooldown_hours}h`),
        h("td", {}, st.cooling ? h("div", { class: "btns" }, badge(`冷却到 ${fmt.time(st.cooldown_until)}`, "bad"), h("button", { class: "ghost", disabled: state.ws?.readonly, onclick: async () => { if (!confirm(`立刻解除 ${site} 的冷却？过早重试可能再次被限流。`)) return; await act(() => api("/api/ratelimit/clear", { body: { site } }), "已解除"); route(); } }, "解除"))
          : st.last_request ? badge(`上次请求 ${fmt.time(st.last_request)}`, "good") : badge("正常", "good")));
    }))), h("div", { class: "small muted", style: { marginTop: "8px" } }, "撞到 429 / 限流页面后会自动冷却；冷却期内的抓取直接跳过，在 Bronze 里记为 skipped。"));
  const testOut = h("div", {});
  const atsSel = h("select", {}, ats.supported.map(x => h("option", { value: x }, x)));
  const boardIn = h("input", { placeholder: "board 名（如 stripe）或招聘页 URL" });
  const allChk = h("input", { type: "checkbox" });
  const atsCard = card("公司招聘页（ATS 直连）", badge(ats.enabled ? "已启用" : "未启用", ats.enabled ? "good" : ""),
    ats.boards.length ? h("div", { class: "table-wrap", style: { maxHeight: "260px" } }, h("table", {}, h("thead", {}, h("tr", {}, ["ATS", "board / URL", "公司", "来源"].map(x => h("th", {}, x)))),
      h("tbody", {}, ats.boards.map(x => h("tr", {}, h("td", {}, badge(x.ats, "info")), h("td", { class: "mono small" }, x.board), h("td", {}, x.company || "—"), h("td", {}, x.source === "auto" ? badge("自动发现", "info") : "配置")))))) : h("div", { class: "muted" }, "还没有配置公司。抓到的职位申请链接指向已知 ATS 时会自动加入。"),
    h("div", { class: "small muted", style: { margin: "8px 0" } }, `标题关键词：${ats.title_keywords.join(", ") || "—"} · 地点：${ats.locations_any.join(", ") || "不限"}`),
    h("h3", {}, "试抓一个公司（只读，不写数据库）"), h("div", { class: "form-grid" }, h("label", { class: "field" }, "ATS", atsSel), h("label", { class: "field", style: { gridColumn: "span 2" } }, "Board", boardIn)),
    h("div", { class: "btns", style: { marginTop: "8px" } }, h("label", { class: "inline" }, allChk, "不按关键词过滤"), h("button", { class: "primary", onclick: () => {
      if (!boardIn.value.trim()) return toast("填 board 名或 URL", "bad");
      startTask(api("/api/ats/test", { body: { ats: atsSel.value, board: boardIn.value.trim(), all: allChk.checked, n: 10 } }), testOut, { title: "试抓", onDone: t => {
        if (t.status !== "done") return;
        testOut.append(h("div", { class: "table-wrap", style: { marginTop: "8px" } }, h("table", {}, h("thead", {}, h("tr", {}, ["公司", "职位", "地点", "JD 字数"].map(x => h("th", {}, x)))),
          h("tbody", {}, t.result.map(r => h("tr", {}, h("td", {}, r.company), h("td", {}, r.job_url ? ext(r.job_url, r.title) : r.title), h("td", { class: "small" }, r.location), h("td", {}, r.jd_chars)))))));
        if (!t.result.length) testOut.append(h("div", { class: "muted" }, "没有符合条件的职位。"));
      } });
    } }, "试抓")), testOut);
  return h("div", {}, pageHead("数据采集", "Bronze 批次是每次抓取的不可变原始记录：每个职位都能追溯到它来自哪次搜索、哪一行原始数据。下面是每个批次在每个站点上的抓取结果、站点节流状态和公司招聘页。"),
    card("采集批次（可用 / 原始）", h("span", { class: "legend" }, h("span", {}, "✓ 成功"), h("span", {}, "0 空"), h("span", {}, "429 限流"), h("span", {}, "跳 冷却跳过")), heat),
    detail.childNodes.length ? h("div", { style: { marginTop: "16px" } }, detail) : null,
    h("div", { class: "grid g2", style: { marginTop: "16px" } }, policy, atsCard));
};

// ================================================================== 报告与实验
PAGES.reports = async () => {
  const d = await api("/api/reports");
  const out = h("div", {});
  const tabs = h("div", { class: "tabs" }), pane = h("div", {});
  const ex = d.examples, exp = d.experiments, cal = d.calibration, m = d.metrics || {};
  const fileBtn = (path, label) => h("button", { class: "ghost", onclick: async () => { const f = await act(() => api(`/api/file?path=${encodeURIComponent(path)}`)); pane.innerHTML = ""; pane.append(card(f.path, h("button", { onclick: () => show(cur) }, "返回"), md(f.text))); } }, label || path);
  let cur = 0;
  const T = [
    ["例子运行", () => !ex ? empty("还没有例子报告。运行 python scripts/run_examples.py") : h("div", {},
      h("div", { class: "grid g4" }, card(null, null, h("div", { class: "stat" }, ex.jobs.length), h("div", { class: "stat-label" }, "职位")),
        card(null, null, h("div", { class: "stat" }, ex.summary.tailored), h("div", { class: "stat-label" }, "生成材料")),
        card(null, null, h("div", { class: "stat" }, `${ex.seconds}s`), h("div", { class: "stat-label" }, `profile ${ex.profile}`)),
        card(null, null, h("div", { class: "stat" }, Object.values(ex.summary.llm_usage || {}).reduce((a, b) => a + b, 0)), h("div", { class: "stat-label" }, "模型调用"))),
      h("div", { class: "grid g2", style: { marginTop: "14px" } },
        card("每个职位的打分拆解", null, h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["分数", "公司 / 职位", "技能", "语义", "LLM", "状态"].map(x => h("th", {}, x)))),
          h("tbody", {}, ex.jobs.map(j => h("tr", {}, h("td", {}, scoreBox(j.score)), h("td", {}, h("b", {}, j.company), h("div", { class: "small" }, j.title), j.filter_reasons ? h("div", { class: "small faint" }, j.filter_reasons.join("；")) : null),
            h("td", {}, fmt.n(j.components?.skills, 2)), h("td", {}, fmt.n(j.components?.semantic, 2)), h("td", {}, fmt.n(j.components?.llm, 2)), h("td", {}, statusBadge(j.status)))))))),
        card("模型调用（按任务）", null, barChart(Object.entries(ex.summary.llm_tasks || {}).map(([k, v]) => ({ label: k, value: v }))))),
      h("div", { class: "btns", style: { marginTop: "10px" } }, fileBtn("reports/examples/REPORT.md", "打开完整 REPORT.md"))) ],
    ["模型 × min_retention", () => !exp ? empty("还没有实验结果。") : (() => {
      const runs = exp.runs.filter(r => !r.skipped);
      const label = r => `${r.profile} · ${r.min_retention}`;
      const skipped = Object.entries(exp.profiles).filter(([, v]) => v.skipped).map(([k]) => k);
      return h("div", {}, skipped.length ? h("div", { class: "hint-row warn" }, `跳过（不可用）：${skipped.join(", ")}`) : null,
        h("div", { class: "grid g2", style: { marginTop: "10px" } },
          card("自检通过率", null, barChart(runs.map((r, i) => ({ label: label(r), value: r.pass_rate, color: PALETTE[["offline", "local", "hybrid", "cloud"].indexOf(r.profile) % PALETTE.length] })), { max: 1, fmtv: fmt.pct })),
          card("平均保留率（越高越接近你的原话）", null, barChart(runs.map(r => ({ label: label(r), value: r.mean_retention, color: PALETTE[["offline", "local", "hybrid", "cloud"].indexOf(r.profile) % PALETTE.length] })), { max: 1, fmtv: v => fmt.n(v, 2) })),
          card("风格相似度", null, barChart(runs.map(r => ({ label: label(r), value: r.mean_style_similarity, color: PALETTE[3] })), { max: 1, fmtv: v => fmt.n(v, 2) })),
          card("打分对比（各 profile 给同一批职位的分）", null, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "职位"), Object.keys(exp.profiles).filter(p => !exp.profiles[p].skipped).map(p => h("th", {}, p)))),
            h("tbody", {}, (Object.values(exp.profiles).find(v => v.scoring)?.scoring.jobs || []).map(j => h("tr", {}, h("td", { class: "small" }, `${j.company} · ${j.title}`),
              Object.entries(exp.profiles).filter(([, v]) => !v.skipped).map(([, v]) => { const x = (v.scoring?.jobs || []).find(y => y.id === j.id); return h("td", {}, x ? scoreBox(x.score) : "—"); }))))))),
        card("每次运行", null, h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["profile", "min_retention", "回答", "通过率", "需人工", "保留率", "风格", "平均尝试", "平均词数", "耗时"].map(x => h("th", {}, x)))),
          h("tbody", {}, runs.map(r => h("tr", {}, h("td", {}, r.profile), h("td", {}, r.min_retention), h("td", {}, r.answers), h("td", {}, fmt.pct(r.pass_rate)), h("td", {}, fmt.pct(r.needs_review_rate)),
            h("td", {}, fmt.n(r.mean_retention, 3)), h("td", {}, fmt.n(r.mean_style_similarity, 3)), h("td", {}, fmt.n(r.mean_attempts, 2)), h("td", {}, fmt.n(r.mean_words, 0)), h("td", {}, `${r.seconds}s`))))))),
        h("div", { class: "btns", style: { marginTop: "10px" } }, fileBtn("reports/experiments/REPORT.md", "打开完整 REPORT.md"), d.experiment_runs.map(r => fileBtn(`${r.dir}/report.md`, `运行 ${r.name}`))));
    })()],
    ["打分校准", () => h("div", {}, cal ? h("div", { class: "grid g2" },
      card(`各分数段面试率（样本 ${cal.n}）`, null, barChart(cal.buckets.map(b => ({ label: `${b.score} 分 (${b.n})`, value: b.rate || 0, lo: b.ci95[0], hi: b.ci95[1] })), { max: 1, fmtv: fmt.pct }),
        h("div", { class: "small muted" }, "竖线 = Wilson 95% 区间；样本少时区间很宽，不要据此调整。")),
      card("区分度与建议", null, hbars(cal.auc, { fmtv: v => v == null ? "—（样本不足）" : fmt.n(v, 2) }), h("div", { class: "small muted" }, "AUC 0.5 = 随机，1.0 = 完全区分"),
        h("div", { style: { marginTop: "10px" } }, cal.suggestion.enough_data ? kv({ 建议权重: cal.suggestion.weights || "—", 建议阈值: cal.suggestion.min_score_to_tailor ?? "—" })
          : h("div", { class: "hint-row warn" }, `数据不足：${Object.entries(cal.suggestion.need || {}).filter(([, v]) => v).map(([k, v]) => `${k} 还差 ${v}`).join("，")}`))))
      : empty("还没有校准结果。"), h("div", { class: "btns", style: { marginTop: "12px" } }, h("button", { class: "primary", onclick: () => startTask(api("/api/calibrate", { body: { ghost_days: 30 } }), out, { title: "打分校准", onDone: () => setTimeout(route, 600) }) }, "重新校准"),
        h("span", { class: "small muted" }, "用职位页把状态改成“面试 / 拒绝”就是在积累校准数据；投递超过 30 天没回音算拒绝。")))],
    ["材料质量", () => m.note ? empty(m.note) : h("div", { class: "grid g2" },
      card("整体指标", null, kv(Object.fromEntries(Object.entries(m).filter(([, v]) => typeof v !== "object").map(([k, v]) => [k, typeof v === "number" ? fmt.n(v, 3) : v])))),
      card("其他", null, h("pre", { class: "console" }, jsonText(Object.fromEntries(Object.entries(m).filter(([, v]) => typeof v === "object"))))))],
  ];
  const show = i => { cur = i; [...tabs.children].forEach((b, k) => b.classList.toggle("on", k === i)); pane.innerHTML = ""; pane.append(T[i][1]()); };
  T.forEach(([label], i) => tabs.append(h("button", { onclick: () => show(i) }, label)));
  show(0);
  const prof = { offline: true, local: false }, ret = { "0.6": true, "0.7": true, "0.8": true };
  const runExp = card("运行对比实验", null, h("div", { class: "btns" }, h("span", { class: "muted small" }, "profile"), ["offline", "local", "hybrid", "cloud"].map(p => h("label", { class: "inline" }, h("input", { type: "checkbox", checked: prof[p], onchange: e => prof[p] = e.target.checked }), p)),
    h("span", { class: "muted small", style: { marginLeft: "12px" } }, "min_retention"), Object.keys(ret).map(r => h("label", { class: "inline" }, h("input", { type: "checkbox", checked: ret[r], onchange: e => ret[r] = e.target.checked }), r)),
    h("button", { class: "primary", onclick: () => startTask(api("/api/experiment", { body: { profiles: Object.keys(prof).filter(k => prof[k]), retention: Object.keys(ret).filter(k => ret[k]).map(Number) } }), out, { title: "对比实验", onDone: () => toast("实验完成，结果写在 output/experiments/", "good") }) }, "运行")),
    h("div", { class: "small muted", style: { marginTop: "6px" } }, "用 samples/jobs.json 的样例职位；local 每个网格单元约 1–2 分钟。"), out);
  return h("div", {}, pageHead("报告与实验", "这里的数据和 reports/ 里给 Codex / Claude Code 读的 Markdown + JSON 是同一份。"), h("div", { class: "card" }, tabs, pane), h("div", { style: { marginTop: "16px" } }, runExp));
};

// ================================================================== 系统与设置
PAGES.system = async (sub) => {
  const tabs = h("div", { class: "tabs" }), pane = h("div", {});
  const T = [
    ["状态", "status", async () => {
      const s = await api("/api/system"), o = s.ollama;
      const out = h("div", {});
      return h("div", {}, h("div", { class: "grid g2" },
        card("本地模型（Ollama）", badge(o.running ? "运行中" : "未运行", o.running ? "good" : "bad"),
          kv({ 地址: o.host, 已安装模型: o.models.join(", ") || "—", 缺少: o.missing.join(", ") || "无", ...(o.error ? { 错误: o.error } : {}) }),
          h("div", { class: "btns", style: { marginTop: "10px" } }, !o.running && o.can_start ? h("button", { class: "primary", onclick: async () => { await act(() => api("/api/ollama/start", { body: {} }), r => r.running ? "Ollama 已启动" : "启动超时，查看 output/logs/ollama_ui.log"); refreshOllama(); route(); } }, "启动项目内的 Ollama") : null,
            o.started_by_ui ? h("button", { onclick: async () => { await act(() => api("/api/ollama/stop", { body: {} }), "已停止"); refreshOllama(); route(); } }, "停止") : null,
            h("button", { onclick: async () => { const r = await act(() => api("/api/models/check")); out.innerHTML = ""; out.append(h("pre", { class: "console" }, jsonText(r))); } }, "检查各 profile 可用性")), out),
        card("运行环境", null, kv({ Python: s.python, 平台: s.platform, 项目目录: s.root, "ANTHROPIC_API_KEY": s.anthropic_key ? "已设置" : "未设置（hybrid / cloud 不可用）",
          依赖: h("div", { class: "chips" }, Object.entries(s.packages).map(([k, v]) => badge(k, v ? "good" : "bad"))) })),
        card("模型 profile", s.active_profile ? badge(`当前：${s.active_profile}`, "info") : badge("当前：按 llm 配置", ""), h("table", {}, h("thead", {}, h("tr", {}, ["profile", "对话模型", "写作层", "向量", "说明"].map(x => h("th", {}, x)))),
          h("tbody", {}, Object.entries(s.profiles).map(([k, v]) => h("tr", {}, h("td", {}, h("b", {}, k)), h("td", { class: "mono small" }, v.chat), h("td", {}, v.writing || "—"), h("td", {}, v.embeddings || "—"), h("td", { class: "small" }, v.description)))))),
        card("夜间定时任务", badge(s.schedule.installed ? "已开启" : "已关闭", s.schedule.installed ? "warn" : ""),
          h("p", { class: "small" }, "定时任务会在每天 02:17 运行流水线。界面不直接开关它（这是系统级设置），需要时在终端运行："),
          h("pre", { class: "console" }, s.schedule.installed ? s.schedule.remove : s.schedule.install))));
    }],
    ["配置文件", "config", async () => {
      const c = await api("/api/config");
      const ta = h("textarea", { class: "code", disabled: c.readonly, oninput: () => state.dirty = true }); ta.value = c.text;
      return card(c.path, c.readonly ? badge("只读", "warn") : h("button", { class: "primary", onclick: async () => { await act(() => api("/api/config", { body: { text: ta.value } }), r => `已保存，备份在 ${r.backup}`); state.dirty = false; } }, "校验并保存"),
        h("div", { class: "small muted", style: { marginBottom: "8px" } }, "保存前会用加载器完整校验一遍（YAML 语法、必需字段、模型 profile）；失败不会写入。"), ta);
    }],
    ["任务", "tasks", async () => {
      const [t, l] = await Promise.all([api("/api/tasks"), api("/api/logs")]);
      const out = h("div", {});
      return h("div", {}, card("本次启动的任务", null, t.tasks.length ? h("table", {}, h("thead", {}, h("tr", {}, ["状态", "任务", "开始", "耗时", ""].map(x => h("th", {}, x)))),
        h("tbody", {}, t.tasks.map(x => h("tr", {}, h("td", {}, badge(x.stopping ? "stopping" : x.status, x.status === "done" ? "good" : x.status === "failed" ? "bad" : x.status === "cancelled" ? "warn" : "info")), h("td", {}, x.title, x.error ? h("div", { class: "small", style: { color: "var(--bad)" } }, x.error) : null),
          h("td", { class: "small muted" }, fmt.time(x.started)), h("td", {}, `${x.seconds}s`), h("td", {}, h("div", { class: "btns" }, h("button", { class: "ghost", onclick: () => { out.innerHTML = ""; out.append(taskConsole(x.id, { title: x.title })); } }, "日志"),
            (x.status === "running" || x.status === "queued") ? h("button", { class: "ghost danger", disabled: x.stopping, onclick: async (e) => {
              e.target.disabled = true; e.target.textContent = "正在停止…";
              await act(() => api(`/api/tasks/${x.id}/cancel`, { body: {} }));
              out.innerHTML = ""; out.append(taskConsole(x.id, { title: x.title }));
            } }, x.stopping ? "正在停止…" : "停止") : null)))))) : h("div", { class: "muted" }, "无"), out),
        h("div", { class: "grid g2", style: { marginTop: "16px" } }, card("历史任务（重启后保留摘要）", null, h("div", { class: "table-wrap", style: { maxHeight: "360px" } }, h("table", {}, h("tbody", {}, l.history.map(x => h("tr", {}, h("td", {}, badge(x.status, x.status === "done" ? "good" : "bad")), h("td", {}, x.title), h("td", { class: "small muted" }, fmt.time(x.started)), h("td", {}, `${x.seconds}s`))))))),
          card("日志文件", null, l.files.length ? l.files.map(f => h("div", {}, h("button", { class: "ghost", onclick: async () => { const r = await act(() => api(`/api/file?path=${encodeURIComponent(f.path)}`)); out.innerHTML = ""; out.append(card(r.path, null, h("pre", { class: "console", style: { maxHeight: "500px" } }, r.text.slice(-60000)))); } }, f.path), h("span", { class: "small muted" }, ` ${(f.size / 1024).toFixed(1)} KB`))) : h("div", { class: "muted" }, "无"))));
    }],
  ];
  const idx = Math.max(0, T.findIndex(x => x[1] === sub));
  T.forEach(([label, key], i) => tabs.append(h("button", { class: i === idx ? "on" : "", onclick: () => location.hash = `#/system/${key}` }, label)));
  pane.append(await T[idx][2]());
  return h("div", {}, pageHead("系统与设置", "模型、依赖、配置文件和后台任务。"), tabs, pane);
};

// ------------------------------------------------------------------ 启动
refreshTopbar(); refreshOllama(); route();
setInterval(refreshTopbar, 4000); setInterval(refreshOllama, 20000);
