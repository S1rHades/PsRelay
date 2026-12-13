// Screen test: opens the UI in its built-in mock (index.html#mock) at laptop
// and Android TV size, walks to each screen with the keyboard (the same keys
// the controller sends) and checks two things a person sees at once:
//   1. the focused item is fully on screen and not under the prompt bar;
//   2. the open page's buttons sit inside the screen (TV: inside the safe area).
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
};

// Screens known to fail today, fixed in a later release. Each entry names
// the release that fixes it; the test fails if one of them starts passing
// (so the list can't go stale) or if any other screen fails.
const KNOWN = {
  "tv:first run": "v2.9 shared TV layout (W1)",
};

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
    }
    const open = [...document.querySelectorAll(".modal.show")].pop();
    if (open) {
      for (const b of open.querySelectorAll(".btn, button")) {
        if (!b.offsetParent) continue;
        const r = box(b);
        if (r.r - r.l < 2) continue;
        if (r.t < sy - 1 || r.l < sx - 1 || r.r > vw - sx + 1 || r.b > vh - sy + 1) out.push(`button “${b.textContent.trim().slice(0, 30)}” is outside the ${tv ? "safe area" : "screen"}`);
      }
    }
    return out;
  }, tv);
}

(async () => {
  const browser = await chromium.launch();
  const fails = [], fixed = [];
  for (const tv of [false, true]) {
    for (const [name, s] of Object.entries(SCREENS)) {
      const page = await browser.newPage({ viewport: tv ? { width: 1920, height: 1080 } : { width: 1536, height: 960 } });
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(URL + (tv ? "?tv" : "?pc") + "#mock");
      await sleep(1300);
      const k = async (key, n = 1) => { for (let i = 0; i < n; i++) { await page.keyboard.press(key); await sleep(220); } };
      if (s.answer !== false) { await k("Enter"); await sleep(150); await k("Enter"); await sleep(500); }
      await s.go(k);
      await sleep(500);
      const probs = [...errors.map((e) => "script error: " + e), ...(await check(page, tv))];
      const id = (tv ? "tv:" : "pc:") + name;
      if (KNOWN[id]) { if (!probs.length) fixed.push(`${id} now passes; remove it from KNOWN (${KNOWN[id]})`); }
      else if (probs.length) fails.push(`${id}: ${probs.join("; ")}`);
      console.log(`${probs.length ? (KNOWN[id] ? "known" : "FAIL ") : "ok   "} ${id}${probs.length ? " - " + probs.join("; ") : ""}`);
      await page.close();
    }
  }
  await browser.close();
  if (fails.length || fixed.length) { console.error("\n" + [...fails, ...fixed].join("\n")); process.exit(1); }
})();
