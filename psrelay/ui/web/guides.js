// Help pages (v2.40): what to do when something looks wrong, the PS5's own
// settings drawn, playing away from home, the Wi-Fi where you sit, recent
// messages, what's new and About. app.js opens them; all share one pop-up.
window.GUIDES = function (U) {
  const { $, esc, S, api, openModal, closeModal, goTo, store } = U;
  const tv = () => S.platform === "androidtv";
  const M = () => $("#modal-guide");
  const TICK = (on) => `<svg class="tk${on ? " on" : ""}" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/>${on ? '<path d="M7 12.5l3.5 3.5L17 9"/>' : ""}</svg>`;

  const on = (id, f) => { const el = $(id, M()); if (el) el.addEventListener("confirm", f); };
  // One pop-up, one page at a time. `back` is the page Circle returns to.
  function page(cls, label, html, { back, prompts, initial, onAction, onFocus } = {}) {
    const m = M(), open = m.classList.contains("show"), title = `${label} ${html.match(/<h2>.*?<\/h2>/)}`, turned = open && m.dataset.page !== title;
    if (open) NAV.pop();
    m.dataset.page = title;
    m.className = `modal guide ${cls}${open ? " show" : ""}`; m.setAttribute("aria-label", label); m.innerHTML = html;
    const leave = () => (back ? back() : closeModal(m));
    if (!m.querySelector("[data-focus]")) { m.insertAdjacentHTML("beforeend", '<div class="actions"><span class="btn" data-focus id="g-ok">OK</span></div>'); on("#g-ok", leave); }
    openModal(m, { prompts: prompts || [["cross", "Select"], ["circle", back ? "Back" : "Close"]], initial, onAction, onFocus, onBack: leave });
    if (turned && MOTION.kit.on()) for (const c of m.children) MOTION.kit.play(c, [{ opacity: 0 }, { opacity: 1 }], 140);
  }
  const row = (id, label, help, icon = "") => `<div class="row" data-focus id="${id}" role="button">${icon}<div class="r-say"><div class="label">${label}</div><div class="help">${help}</div></div><div class="value">›</div></div>`;

  // ---- The PS5's own menus to open, in order.
  // A step is a name, or [name, true] for a switch to turn on.
  const menus = (steps) => `<ol class="ps-menus">${steps.map((s) => { const [name, sw] = [].concat(s); return `<li class="ps-menu"><span>${name}</span>${sw ? "<u></u>" : ""}</li>`; }).join("")}</ol>`;
  const NEEDS = [
    ["Remote Play is on", ["Settings", "System", "Remote Play", ["Enable Remote Play", true]], "Without it the PS5 answers nobody."],
    ["It can wake up", ["Settings", "System", "Power Saving", "Features Available in Rest Mode"], "Turn on Stay Connected to the Internet and Enable Turning On PS5 from Network. Then PSRelay can wake it, at home and away."],
    ["Its software is up to date", ["Settings", "System", "System Software", "System Software Update and Settings"], "An old PS5 version can refuse Remote Play."],
    ["The code to add it", ["Settings", "System", "Remote Play", "Link Device"], "Only needed once, and not at all when you add the PS5 from your PlayStation account."],
  ];
  function openNeeds(back) {
    const show = (i) => { U.aboutRow(M(), $(`#gn-${i}`, M())); $("#g-one", M()).innerHTML = `${menus(NEEDS[i][1])}<p>${NEEDS[i][2]}</p>`; };
    page("wide", "What your PS5 needs", `<h2>What your PS5 needs</h2><p>Set these once on the PS5 itself.</p>
      <div class="list" data-nav-group>${NEEDS.map(([t, path], i) => `<div class="row" data-focus id="gn-${i}"><div class="r-say"><div class="label">${t}</div><div class="help">${path.map((x) => [].concat(x)[0]).join(", ")}</div></div></div>`).join("")}</div><div class="g-one" id="g-one"></div>`,
    { back, prompts: [["dpad", "Browse"], ["circle", back ? "Back" : "Close"]], onFocus: (el) => show(+el.id.slice(3)) });
    show(0);
  }

  // ---- Pick the picture that matches what you see.
  const scene = (extra) => `<path d="M20 92L58 48L84 78L104 58L140 92"/><circle cx="112" cy="34" r="9"/>${extra}`;
  const svg = (inner, cls = "") => `<svg class="g-pic ${cls}" viewBox="0 0 160 108" aria-hidden="true"><rect x="8" y="8" width="144" height="92" rx="10" class="edge"/>${inner}</svg>`;
  const WRONG = {
    blurry: ["Blurry", svg(`<g class="soft">${scene("")}</g>`)],
    stutter: ["It stutters", svg('<path class="fr" d="M26 34v40M44 34v40M62 34v40M116 34v40M134 34v40"/><path class="hot" d="M80 54h.1M89 54h.1M98 54h.1"/>')],
    late: ["Feels late", svg('<circle cx="80" cy="54" r="28"/><path class="hot" d="M80 38v16l12 8"/>')],
    link: ["Won't connect", svg('<path d="M24 54h36M100 54h36"/><path class="hot" d="M72 46l16 16M88 46L72 62"/>')],
  };
  // What helps, the likeliest first: [label, help, what Cross does].
  function fixes(k) {
    const go = (cat, key, label, help) => [`${label}: ${esc(U.word(key))}`, help, () => { closeModal(M()); goTo(cat, key); }];
    const wifi = tv() ? null : ["Wi-Fi where you sit", "How strong it is there, and which quality it can carry.", () => openWifi(() => openWrong(k))];
    return ({
      blurry: [go("picture", "preset", "Quality", "A higher one sends more detail. It needs a steady connection."), go("smooth", "fps", "Frame rate", "30 gives each frame twice the data: clearer in motion, less smooth."), wifi],
      stutter: [wifi, tv() ? go("smooth", "recovery", "Recovery", "Hides glitches by keeping the last good picture.") : go("smooth", "lag_mode", "Feel", "Most games and Slower games even out an uneven network. Shooters doesn't."), go("smooth", "bitrate_auto", "Lower bitrate by itself", "On finds the most your connection holds."), go("picture", "preset", "Quality", "A lower one is easier on a weak connection.")],
      late: [tv() ? ["The TV's game mode", "Turn it on in your TV's own picture settings. It is often the biggest gain.", null] : go("smooth", "lag_mode", "Feel", "Shooters shows each frame the moment it's ready."), go("smooth", "fps", "Frame rate", "60 answers sooner than 30."), ["A cable instead of Wi-Fi", "From the PS5 to the router first. Through PSN, distance adds delay that no setting removes.", null]],
      link: [["What your PS5 needs", "Its own settings, each menu drawn.", () => openNeeds(() => openWrong(k))], ["A VPN in the way", `Turn it off on ${tv() ? "this TV" : "this PC"} and try again.`, null], ["Away from home", "Whether everything is ready for playing through PSN.", () => openAway(() => openWrong(k))]],
    })[k].filter(Boolean);
  }
  function openWrong(k) {
    const list = fixes(k), first = list.findIndex((f) => f[2]);
    page("wide", WRONG[k][0], `<h2>${WRONG[k][0]}</h2><p>Try these one at a time, from the top.</p>
      <div class="list" data-nav-group>${list.map(([t, h, f], i) => (f ? row(`gf-${i}`, t, h) : `<div class="row still"><div class="r-say"><div class="label">${t}</div><div class="help">${h}</div></div></div>`)).join("")}</div><div class="g-one">${WRONG[k][1]}</div>`,
    { back: () => openHelp(k), initial: `#gf-${first}` });
    list.forEach(([, , f], i) => f && on(`#gf-${i}`, f));
  }
  function openHelp(at) {
    const more = [["needs", "What your PS5 needs", "Its own settings, each menu drawn", () => openNeeds(() => openHelp("needs"))],
      ["away", "Ready for away from home?", "Check it while you're still at home", () => openAway(() => openHelp("away"))],
      !tv() && ["wifi", "Wi-Fi where you sit", "Live signal, and the quality it can carry", () => openWifi(() => openHelp("wifi"))],
      ["msgs", "Messages", "Notices from the last seven days", () => openMessages(() => openHelp("msgs"))]].filter(Boolean);
    page("", "Help", `<h2>What's wrong?</h2><div class="g-tiles" data-nav-group>${Object.entries(WRONG).map(([k, [t, pic]]) => `<div class="g-tile" data-focus id="gh-${k}" role="button">${pic}<b>${t}</b></div>`).join("")}</div>
      <div class="list" data-nav-group>${more.map(([k, t, h]) => row(`gh-${k}`, t, h)).join("")}</div>`, { initial: `#gh-${at || "blurry"}` });
    Object.keys(WRONG).forEach((k) => on(`#gh-${k}`, () => openWrong(k)));
    more.forEach(([k, , , f]) => on(`#gh-${k}`, f));
  }

  // ---- Ready for away from home? Three things, ticked when PSRelay has seen them.
  const seen = (what, c) => localStorage.getItem(`psr-${what}`) === "1" || !!(c && localStorage.getItem(`psr-${what}-${c.name}`) === "1");
  const mark = (what, c) => { if (c) store(`psr-${what}-${c.name}`, "1"); };
  function openAway(back) {
    const c = S.cfg.consoles[S.focusIndex], name = c ? esc(c.name) : "your PS5";
    const list = [
      ["Signed in to PlayStation", S.psn.signed_in, S.psn.signed_in ? `As ${esc(S.psn.online_id || "you")}.` : "Sign in under Your PS5s, PlayStation account."],
      ["Rest mode answers", seen("rested", c), seen("rested", c) ? `PSRelay has seen ${name} in rest mode on the network.` : `Put ${name} in rest mode and leave this page open for a moment. If no tick comes, see What your PS5 needs.`],
      ["Tested through PSN", seen("psn", c), seen("psn", c) ? "It has worked through PSN before." : "Under Your PS5s, set Connect to PSN and connect once, while you can still reach the PS5."],
    ];
    const ready = list.every((x) => x[1]), at = NAV.top() && NAV.top().root === M() && NAV.top().focused && NAV.top().focused.id;
    page("away", "Ready for away from home?", `<h2>${ready ? "Ready for away from home" : "Ready for away from home?"}</h2><p>${ready ? `You can play ${name} from anywhere with a good connection.` : "Do these at home, where you can still walk over to the PS5."}</p>
      <div class="g-ticks">${list.map(([t, y, h]) => `<div>${TICK(y)}<div><b>${t}</b><span>${h}</span></div></div>`).join("")}</div>
      <div class="actions">${ready ? "" : '<span class="btn" data-focus id="ga-ps5s">Your PS5s</span>'}<span class="btn" data-focus id="ga-needs">What your PS5 needs</span></div>`, { back, initial: at && /^ga-/.test(at) ? `#${at}` : undefined });
    on("#ga-ps5s", () => { closeModal(M()); U.openPs5s(); });
    on("#ga-needs", () => openNeeds(() => openAway(back)));
    awayAgain = () => M().classList.contains("show") && M().classList.contains("away") && list.some((x, i) => x[1] !== [S.psn.signed_in, seen("rested", c), seen("psn", c)][i]) && openAway(back);
  }
  let awayAgain = null;
  // A PS5 seen in rest mode, or a stream that came through PSN: remembered for the ticks.
  function saw(what, c) { if (!seen(what, c)) { mark(what, c); if (awayAgain) awayAgain(); } }

  // ---- The Wi-Fi where you sit, live. A guess from Windows' own numbers: a
  // quality is offered when the link is four times its bitrate.
  function carries(l) {
    const by = l.signal_pct >= 75 ? 80 : l.signal_pct >= 55 ? 40 : l.signal_pct >= 35 ? 25 : 0;
    const most = Math.min(by, l.rx_mbps ? l.rx_mbps / 4 : 80, l.band === "2.4 GHz" ? 25 : 80);
    return most >= 80 ? "Best" : most >= 40 ? "High" : most >= 25 ? "Balanced" : "";
  }
  function openWifi(back) {
    page("wifi", "Wi-Fi where you sit", `<h2>Wi-Fi where you sit</h2><p>Walk around with the laptop. The numbers follow.</p><div class="g-wifi" id="g-wifi"><p>Reading…</p></div>`, { back, prompts: [["circle", back ? "Back" : "Close"]] });
    let best = 0;
    (async function look() {
      const box = $("#g-wifi"); if (!box || !M().classList.contains("show")) return;
      let l = null; try { l = await api.get_link(); } catch {}
      if (!box.isConnected) return;
      if (!l || l.kind !== "wifi" || l.signal_pct == null) box.innerHTML = `<p>${l && l.kind === "ethernet" ? "This PC is on a cable. That's better than any Wi-Fi." : "Windows doesn't say how strong the Wi-Fi is right now."}</p>`;
      else {
        const q = carries(l), n = l.signal_pct >= 75 ? 3 : l.signal_pct >= 55 ? 2 : l.signal_pct >= 35 ? 1 : 0; best = Math.max(best, l.signal_pct);
        box.innerHTML = `<svg viewBox="0 0 160 120" class="${q ? "" : "low"}" aria-hidden="true">${[24, 46, 68].map((r, i) => `<path class="${i < n ? "on" : ""}" d="M${80 - r * 0.8} ${104 - r * 0.8}A${r * 1.13} ${r * 1.13} 0 0 1 ${80 + r * 0.8} ${104 - r * 0.8}"/>`).join("")}<circle cx="80" cy="104" r="5"/></svg>
          <div><b>${l.signal_pct}%</b><span class="${q ? "g-good" : "g-fair"}">${q ? `Should carry ${q}` : "Too weak for a steady stream"}</span><small>${[l.band, l.rx_mbps && `${l.rx_mbps} Mbps link`, best > l.signal_pct && `best so far ${best}%`].filter(Boolean).join(", ")}</small></div>`;
      }
      setTimeout(look, 1000);
    })();
  }

  // ---- Messages of the last seven days, on this device only.
  const DAY = 864e5, KEEP = 30;
  const messages = () => { try { return JSON.parse(localStorage.getItem("psr-msgs") || "[]").filter((x) => Date.now() - x[0] < 7 * DAY); } catch { return []; } };
  function log(text, sub, level) {
    const a = messages(); if (a[0] && a[0][1] === text && Date.now() - a[0][0] < 6e4) return;
    store("psr-msgs", JSON.stringify([[Date.now(), text, sub || "", level || "info"], ...a].slice(0, KEEP)));
  }
  function when(t) {
    const d = new Date(t), hm = LANG.time(d);
    return d.toDateString() === new Date().toDateString() ? hm : `${d.toLocaleDateString(LANG.loc(), { weekday: "short" })} ${hm}`;
  }
  function openMessages(back) {
    const a = messages();
    page("", "Messages", `<h2>Messages</h2>${a.length ? `<div class="list g-msgs" data-scroll-col data-nav-group>${a.map(([t, x, sub, lv], i) => `<div class="row" data-focus id="gm-${i}"><i class="dot ${lv === "warn" ? "rest" : "good"}"></i><div class="r-say"><div class="label">${esc(x)}</div>${sub ? `<div class="help">${esc(sub)}</div>` : ""}</div><div class="value">${when(t)}</div></div>`).join("")}</div>` : "<p>Nothing in the last seven days.</p>"}`,
      { back, prompts: [["circle", back ? "Back" : "Close"]] });
  }

  // ---- What an update brings: its notes as short lines, New or Fixed.
  function brings(notes) {
    const out = [];
    for (const l of (notes || "").split("\n")) {
      const t = l.trim(); if (!/^[-*]\s+/.test(t)) continue;
      const x = t.replace(/^[-*]\s+/, ""), head = (x.match(/^\*\*(.+?)\*\*/) || [0, ""])[1].replace(/[:.]$/, ""), fixed = /^fix/i.test(head || x);
      const say = (fixed && /^fixed$/i.test(head) ? x.replace(/^\*\*.+?\*\*\s*/, "") : head || x).replace(/\*\*/g, "").split(/(?<=[.:])\s/)[0].replace(/[.:]$/, "");
      if (!/not (tried|tested)|checked in the/i.test(x)) out.push([fixed ? "Fixed" : "New", say.charAt(0).toUpperCase() + say.slice(1)]);
    }
    return out;
  }
  const bringsHtml = (notes, version, max = 6) => {
    const a = brings(notes), top = a.slice(0, max), left = a.length - top.length, part = (k, title) => { const l = top.filter((x) => x[0] === k); return l.length ? `<h3>${title}</h3><ul>${l.map(([, t]) => `<li>${esc(t)}</li>`).join("")}</ul>` : ""; };
    return a.length ? `<div class="brings">${part("New", `New in v${esc(version)}`)}${part("Fixed", "Fixed")}${left ? `<p class="more">and ${left} more</p>` : ""}</div>` : "";
  };

  // ---- What's new, once after updating and from About. Written per version.
  const NEWS = { version: "2.40", pages: () => [
    ["See where it stopped", `When a connection fails, the picture shows which part to look at: ${tv() ? "this TV" : "this PC"}, your router, PSN or the PS5.`, FAILS.fail("router", tv(), "home")],
    ["Try your controller first", "Settings, Controller and sound, Controller test. Press anything and it lights up.", PADFIG.draw({}).replace('class="pf"', 'class="pf part lamp"')],
    ["Help with pictures", "Settings, PSRelay, Help. Pick the picture that looks like your problem.", `<div class="g-tiles">${Object.values(WRONG).slice(0, 2).map(([t, p]) => `<div class="g-tile">${p}<b>${t}</b></div>`).join("")}</div>`],
  ] };
  function openNews(back, at = 0) {
    const p = NEWS.pages(), [t, x, pic] = p[at], last = at === p.length - 1, turn = (i) => i >= 0 && i < p.length && openNews(back, i);
    const next = () => (last ? (back ? back() : closeModal(M())) : turn(at + 1));
    page("news", `New in version ${NEWS.version}`, `<div class="g-news">${pic}</div><h2>${t}</h2><p>${x}</p><div class="g-foot">${at ? MOUSE.round("back", "l1", "Page before") : ""}<span class="g-dots" role="img" aria-label="Page ${at + 1} of ${p.length}">${p.map((_, i) => `<i class="${i === at ? "on" : ""}"></i>`).join("")}</span><span class="btn primary" data-focus id="gw-next">${last ? "Done" : "Next"}</span></div>`,
      { back, prompts: [["cross", last ? "Done" : "Next"], ["l1r1", "Page"], ["circle", "Close"]],
        onAction: (a) => { if (a === "l1" || a === "left") { turn(at - 1); return true; } if (a === "r1" || a === "right") { turn(at + 1); return true; } return false; } });
    on("#gw-next", next);
  }
  const newsFor = (v) => v === NEWS.version;

  // ---- What the overlay during a stream shows, where and how big (Windows).
  const NUMS = [["Frame rate", "60 fps"], ["Delay", "14 ms"], ["Bitrate", "38 Mbps"], ["Frames lost", "0 lost"], ["Battery", "Half"], ["Clock", "21:47"]];
  const PLACES = { usual: "Usual place", tl: "Top left", tr: "Top right", bl: "Bottom left", br: "Bottom right" };
  function openOverlay(at = "go-overlay") {
    const st = S.cfg.stream, bits = st.overlay_show || (st.overlay === "side" ? 15 : 7), now = { overlay: { off: "Off", top: "One line", side: "A list" }[st.overlay], overlay_place: PLACES[st.overlay_place || "usual"], overlay_size: { small: "Small", normal: "Normal", large: "Large" }[st.overlay_size || "normal"] };
    const turns = { overlay: ["off", "top", "side"], overlay_place: Object.keys(PLACES), overlay_size: ["small", "normal", "large"] };
    const names = { overlay: "Overlay", overlay_place: "Where", overlay_size: "Size" };
    page("wide over", "Overlay", `<h2>Overlay</h2><p>Live numbers over the game. In a stream, Overlay in the Control Center switches it.</p>
      <div class="list" data-nav-group>${Object.keys(turns).map((k) => `<div class="row" data-focus id="go-${k}" role="button"><div class="r-say"><div class="label">${names[k]}</div></div><div class="value">${now[k]}</div></div>`).join("")}</div>
      <div class="g-one"><div class="g-scene" data-place="${st.overlay_place || "usual"}" data-kind="${st.overlay || "off"}" data-size="${st.overlay_size || "normal"}"><svg viewBox="0 0 160 90" preserveAspectRatio="none" aria-hidden="true"><path d="M0 90V66L34 34L62 62L88 44L128 70L160 52V90Z"/></svg><div>${NUMS.filter((_, i) => bits >> i & 1).map(([, v]) => `<span>${v}</span>`).join("")}</div></div></div>
      <div class="g-nums" data-nav-group>${NUMS.map(([t], i) => `<div class="g-tile" data-focus id="go-${i}" role="checkbox" aria-checked="${!!(bits >> i & 1)}">${TICK(bits >> i & 1)}<b>${t}</b></div>`).join("")}</div>`,
    { initial: `#${at}`, prompts: [["cross", "Change"], ["circle", "Close"]], onAction: (a, el) => { const k = el && el.id.slice(3); if (!turns[k] || !["left", "right"].includes(a)) return false; turn(k, a === "right" ? 1 : -1); return true; } });
    // Not into st: each save brings a new copy of the settings, and st is still the old one.
    const set = (v, id) => { Object.assign(S.cfg.stream, v); U.save(); openOverlay(id); };
    const turn = (k, d) => { const o = turns[k]; set({ [k]: o[(o.indexOf(st[k] || (k === "overlay_place" ? "usual" : "normal")) + d + o.length) % o.length] }, `go-${k}`); };
    Object.keys(turns).forEach((k) => on(`#go-${k}`, () => turn(k, 1)));
    NUMS.forEach((_, i) => on(`#go-${i}`, () => { if (bits !== 1 << i) set({ overlay_show: bits ^ (1 << i) }, `go-${i}`); else U.toast("Leave at least one number.", "info"); }));
  }

  // ---- The Control Center's round controls: five of the eight are the player's
  // (config.py CC_BUTTONS; engine/cc_layout.h draws them in this order).
  const CTRLS = { quality: ["Quality", "preset"], overlay: ["Overlay", "overlay"], mark: ["Mark this", "mark"], timer: ["Sleep timer", "timer"], mic: ["Microphone", "mic"], fullscreen: ["Full screen", "fullscreen"], wifi: ["Wi-Fi mode", "wifi_mode"], recovery: ["Recovery", "recovery"], output: ["Sound", "sound"] };
  const DOES = { quality: "Balanced, High or Best, in one press", overlay: "Live numbers over the game", mark: "Marks this moment on the stream's graph", timer: "Ends the stream in 30, 60 or 90 minutes, and asks first", mic: "Mutes and unmutes you", fullscreen: "The whole screen or a window", wifi: "Pauses Wi-Fi scans while you play", recovery: "Hides glitches by keeping the last good picture", output: "Plays on the next speaker, headphones or controller" };
  const chosen = () => { const a = (S.cfg.stream.cc_buttons || "").split(",").filter((k) => CTRLS[k]); return [...new Set([...a, ...Object.keys(CTRLS)])].slice(0, 5); };
  function openButtons(at = 0) {
    const a = chosen(), dot = (label, sym, id, cls = "") => `<div class="g-ctrl ${cls}"${id ? ` data-focus id="${id}" role="button"` : ""}><i>${SYM(sym)}</i><b>${label}</b></div>`;
    page("ctrls", "Control Center buttons", `<h2>Control Center buttons</h2><p>Five of the eight are yours. Pick a place, then what goes there.</p>
      <div class="g-ctrls" data-nav-group>${dot("Resume", "resume", "", "still")}${dot("Reconnect", "refresh", "", "still")}${a.map((k, i) => dot(...CTRLS[k], `gc-${i}`)).join("")}${dot("End stream", "power", "", "still")}</div><p class="g-does" id="g-does" aria-live="polite"></p>`,
    { initial: `#gc-${at}`, prompts: [["cross", "Change"], ["circle", "Close"]], onFocus: (el) => { const k = a[+el.id.slice(3)]; $("#g-does", M()).textContent = `${CTRLS[k][0]}: ${DOES[k].charAt(0).toLowerCase()}${DOES[k].slice(1)}.`; } });
    a.forEach((_, i) => on(`#gc-${i}`, () => pickButton(i)));
  }
  function pickButton(i) {
    const a = chosen();
    page("ctrls", "Choose a button", `<h2>Place ${i + 3} of 8</h2><div class="g-pick" data-nav-group>${Object.entries(CTRLS).map(([k, [t, sym]]) => `<div class="g-tile${a[i] === k ? " on" : ""}" data-focus id="gk-${k}" role="button"><i>${SYM(sym)}</i><b>${t}</b><small>${a[i] === k ? "Here now" : a.includes(k) ? `Swaps with place ${a.indexOf(k) + 3}` : DOES[k]}</small></div>`).join("")}</div>`,
    { back: () => openButtons(i), initial: `#gk-${a[i]}` });
    Object.keys(CTRLS).forEach((k) => on(`#gk-${k}`, () => {
      const was = a.indexOf(k); if (was >= 0) a[was] = a[i];
      a[i] = k; S.cfg.stream.cc_buttons = a.join(","); U.save(); openButtons(i);
    }));
  }

  // ---- About.
  const PARTS = [["chiaki-ng and Chiaki", "AGPL-3.0"], ["FFmpeg", "LGPL and GPL"], ["libplacebo", "LGPL-2.1"], ["SDL", "zlib"], ["AMD FSR 1.0", "MIT"], ["pywebview", "BSD-3-Clause"], ["ZXing", "Apache-2.0"], ["Inter", "OFL-1.1"]];
  function openAbout() {
    page("about", "About PSRelay", `<img class="g-logo" src="logo-${S.cfg.app_icon || "blueprint"}.svg" alt=""><h2>PSRelay ${esc(S.version || "")}</h2>
      <p>Free and open source, under the AGPL-3.0. Not made by, or connected to, Sony.</p>
      <div class="g-parts"><b>Built with</b>${PARTS.map(([n, l]) => `<div><span>${n}</span><span>${l}</span></div>`).join("")}</div>
      <p class="g-link">github.com/S1rHades/PsRelay</p>
      <div class="actions">${tv() ? "" : '<span class="btn" data-focus id="gb-open">Open the project page</span>'}<span class="btn" data-focus id="gb-news">What's new</span></div>`);
    on("#gb-open", () => api.open_project());
    on("#gb-news", () => openNews(openAbout));
  }

  // ---- The three things you need, on the first page.
  const three = () => {
    const pad = S.pad && S.pad.connected, ps5 = !!S.anyPs5;
    return `<div class="g-three">${[[tv() ? "This TV" : "This PC", true], [ps5 ? "PS5 found" : "Your PS5", ps5], [pad ? U.padName() : "A controller", pad]].map(([t, y]) => `<span>${TICK(y)}${t}</span>`).join("")}</div>`;
  };
  return { menus, openOverlay, openButtons, openHelp, openNeeds, openAway, openWifi, openMessages, openAbout, openNews, newsFor, log, saw, bringsHtml, three };
};
