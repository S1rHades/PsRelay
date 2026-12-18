// Screen test: opens the UI in its built-in mock (index.html#mock) at laptop
// and Android TV size, walks to each screen with the keyboard (the same keys
// the controller sends) and checks two things a person sees at once:
//   1. the focused item is fully on screen and not under the prompt bar;
//   2. the open page's buttons sit inside the screen (TV: inside the safe area);
//   3. on TV, no visible text is under 24 px (v2.13).
// Run: node tests/ui/screens.js   (needs Playwright + Chromium; CI installs them)
const { chromium } = require("playwright");
const path = require("path");

const URL = "file://" + path.resolve(__dirname, "../../psrelay/ui/web/index.html").replace(/\\/g, "/");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Each screen: how to get there. `answer` = also answer the two first-run pages.
const SCREENS = {
  "first run": { answer: false, go: async () => {} },
  home: { go: async () => {} },
  "home, game row": { go: async (k) => { await k("ArrowDown"); await k("ArrowRight", 2); } },
  "console options": { go: async (k) => { await k("s"); } },
  settings: { go: async (k) => { await k("t"); await k("Enter"); } },
  "settings, controller": { go: async (k) => { await k("t"); await k("Enter"); await k("ArrowDown", 2); await k("ArrowRight"); } },
  pairing: { go: async (k) => { await k("ArrowRight", 2); await k("Enter"); } },
  // v2.23: the row scrolls to its last tile (it used to stay put, the end past the window).
  "home, game row end": { go: async (k) => { await k("ArrowDown"); await k("ArrowRight", 12); } },
  "stream history, last": { go: async (k) => { await k("ArrowDown", 5); await k("Enter"); await sleep(300); await k("ArrowDown", 8); } },
  "home, see all": { go: async (k) => { await k("ArrowDown", 5); } },
  connecting: { go: async (k, page) => { await k("Enter"); await sleep(1200); } },
  "connect failed": { go: async (k, page) => { await k("Enter"); await sleep(2500); await page.evaluate(() => PSR.onEvent({ type: "watchdog", state: "failed", reason: "The PS5 did not answer", ending: { kind: "error", title: "Couldn't reach Living Room PS5" } })); } },
  reconnecting: { go: async (k, page) => { await page.evaluate(() => { PSR.onEvent({ type: "stream_mode", on: true }); PSR.onEvent({ type: "watchdog", state: "recovering", reason: "The network went quiet for 4 s", retry_in: 7, recoveries: 1, played_s: 1380, recent_mbps: Array.from({ length: 60 }, (_, i) => 24 + 4 * Math.sin(i / 5)) }); }); } },
  summary: { go: async (k, page) => { await page.evaluate(() => { const s = window.__mockSessions()[0]; s.ending = { kind: "normal", title: "You ended the stream" }; PSR.onEvent({ type: "debrief", summary: s }); }); } },
  "summary, all numbers": { go: async (k, page) => { await page.evaluate(() => { const s = window.__mockSessions()[0]; s.ending = { kind: "normal", title: "You ended the stream" }; PSR.onEvent({ type: "debrief", summary: s }); }); await sleep(400); await k("s"); } },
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
    // v2.23: the game art panel never sits over the game row.
    const art = document.getElementById("game-bg"), games = document.getElementById("games");
    if (art && games && getComputedStyle(art).display !== "none" && parseFloat(getComputedStyle(art).opacity) > 0.5) {
      const a = box(art), g = box(games.querySelector(".g-tile") || games);
      if (a.b > g.t + 1 && a.t < g.b && document.querySelector("#screen-consoles.active") && !document.querySelector(".modal.show, .settings-page.show")) out.push("the game art panel overlaps the game row");
    }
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
  for (const [tv, small] of [[false, false], [false, true], [true, false]]) {
    for (const [name, s] of Object.entries(SCREENS)) {
      const page = await browser.newPage({ viewport: tv ? { width: 1920, height: 1080 } : small ? { width: 960, height: 570 } : { width: 1536, height: 960 } });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(URL + (tv ? "?tv" : "?pc") + "#mock");
      await sleep(1300);
      const k = async (key, n = 1) => { for (let i = 0; i < n; i++) { await page.keyboard.press(key); await sleep(220); } };
      if (s.answer !== false) { await k("Enter"); await sleep(150); await k("Enter"); await sleep(500); }
      await s.go(k, page);
      await sleep(500);
      const probs = [...errors.map((e) => "script error: " + e), ...(await check(page, tv))];
      const id = (tv ? "tv:" : small ? "small:" : "pc:") + name;
      if (KNOWN[id]) { if (!probs.length) fixed.push(`${id} now passes; remove it from KNOWN (${KNOWN[id]})`); }
      else if (probs.length) fails.push(`${id}: ${probs.join("; ")}`);
      console.log(`${probs.length ? (KNOWN[id] ? "known" : "FAIL ") : "ok   "} ${id}${probs.length ? " - " + probs.join("; ") : ""}`);
      await page.close();
    }
  }
  // Walks: D-pad paths that must land where the player expects (v2.9, H1/H3).
  const WALKS = [
    ["Up from the third game returns to your console", ["ArrowDown", "ArrowRight", "ArrowRight", "ArrowUp"], "card-0"],
    ["Down again returns to that game", ["ArrowDown", "ArrowRight", "ArrowRight", "ArrowUp", "ArrowDown"], (id) => /^game-/.test(id)],
    ["Up from a recent stream returns to the game you left", ["ArrowDown", "ArrowRight", "ArrowDown", "ArrowRight", "ArrowUp"], (id, first) => id === first],
  ];
  for (const tv of [false, true]) {
    for (const [name, keys, want] of WALKS) {
      const page = await browser.newPage({ viewport: tv ? { width: 1920, height: 1080 } : { width: 1536, height: 960 } });
      await page.goto(URL + (tv ? "?tv" : "?pc") + "#mock");
      await sleep(1300);
      for (const key of ["Enter", "Enter"]) { await page.keyboard.press(key); await sleep(350); }
      await sleep(500);
      let first = null;
      for (const [i, key] of keys.entries()) {
        await page.keyboard.press(key); await sleep(230);
        if (i === 1) first = await page.evaluate(() => document.querySelector(".focused").id);
      }
      const id = await page.evaluate(() => { const f = document.querySelector(".focused"); return f ? f.id || f.dataset.stream : ""; });
      const ok = typeof want === "function" ? want(id, first) : id === want;
      const tag = (tv ? "tv:" : "pc:") + "walk: " + name;
      console.log(`${ok ? "ok   " : "FAIL "} ${tag}${ok ? "" : ` - focus ended on ${id}`}`);
      if (!ok) fails.push(`${tag}: focus ended on ${id}`);
      await page.close();
    }
  }
  await browser.close();
  if (fails.length || fixed.length) { console.error("\n" + [...fails, ...fixed].join("\n")); process.exit(1); }
})();
