// Screen test: opens the UI in its built-in mock (index.html#mock) at laptop
// and Android TV size, walks to each screen with the keyboard (the same keys
// the controller sends) and checks two things a person sees at once:
//   1. the focused item is fully on screen and not under the prompt bar;
//   2. the open page's buttons sit inside the screen (TV: inside the safe area);
//   3. on TV, no visible text is under 24 px (v2.13).
// Run: node tests/ui/screens.js   (needs Playwright + Chromium; CI installs them)
// UI_LANG=ar node tests/ui/screens.js checks the same screens in Arabic (fr and de too).
const { chromium } = require("playwright");
const path = require("path");

const URL = "file://" + path.resolve(__dirname, "../../psrelay/ui/web/index.html").replace(/\\/g, "/");
const UI_LANG = process.env.UI_LANG || ""; // fr, de or ar: the same screens in that language
const SWAP = UI_LANG === "ar" ? { ArrowLeft: "ArrowRight", ArrowRight: "ArrowLeft" } : {}; // it runs from right to left
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Each screen: how to get there. `answer: false` leaves the home-network question open; `q`: more of the mock's switches.
const SUMMARY = (page) => page.evaluate(() => { const s = window.__mockSessions()[0]; s.ending = { kind: "normal", title: "You ended the stream" }; PSR.onEvent({ type: "debrief", summary: s }); });
// Down to a setting, by its key: its name changes with the language.
async function toRow(k, page, key) {
  for (let i = 0; i < 40 && !(await page.evaluate((x) => { const r = document.querySelector(".focused")._row; return !!r && r.key === x; }, key)); i++) await k("ArrowDown");
  if (!(await page.evaluate((x) => ((document.querySelector(".focused") || {})._row || {}).key === x, key))) throw new Error(`no row ${key} on this page`);
}
// Settings, PSRelay, down to a row, then one thing on the page it opens.
async function helpPage(k, page, row, then) {
  await k("t"); await k("Enter"); await k("ArrowDown", 4); await k("Enter");
  await toRow(k, page, row);
  await k("Enter");
  if (then) { await page.evaluate((id) => NAV.setFocus(document.querySelector(id)), then); await k("Enter"); }
}
// Settings, Smoothness, down to a row and into it.
async function smoothPage(k, page, row) {
  await k("t"); await k("Enter"); await k("ArrowDown"); await k("Enter");
  await toRow(k, page, row);
  await k("Enter");
}
const HIT = async (page, sel) => { await page.evaluate((x) => NAV.setFocus(document.querySelector(x), { instant: true }), sel); await page.keyboard.press("Enter"); await sleep(700); };
const SCREENS = {
  "home network question": { answer: false, go: async () => {} },
  welcome: { answer: false, q: "&noconsoles&nohist", go: async () => {} },
  home: { go: async () => {} },
  "home, last stream": { go: async (k) => { await k("ArrowDown"); } },
  "home, no streams": { q: "&nohist", go: async () => {} },
  "your PS5s": { go: async (k) => { await k("ArrowUp"); } },
  "your PS5s, last row": { go: async (k) => { await k("ArrowUp"); await k("ArrowDown", 6); } },
  "PS5 options": { go: async (k) => { await k("ArrowUp"); await k("s"); } },
  pairing: { go: async (k) => { await k("ArrowUp"); await k("ArrowDown", 2); await k("Enter"); } },
  settings: { go: async (k) => { await k("t"); await k("Enter"); } },
  "settings, picture, last row": { go: async (k) => { await k("t"); await k("Enter", 2); await k("ArrowDown", 12); } },
  "settings, smoothness": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown"); await k("Enter"); } },
  "settings, controller": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 2); await k("Enter"); } },
  "controller test": { nofocus: true /* every press lights the drawing instead */, go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 2); await k("Enter"); await sleep(300); await k("ArrowDown"); await k("Enter"); await sleep(900); } },
  "your controllers": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 2); await k("Enter"); await sleep(300); await k("ArrowDown", 2); await k("Enter"); } },
  "settings, controller, last row": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 2); await k("Enter"); await sleep(300); await k("ArrowDown", 16); } },
  "help": { go: async (k, page) => { await helpPage(k, page, "help"); } },
  "help, blurry": { go: async (k, page) => { await helpPage(k, page, "help", "#gh-blurry"); } },
  "help, won't connect": { go: async (k, page) => { await helpPage(k, page, "help", "#gh-link"); } },
  "help, what your PS5 needs": { go: async (k, page) => { await helpPage(k, page, "help", "#gh-needs"); } },
  "help, away from home": { go: async (k, page) => { await helpPage(k, page, "help", "#gh-away"); } },
  "help, messages": { go: async (k, page) => { await helpPage(k, page, "help", "#gh-msgs"); } },
  "overlay": { pc: true, go: async (k, page) => { await smoothPage(k, page, "overlay"); await k("Enter"); } },
  "control center buttons": { pc: true, go: async (k, page) => { await smoothPage(k, page, "cc_buttons"); } },
  "control center buttons, choose": { pc: true, go: async (k, page) => { await smoothPage(k, page, "cc_buttons"); await k("Enter"); } },
  "about": { go: async (k, page) => { await helpPage(k, page, "about"); } },
  "what's new": { go: async (k, page) => { await helpPage(k, page, "about", "#gb-news"); } },
  "button mapping": { go: async (k, page) => { await k("t"); await k("Enter"); await k("ArrowDown", 2); await k("Enter"); await toRow(k, page, "mapping"); await k("Enter"); await sleep(300); await page.evaluate(() => PSR.onEvent({ type: "remap_found", button: "l2" })); await sleep(300); } },
  "settings, PSRelay, last row": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 4); await k("Enter"); await k("ArrowDown", 22); } },
  "background picker, last": { go: async (k, page) => { await k("t"); await k("Enter"); await k("ArrowDown", 3); await k("Enter"); await toRow(k, page, "background"); await k("Enter"); await k("ArrowDown", 2); await k("ArrowRight", 3); if (!(await page.evaluate(() => document.querySelector(".focused").dataset.bg === "black"))) throw new Error("the picker did not open on its last tile"); } },
  "settings, look": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 3); await k("Enter"); await k("ArrowDown", 6); } },
  "settings, look, last row": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 3); await k("Enter"); await k("ArrowDown", 14); } },
  "settings, last page in the list": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 4); } },
  "bitrate it learned": { q: "&learned", go: async (k, page) => { await smoothPage(k, page, "learned"); } },
  "HDR off in Windows": { pc: true, q: "&hdr=off", go: async (k, page) => { await k("t"); await k("Enter", 2); await toRow(k, page, "hdr_mode"); await k("ArrowRight"); } },
  "report saved": { pc: true, go: async (k, page) => { await helpPage(k, page, "diagnostics"); await sleep(2500); } },
  "defaults restored": { go: async (k, page) => { await helpPage(k, page, "reset"); await sleep(300); await HIT(page, "#cf-yes"); } },
  keyboard: { go: async (k, page) => { await k("ArrowUp"); await k("s"); await HIT(page, "#opt-rename"); await k("ArrowDown"); } },
  "stream history, one minute": { go: async (k) => { await k("ArrowDown"); await k("Enter"); await sleep(300); await k("ArrowRight"); await k("ArrowUp"); } },
  "stream history, compared": { go: async (k) => { await k("ArrowDown"); await k("Enter"); await sleep(300); await k("ArrowDown", 2); await k("t"); await k("ArrowUp", 2); } },
  "stream history, month": { go: async (k) => { await k("ArrowDown"); await k("Enter"); await sleep(300); await k("e"); } },
  "stream history, totals": { go: async (k) => { await k("ArrowDown"); await k("Enter"); await sleep(300); await k("q"); await k("ArrowDown"); } },
  "stream history, last": { go: async (k) => { await k("ArrowDown"); await k("Enter"); await sleep(300); await k("ArrowDown", 8); } },
  connecting: { go: async (k, page) => { await k("Enter"); await sleep(1200); } },
  "connect failed": { go: async (k, page) => { await k("Enter"); await sleep(2500); await page.evaluate(() => PSR.onEvent({ type: "watchdog", state: "failed", reason: "The PS5 did not answer", ending: { kind: "error", title: "Couldn't reach Living Room PS5" } })); } },
  reconnecting: { go: async (k, page) => { await k("Enter"); await sleep(700); await page.evaluate(() => { PSR.onEvent({ type: "stream_mode", on: true }); PSR.onEvent({ type: "watchdog", state: "recovering", reason: "The network went quiet for 4 s", retry_in: 7, recoveries: 1, played_s: 1380, recent_mbps: Array.from({ length: 60 }, (_, i) => 24 + 4 * Math.sin(i / 5)) }); }); } },
  // v2.51: a try that failed before any picture, the PS5's login PIN, and a short stream far under its aim.
  "trying again": { go: async (k, page) => { await k("Enter"); await sleep(700); await page.evaluate(() => PSR.onEvent({ type: "watchdog", state: "recovering", played: false, reason: "Your PS5 took too long to send its details", retry_in: 4, recoveries: 1 })); await sleep(300);
    await page.evaluate(() => PSR.onEvent({ type: "watchdog", state: "starting", played: false, reason: "", recoveries: 1 })); if (!/took too long/.test(await page.textContent("#conn-text"))) throw new Error("the reason went when the next try began"); } },
  "login PIN": { pc: true, q: "&pin", go: async (k, page) => { await k("Enter"); await sleep(3000); await k("Enter", 2); if ((await page.evaluate(() => document.querySelector("#osk-preview").textContent)) !== "••") throw new Error("Enter should type on the on-screen keys");
    await k("5", 1); await k("6", 1); await k("Enter"); await sleep(300); if (await page.evaluate(() => { const l = NAV.top(); return l.root.id === "osk" && document.querySelector("#osk-preview").textContent.length === 4; })) throw new Error("Enter after typing should be Done"); } },
  "summary, short": { pc: true, go: async (k, page) => { await page.evaluate(() => { const s = window.__mockSessions()[1]; Object.assign(s, { played_s: 240, grade: "Short", ending: { kind: "normal", title: "You ended the stream" } }); const t = s.timeline; for (const x of ["mbps", "aim", "fps", "rtt", "lost"]) t[x] = t[x].slice(0, 4); t.marks = []; t.mbps = t.mbps.map((v) => v / 3); t.aim = t.aim.map(() => 39); PSR.onEvent({ type: "debrief", summary: s }); }); } },
  summary: { go: async (k, page) => { await SUMMARY(page); } },
  // v2.39: the pop-ups and questions one step further in.
  "log question": { go: async (k, page) => { await SUMMARY(page); await sleep(700); await k("Escape"); await sleep(400); } },
  "remove a PS5": { go: async (k, page) => { await k("ArrowUp"); await k("s"); await HIT(page, "#opt-remove"); } },
  "rename a PS5": { go: async (k, page) => { await k("ArrowUp"); await k("s"); await HIT(page, "#opt-rename"); } },
  "sign in": { go: async (k, page) => { await k("ArrowUp"); await HIT(page, "#ps5-psn"); } },
  "choose your PS5": { q: "&psn", go: async (k, page) => { await k("ArrowUp"); await HIT(page, "#ps5-add"); await sleep(2200); } },
  "rest mode help": { go: async (k, page) => { await k("Enter"); await sleep(2500); await page.evaluate(() => PSR.onEvent({ type: "watchdog", state: "failed", reason: "The PS5 did not answer", ending: { kind: "error", title: "Couldn't reach Living Room PS5" } })); await sleep(700); await HIT(page, "#conn-rest"); } },
  "summary, all numbers": { go: async (k, page) => { await SUMMARY(page); await sleep(400); await k("s"); } },
};

// Screens known to fail today, fixed in a later release. Each entry names
// the release that fixes it; the test fails if one of them starts passing
// (so the list can't go stale) or if any other screen fails.
const KNOWN = {};

async function check(page, tv) {
  return page.evaluate((tv) => {
    const out = [];
    const vw = innerWidth, vh = innerHeight;
    const z = parseFloat(getComputedStyle(document.body).zoom) || 1;
    const css = getComputedStyle(document.body);
    const sx = tv ? (parseFloat(css.getPropertyValue("--safe-x")) || 0) * z : 0;
    const sy = tv ? (parseFloat(css.getPropertyValue("--safe-y")) || 0) * z : 0;
    const bar = document.getElementById("prompts");
    // getBoundingClientRect is already in screen pixels (zoom included);
    // the safe-area variables are CSS pixels inside the zoomed body.
    const barTop = bar && bar.offsetParent !== null ? bar.getBoundingClientRect().top : vh;
    const box = (e) => { const r = e.getBoundingClientRect(); return { l: r.left, t: r.top, r: r.right, b: r.bottom }; };
    const f = document.querySelector(".focused");
    if (!f) out.push("nothing is focused");
    else {
      const r = box(f);
      if (r.t < 0 || r.l < 0 || r.r > vw + 1 || r.b > vh + 1) out.push(`focused “${(f.textContent || f.id).trim().slice(0, 30)}” is off screen`);
      else if (r.b > barTop + 1) out.push(`focused “${(f.textContent || f.id).trim().slice(0, 30)}” is under the prompt bar`);
      else {
        // v2.23: also not cut off by a row or list that scrolls (or clips) around it.
        for (let e = f.parentElement; e && e !== document.body; e = e.parentElement) {
          const cs = getComputedStyle(e), q = e.getBoundingClientRect();
          const cutX = cs.overflowX !== "visible" && (r.l < q.left - 1 || r.r > q.right + 1);
          const cutY = cs.overflowY !== "visible" && (r.t < q.top - 1 || r.b > q.bottom + 1);
          if (cutX || cutY) { out.push(`focused “${(f.textContent || f.id).trim().slice(0, 30)}” is cut off by its ${e.id || e.className.split(" ")[0]}`); break; }
        }
      }
    }
    // v2.39: the focus ring follows the item's corners and nothing cuts it; no words or
    // values stick out of their row or box.
    if (f) {
      const b = getComputedStyle(f, "::before"), z2 = f.getBoundingClientRect().width / f.offsetWidth || 1, out2 = -(parseFloat(b.top) || 0);
      const own = parseFloat(getComputedStyle(f).borderTopLeftRadius);
      if (b.content !== "none" && out2 > 0 && own < f.offsetHeight / 2 - 1 && Math.abs(parseFloat(b.borderTopLeftRadius) - own - out2) > 1.5) out.push("the focus ring's corners don't follow its item");
      const r = f.getBoundingClientRect(), o = out2 * z2;
      for (let e = f.parentElement; e && e !== document.body && b.content !== "none"; e = e.parentElement) {
        if (getComputedStyle(e).overflowX === "visible" && getComputedStyle(e).overflowY === "visible") continue;
        const q = e.getBoundingClientRect();
        if (r.left - o < q.left - 1 || r.right + o > q.right + 1 || r.top - o < q.top - 1 || r.bottom + o > q.bottom + 1) { out.push(`the focus ring is cut by ${e.id || e.className.split(" ")[0]}`); break; }
      }
    }
    const spill = new Set();
    for (const row of document.querySelectorAll(".row, .ps5-card, .bg-tile, .next-tile")) {
      const q = row.getBoundingClientRect(); if (!q.width || !row.offsetParent) continue;
      for (const e of row.querySelectorAll("*")) {
        const r = e.getBoundingClientRect(); if (!r.width || e.closest("svg svg, .sr") || getComputedStyle(e).visibility === "hidden") continue;
        if (r.right > q.right + 1.5 || r.left < q.left - 1.5) { spill.add(`${(row.textContent || row.id).trim().slice(0, 24)}`); break; }
      }
    }
    if (spill.size) out.push(`sticks out of its row: ${[...spill].slice(0, 4).join("; ")}`);
    const open = [...document.querySelectorAll(".modal.show")].pop();
    if (open) {
      for (const b of open.querySelectorAll(".btn, button")) {
        if (!b.offsetParent) continue;
        const r = box(b);
        if (r.r - r.l < 2) continue;
        // 12 px slack: the focused button is drawn slightly larger.
        const t = 12;
        if (r.t < sy - t || r.l < sx - t || r.r > vw - sx + t || r.b > vh - sy + t) out.push(`button “${b.textContent.trim().slice(0, 30)}” is outside the ${tv ? "safe area" : "screen"}`);
      }
    }
    // v2.40: nothing sticks out of its own box, and no words end in "…".
    for (const card of document.querySelectorAll(".row, .btn, .n-tile, .seg, .ps5-card, .rec, .vs, .g-tile, .g-ctrl, .set-cat, .ctl")) {
      if (!card.offsetParent || card.closest(".hero-next")) continue;
      const c = box(card), words = card.textContent.trim().slice(0, 30);
      if (c.r < 0 || c.l > vw || c.t > vh || c.b < 0) continue;
      const over = [...card.querySelectorAll("*")].find((e) => { if (!e.getClientRects().length || +getComputedStyle(e).opacity === 0) return false; const r = box(e); return r.r > r.l && (r.r > c.r + 2 || r.l < c.l - 2) && !e.closest(".focus-ring, [aria-hidden=true]"); });
      if (over) out.push(`“${words}” has something sticking out (${over.tagName.toLowerCase()}.${over.getAttribute("class") || ""})`);
      if (card.closest(".guide") && [...card.querySelectorAll("*")].some((e) => getComputedStyle(e).overflow === "hidden" && (e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1))) out.push(`“${words}” is cut short`);
    }
    // v2.39: no words of the open page hide under its buttons or past its end.
    if (open) {
      const walk = document.createTreeWalker(open, NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        const e = n.parentElement; if (!n.textContent.trim() || !e.offsetParent || e.closest(".btn, svg, [aria-hidden=true], .set-panels, #ps5-list, .h-list, .mp-rows, .mp-pick")) continue;
        const range = document.createRange(); range.selectNodeContents(n);
        const r = range.getBoundingClientRect(); if (!r.width) continue;
        const at = document.elementFromPoint(r.left + Math.min(20, r.width / 2), r.bottom - 4), q = open.getBoundingClientRect();
        if ((at && at.closest(".btn, .actions") && !e.closest(".btn, .actions")) || r.bottom > Math.min(vh, q.bottom) + 1) { out.push(`“${n.textContent.trim().slice(0, 30)}” is hidden under the buttons or the page's end`); break; }
      }
    }
    const cards = [...document.querySelectorAll(".pcard")].filter((c) => c.offsetParent && c.lastElementChild.getBoundingClientRect().bottom > c.getBoundingClientRect().bottom - 4);
    if (cards.length) out.push(`“${cards[0].textContent.trim().slice(0, 30)}” doesn't fit its card`);
    // v2.13: on TV no visible text is under 24 screen px (12 sp at 1080p).
    if (tv) {
      const small = new Set();
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let n = w.nextNode(); n; n = w.nextNode()) {
        const e = n.parentElement;
        if (!n.textContent.trim() || !e || !e.offsetParent || e.closest("svg, .glyph, [aria-hidden=true]")) continue;
        const r = e.getBoundingClientRect(); if (r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) continue;
        const px = parseFloat(getComputedStyle(e).fontSize) * z;
        if (px < 23.5) small.add(`${n.textContent.trim().slice(0, 24)} (${Math.round(px)} px)`);
      }
      if (small.size) out.push(`text under 24 px: ${[...small].slice(0, 4).join("; ")}`);
    }
    return out;
  }, tv);
}

(async () => {
  const browser = await chromium.launch();
  const fails = [], fixed = [];
  // v2.23: a small laptop window that isn't maximised (960 x 600 less the title bar) too.
  // v2.53: and full screen on a 1920 x 1200 laptop at 150%, where rows are at their narrowest.
  for (const [tv, small, laptop] of [[false, false], [false, true], [true, false], [false, false, true]]) {
    for (const [name, s] of Object.entries(SCREENS)) {
      if (tv && s.pc) continue; // Windows only
      if (laptop && !/^(settings|stream history|summary|background|your PS5s)/.test(name)) continue;
      const page = await browser.newPage({ viewport: tv ? { width: 1920, height: 1080 } : small ? { width: 960, height: 570 } : laptop ? { width: 1280, height: 800 } : { width: 1536, height: 960 } });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(URL + (tv ? "?tv" : "?pc") + (UI_LANG ? `&lang=${UI_LANG}` : "") + (s.q || "") + "#mock");
      await sleep(1300);
      const k = async (key, n = 1) => { for (let i = 0; i < n; i++) { await page.keyboard.press(SWAP[key] || key); await sleep(220); } };
      if (s.answer !== false) { await k("Enter"); await sleep(500); }
      await s.go(k, page);
      await sleep(500);
      // The ring glides to its item: measure it once it's there, however slow this computer is.
      await page.waitForFunction(() => { const f = document.querySelector(".focused"); return !f || !f.getAnimations({ subtree: true }).some((x) => x.effect.pseudoElement === "::before" && x.effect.getComputedTiming().iterations < 9 && x.playState === "running"); }, null, { timeout: 3000 }).catch(() => {});
      const probs = [...errors.map((e) => "script error: " + e), ...(await check(page, tv)).filter((x) => !(s.nofocus && x === "nothing is focused"))];
      const id = (tv ? "tv:" : small ? "small:" : laptop ? "laptop:" : "pc:") + name;
      if (KNOWN[id]) { if (!probs.length) fixed.push(`${id} now passes; remove it from KNOWN (${KNOWN[id]})`); }
      else if (probs.length) fails.push(`${id}: ${probs.join("; ")}`);
      console.log(`${probs.length ? (KNOWN[id] ? "known" : "FAIL ") : "ok   "} ${id}${probs.length ? " - " + probs.join("; ") : ""}`);
      await page.close();
    }
  }
  // Walks: D-pad paths that must land where the player expects (v2.9, H1/H3).
  const WALKS = [
    ["Home opens on Connect", [], "btn-connect"],
    ["Up opens Your PS5s on the one in use", ["ArrowUp"], "ps5-0"],
    ["Circle there returns to Connect", ["ArrowUp", "Escape"], "btn-connect"],
    ["Picking another PS5 lands on Connect", ["ArrowUp", "ArrowRight", "Enter"], "btn-connect"],
    ["Down and Up go to the last stream and back", ["ArrowDown", "ArrowUp"], "btn-connect"],
    ["Settings opens on the setting you left", ["t", "Enter", "ArrowDown", "Enter", "ArrowDown", "Escape", "Escape", "Enter"], "smooth-1"],
    ["Circle in Settings goes to the list, then home", ["t", "Enter", "Enter", "Escape", "Escape"], "gear-icon"],
  ];
  for (const tv of [false, true]) {
    for (const [name, keys, want] of WALKS) {
      const page = await browser.newPage({ viewport: tv ? { width: 1920, height: 1080 } : { width: 1536, height: 960 } });
      await page.goto(URL + (tv ? "?tv" : "?pc") + "#mock");
      await sleep(1300);
      await page.keyboard.press("Enter");
      await sleep(500);
      for (const key of keys) { await page.keyboard.press(SWAP[key] || key); await sleep(230); }
      const id = await page.evaluate(() => { const f = document.querySelector(".focused"); return f ? f.id || f.dataset.stream : ""; });
      const ok = id === want;
      const tag = (tv ? "tv:" : "pc:") + "walk: " + name;
      console.log(`${ok ? "ok   " : "FAIL "} ${tag}${ok ? "" : ` - focus ended on ${id}`}`);
      if (!ok) fails.push(`${tag}: focus ended on ${id}`);
      await page.close();
    }
  }
  // The log question comes once, after a stream: on the TV, which has no
  // summary page, as soon as the stream has ended. And Play again never
  // wakes another PS5 than the one the stream was on.
  const check1 = async (name, tv, run) => {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
    await page.goto(URL + (tv ? "?tv" : "?pc") + "#mock"); await sleep(1300);
    await page.keyboard.press("Enter"); await sleep(500);
    const ok = await run(page);
    console.log(`${ok ? "ok   " : "FAIL "} ${name}`);
    if (!ok) fails.push(name);
    await page.close();
  };
  const shown = (page, id) => page.evaluate((id) => document.querySelector(id).classList.contains("show"), id);
  await check1("tv: asks about logs after the first stream", true, async (page) => {
    const before = await shown(page, "#modal-consent");
    await page.evaluate(() => { PSR.onEvent({ type: "stream_mode", on: true }); PSR.onEvent({ type: "stream_mode", on: false }); PSR.onEvent({ type: "watchdog", state: "stopped", reason: "Stream ended" }); });
    await sleep(700);
    return !before && await shown(page, "#modal-consent");
  });
  await check1("pc: Play again on a PS5 that's gone starts nothing", false, async (page) => {
    await page.evaluate(() => { const s = window.__mockSessions()[0]; s.console = "Old name"; s.ending = { kind: "normal" }; PSR.onEvent({ type: "debrief", summary: s }); });
    await sleep(500); await page.keyboard.press(SWAP.ArrowRight || "ArrowRight"); await sleep(250); await page.keyboard.press("Enter"); await sleep(700);
    return !(await shown(page, "#modal-debrief")) && !(await shown(page, "#modal-connect"));
  });
  await check1("pc: L1 and R1 turn the pages of your streams, L2 and R2 sift the list", false, async (page) => {
    const press = async (x) => { await page.keyboard.press(x); await sleep(350); }, on = () => page.evaluate(() => [...document.querySelectorAll(".h-filter .on")].map((x) => x.textContent).join() + document.querySelectorAll("[data-stream]").length);
    await press("ArrowDown"); await press("Enter"); const all = await on(); await press("PageDown"); const home = await on(); await press("PageDown"); const psn = await on(); await press("e"); const month = await on();
    console.log(`      ${[all, home, psn, month]}`);
    return /^List,All/.test(all) && /^List,At home/.test(home) && /^List,PSN/.test(psn) && +home.slice(12) + +psn.slice(8) === +all.slice(8) && month === "Month0";
  });
  await check1("pc: Shift changes the letters and leaves the Space key its name", false, async (page) => {
    const press = async (x) => { await page.keyboard.press(x); await sleep(300); }, keys = () => page.evaluate(() => ['[data-k="q"]', '[data-k=" "]'].map((x) => document.querySelector(`#osk ${x}`).textContent).join());
    await press("ArrowUp"); await press("s"); await HIT(page, "#opt-rename"); const was = await keys(); await page.evaluate(() => document.querySelector('#osk [data-k="SHIFT"]').dispatchEvent(new CustomEvent("confirm", { bubbles: true })));
    return was === "q,Space" && await keys() === "Q,Space";
  });
  // v2.44: the light on the gear goes on to the page where the update waits.
  await check1("pc: a waiting update lights the gear and PSRelay in the list", false, async (page) => {
    const lit = () => page.evaluate(() => ["#gear-icon", '.set-cat[data-cat="system"]'].map((s) => document.querySelector(s).classList.contains("lit")).join());
    const before = await lit();
    await page.evaluate(async () => (await API).check_update()); await sleep(300);
    return before === "false,false" && await lit() === "true,true";
  });
  const saved = (page) => page.evaluate(async () => (await (await API).get_state()).config.stream);
  // v2.48: the mouse. A click chooses, pointing doesn't, and every button hint has something to click.
  const mouse = async (page, sel, o) => { const b = page.locator(sel).first(); await b.scrollIntoViewIfNeeded(); await b.click({ timeout: 3000, ...o }); await sleep(450); };
  const wake = async (page) => { await page.mouse.move(500, 300); await page.mouse.move(560, 340, { steps: 4 }); await sleep(250); };
  const top = (page) => page.evaluate(() => NAV.top().root.id);
  const cat = (page, c) => mouse(page, `.set-cat[data-cat="${c}"]`);
  const rowOf = (page, key) => page.evaluate((k) => "#" + [...document.querySelectorAll("#settings .row, #eng-list .row")].find((r) => r.offsetParent && r._row && r._row.key === k).id, key);
  // The hints that have no visible, reachable button of their own.
  const lost = (page) => page.evaluate(() => {
    const l = NAV.top(); if (l.root.id === "osk") return l.root.querySelector(".m-text") === document.activeElement || l.root.querySelector('[data-ok="1"]').offsetParent ? [] : ["the text field"];
    const p = typeof l.prompts === "function" ? l.prompts(l.focused) : l.prompts || [], out = [];
    const seen = (e) => { if (!e || !e.getClientRects().length) return false; e.scrollIntoView({ block: "nearest" }); const r = e.getBoundingClientRect(), at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!at && (e.contains(at) || at.contains(e)); };
    for (const [g, label] of p) {
      if (["cross", "dpad"].includes(g) || (g === "circle" && l.root.id === "") || label === "Top / Bottom") continue;
      const own = { triangle: "#gear-icon", options: "#full-icon", l1r1: "#h-page, #hero-next span, #gw-next", l2r2: "#h-way" }[g];
      const words = [...l.root.querySelectorAll(".btn, .m-tool")].find((b) => b.textContent.trim() === label || (g === "circle" && /^(Cancel|Not now|Done|Close|Stay on home)$/.test(b.textContent.trim())));
      if (![...l.root.querySelectorAll(g === "l2r2" ? '[data-act="l2"]' : `[data-act="${g}"]`), ...(own ? l.root.querySelectorAll(own) : []), words].some(seen)) out.push(`${g} ${label}`);
    }
    return out;
  });
  for (const small of [false, true]) for (const [name, s] of Object.entries(SCREENS)) {
    if (s.answer === false || UI_LANG) continue;
    const page = await browser.newPage({ viewport: small ? { width: 960, height: 570 } : { width: 1536, height: 960 } });
    await page.goto(URL + "?pc" + (s.q || "") + "#mock"); await sleep(1300);
    const k = async (key, n = 1) => { for (let i = 0; i < n; i++) { await page.keyboard.press(key); await sleep(220); } };
    await k("Enter"); await sleep(500); await s.go(k, page); await sleep(400); await wake(page);
    const said = await lost(page), ring = await page.locator(".focused").count();
    const off = await page.evaluate(() => [...NAV.top().root.querySelectorAll(".m-round, .m-tool")].filter((e) => { const r = e.getBoundingClientRect(); return r.width && (r.left < 0 || r.right > innerWidth + 1); }).map((e) => e.title || e.textContent));
    const bad = [...said.map((x) => `nothing to click for ${x}`), ...(ring ? ["the ring is still there"] : []), ...off.map((x) => `${x} is off screen`)];
    const id = `${small ? "small" : "pc"}:mouse: ${name}`;
    console.log(`${bad.length ? "FAIL " : "ok   "} ${id}${bad.length ? " - " + bad.join("; ") : ""}`);
    if (bad.length) fails.push(`${id}: ${bad.join("; ")}`);
    await page.close();
  }
  if (!UI_LANG) {
    await check1("mouse: one click opens a page, and crossing the list leaves it open", false, async (page) => {
      await wake(page); await mouse(page, "#gear-icon"); await cat(page, "smooth");
      const shown = () => page.evaluate(() => document.querySelector(".set-panel:not([hidden])").dataset.panel), first = await shown();
      for (const c of ["picture", "controls", "look", "system"]) { await page.hover(`.set-cat[data-cat="${c}"]`); await sleep(150); }
      return first === "smooth" && await shown() === "smooth";
    });
    await check1("mouse: Back leaves Settings in one click, a cross and a click outside close a window", false, async (page) => {
      await wake(page); await mouse(page, "#gear-icon"); await cat(page, "system"); await mouse(page, await rowOf(page, "about"));
      const a = await top(page); await mouse(page, "#modal-guide .m-x"); const b = await top(page);
      await mouse(page, await rowOf(page, "about")); await page.mouse.click(8, 500); await sleep(450); const c = await top(page);
      await mouse(page, "#settings .m-back");
      return a === "modal-guide" && b === "settings" && c === "settings" && !(await shown(page, "#settings"));
    });
    await check1("mouse: a stream or a day opens with one click, pointing changes nothing", false, async (page) => {
      await wake(page); await mouse(page, "#last-stream"); await mouse(page, '[data-stream="2"]');
      const say = () => page.evaluate(() => document.querySelector("#h-one").textContent), was = await say();
      await page.hover('[data-stream="1"]'); await sleep(200); const same = await say() === was;
      await mouse(page, "#h-page > span:nth-child(2)"); await mouse(page, ".day.ok, .day.rough");
      return same && await page.locator("#h-page .on").textContent() === "List" && await page.locator("[data-stream]").count() > 0;
    });
    await check1("mouse: the row the words are about is marked, one at a time", false, async (page) => {
      await wake(page); await mouse(page, "#gear-icon"); const seen = [];
      for (const key of ["hdr_mode", "fsr_sharpness"]) { await page.hover(await rowOf(page, key)); await sleep(250); seen.push(await page.evaluate(() => [...document.querySelectorAll("#settings .here")].map((r) => r._row.key).join() + "=" + document.querySelector("#set-side h3").textContent)); }
      return seen.join() === "hdr_mode=HDR,fsr_sharpness=Sharpness";
    });
    await check1("mouse: choices, a list and a slider save what was clicked, and Undo puts it back", false, async (page) => {
      await wake(page); await mouse(page, "#gear-icon"); await cat(page, "picture");
      const first = (await saved(page)).preset, q = await rowOf(page, "preset"), get = async (key) => { await sleep(500); return (await saved(page))[key]; };
      const mbps = await get("bitrate_mbps"); await mouse(page, `${q} .seg > span:nth-child(1)`); const low = await get("bitrate_mbps");
      await mouse(page, '.m-tool[data-act="square"]'); const back = await get("bitrate_mbps");
      await cat(page, "controls"); const v = await rowOf(page, "volume"), l = page.locator(`${v} .m-slide`); await l.scrollIntoViewIfNeeded();
      const b = await l.boundingBox(); await page.mouse.move(b.x + b.width * 0.9, b.y + 10); await page.mouse.down(); await page.mouse.move(b.x + b.width * 0.3, b.y + 90, { steps: 4 }); await page.mouse.up();
      const vol = await get("volume");
      await cat(page, "picture"); const f = await rowOf(page, "fsr_sharpness"), old = await get("fsr_sharpness"); await mouse(page, `${f} .m-drop`); await mouse(page, ".m-menu > div:first-child"); const now = await get("fsr_sharpness");
      console.log(`      ${[first, mbps, low, back, vol, old, now]}`);
      return low !== mbps && back === mbps && vol === 30 && now !== old && !(await page.locator(".m-menu").count());
    });
    await check1("mouse: a PS5's own menu, and a name typed in a text field", false, async (page) => {
      await wake(page); await mouse(page, "#ps5-pill"); await mouse(page, "#ps5-1", { button: "right" });
      const which = await page.locator("#modal-options h2").textContent(); await mouse(page, "#opt-rename");
      await page.keyboard.type("Quest room"); const open = await top(page) === "osk"; await page.keyboard.press("Enter"); await sleep(500);
      return which === "Bedroom PS5" && open && await page.evaluate(async () => (await (await API).get_state()).config.consoles[1].name) === "Quest room";
    });
    await check1("mouse: right-click elsewhere does nothing, and Remove is never the filled button", false, async (page) => {
      await wake(page); await mouse(page, "#gear-icon"); await page.mouse.click(700, 500, { button: "right" }); await sleep(300); const stay = await top(page) === "settings";
      await mouse(page, "#settings .m-back"); await mouse(page, "#ps5-pill"); await mouse(page, "#ps5-0 .m-round.more"); await mouse(page, "#opt-remove"); await page.mouse.move(5, 5); await sleep(300);
      const [yes, no] = await page.evaluate(() => ["#cf-yes", "#cf-no"].map((x) => getComputedStyle(document.querySelector(x)).backgroundColor));
      return stay && yes === no;
    });
    await check1("mouse: the first press brings the ring back and does nothing else", false, async (page) => {
      await wake(page); const off = await page.locator(".focused").count(); await page.keyboard.press("Enter"); await sleep(400);
      const on = await page.locator(".focused").count(), still = !(await shown(page, "#modal-connect")); await page.keyboard.press("Enter"); await sleep(400);
      return off === 0 && on === 1 && still && await shown(page, "#modal-connect");
    });
    await check1("mouse: a shaken table isn't the mouse, a real move is", false, async (page) => {
      await page.mouse.move(500, 300); for (let i = 0; i < 20; i++) await page.mouse.move(500 + (i % 2), 300);
      const calm = await page.evaluate(() => MOUSE.on); await wake(page); return !calm && await page.evaluate(() => MOUSE.on);
    });
    await check1("mouse: the side button closes an open list and stays in Settings", false, async (page) => {
      await wake(page); await mouse(page, "#gear-icon"); await cat(page, "picture"); await mouse(page, `${await rowOf(page, "fsr_sharpness")} .m-drop`);
      const open = await page.locator(".m-menu").count();
      await page.evaluate(() => { const o = { button: 3, bubbles: true, cancelable: true }; document.body.dispatchEvent(new PointerEvent("pointerdown", o)); document.body.dispatchEvent(new MouseEvent("mouseup", o)); });
      await sleep(450); return open === 1 && await page.locator(".m-menu").count() === 0 && await top(page) === "settings";
    });
    await check1("mouse: a letter that can't be in a PIN leaves the cursor where it was", false, async (page) => {
      await wake(page); await page.evaluate(() => { OSK.open({ layout: "pin", value: "1234", max: 8 }); });
      const f = page.locator(".m-text"); await f.click(); await f.evaluate((e) => e.setSelectionRange(2, 2)); await page.keyboard.type("x9");
      return await f.inputValue() === "12934";
    });
    await check1("tv: a pointer never switches the menus to the mouse", true, async (page) => { await wake(page); return !(await page.evaluate(() => MOUSE.on)) && await page.locator(".focused").count() === 1; });
  }
  // v2.43: each press on these pages is saved, also the ones after the first.
  const press = async (page, sel) => { await HIT(page, sel); return saved(page); };
  await check1("pc: every choice on the Overlay page is saved", false, async (page) => {
    const k = async (key, n = 1) => { for (let i = 0; i < n; i++) { await page.keyboard.press(SWAP[key] || key); await sleep(220); } };
    await smoothPage(k, page, "overlay");
    const got = [(await press(page, "#go-overlay")).overlay, (await press(page, "#go-overlay_place")).overlay_place, (await press(page, "#go-overlay_size")).overlay_size,
      (await press(page, "#go-3")).overlay_show, (await press(page, "#go-0")).overlay_show, (await press(page, "#go-overlay")).overlay];
    console.log(`      ${got}`);
    return `${got}` === "top,tl,large,15,14,side";
  });
  await check1("pc: every Control Center button chosen is saved", false, async (page) => {
    const k = async (key, n = 1) => { for (let i = 0; i < n; i++) { await page.keyboard.press(SWAP[key] || key); await sleep(220); } };
    await smoothPage(k, page, "cc_buttons");
    await HIT(page, "#gc-0"); await press(page, "#gk-wifi"); await HIT(page, "#gc-1");
    const got = (await press(page, "#gk-output")).cc_buttons;
    console.log(`      ${got}`);
    return got === "wifi,output,mark,timer,mic";
  });
  await browser.close();
  if (fails.length || fixed.length) { console.error("\n" + [...fails, ...fixed].join("\n")); process.exit(1); }
})();
