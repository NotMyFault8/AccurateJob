// Interface language. English is the source language and the default; Chinese is optional (button in the top bar).
// How it works: a MutationObserver looks at new text nodes and placeholder/title attributes and replaces whole
// strings found in i18n.zh.js. {} is a placeholder; if the captured text is in the table too, it is translated as well.
// Not translated: input and textarea contents, pre/code (raw JSON, logs, job descriptions) and anything marked .no-i18n.
// Your profile, answers, letters and the original postings are not in the table, so they stay as written.
// In English mode the same table is used backwards, so records saved by earlier Chinese versions also show in English.
(function () {
  const KEY = "accuratejob.lang";
  const LANG = localStorage.getItem(KEY) === "zh" ? "zh" : "en";
  const ZH = LANG === "zh";
  window.LANG = LANG;
  window.setLang = (lang) => { localStorage.setItem(KEY, lang); location.reload(); };
  document.documentElement.lang = ZH ? "zh-CN" : "en";

  const HAN = /[\u4e00-\u9fff]/;
  const exact = new Map(), patterns = [];
  const esc = (x) => x.replace(/[.*+?^$()|[\]\\{}]/g, "\\$&");
  for (const [en, zh] of Object.entries(window.I18N_ZH || {})) {
    const [k, v] = ZH ? [en, zh] : [zh, en];
    if (!k.includes("{}")) { if (!exact.has(k)) exact.set(k, v); continue; }
    const parts = k.split("{}");
    const fixed = parts.join("").replace(/[^\p{L}]/gu, "").length;
    patterns.push({ parts, v, fixed, re: new RegExp("^" + parts.map(esc).join("([\\s\\S]*?)") + "$") });
  }
  // Wording of earlier Chinese versions that the current table words differently or no longer has
  const LEGACY = {
    "需人工确认": "Needs your confirmation", "不写": "None", "不投": "Skip", "缺失技能": "Missing skills", "注意": "Notes", "得分": "Score",
    "学历": "Education", "经验": "Experience", "回答数": "Answers", "平均字数": "Avg words",
    "有必填的 Cover Letter 栏": "Has a required cover letter field", "有选填的 Cover Letter 栏": "Has an optional cover letter field",
    "没有 Cover Letter 栏": "No cover letter field",
  };
  if (!ZH) for (const [k, v] of Object.entries(LEGACY)) if (!exact.has(k)) exact.set(k, v);
  patterns.sort((a, b) => b.parts.join("").length - a.parts.join("").length);   // more fixed text = more specific = first

  // Text worth a look. English mode: only leftovers with Chinese characters or full-width punctuation.
  const NEEDS = ZH ? /[A-Za-z]|^\s*(?:: |\()/ : /[\u4e00-\u9fff]|^\s*[：（）]/;
  const PUNCT = ZH ? { ":": "：" } : { "：": ": ", "（": " (", "）": ")" };
  const SEPS = ZH ? [["\n", "\n"], ["; ", "；"]] : [["\n", "\n"], ["；", "; "], ["; ", "; "]];
  const COLON = ZH ? ": " : "：";

  // English fixed text is ordinary words, so a pattern with little of it ("Run {}") may only capture short values.
  // "Run {}" must not fire on someone's own "Run monthly reports": without punctuation of ours, only single words,
  // lists of them and texts from the table count as values.
  // A pattern that opens with its own label ("Reason: {}") is ours as well.
  const safe = (p, m) => !ZH || p.fixed >= 12 || /^[A-Z][^{}]*: $/.test(p.parts[0]) || m.slice(1).every((g, i) => own(p.parts, i) || !/\s/.test(g)
    || exact.has(g.trim()) || (/[:·(“×]/.test(p.parts.join("")) ? g.length <= 24 : /^\S+(?:, \S+)*$/.test(g)));
  // A value in “quotes”, or before the double space of a "  (note)" / "  <!-- note -->", is somebody's own text
  const own = (parts, i) => parts[i].endsWith("“") || /^ {2}[(<（]/.test(parts[i + 1]);

  function matchPattern(core, allowed, known) {
    for (const p of patterns) {
      const { parts, v, re } = p;
      // Check the fixed text first, so several placeholders never backtrack over a long string
      if (!core.startsWith(parts[0]) || !core.endsWith(parts[parts.length - 1])) continue;
      if (!parts.every((x) => core.includes(x)) || !allowed(parts)) continue;
      const m = core.match(re);
      if (!m || !safe(p, m) || (known && !m.slice(1).every((g) => exact.has(g)))) continue;
      let i = 0;
      return v.replace(/\{\}/g, () => {
        const g = m[++i] ?? "";
        return own(parts, i - 1) ? exact.get(g) ?? g : tr(g);
      });
    }
    return null;
  }
  function split(core, sep, join) {
    const parts = core.split(sep), done = [];
    let changed = false;
    for (let i = 0, j; i < parts.length; i = j) {
      // a text from the table may contain the separator itself: take the longest run of parts that is one
      for (j = Math.min(parts.length, i + 4); j > i + 1 && !exact.has(parts.slice(i, j).join(sep)); j--);
      const one = parts.slice(i, j).join(sep), t = tr(one);
      changed = changed || t !== one;
      done.push(t);
    }
    return changed ? done.join(join) : null;
  }
  function trCore(core) {
    if (exact.has(core)) return exact.get(core);
    const lead = PUNCT[core[0]];                 // punctuation left next to inline bold or code
    const strip = () => lead + tr(core.slice(1).trimStart());
    if (lead && (core[0] === ":" || core[0] === "：" || !HAN.test(core))) return strip();
    if ((!ZH && !HAN.test(core)) || core.length > 4000) return core;
    // Fixed prefixes: log time and level, checkboxes, icons
    const px = core.match(/^(\d\d:\d\d:\d\d(?: [A-Z]+ +[\w.]+ ·)? |(?:WARNING|ERROR) |\w+(?:Error|Exit): |\[[ x]\] |⚠️ ?|✅ ?|✓ |📍 ?)([\s\S]+)$/u);
    if (px) return px[1] + tr(px[2]);
    const long = core.length > 400;              // long text: only patterns with enough fixed text, to leave prose alone
    const solid = (parts) => !long || parts.join("").length >= (ZH ? 16 : 4);
    // Several sentences joined together: split first, then translate each. Only a pattern that contains the
    // separator itself may match the whole string before that.
    const sep = SEPS.find(([x]) => core.includes(x));
    if (sep) {
      const t = matchPattern(core, (parts) => solid(parts) && parts.some((x) => x.includes(sep[0])))
        ?? matchPattern(core, solid, true)       // "Label: {}" around a whole text from the table that contains the separator
        ?? split(core, sep[0], sep[1]);
      if (t !== null) return t;
    }
    const whole = matchPattern(core, solid);
    if (whole !== null) return whole;
    if (core.includes(" · ")) { const t = split(core, " · ", " · "); if (t !== null) return t; }
    const lc = core.match(/^(.+?)(:?) (\d[\d.]*%?)$/);  // "label 3", "label: 3"
    if (lc && exact.has(lc[1])) return exact.get(lc[1]) + lc[2] + " " + lc[3];
    // Issue types in a statistics table: only the part of "Removed repetition: {}" before the colon is left
    const head = patterns.find(({ parts }) => parts[0] === core + COLON);
    if (head) return head.v.split("{}")[0].replace(/[:：]\s*$/, "");
    if (core.startsWith("· ")) return "· " + tr(core.slice(2));
    return lead && !ZH ? strip() : core;
  }
  function tr(text) {
    if (!text || !NEEDS.test(text)) return text;
    const [, pre, core, post] = text.match(/^(\s*)([\s\S]*?)(\s*)$/);
    return pre + trCore(core) + post;
  }
  window.tr = tr;

  const btn = document.getElementById("lang-btn");
  if (btn) {
    btn.textContent = ZH ? "EN" : "中文";
    btn.onclick = () => {
      if (typeof state !== "undefined" && state.dirty && !window.confirm("You have unsaved changes. Switch language anyway?")) return;
      if (typeof state !== "undefined") state.dirty = false;
      window.setLang(ZH ? "en" : "zh");
    };
  }

  const SKIP = "textarea, pre, code, .no-i18n, [contenteditable]";
  const ATTRS = ["placeholder", "title", "aria-label"];
  function skip(el) { return el && el.closest && el.closest(SKIP); }
  function translateAttrs(el) {
    for (const a of ATTRS) { const v = el.getAttribute(a); if (v && NEEDS.test(v)) { const t = tr(v); if (t !== v) el.setAttribute(a, t); } }
  }
  function walk(root) {
    if (root.nodeType === 3) {
      if (!skip(root.parentElement)) { const t = tr(root.nodeValue); if (t !== root.nodeValue) root.nodeValue = t; }
      return;
    }
    if (root.nodeType !== 1) return;
    if (skip(root)) { if (root.matches("textarea")) translateAttrs(root); return; }   // leave the text, translate the hint
    translateAttrs(root);
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n;
    while ((n = tw.nextNode())) {
      if (n.nodeType === 1) {
        if (!n.matches(".no-i18n")) translateAttrs(n);
      } else if (NEEDS.test(n.nodeValue) && !skip(n.parentElement)) {
        const t = tr(n.nodeValue); if (t !== n.nodeValue) n.nodeValue = t;
      }
    }
  }
  // Stop observing while translating, so our own changes don't trigger the observer again
  const OPTS = { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS };
  const obs = new MutationObserver((muts) => {
    obs.disconnect();
    try {
      for (const m of muts) {
        if (m.type === "characterData") walk(m.target);
        else if (m.type === "attributes") { if (m.target.nodeType === 1 && !skip(m.target)) translateAttrs(m.target); }
        else m.addedNodes.forEach(walk);
      }
    } finally {
      obs.observe(document.body, OPTS);
    }
  });
  const start = () => {
    document.title = tr(document.title);
    walk(document.body);
    obs.observe(document.body, OPTS);
  };
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
  const c = window.confirm.bind(window), a = window.alert.bind(window), p = window.prompt.bind(window);
  window.confirm = (msg) => c(tr(String(msg)));
  window.alert = (msg) => a(tr(String(msg)));
  window.prompt = (msg, d) => p(tr(String(msg)), d);
})();
