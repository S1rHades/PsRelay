// The menus in another language (v2.40). The page is written in English;
// this puts each phrase from words.js in its place as it appears, before it is
// drawn. In English none of it runs. A phrase without a translation stays English.
(function () {
  const CODES = ["en", "fr", "de", "ar"], ATTRS = ["aria-label", "title", "placeholder"];
  const NUM = /(?<![A-Za-uw-z])\d+(?:[.,:]\d+)*/g; // not the 5 in PS5; the one in v2.40 counts
  const LOC = { fr: "fr", de: "de", ar: "ar-u-nu-latn" };
  let code = "en", exact = null, shaped = [], known = new Map();
  const src = new Map(); // text node, or element for its attributes -> { of, to }

  function learn(col) {
    exact = new Map(); shaped = []; known = new Map();
    for (const line of WORDS.split("\n")) {
      const cells = line.split("|"); if (cells.length < CODES.length) continue;
      const nums = cells[0].match(NUM) || [];
      // Each number in the translation points at the same number in the English.
      const out = cells[col].replace(NUM, (n) => { const i = nums.indexOf(n); return i < 0 ? n : `\u0001${i}\u0002`; });
      if (!cells[0].includes("{}")) { exact.set(cells[0].replace(NUM, "#"), out); continue; }
      const parts = cells[0].replace(NUM, "\u0001").split(/(\{\}|\u0001)/);
      shaped.push({ size: cells[0].length, out,
        kinds: parts.filter((p) => p === "{}" || p === "\u0001"),
        re: new RegExp(`^${parts.map((p) => (p === "{}" ? "(.+?)" : p === "\u0001" ? "(\\d+(?:[.,:]\\d+)*)" : p.replace(/[.*+?^$()|[\]\\{}]/g, "\\$&"))).join("")}$`, "s") });
    }
    shaped.sort((a, b) => b.size - a.size); // the most exact shape first
  }
  function fill(out, nums, texts) {
    let i = 0;
    return out.replace(/\{(\d?)\}/g, (_, n) => texts[n ? n - 1 : i++]).replace(/\u0001(\d+)\u0002/g, (_, n) => nums[n]);
  }
  function say(t, deep = 0) {
    const hit = exact.get(t.replace(NUM, "#"));
    if (hit !== undefined) return fill(hit, t.match(NUM) || [], []);
    if (deep < 3) for (const s of shaped) {
      const m = s.re.exec(t); if (!m) continue;
      const nums = [], texts = [];
      s.kinds.forEach((k, i) => (k === "{}" ? texts.push(say(m[i + 1], deep + 1)) : nums.push(m[i + 1])));
      return fill(s.out, nums, texts);
    }
    return t;
  }
  function tr(raw) {
    const t = raw.trim().replace(/[ \t\r\n]+/g, " "); // not the spaces that keep a name in one piece
    if (!exact || !/[A-Za-z]/.test(t)) return raw;
    let to = known.get(t);
    if (to === undefined) { if (known.size > 4000) known.clear(); known.set(t, (to = say(t))); }
    return to === t ? raw : raw.match(/^\s*/)[0] + to + raw.match(/\s*$/)[0];
  }

  function text(n) {
    const was = src.get(n), v = n.nodeValue; if (was && was.to === v) return;
    const to = tr(v); if (to === v) { if (was) src.delete(n); return; }
    src.set(n, { of: v, to }); n.nodeValue = to;
  }
  function attrs(el) {
    for (const a of ATTRS) {
      const v = el.getAttribute(a); if (!v) continue;
      const all = src.get(el) || {}; if (all[a] && all[a].to === v) continue;
      const to = tr(v); if (to === v) continue;
      all[a] = { of: v, to }; src.set(el, all); el.setAttribute(a, to);
    }
  }
  function walk(root) {
    if (root.nodeType === 3) return text(root);
    if (root.nodeType !== 1) return;
    attrs(root);
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    for (let n = w.nextNode(); n; n = w.nextNode()) (n.nodeType === 3 ? text : attrs)(n);
  }
  const eye = new MutationObserver((list) => {
    for (const m of list) {
      if (m.type === "characterData") text(m.target);
      else if (m.type === "attributes") attrs(m.target);
      else m.addedNodes.forEach(walk);
    }
    if (src.size > 3000) for (const n of src.keys()) if (!n.isConnected) src.delete(n);
  });

  function set(next) {
    next = CODES.includes(next) ? next : "en"; if (next === code) return;
    eye.disconnect();
    for (const [n, s] of src) { // back to the page's own English first
      if (n.nodeType === 3) { if (n.nodeValue === s.to) n.nodeValue = s.of; } else for (const a in s) if (n.getAttribute(a) === s[a].to) n.setAttribute(a, s[a].of);
    }
    src.clear(); exact = null; code = next;
    document.documentElement.lang = code; document.documentElement.dir = code === "ar" ? "rtl" : "ltr";
    if (code === "en") return;
    learn(CODES.indexOf(code)); walk(document.body);
    eye.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  }
  // One clock (v2.41): 12 or 24 hours as Windows or the TV is set, "7:55 PM" or "19:55".
  let h24 = null;
  const clock24 = () => h24 ?? !new Intl.DateTimeFormat([], { hour: "numeric" }).resolvedOptions().hour12;
  const time = (d) => d.toLocaleTimeString(LOC[code] || [], clock24() ? { hour: "2-digit", minute: "2-digit", hourCycle: "h23" } : { hour: "numeric", minute: "2-digit", hour12: true });
  const hour = (h) => (clock24() ? `${String(h).padStart(2, "0")}:00` : new Date(2000, 0, 1, h).toLocaleTimeString(LOC[code] || [], { hour: "numeric", hour12: true }));
  window.LANG = { set, time, hour, clock: (v) => { h24 = typeof v === "boolean" ? v : null; }, tr: (t) => tr(t), code: () => code, rtl: () => code === "ar", loc: () => LOC[code] || [],
    NAMES: [["en", "English"], ["fr", "Français"], ["de", "Deutsch"], ["ar", "العربية"]] };
})();
