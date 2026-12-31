// PSRelay main window.
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const setPic = (im, src) => { if (im.getAttribute("src") !== src) im.src = src; };
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  let api = null;
  const S = { more: {}, cfg: null, registered: [], chiakiFound: "", found: {}, focusIndex: 0, connecting: false, update: { status: "idle" }, updateToasted: false, psn: { signed_in: false } };

  // ------------------------------------------------------------------ chrome
  $("#gear-icon").innerHTML = SYM("gear");
  document.querySelectorAll(".set-cat").forEach((c) => { $(".set-ico", c).innerHTML = SYM(c.dataset.cat); });
  $("#gear-icon").setAttribute("data-focus", "");
  NAV.promptsEl = $("#prompts");
  // Clicking outside a dialog closes it, like Circle.
  $("#modal-scrim").addEventListener("click", () => NAV.action("circle"));

  const ON = "On\u200b"; // a PS5 that is on; the unseen mark tells it from a setting that is On, which other languages say differently
  function paintClock(d = new Date()) {
    const now = LANG.time(d);
    MOTION.roll($("#clock"), now); MOTION.roll($("#rest-clock"), now);
    $("#rest-clock").dataset.at = d.getMinutes() % 4; // it moves a little each minute, so an OLED never holds one spot
    paintNight();
  }
  function tickClock() {
    const d = new Date(); paintClock(d);
    setTimeout(tickClock, (60 - d.getSeconds()) * 1000 + 50);
  }
  // Dim at night: from the chosen hour until 7 in the morning, a warm shade
  // over the menus. Never over a stream (style.css).
  function paintNight() {
    const from = (S.cfg && S.cfg.dim_from) || 0, h = new Date().getHours();
    document.body.classList.toggle("night", !!from && (h >= from || h < 7));
  }
  // Choosing an hour shows the shade for a moment, whatever the time is.
  let nightTimer = 0;
  function showNight(on) { clearTimeout(nightTimer); document.body.classList.toggle("night", !!on); nightTimer = setTimeout(paintNight, 1800); }
  tickClock();

  // Wi-Fi strength beside the clock, read every 30 seconds while the menus are
  // up. On a cable, or when it can't be read, nothing shows.
  async function paintLink() {
    if (document.body.classList.contains("streaming") || !api || !api.get_link) return;
    let l = null; try { l = await api.get_link(); } catch {}
    const pct = l && l.kind === "wifi" ? l.signal_pct : null, on = pct == null ? 0 : pct >= 75 ? 4 : pct >= 55 ? 3 : pct >= 35 ? 2 : 1;
    const word = on > 2 ? "strong" : on === 2 ? "weak" : "very weak";
    $("#link").innerHTML = on ? `<span class="g-bars${on < 3 ? " g-fair" : ""}" role="img" aria-label="Wi-Fi ${word}">${[1, 2, 3, 4].map((i) => `<i${i <= on ? ' class="on"' : ""}></i>`).join("")}</span>${on < 3 ? "Weak Wi-Fi" : ""}` : "";
  }
  setInterval(paintLink, 30000);
  // The home screen rests (v2.37): after three minutes without a press only
  // the clock and the background are left. Any button or the mouse brings the
  // menu back, and that press does nothing else.
  const REST_MS = 3 * 60 * 1000;
  let restTimer = 0;
  function woke() {
    const was = document.body.classList.contains("resting");
    document.body.classList.remove("resting"); if (was) { AMBIENT.pace(); MOTION.rouse([base.focused, $("#hero h1"), $("#hero-meta"), $(".hero-side"), $("#hero-last"), $(".topbar")]); }
    clearTimeout(restTimer); restTimer = setTimeout(rest, REST_MS);
    return was;
  }
  function rest() {
    const b = document.body.classList;
    if (NAV.top() !== base || S.connecting || !S.cfg || !S.cfg.consoles.length || b.contains("streaming")) return void woke();
    b.add("resting"); AMBIENT.pace(0.3); MOTION.rest($("#clock"), $("#rest-clock"));
  }
  NAV.woke = woke;
  // A list with more below it says so at its foot (style.css, ".more"): the settings
  // pages, your PS5s, your streams, the mapping lists and the messages.
  const LONG = ".set-panels, #ps5-list, .h-list, .mp-rows, .mp-pick, .g-msgs";
  const more = (el) => el.classList.toggle("more", el.scrollHeight - el.scrollTop - el.clientHeight > 12);
  const below = () => $$(LONG).forEach(more);
  document.addEventListener("scroll", (e) => { if (e.target.matches && e.target.matches(LONG)) more(e.target); }, { passive: true, capture: true });
  addEventListener("resize", below);
  // The row that the words beside a list are about.
  const aboutRow = (root, el) => { $$(".here", root).forEach((x) => x !== el && x.classList.remove("here")); if (el) el.classList.add("here"); };

  let toastTimer = 0;
  // v1.92 (field guide: change blindness, feedback loops): a confirmation
  // shows where the player is looking, just under (or over) the focused item,
  // not in a far corner. Notices about nothing in particular (near = false)
  // keep the top-right spot.
  // v2.41: it stays as long as its words take to read, in the language they are shown in.
  const readMs = (text) => Math.min(12000, Math.max(2200, 1200 + 260 * LANG.tr(String(text)).trim().split(/\s+/).length));
  function toast(text, level = "info", ms = 0, near = true) {
    const t = $("#toast");
    t.textContent = text; t.className = `toast show ${level}`; if (level === "warn") MOTION.warn(t);
    t.style.left = t.style.top = t.style.right = "";
    const f = near && NAV.top() && NAV.top().focused;
    const r = f && f.getBoundingClientRect();
    if (r && r.width && r.height) {
      const z = parseFloat(getComputedStyle(document.body).getPropertyValue("--z")) || 1;
      const vw = innerWidth / z, vh = innerHeight / z, x = r.left / z, below = r.bottom / z + 12;
      t.classList.add("near");
      t.style.right = "auto";
      t.style.left = `${Math.max(24, Math.min(x, vw - Math.min(560, vw * 0.8) - 24))}px`;
      t.style.top = below + 60 < vh - 64 ? `${below}px` : `${Math.max(24, r.top / z - 64)}px`;
    }
    clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.className = "toast"), Math.max(ms, readMs(text)));
  }

  // ------------------------------------------------------- controller type
  const here = () => (S.platform === "androidtv" ? "this TV" : "this PC");
  const FAMILY_LABEL = { ps5: "DualSense", ps4: "DualShock 4", xbox: "Xbox controller", switch: "Switch controller", generic: "Controller" };
  let lastPad;
  let notifyTimer = 0;
  // PS5-style notification card, top right. Never shown while streaming.
  // v1.88 (UX laws: Von Restorff): nothing pops up over a full-page screen
  // (first launch, pairing, connecting); the latest notice waits for it to close.
  const fullPageUp = () => !!document.querySelector(".modal.show, #pair.show");
  let notifyLater = null, notifyLast = null;
  // A full page opening takes down a notice that's showing; it comes back after.
  function holdNotify() {
    const n = $("#notify");
    if (n.classList.contains("show") && notifyLast) { n.classList.remove("show"); clearTimeout(notifyTimer); notify(...notifyLast); }
  }
  // off: the controller drawing without its light (it disconnected).
  function notify(title, sub, icon, off) {
    if (document.body.classList.contains("streaming")) return;
    if (!/ connected$/.test(title)) GUIDE.log(title, sub, off ? "warn" : "info"); // a controller coming on is no news
    notifyLast = [title, sub, icon, off];
    if (fullPageUp()) {
      const first = !notifyLater;
      notifyLater = [title, sub, icon, off];
      if (first) {
        const wait = setInterval(() => {
          if (document.body.classList.contains("streaming")) { clearInterval(wait); notifyLater = null; return; }
          if (fullPageUp()) return;
          clearInterval(wait); const n = notifyLater; notifyLater = null; notify(...n);
        }, 1000);
      }
      return;
    }
    const n = $("#notify"), older = MOTION.older(n);
    // Controller notifications show the controller drawing on its own (no tile).
    n.innerHTML = `<div class="n-ico${icon ? "" : " pad"}">${icon || `<img src="pad${off ? "-off" : ""}.svg" alt="">`}</div><div><div class="n-title">${esc(title)}</div>${sub ? `<div class="n-sub">${esc(sub)}</div>` : ""}</div>`;
    n.classList.toggle("off", !!off);
    n.classList.remove("show"); void n.offsetWidth; n.classList.add("show"); MOTION.notice(n, older);
    clearTimeout(notifyTimer); notifyTimer = setTimeout(() => n.classList.remove("show"), 4000);
  }
  function setController(info) {
    if (!info) return;
    if (info.connected && !(S.pad && S.pad.connected)) woke();
    S.pad = info;
    if ($(".g-three")) $(".g-three").outerHTML = GUIDE.three();
    const fam = info.family || "generic";
    // No controller: the keyboard's keys, or on a TV its remote's OK and Back.
    const tv = S.platform === "androidtv";
    GLYPH.setFamily(info.connected ? fam : tv ? "remote" : "keyboard");
    document.body.classList.toggle("no-pad", !info.connected && !tv);
    NAV.renderPrompts();
    const key = info.connected ? info.name || fam : null;
    if (key !== lastPad) {
      if (info.connected) {
        const words = `${FAMILY_LABEL[fam]} connected`, say = () => notify(words, info.pct != null ? `Battery ${info.pct}%` : info.name && FAMILY_LABEL[fam] === "Controller" ? info.name : "Ready to play");
        // One that arrives while home is up gets a moment; one that was already on at the start doesn't.
        if (lastPad === null && NAV.top() === base) MOTION.arrive(PADFIG.draw({ family: fam }), words, say); else say();
      }
      else if (lastPad) {
        MOTION.press(); // one still being drawn says "connected" first, not after this
        notify("Controller disconnected", tv ? "Use the TV remote, or connect a controller." : "Use the mouse or keyboard, or connect a controller.", null, true);
        if (NAV.top() === base) MOTION.depart(PADFIG.draw({ family: lastFam }));
      }
    }
    // On the Button mapping page that waits for one: it plugs into the drawing, then the page opens on it.
    if (info.connected && lastPad === null && NAV.top().root === $("#modal-map") && !(MAP.info && MAP.info.connected)) { MOTION.plug($(".mp-empty .pf", $("#modal-map"))); setTimeout(() => { if (NAV.top().root === $("#modal-map")) { closeMapping(); openMapping(); } }, MOTION.kit.still() ? 0 : 560); }
    lastPad = key; if (info.connected) lastFam = fam;
    NAV.renderPrompts();
    const m = $("#modal-check"); if (m.classList.contains("show")) NAV.renderPrompts();
  }

  // ------------------------------------------------------------ home
  // Home is your PS5 (v2.36): its name, whether it's on, and Connect, with the
  // last stream in one line under it. Up opens "Your PS5s", L1 / R1 switch.
  function renderConsoles() {
    if (!S.cfg) return;
    const cons = S.cfg.consoles, some = cons.length > 0;
    S.focusIndex = Math.min(S.focusIndex, Math.max(0, cons.length - 1));
    for (const id of ["#ps5-pill", "#hero", "#hero-last"]) $(id).hidden = !some;
    $(".brand").hidden = some; $("#welcome").hidden = some;
    if (!some) return renderWelcome();
    paintStatuses(); lastStreamLine();
    // First drawn, or back from the welcome: Connect is the thing to press.
    const f = base.focused, go = $("#btn-connect");
    if (f && f.isConnected && !f.closest("[hidden]")) return;
    if (NAV.top() === base) NAV.setFocus(go, { instant: true, silent: true }); else base.focused = go;
  }

  // Line icons, one stroke (as the Settings categories).
  const line = (d) => `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const ICON = {
    ps5: line('<path stroke-width="1.5" d="M4.4 7.2L10.6 2.4 12.8 21.6 4.6 19.6C3.6 15.5 4.4 11.5 4.4 7.2zM16.6 4.8L20.2 3.1 18 21.3 20.8 20.8C21 16.5 20.7 13.8 19.3 10.8"/><path stroke="#5b9dff" stroke-width="1.7" d="M13.9 6L15.4 20"/>'),
    user: SYM("user"), wifi: SYM("lan_search"), code: SYM("address"), plus: SYM("plus"),
    chev: line('<path class="go" d="M9 5l7 7-7 7"/>'),
  };
  // Which PS5 it is (v2.40), chosen under Your PS5s; the drawing matches it.
  const MODELS = [["", "PS5"], ["digital", "PS5 Digital"], ["slim", "Slim"], ["slim-digital", "Slim Digital"], ["pro", "Pro"]];
  const picOf = (c, off) => `console${c && c.model ? `-${c.model}` : ""}${off ? "-off" : ""}.svg`;
  // Sony's page is open: its outline, with a light circling it until you're done.
  const SONY = '<svg class="sony" viewBox="0 0 160 104" aria-hidden="true"><path d="M12 4H148q8 0 8 8V92q0 8 -8 8H12q-8 0 -8 -8V12q0 -8 8 -8ZM4 22H156"/><path class="run" pathLength="100" d="M12 4H148q8 0 8 8V92q0 8 -8 8H12q-8 0 -8 -8V12q0 -8 8 -8Z"/></svg>';
  // The S fills with light as an update downloads, and draws back out while PSRelay restarts.
  const S_LINE = "M184 132H300C376 132 400 170 400 196S376 256 300 256H212C136 256 112 290 112 316S136 380 212 380H328";
  const S_FILL = (k, out) => `<svg class="s-fill${out ? " out" : ""}" viewBox="60 90 392 332" aria-hidden="true"><path d="${S_LINE}"/><path class="lit" pathLength="100" stroke-dasharray="${Math.max(0.1, k * 100).toFixed(1)} 200" d="${S_LINE}"/></svg>`;
  const TICK = '<svg class="tick" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 13l5.5 5.5L20 6.5"/></svg>';
  const rests = (st) => (st === "warn" ? ' class="rests"' : ""); // its lights are orange in rest mode, as on the console
  const statusDot = (cls) => `<i class="dot ${cls === "warn" ? "rest" : cls}"></i>`;
  function consoleStatus(c) {
    const f = c.host ? S.found[c.host] : null;
    return c.route === "psn" ? (S.psn.signed_in ? ["away", "Via PSN"] : ["", "Sign in to PSN"])
      : f ? (f.awake ? ["good", ON] : ["warn", "Rest mode"])
      : c.route === "home" ? ["", "Not found yet"]
      : S.psn.signed_in ? ["away", c.host ? "Away, via PSN" : "Via PSN"] : ["", c.host ? "Not found yet" : "Sign in to PSN"];
  }
  // v2.4: the PSN sign-in state arrives after home is drawn, so the words
  // repaint on their own.
  // How long this PS5 usually takes, at home or through PSN: null until it has once.
  const usualTime = (c, route) => ((S.connectTimes || {})[c.name] || {})[route];
  let homeLast = null;
  function paintStatuses() {
    const c = S.cfg && S.cfg.consoles[S.focusIndex]; if (!c) return;
    const st = consoleStatus(c);
    const usual = usualTime(c, st[0] === "away" ? "away" : "home");
    const same = homeLast && homeLast.c === c.name ? homeLast.st : null, cameOn = same === "warn" && st[0] === "good", slept = same === "good" && st[0] === "warn", found = same === "" && st[0];
    homeLast = { c: c.name, st: st[0] };
    $("#hero-name").textContent = c.name;
    setPic($("#hero .hero-pic"), picOf(c)); $("#hero .hero-pic").classList.toggle("rests", st[0] === "warn");
    $("#hero-meta").innerHTML = `${statusDot(st[0])}${esc(st[1])}`;
    $("#btn-connect").textContent = st[0] === "away" ? "Connect through PSN" : st[0] ? "Connect at home" : "Connect";
    if (cameOn && NAV.top() === base) MOTION.awake($("#hero-meta .dot"), $(".hero-pic"));
    if (slept && NAV.top() === base) MOTION.state($(".hero-pic"), $("#hero-meta .dot"), false);
    if ((cameOn || found) && NAV.top() === base) MOTION.sheen($("#btn-connect"));
    paintWay(c, st);
    $("#hero-hint").textContent = usual ? `Ready in about ${usual} s` : "";
    if ($("#modal-ps5s").classList.contains("show")) renderPs5s();
  }

  // The way to your PS5 beside its picture: lit once PSRelay can reach it,
  // dotted until then. The delay is the last stream's on the same route.
  // With more than one PS5, the next one (R1) waits at the edge.
  function paintWay(c, st) {
    const psn = st[0] === "away", home = st[0] === "good" || st[0] === "warn";
    const last = played().find((x) => x.console === c.name && (x.route === "away") === psn && x.rtt_ms != null);
    const tv = S.platform === "androidtv", way = $("#hero-way"), lit = home || psn, was = way.dataset.lit, ms = $("small", way) && $("small", way).textContent;
    way.innerHTML = `<svg viewBox="0 0 330 112" aria-hidden="true"><path class="w-body" d="${tv ? "M10 18Q10 10 18 10H122Q130 10 130 18V88Q130 96 122 96H18Q10 96 10 88ZM46 96L40 106M94 96L100 106" : "M22 88V20Q22 12 30 12H110Q118 12 118 20V88M6 88H134L136 95Q136 100 130 100H10Q4 100 4 95Z"}"/>
      <path class="${home || psn ? "w-lit" : "w-dots"}" d="M156 62H322"/></svg><div>${home ? "Home network" : psn ? "Through PSN" : esc(st[1])}${(home || psn) && last ? `<small>${Math.round(last.rtt_ms)} ms last time</small>` : ""}</div>`;
    way.dataset.lit = `${c.name}/${lit}`;
    if (was === `${c.name}/${!lit}`) MOTION.way($("svg", way), lit); else if (was === way.dataset.lit) MOTION.tally($("small", way), ms);
    const cons = S.cfg.consoles, next = cons.length > 1 ? cons[(S.focusIndex + 1) % cons.length] : null, el = $("#hero-next");
    el.hidden = !next;
    if (next) el.innerHTML = `<img src="${picOf(next)}"${rests(consoleStatus(next)[0])} alt=""><span>${GLYPH.r1}${esc(next.name)}${MOUSE.icons.next}</span>`;
  }

  // No PS5 yet: adding one is the first thing on screen, three ways.
  function renderWelcome() {
    const rows = [["wl-psn", ICON.user, S.psn.signed_in ? "Add from your PlayStation account" : "Sign in with PlayStation", "Finds your PS5s and works away from home too"],
      ["wl-lan", ICON.wifi, "Look on this network", "Then type the code your PS5 shows"], ["wl-ip", ICON.code, "Type its address", "If it isn't found"]];
    const was = base.focused && base.focused.id;
    $("#welcome").innerHTML = `<div><h1>Play your PS5 here</h1><p>Add it once. After that it's one press.</p>
      <div class="list">${rows.map(([id, ico, t, h]) => `<div class="row" data-focus id="${id}">${ico}<div><div class="label">${t}</div><div class="help">${h}</div></div><div class="value">${ICON.chev}</div></div>`).join("")}</div></div>
      <div class="w-side">${wayPic()}${GUIDE.three()}</div>`;
    if (!S.sawWay) { S.sawWay = true; MOTION.first($("#welcome .way")); }
    $("#wl-psn").addEventListener("confirm", () => openAdd());
    // Choosing to look is the permission to look; nothing is sent before.
    $("#wl-lan").addEventListener("confirm", async () => { S.cfg = await api.set_lan_search(true); openAdd("find"); });
    $("#wl-ip").addEventListener("confirm", async () => {
      const v = await OSK.open({ label: "Your PS5's address", layout: "ip", placeholder: "192.168.1.20", max: 39 });
      if (v === null) return;
      const r = await api.validate_host(v);
      if (r.error) return toast(r.error, "warn", 5000);
      openAdd("link", r.value);
    });
    if (NAV.top() === base) NAV.setFocus($(`#welcome #${was || "wl-psn"}`) || $("#wl-psn"), { instant: true, silent: true });
  }

  // How to reach the Control Center once the game is up (v1.42); on the home
  // screen too since v1.88 (UX laws: recognition over recall).
  function ccTip() {
    const name = { ps5: "Options", ps4: "Options", xbox: "Menu" }[GLYPH.family] || "Start";
    return GLYPH.family === "remote" ? "During the stream, press <b>Back</b> for the stream menu."
      : S.platform === "androidtv" ? `During the stream, hold ${GLYPH.options} <b>${name}</b> or press <b>Back</b> for the stream menu.`
      : MOUSE.on ? "During the stream, right-click for the Control Center."
      : GLYPH.family === "keyboard" ? "During the stream, press <b>Esc</b> for the Control Center."
      : `During the stream, hold ${GLYPH.options} <b>${name}</b> for the Control Center.`;
  }

  // One tip while you wait: the Control Center first, then a different one
  // each time. Only things that are true on this device.
  function waitTip() {
    const G = GLYPH, tips = [ccTip()], many = S.cfg.consoles.length > 1;
    if (G.family === "remote") tips.push(`On home, press Up for <b>Your PS5s</b>.`, `Hold ${G.cross} on a PS5 in the list to rename or remove it.`);
    else if (G.family !== "keyboard") tips.push(`On home, ${G.triangle} then ${G.cross} opens Settings.`, `On home, press Up for <b>Your PS5s</b>.`,
      `In Settings, ${G.l2} and ${G.r2} jump to the top and bottom.`, ...(many ? [`On home, ${G.l1} and ${G.r1} switch between your PS5s.`] : []),
      ...(S.platform === "androidtv" ? [] : [`After a stream, ${G.square} shows every number.`]));
    let n = 0; try { n = +localStorage.getItem("psr-tip") || 0; store("psr-tip", n + 1); } catch {}
    return tips[n % tips.length];
  }

  // ------------------------------------------- v2.2: streams, minute by minute
  // The user's glass-dashboard redesign (11 Dec): one dot ring for a verdict,
  // a filled line for "how has it been", a strip with one cell a minute, and
  // the last three streams on Home with every stream behind See all.
  // Four bars beside a grade: Excellent fills them, Poor lights one.
  const GRADE_BARS = { Excellent: 4, Good: 3, Fair: 2, Poor: 1 };
  const gradeBars = (g) => (GRADE_BARS[g] ? `<span class="g-bars ${gradeCls(g)}" aria-hidden="true">${[1, 2, 3, 4].map((i) => `<i${i <= GRADE_BARS[g] ? ' class="on"' : ""}></i>`).join("")}</span>` : "");
  const isShort = (sm) => sm.grade === "Short"; // under 5 minutes: no grade (core/report.py)
  const gradeCls = (g) => `g-${String(g || "none").toLowerCase()}`;
  function startedAt(sm) {
    const d = sm && sm.started ? new Date(sm.started.replace(" ", "T")) : null;
    return d && !isNaN(d) ? d : null;
  }
  function whenText(sm, withTime = true) {
    const d = startedAt(sm);
    if (!d) return "";
    const today = d.toDateString() === new Date().toDateString();
    const day = today ? "Today" : d.toLocaleDateString(LANG.loc(), { day: "numeric", month: "short" });
    return withTime ? `${day}, ${LANG.time(d)}` : day;
  }
  // Each minute's cell: red when it reconnected, amber when more than a few frames were lost
  // or the frame rate fell under 90% of the target, green otherwise.
  function minuteCells(sm) {
    const tl = sm.timeline; if (!tl || !tl.mbps) return [];
    const step = (tl.step_min || 1) * 60, tgt = sm.fps_target || 60;
    const bad = new Set((tl.drops || []).map((d) => Math.floor(d.at_s / step)));
    return tl.mbps.map((m, i) => {
      if (bad.has(i)) return "bad";
      if (m == null && tl.fps[i] == null) return "none";
      return (tl.lost[i] || 0) > 3 || (tl.fps[i] != null && tl.fps[i] < tgt * 0.9) ? "warn" : "good";
    });
  }
  // The PS5 aimed for more than twice what came: drawn to that height the stream is
  // a flat line at the foot, so the graph fits what came and its key says the aim.
  function aimAbove(tl) {
    const most = Math.max(...(tl.aim || []).map((x) => x || 0), 0);
    return most > 2 * Math.max(5, ...tl.mbps.map((x) => x || 0)) ? Math.round(most) : 0;
  }
  // The filled line (Mbps), the dashed PS5 aim, amber rough patches and red
  // reconnect marks. Drawn in a 1000 x H box stretched to the width.
  function sessionChart(sm, h, mini) {
    const tl = sm.timeline; if (!tl || !tl.mbps || tl.mbps.length < 2) return "";
    const v = tl.mbps.map((x) => x || 0), n = v.length, W = 1000;
    const top = Math.max(5, ...v, ...(aimAbove(tl) ? [] : tl.aim || []).map((x) => x || 0)) * 1.2;
    const X = (i) => (i / (n - 1)) * W, Y = (x) => h - (x / top) * h;
    const line = v.map((x, i) => `${X(i).toFixed(1)},${Y(x).toFixed(1)}`).join(" ");
    let o = `<svg class="chart" viewBox="0 0 ${W} ${h}" preserveAspectRatio="none" style="height:${h}px" aria-hidden="true"><defs><linearGradient id="chart-fade" x2="0" y2="1"><stop/><stop offset="1"/></linearGradient></defs>`;
    o += `<polygon points="0,${h} ${line} ${W},${h}" class="area"/>`;
    if (!mini) roughPatches(sm).forEach((p) => { o += `<rect x="${(X(p.from) - W / n / 2).toFixed(1)}" y="0" width="${((p.to - p.from) * W / (n - 1) + W / n).toFixed(1)}" height="${h}" class="rough"/>`; }); // one block, also across a reconnect
    o += `<polyline points="${line}" class="line" vector-effect="non-scaling-stroke"/>`;
    const aim = (aimAbove(tl) ? [] : tl.aim || []).map((x, i) => (x ? `${X(i).toFixed(1)},${Y(x).toFixed(1)}` : null)).filter(Boolean);
    if (aim.length > 1) o += `<polyline points="${aim.join(" ")}" class="aim" vector-effect="non-scaling-stroke"/>`;
    const step = (tl.step_min || 1) * 60;
    (tl.drops || []).forEach((d) => { const x = X(Math.min(n - 1, d.at_s / step)).toFixed(1); o += `<line x1="${x}" x2="${x}" y1="0" y2="${h}" class="drop" vector-effect="non-scaling-stroke"/>`; });
    (tl.marks || []).forEach((at) => { const x = X(Math.min(n - 1, at / step)).toFixed(1); o += `<line x1="${x}" x2="${x}" y1="0" y2="${h}" class="mark" vector-effect="non-scaling-stroke"/>`; }); // "Mark this" in the Control Center
    return o + "</svg>";
  }

  // What each line in that graph is, for the ones it has.
  function chartKey(sm) {
    const tl = sm.timeline, on = [["aim", aimAbove(tl) ? `PS5 aimed for ${aimAbove(tl)} Mbps, above this graph` : "What the PS5 aimed for", (tl.aim || []).filter(Boolean).length > 1], ["mark", "You marked this", (tl.marks || []).length], ["drop", "Reconnects", (tl.drops || []).length]].filter((x) => x[2]);
    return on.length ? `<div class="chart-key" dir="auto">${on.map(([k, t]) => `<span><svg viewBox="0 0 18 12" aria-hidden="true"><path class="${k}" d="${k === "aim" ? "M0 6H18" : "M9 0V12"}"/></svg>${t}</span>`).join("")}</div>` : "";
  }

  // The last stream, in one line; Cross opens every stream.
  const fmtMin = (s, words) => { const t = Math.round((s || 0) / 60), h = Math.floor(t / 60), m = t % 60; return t < 1 ? "under a minute" : h ? `${h} h ${m} min` : words ? `${m} minute${m === 1 ? "" : "s"}` : `${m} min`; };
  function played() { const a = (S.recent || []).filter((x) => x.played_s); return a.length || !(S.lastSession && S.lastSession.played_s) ? a : [S.lastSession]; }
  function lastStreamLine() {
    const el = $("#hero-last"), sm = played()[0], had = base.focused && base.focused.id === "last-stream";
    // On Mondays, last week in this place, until it's been opened once.
    const wk = ST.week(played());
    if (wk && wk.monday && localStorage.getItem("psr-week") !== wk.id) {
      el.innerHTML = `<div class="last" data-focus id="last-stream" data-week role="button"><b>Your week</b><span>${fmtMin(wk.total)} in ${wk.count} stream${wk.count === 1 ? "" : "s"}</span>${ST.weekBars(wk)}<span class="all">Open ${ICON.chev}</span></div>`;
      $("#last-stream").addEventListener("confirm", () => openWeek(wk));
      if (had) { if (NAV.top() === base) NAV.setFocus($("#last-stream"), { instant: true, silent: true }); else base.focused = $("#last-stream"); }
      return;
    }
    const n = sm ? sm.reconnects || 0 : 0;
    el.innerHTML = !sm ? S.platform === "androidtv" ? "" /* the TV keeps no history */ : `<div class="last none"><span><b>Your first stream goes here</b> How long you played and how smooth it was</span><svg viewBox="0 0 300 40" aria-hidden="true"><path d="M4 28C40 6 70 6 104 20S180 36 214 18S270 10 296 20"/></svg></div>`
      : `<div class="last" data-focus id="last-stream" role="button"><b class="${gradeCls(sm.grade)}">${esc(isShort(sm) ? "Stream" : sm.grade || "Stream")}</b><span>Last stream, ${fmtMin(sm.played_s)}${n ? ` with ${n === 1 ? "one reconnect" : `${n} reconnects`}` : ""}</span>${sessionChart(sm, 36, true)}<span class="all">All streams ${ICON.chev}</span></div>`;
    if (!sm) { if (!S.sketched) { S.sketched = true; MOTION.sketch($(".last.none svg")); } return; }
    $("#last-stream").addEventListener("confirm", openHistory);
    if (had) { if (NAV.top() === base) NAV.setFocus($("#last-stream"), { instant: true, silent: true }); else base.focused = $("#last-stream"); }
  }

  // What went wrong and when, in a sentence or two (the summary and history).
  // A rough patch is a run of minutes with lost frames, a low frame rate or a drop.
  function roughPatches(sm) {
    const out = [], rough = minuteCells(sm).map((c) => c === "warn" || c === "bad");
    rough.forEach((r, i) => { if (r) { if (rough[i - 1]) out[out.length - 1].to = i; else out.push({ from: i, to: i }); } });
    return out;
  }
  const longest = (list) => list.reduce((a, b) => (!a || b.to - b.from > a.to - a.from ? b : a), null);
  function patchText(p, sm) {
    const k = sm.timeline.step_min || 1, a = p.from * k + 1, b = (p.to + 1) * k;
    return a === b ? `minute ${a}` : `minute ${a} to ${b}`;
  }
  // "Mark this" in the Control Center: the minutes the player marked.
  function marked(sm) {
    const m = [...new Set(((sm.timeline && sm.timeline.marks) || []).map((at) => Math.floor(at / 60) + 1))];
    return m.length ? `You marked minute${m.length > 1 ? "s" : ""} ${m.length > 1 ? `${m.slice(0, -1).join(", ")} and ` : ""}${m[m.length - 1]}.` : "";
  }
  function story(sm) {
    const list = roughPatches(sm), top = longest(list), n = sm.reconnects || 0;
    const drops = (sm.timeline && sm.timeline.drops) || [], via = sm.route === "away" ? "through PSN" : "on your home network";
    return [top ? `${list.length === 1 ? "One rough patch," : `${list.length} rough patches, the longest`} ${top.from === top.to ? "at" : "from"} ${patchText(top, sm)}.` : sm.timeline && !n ? "No rough patches." : "",
      !n ? "" : n === 1 ? `The connection ${via} dropped and PSRelay was back${drops[0] ? ` in ${fmtDur(drops[0].len_s)}` : ""}.` : `The connection ${via} dropped ${n} times and PSRelay reconnected each time.`, marked(sm)].filter(Boolean).join(" ");
  }

  // The one number box used after a stream and in the history, with the names
  // the Control Center uses. A number that isn't good also says so in a word.
  const nTile = (label, value, unit, w) => `<div class="n-tile"><div class="k"><span>${label}</span>${w ? `<b class="${w[0]}">${w[1]}</b>` : ""}</div><div class="n ${w ? w[0] : ""}">${value ?? '<span class="na">Not measured</span>'}${value != null && unit ? ` <small>${unit}</small>` : ""}</div></div>`;
  const band = (v, good, ok, words) => (v == null || good(v) ? null : ok(v) ? ["warn", words[0]] : ["bad", words[1]]);
  function mainTiles(sm) {
    const tgt = sm.fps_target || 60;
    return nTile("Frame rate", sm.fps_avg, "fps", band(sm.fps_avg, (v) => v >= tgt * 0.95, (v) => v >= tgt * 0.8, ["A little low", "Low"]))
      + nTile("Delay", sm.rtt_ms != null ? Math.round(sm.rtt_ms) : null, "ms", band(sm.rtt_ms, (v) => v < 80, (v) => v < 120, ["OK", "Slow"]))
      + nTile("Bitrate", sm.mbps_avg, "Mbps") + nTile("Reconnects", sm.reconnects || 0);
  }
  // Square: the smaller numbers too, as a list. What wasn't measured is one line under it.
  function moreTiles(sm) {
    const st = sm.settings || {}, loss = sm.loss_avg_pct ?? sm.loss_max_pct, upm = sm.unrepaired_per_min;
    const rows = [["Lowest frame rate", sm.fps_min, "fps"], ["Packet loss", loss, "%", band(loss, (v) => v <= 0.5, (v) => v <= 2, ["Some", "High"])],
      upm != null ? ["Freezes", upm, "a minute", band(upm, (v) => v <= 0.2, (v) => v <= 1, ["Some", "Many"])] : ["Frames lost", sm.frames_lost],
      [S.platform === "androidtv" ? "TV delay" : "PC delay", sm.pc_ms, "ms"], ["Connected in", sm.connect_s != null ? Math.round(sm.connect_s) : null, "s"],
      ["PS5 aimed for", sm.ps_target_mbps, "Mbps"], ["Picture", sm.resolution ? sm.resolution.replace("x", " × ") : st.resolution ? `${st.resolution}p` : null, sm.upscaled_to ? `to ${sm.upscaled_to === 2160 ? "4K" : "2K"}` : ""],
      ["Video", st.codec ? codecLabel(st.codec) : null, sm.decode ? (sm.decode === "hw" ? "hardware" : "software") : ""]];
    const not = rows.filter(([, v]) => v == null);
    return `<div class="n-list">${rows.filter(([, v]) => v != null).map(([k, v, unit, w]) => `<div><span>${k}</span><b class="${w ? w[0] : ""}">${w ? `<em>${w[1]}</em>` : ""}${v}${unit ? ` <small>${unit}</small>` : ""}</b></div>`).join("")}</div>${
      not.length ? `<p class="n-not">Not measured this time: ${not.map(([k]) => `<span>${k}</span>`).join("")}</p>` : ""}`;
  }
  // A dial, `v` (0 to 1) of it lit, with `inside` in the middle.
  const dial = (v, cls, inside) => `<div class="dial ${cls}"><svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="50" pathLength="100" stroke-dasharray="75 100"/><circle class="v" cx="60" cy="60" r="50" pathLength="100" stroke-dasharray="${(75 * Math.max(0.03, Math.min(1, v))).toFixed(1)} 100"/></svg><div>${inside}</div></div>`;
  // Three things you feel, longer is better. One that wasn't measured is left out.
  function feelBars(sm) {
    const f = (x) => Math.max(0.05, Math.min(1, x)), fps = sm.fps_avg, tgt = sm.fps_target || (sm.settings || {}).fps || 60;
    const rows = [["Steady picture", fps == null ? null : f((fps / tgt - 0.7) / 0.3)], ["Quick response", sm.rtt_ms == null ? null : f(1 - (sm.rtt_ms - 15) / 135)], ["Kept connection", f(1 - (sm.reconnects || 0) * 0.25)]];
    return `<div class="feel" aria-hidden="true">${rows.filter(([, x]) => x != null).map(([n, x]) => `<div>${n}<i><b style="width:${Math.round(x * 100)}%"></b></i></div>`).join("")}</div>`;
  }
  // One stream: the verdict, what happened, the chart and four numbers.
  // `all` swaps the chart for every number.
  function streamPage(sm, h, all) {
    const e = sm.ending || {}, bad = !!e.title && !["user", "normal"].includes(e.kind), g = sm.grade && sm.grade !== "None" && !isShort(sm) ? sm.grade : "";
    const top = longest(roughPatches(sm)), n = sm.timeline && sm.timeline.mbps ? sm.timeline.mbps.length : 0, chart = sessionChart(sm, h);
    const at = top && n > 1 ? Math.min(80, Math.max(18, ((top.from + top.to) / 2 / (n - 1)) * 100)) : 0;
    const say = [bad && sm.played_s ? `${e.title}.` : "", bad ? e.detail : "", bad ? e.tip : "", sm.played_s ? story(sm) : ""].filter(Boolean).join(" ");
    const graph = !sm.played_s ? "" : !chart ? `<p class="say">No minute by minute record for this stream.</p>`
      : `<div class="s-chart" dir="ltr" data-focus id="s-graph" role="slider" aria-label="Bitrate, minute by minute">${chartKey(sm)}${chart}<div class="axis"><span>0 min</span>${isBest(sm) ? `<b class="best">Your longest smooth stream yet</b>` : ""}${top ? `<b class="warn" style="left:${at.toFixed(1)}%">${patchText(top, sm).replace("m", "M")}</b>` : ""}<span>${fmtMin(sm.played_s)}</span></div></div>`;
    const head = `<h2>${!sm.played_s ? esc(e.title || "The stream ended") : `${g ? `<span class="${gradeCls(g)}">${g}</span>, ` : ""}${fmtMin(sm.played_s, true)}`}</h2>
      <p class="say">${sm.played_s && isShort(sm) ? "<span>Too short to grade.</span> " : ""}<span>${esc(say)}</span></p>`;
    return `${g && sm.played_s ? `<div class="s-top">${dial(GRADE_BARS[g] / 4, gradeCls(g), "")}<div>${head}</div>${feelBars(sm)}</div>` : head}${all ? "" : graph}${all ? "" : ST.helped(sm, changedText) || ST.why(sm)}
      ${sm.played_s || all ? `<div class="n-tiles">${mainTiles(sm)}</div>${all ? moreTiles(sm) : ""}` : ""}`;
  }

  // A changed setting in words: "Bitrate 40 to 20".
  function changedText(key, was, now) {
    const r = [...PIC_ROWS, ...SMOOTH_ROWS].find((x) => x.key === key), say = (v) => { const o = r && (r.options || []).find((x) => x[0] === v || String(x[0]) === String(v)); return o ? o[1] : v === true ? "On" : v === false ? "Off" : String(v); };
    return `${r ? r.label : key === "bitrate_mbps" ? "Bitrate" : key.replace(/_/g, " ")} ${say(was)} to ${say(now)}`;
  }
  // What the pages remember. The Windows window forgets its storage when it closes,
  // so there a file keeps it too (core/remembered.py), written one at a time, in order.
  let keepIn = null;
  function recall(all) { Object.entries(all).forEach(([k, v]) => localStorage.setItem(k, v)); keepIn = Promise.resolve(); }
  function store(k, v) { localStorage.setItem(k, v); if (keepIn) keepIn = keepIn.then(() => api.remember(k, String(v))).catch(() => {}); }
  const GUIDE = GUIDES({ $, store, save: () => save(), toast: (...a) => toast(...a), esc: (x) => esc(x), S, api: new Proxy({}, { get: (_, k) => (...a) => api[k](...a) }), openModal: (...a) => { openModal(...a); below(); }, aboutRow, closeModal: (m) => closeModal(m), goTo: (...a) => goTo(...a), openPs5s: () => { if (settingsOpen()) closeSettings(); openPs5s(); },
    word: (key) => { const row = EVERY_ROW().find((r) => r.key === key); return valueText(row, getVal(row)); }, padName: () => FAMILY_LABEL[S.pad.family || "generic"] });
  const TRY = TRYOUT({ $, esc: (x) => esc(x), S, api: new Proxy({}, { get: (_, k) => (...a) => api[k](...a) }), openModal: (...a) => openModal(...a), closeModal: (m) => closeModal(m), toast: (...a) => toast(...a) });
  const ST = STREAMS({ esc: (x) => esc(x), startedAt, whenText, fmtMin, gradeCls, gradeBars, minuteCells, nTile, dial });
  // The graph under the pad: Left / Right move a minute, Cross swaps the worst
  // and the best one, Circle goes back to the buttons. For the summary and history.
  function graphKeys(m, back) {
    let at = null, of = null;
    const on = (sm, a, el) => {
      if (!el || el.id !== "s-graph") return false;
      const r = ST.minutes(sm); if (!r) return false;
      if (a === "cross" && MOUSE.on) return true; // the pointer is on its minute already
      if (a === "left" || a === "right") at = Math.min(r.n - 1, Math.max(0, at + (a === "right" ? 1 : -1)));
      else if (a === "cross") at = at === r.worst ? r.best : r.worst;
      else if (a === "circle") { NAV.setFocus($(back(), m)); return true; } else return false;
      ST.showMinute(el, sm, at); NAV.renderPrompts(); return true;
    };
    const focus = (sm, el) => {
      const g = $("#s-graph", m); if (!g) return;
      if (el !== g) { ST.showMinute(g, sm, null); return; }
      const r = ST.minutes(sm); if (!r) return;
      if (of !== sm || at == null) { at = r.worst; of = sm; }
      ST.showMinute(g, sm, at);
    };
    // The mouse: the minute under the pointer.
    const point = (sm) => { m.onmousemove = (e) => {
      const g = $("#s-graph", m), one = sm(), r = MOUSE.on && g && one && ST.minutes(one); if (!r) return;
      if (!g.contains(e.target)) { if (g.dataset.on) { delete g.dataset.on; ST.showMinute(g, one, null); } return; }
      const b = g.getBoundingClientRect(), i = Math.round(Math.max(0, Math.min(1, (e.clientX - b.left) / b.width)) * (r.n - 1));
      if (g.dataset.on !== String(i)) { g.dataset.on = i; ST.showMinute(g, one, i); }
    }; };
    const prompts = (sm) => { const r = ST.minutes(sm); return [["dpad", "Minute"], ["cross", r && at === r.worst ? "Best minute" : "Worst minute"], ["circle", "Back"]]; };
    return { on, focus, prompts, point };
  }
  function openWeek(wk) {
    const m = $("#modal-options"), close = () => { closeModal(m); lastStreamLine(); };
    store("psr-week", wk.id);
    m.innerHTML = `<h2>Your week</h2><div class="week-card">${ST.weekBars(wk)}<div class="n">${fmtMin(wk.total)}<small>in ${wk.count} stream${wk.count === 1 ? "" : "s"}</small></div></div>
      <p><b>Best:</b> ${esc(whenText(wk.best))}, ${isShort(wk.best) ? "" : `${esc(wk.best.grade || "")} for `}${fmtMin(wk.best.played_s)}.</p>${wk.tip ? `<p><b>One tip:</b> ${esc(wk.tip.tip)}</p>` : ""}
      <div class="actions"><span class="btn main" data-focus id="wk-ok">OK</span><span class="btn" data-focus id="wk-all">All streams</span></div>`;
    $("#wk-ok", m).addEventListener("confirm", close);
    $("#wk-all", m).addEventListener("confirm", () => { close(); openHistory(); });
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Back"]], onBack: close });
  }

  // The last 14 days, one light a day, as tall as that day was long.
  function twoWeeks(list) {
    const now = new Date(), days = Array.from({ length: 14 }, (_, i) => { const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 13 + i); return { d, s: 0 }; });
    list.forEach((x) => { const t = startedAt(x), day = t && days.find((e) => e.d.toDateString() === t.toDateString()); if (day) day.s += x.played_s; });
    const top = Math.max(...days.map((e) => e.s)); if (!top) return "";
    return `<div class="weeks" role="img" aria-label="${fmtMin(days.reduce((a, e) => a + e.s, 0))} in the last two weeks">${days.map((e, i) =>
      `<span class="${i === 13 ? "today" : ""}"><i${e.s ? ` style="height:${Math.max(12, Math.round((e.s / top) * 100))}%"` : ' class="none"'}></i>${e.d.toLocaleDateString(LANG.loc(), { weekday: "narrow" })}</span>`).join("")}</div>`;
  }

  // Every stream: the list on the left, the focused one's page on the right.
  // L1 / R1 change the page (the PS5's tab buttons): the list, a month of days,
  // and what it all adds up to (v2.40). L2 / R2 sift the list: home or PSN.
  function openHistory() {
    const m = $("#modal-history"), PAGES = ["List", "Month", "Totals"], ROUTES = [["", "All"], ["home", "At home"], ["away", "PSN"]];
    let page = 0, way = 0, all = false, list = [], at = 0, day = "", back = 0, cmp = null, mon = null;
    const every = () => played(), lists = () => page === 0;
    const G = graphKeys(m, () => "#h-again"); G.point(() => list[at]);
    const detail = () => {
      const sm = list[at], two = cmp && sm && cmp !== sm;
      $("#h-one", m).innerHTML = !sm ? "" : `${two ? ST.pair(sm, cmp) : streamPage(sm, 120, all)}${cmp && !two ? '<p class="say tip">Pick another stream to put over this one.</p>' : ""}<div class="actions"><span class="btn main" data-focus id="h-again" data-left="[data-stream='${at}']">Play again</span></div>`;
      if (sm) $("#h-again", m).addEventListener("confirm", () => { closeModal(m); playAgain(sm); });
    };
    const item = (x, i) => {
      return `<div class="row s-row${x === cmp ? " marked" : ""}" data-focus data-stream="${i}" data-key="${esc(x.started || i)}" data-right="#h-again" role="button" aria-label="${esc(`${x.grade || ""} stream, ${whenText(x)}, ${fmtMin(x.played_s)}`)}"><div><div class="label">${esc(whenText(x))}</div><div class="help">${fmtMin(x.played_s)}</div></div><div class="value"><b class="${gradeCls(x.grade)}">${esc(x.grade || "")}</b>${gradeBars(x.grade)}</div></div>`;
    };
    const body = () => {
      if (page === 2) return every().length ? `<div class="h-sum">${ST.totals(every())}</div>` : "<p>No streams yet.</p>";
      if (page === 1) { mon = ST.month(every(), back); return `<div class="h-body h-month"><div><h3>${esc(mon.title)}${MOUSE.round("back", "l2", "Month before")}${MOUSE.round("next", "r2", "Month after")}</h3>${mon.html}</div><div class="h-side"><div class="h-one" id="h-one"></div>${mon.chips}</div></div>`; }
      return `<div class="h-body"><div class="h-list" data-scroll-col data-nav-group>${list.map(item).join("") || `<p>No streams ${way === 2 ? "through PSN" : way ? "on the home network" : ""} yet.</p>`}</div><div class="h-one" id="h-one"></div></div>`;
    };
    const tabs = (names, on) => names.map((t, k) => `<span class="${k === on ? "on" : ""}">${t}</span>`).join("");
    const draw = (open) => {
      const a = every(), in30 = a.filter((x) => { const d = startedAt(x); return d && Date.now() - d.getTime() < 30 * 864e5; });
      const lamps = MOTION.lamps(m), sift = lists() && MOTION.sift($(".h-list", m)), opened = !$(".h-head", m);
      list = lists() ? a.filter((x) => (!way || (x.route === "away") === (way === 2)) && (!day || dayOf(x) === day)) : [];
      at = Math.max(0, open ? list.indexOf(open) : 0);
      m.innerHTML = `<div class="h-head"><div><h2>Your streams</h2><p>${day ? esc(whenText(list[0], false)) + " only" : `${in30.length} stream${in30.length === 1 ? "" : "s"}, ${fmtMin(in30.reduce((t, x) => t + x.played_s, 0))} in 30 days`}</p></div>
          ${lists() && a.length ? `<div class="fort"><span>Last 14 days</span>${twoWeeks(a)}</div>` : ""}<div class="h-filter">${GLYPH.l1}<span class="seg" id="h-page">${tabs(PAGES, page)}</span>${GLYPH.r1}${lists() ? `<span class="seg" id="h-way">${tabs(ROUTES.map((x) => x[1]), way)}</span>` : ""}</div></div>${body()}`;
      $$("#h-page > span", m).forEach((s, k) => s.addEventListener("click", () => { page = k; day = ""; draw(); }));
      $$("#h-way > span", m).forEach((s, k) => s.addEventListener("click", () => { way = k; day = ""; draw(); }));
      MOTION.slide(m, lamps);
      if (lists()) { detail(); MOTION.draw($("#h-one", m)); sift($(".h-list", m)); if (opened) MOTION.result(m); }
      NAV.setFocus(m.querySelector(`[data-stream="${at}"]`) || m.querySelector(".day.today") || m.querySelector(".day[data-focus].ok, .day[data-focus].rough, [data-focus]") || m, { instant: true });
      requestAnimationFrame(below);
    };
    const dayOf = (x) => { const d = startedAt(x); return d ? `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}` : ""; };
    openModal(m, { prompts: (el) => (el && el.id === "s-graph" ? G.prompts(list[at]) : page === 1 ? [["cross", "This day's streams"], ["l2r2", "Other month"], ["l1r1", "Page"], ["circle", "Back"]]
        : page === 2 ? [["cross", "Open"], ["l1r1", "Page"], ["circle", "Back"]]
        : [["triangle", cmp ? "Stop comparing" : "Compare"], ["square", all ? "Fewer numbers" : "Every number"], ["l2r2", "Home or PSN"], ["l1r1", "Page"], ["circle", day ? "All days" : "Back"]]),
      onBack: () => { if (day) { day = ""; page = 1; draw(); } else closeModal(m); },
      onFocus: (el) => {
        if (el.dataset.day) { aboutRow(m, el); $("#h-one", m).innerHTML = ST.dayPage(el.dataset.day, mon.by); ST.light(m, el.dataset.day); return; }
        const i = +el.dataset.stream; if (el.dataset.stream !== undefined && i !== at) { at = i; const was = MOTION.shape($("#h-one", m)); detail(); MOTION.bend($("#h-one", m), was); }
        if (lists() && list[at]) { aboutRow(m, $(`[data-stream="${at}"]`, m)); G.focus(list[at], el); }
      },
      onAction: (a, el) => {
        if (list[at] && G.on(list[at], a, el)) return true;
        if (["l1", "r1", "l1r1"].includes(a)) { page = (page + (a === "l1" ? 2 : 1)) % 3; day = ""; draw(); return true; }
        if (lists() && (a === "l2" || a === "r2")) { way = (way + (a === "r2" ? 1 : 2)) % 3; day = ""; draw(); return true; }
        if (page === 1 && (a === "l2" || a === "r2")) { back = Math.max(0, Math.min(11, back + (a === "l2" ? 1 : -1))); draw(); return true; }
        if (a === "cross" && el && el.dataset.day) { if (!mon.by[el.dataset.day]) return toast("No streams that day."), true; day = el.dataset.day; page = way = 0; draw(); return true; }
        if (a === "cross" && el && el.dataset.route) { page = 0; way = el.dataset.route === "away" ? 2 : 1; draw(); return true; }
        if (a === "cross" && el && el.dataset.open) { const x = every()[+el.dataset.open]; page = way = 0; draw(x); return true; }
        if (!lists() || !list[at]) return false;
        if (a === "triangle") { cmp = cmp ? null : list[at]; draw(list[at]); return true; }
        if (a === "square") { all = !all; const on = el && el.closest("#h-one"); detail(); if (all) MOTION.unpack($("#h-one", m)); if (on) NAV.setFocus($("#h-again", m), { instant: true }); NAV.renderPrompts(); return true; }
        return false;
      } });
    draw();
  }
  // The same PS5 again, when it's still here.
  function playAgain(sm) {
    const i = S.cfg.consoles.findIndex((c) => c.name === sm.console);
    // Renamed or removed since: with several PS5s, never wake one you didn't pick.
    if (i < 0 && S.cfg.consoles.length > 1) return toast(`${sm.console} isn't in your list any more. Pick a PS5 and play from there.`, "warn", 5000);
    if (i >= 0) S.focusIndex = i;
    renderConsoles(); connect(S.focusIndex);
  }

  // Shared by connecting, reconnecting, a failed start and the summary: the
  // PS5 top left, battery (on Bluetooth) and time top right.
  const pageHead = (name) => `<span class="thumb">${ICON.ps5}</span><div class="sh-name"><b>${esc(name)}</b></div><span class="battery">${$("#battery").innerHTML}</span><span class="clock">${$("#clock").textContent}</span>`;

  const base = {
    root: $(".app"), initial: "#btn-connect",
    // Triangle moves to the Settings gear; Options switches full screen; Up on
    // Connect opens your PS5s, and so does the button top left.
    prompts: (el) => {
      if (el && el.id === "full-icon") return [["cross", fullLabel()], ["circle", "Back"]];
      if (el && el.id === "gear-icon") return [["cross", "Open settings"], ["circle", "Back"]];
      if (el && el.id === "ps5-pill") return [["cross", "Your PS5s"], ["circle", "Back"], ["triangle", "Settings"]];
      if (el && el.id === "last-stream") return [["cross", el.dataset.week !== undefined ? "Your week" : "All streams"], ["circle", "Back"], ["triangle", "Settings"]];
      if (!S.cfg || !el || el.id !== "btn-connect") return [["cross", "Select"], ["triangle", "Settings"]];
      return [["cross", el.textContent], S.cfg.consoles.length > 1 ? ["l1r1", "Other PS5"] : ["dpad", "Up for your PS5s"], ["triangle", "Settings"], ...(S.platform === "androidtv" ? [] : [["options", fullLabel()]])];
    },
    onBack: () => { const f = base.focused; if (f && f.id !== "btn-connect" && !f.closest("#welcome")) homeFocus(); },
    onAction: (a, el) => {
      if (a === "triangle") { NAV.setFocus($("#gear-icon")); return true; }
      if (a === "options") { if (S.cfg && S.platform !== "androidtv") setFullscreen(!S.cfg.fullscreen); return true; } // a TV app is always full screen
      if (a === "down" && el && el.closest(".topbar")) { homeFocus(); return true; }
      if (!el || !S.cfg || !S.cfg.consoles.length) return false;
      if (a === "up" && el.id === "btn-connect") { openPs5s(); return true; }
      // L1 / R1: the previous or next PS5.
      const n = S.cfg.consoles.length;
      if ((a === "l1" || a === "r1") && n > 1) { const next = MOTION.leave($("#hero"), a === "r1" ? 1 : -1); S.focusIndex = (S.focusIndex + (a === "r1" ? 1 : n - 1)) % n; renderConsoles(); next(); return true; }
      return false;
    },
  };
  $("#ps5-pill").innerHTML = `${ICON.ps5}<b>Your PS5s</b>`;
  // Back to the first thing to do: Connect, or adding a PS5.
  function homeFocus() { NAV.setFocus(S.cfg && S.cfg.consoles.length ? $("#btn-connect") : $("#wl-psn")); }
  $("#full-icon").addEventListener("confirm", () => { if (S.cfg) setFullscreen(!S.cfg.fullscreen); });
  $("#gear-icon").addEventListener("confirm", () => openSettings());
  $("#ps5-pill").addEventListener("confirm", () => openPs5s());
  $("#btn-connect").addEventListener("confirm", () => connect(S.focusIndex));

  // ------------------------------------------------------ your PS5s (v2.26)
  // Everything about your PS5s in one panel: which one to use, how to reach
  // it, adding one, the PlayStation account and the network search.
  const ROUTE_HELP = { auto: "Tries your home network first, then PSN", home: "Only on your home network, never through PSN", psn: "Always through PSN. Connects sooner when you're away" };
  const routesOf = (c) => (c.host ? [["auto", "Automatic"], ["home", "At home"], ["psn", "PSN"]] : [["auto", "Automatic"], ["psn", "PSN"]]);
  const routeOf = (c) => (routesOf(c).some(([k]) => k === c.route) ? c.route : "auto");
  // The way there, small: a straight line at home, an arc over the globe
  // through PSN. Automatic takes the line first, with the arc behind it.
  const routeWay = (r) => `<svg class="r-way" viewBox="0 0 150 50" aria-hidden="true"><path d="${S.platform === "androidtv" ? "M5 13h38v23H5zM15 41h18" : "M10 34V20q0-3 3-3h22q3 0 3 3v14M5 34h38l1 3H4z"}M128 10h12v32h-12zM134 10v32"/><g class="${r === "home" ? "r-off" : ""}"><circle cx="85" cy="30" r="12"/><ellipse cx="85" cy="30" rx="5" ry="12"/></g><path class="${r === "psn" ? "r-off" : "r-lit"}" d="M50 30H122"/><path class="${r === "psn" ? "r-lit" : r === "auto" ? "r-dots" : "r-off"}" d="M50 28Q85 -14 122 28"/></svg>`;
  let routeAt = 0; // whose route the row in "Your PS5s" shows
  function openPs5s() {
    routeAt = S.focusIndex;
    const m = $("#modal-ps5s"), close = () => { MOTION.furl(m, MOTION.box($("#ps5-pill"))); closeModal(m); renderConsoles(); };
    m.innerHTML = `<h2>Your PS5s</h2><div class="list" id="ps5-list" data-scroll-col></div>`;
    m.classList.add("show"); // so the rows can be measured and focused
    renderPs5s();
    openModal(m, { initial: `#ps5-${S.focusIndex}`, onBack: close,
      prompts: (el) => (el && el.dataset.ps5 !== undefined ? [["cross", "Use this PS5"], ["square", "Rename or remove"], ["circle", "Back"]]
        : [["cross", el && el.dataset.stepper !== undefined ? "Switch" : "Select"], ["circle", "Back"]]),
      onFocus: (el) => { const i = el.dataset.ps5; if (i !== undefined && +i !== routeAt) { routeAt = +i; renderPs5s(); } },
      onAction: (a, el) => { if (a === "square" && el && el.dataset.ps5 !== undefined) { openOptions(+el.dataset.ps5); MOTION.turn(el, $("#modal-options")); return true; } return false; } });
    MOTION.bloom(m, MOTION.box($("#ps5-pill"))); MOTION.deal($$(".ps5-card", m), S.newPs5 ? S.cfg.consoles.findIndex((c) => c.name === S.newPs5) : -1); S.newPs5 = "";
  }
  function renderPs5s() {
    const box = $("#ps5-list"); if (!box) return;
    const m = $("#modal-ps5s"), layer = NAV.top(), was = layer.root === m && layer.focused ? layer.focused.id : "", acc = S.psn;
    const cons = S.cfg.consoles, states = new Map($$(".ps5-card[data-st]", box).map((el) => [el.dataset.name, el.dataset.st]));
    const ps5 = (c, i) => {
      const st = consoleStatus(c);
      return `<div class="ps5-card" data-focus data-ps5="${i}" data-name="${esc(c.name)}" data-st="${st[0]}" id="ps5-${i}" role="button"><img src="${picOf(c)}"${rests(st[0])} alt=""><b>${esc(c.name)}</b><span>${statusDot(st[0])}${esc(st[1])}</span>${MOUSE.round("more", "square", "Rename or remove")}</div>`;
    };
    // How the PS5 you were last on connects: one row under the pictures.
    routeAt = Math.min(routeAt, cons.length - 1);
    const at = cons[routeAt], r = at && routeOf(at);
    const route = !at ? "" : `<div class="row p-route" data-focus data-stepper id="ps5-route"><div class="r-say"><div class="label">${cons.length > 1 ? `Connect to ${esc(at.name)}` : "Connect"}</div><div class="help">${ROUTE_HELP[r]}</div></div>${routeWay(r)}<div class="value"><span class="seg">${routesOf(at).map(([k, n]) => `<span class="${k === r ? "on" : ""}">${n}</span>`).join("")}</span></div></div>`;
    const row = (id, ico, label, value) => `<div class="row" data-focus id="${id}">${ico}<div class="label">${label}</div><div class="value">${value}</div></div>`;
    box.innerHTML = `<div class="ps5-cards">${cons.map(ps5).join("")}<div class="ps5-card add" data-focus id="ps5-add" role="button"><span class="add-pic">${ICON.plus}<img src="console-off.svg" alt=""></span><b>Add a PS5</b></div></div>${route}<hr>${
      row("ps5-psn", ICON.user, "PlayStation account", acc.busy ? "Signing in…" : !acc.signed_in ? "Sign in" : acc.remote_ready === false ? "Sign in once more" : esc(acc.online_id))}<div class="list" id="eng-list"></div>`;
    rerender("eng");
    S.cfg.consoles.forEach((c, i) => {
      const el = $(`#ps5-${i}`, box), st = el.dataset.st, before = states.get(c.name);
      if (before && before !== st && [before, st].every((x) => x === "good" || x === "warn")) MOTION.state($("img", el), $(".dot", el), st === "good");
      el.addEventListener("confirm", () => { const go = MOTION.lift($("img", el)); closeModal(m); S.focusIndex = i; renderConsoles(); homeFocus(); go($(".hero-pic")); });
    });
    const nextRoute = async (dir) => {
      const rs = routesOf(at), k = rs.findIndex(([x]) => x === r);
      const cfg = await api.set_console_route(routeAt, rs[(k + dir + rs.length) % rs.length][0]), lamps = MOTION.lamps(box);
      S.cfg = cfg; paintStatuses(); MOTION.slide($("#ps5-list"), lamps); MOTION.route($("#ps5-route .r-way"));
    };
    if (at) { $("#ps5-route", box).addEventListener("step", (e) => nextRoute(e.detail)); $("#ps5-route", box).addEventListener("confirm", () => nextRoute(1)); }
    $("#ps5-add", box).addEventListener("confirm", () => { closeModal(m); openAdd(); });
    $("#ps5-psn", box).addEventListener("confirm", openPSN);
    const again = was && document.getElementById(was);
    if (again) NAV.setFocus(again, { instant: true, silent: true });
    requestAnimationFrame(below);
  }

  // ------------------------------------------------------- stream settings
  const codecLabel = (c) => ({ h264: "H.264", h265: "HEVC", h265_hdr: "HEVC HDR" })[c] || c;
  // PSRelay's engine streams everything; chiaki-ng only pairs consoles.
  // v2.26: Picture and Smoothness, by goal. On each, the few rows players
  // change often, then an expander for everything else.
  const isFsr = () => S.cfg && S.cfg.stream.upscale === "fsr";
  // Quality presets (v1.88), as other streaming apps offer.
  // They set resolution, bitrate and upscaling; frame rate,
  // codec and Lowest lag are rows of their own and no preset touches them.
  // Settings that match no preset show as Custom, so nothing changes by itself.
  // v2.25: the PS5 takes up to 100 Mbps at 1080p (config.py BITRATE_STEPS, kept in step by a test).
  const BITRATE_STEPS = [15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 100];
  const PRESET_KEYS = ["balanced", "high", "best"];
  const PRESET_NAMES = { balanced: "Balanced", high: "High", best: "Best", custom: "Custom" };
  const PRESET_HELP = {
    balanced: "Steady on busy Wi-Fi or a slower PC: 1080p at up to 25 Mbps, plain sharpening.",
    high: "Sharp 1080p at up to 40 Mbps, stepping down by itself on a weak link. Right for most homes and PSN.",
    best: "The most detail: up to 80 Mbps with FSR upscaling. Needs a strong connection; auto bitrate steps down if it can't carry it.",
    custom: "Your own mix, set under More picture settings. Try a preset: Custom brings your mix back.",
  };
  function presetValues(k) {
    const tv = S.platform === "androidtv";
    const v = { balanced: { bitrate_mbps: 25, upscale: "sharp" }, high: { bitrate_mbps: 40, upscale: tv ? "sharp" : "fsr" }, best: { bitrate_mbps: 80, upscale: "fsr" } }[k];
    return { resolution: 1080, bitrate_auto: true, upscale_to: "screen", ...v };
  }
  // v1.92 (field guide: error prevention and recovery): choosing a preset
  // keeps the player's own mix (config custom_mix), and Custom stays in the
  // list to bring it back, so trying a preset is never a one-way step.
  const MIX_KEYS = ["resolution", "bitrate_mbps", "bitrate_auto", "upscale", "upscale_to"];
  const hasMix = () => !!(S.cfg && S.cfg.custom_mix && Object.keys(S.cfg.custom_mix).length);
  // Latency modes (v1.95), named modes as other streaming apps offer: one choice
  // for the knobs that trade lag for smoothness (Lowest lag, Frame pacing,
  // Recovery, Frame generation), which stay rows of their own under More
  // connection settings. A mix that matches no mode is Custom and is kept while the
  // player tries a mode (config custom_lag), as the Quality presets do.
  const LAG_KEYS = ["competitive", "balanced", "smooth"];
  const LAG_NAMES = { competitive: "Shooters", balanced: "Most games", smooth: "Slower games", custom: "Custom" };
  const LAG_HELP = {
    competitive: "Each frame the moment it's ready: about 20 ms sooner than Most games, but fast motion can tear. For shooters and fighting games.",
    balanced: "No tearing, a steady rhythm on an uneven network, glitches hidden. Right for most games.",
    smooth: "Adds frame generation (30 fps moves like 60) and stronger glitch hiding, for slower games. About 17 ms more lag at 30 fps.",
    custom: "Your own mix, set under More connection settings. Try a mode: Custom brings your mix back.",
  };
  const LAG_MIX = ["present", "pacing", "recovery", "frame_gen"];
  function lagValues(k) {
    return {
      competitive: { present: "immediate", pacing: "low_latency", recovery: "smart", frame_gen: "off" },
      balanced: { present: "smooth", pacing: "adaptive", recovery: "smart", frame_gen: "off" },
      smooth: { present: "smooth", pacing: "adaptive", recovery: "strong", frame_gen: "linear" },
    }[k];
  }
  const hasLagMix = () => !!(S.cfg && S.cfg.custom_lag && Object.keys(S.cfg.custom_lag).length);
  function lagOf() {
    const st = S.cfg && S.cfg.stream;
    if (!st) return "balanced";
    return LAG_KEYS.find((k) => Object.entries(lagValues(k)).every(([key, val]) => (st[key] ?? lagValues("balanced")[key]) === val)) || "custom";
  }
  function presetOf() {
    const st = S.cfg && S.cfg.stream;
    if (!st) return "high";
    return PRESET_KEYS.find((k) => Object.entries(presetValues(k)).every(([key, val]) => (key === "bitrate_auto" ? st[key] !== false : st[key] === val))) || "custom";
  }
  // Rows for a PC only (pc: true) aren't shown on Android TV; tv: true the other way round.
  // One HDR choice (v2.26) for three settings: the format, its output and a screen without HDR.
  const hdrMode = () => { const s = S.cfg.stream; return s.codec !== "h265_hdr" || s.hdr === "off" ? "off" : s.hdr_sdr === "10bit" ? "always" : "on"; };
  const hdrValues = (v) => (v === "off" ? { codec: "h265" } : { codec: "h265_hdr", hdr: "auto", hdr_sdr: v === "always" ? "10bit" : "sdr" });
  const PIC_ROWS = [
    { key: "preset", label: "Quality", get help() { return PRESET_HELP[presetOf()]; }, kind: "seg", cards: { balanced: ["Up to 25 Mbps", "Busy Wi-Fi"], high: ["Up to 40 Mbps", "Most homes"], best: ["Up to 80 Mbps", "Strong connection"], custom: ["Your own mix"] }, get options() { return [...PRESET_KEYS.map((k) => [k, PRESET_NAMES[k]]), ...(presetOf() === "custom" || hasMix() ? [["custom", "Custom"]] : [])]; } },
    { key: "fsr_sharpness", label: "Sharpness", help: "Stronger shows more detail, but also more compression blocks in busy scenes. Uses FSR.", kind: "range", values: [2, 1.5, 1, 0.5, 0.2, 0], fmt: (v) => ({ 0: "Strongest", 0.2: "Strong (AMD default)", 0.5: "Medium", 1: "Light", 1.5: "Lighter", 2: "Lightest" })[v] ?? String(v), when: isFsr },
    { key: "hdr_mode", label: "HDR", get help() { return S.platform === "androidtv" ? "Brighter highlights and deeper colour, on a TV that shows HDR." : S.hdr === "off" ? "Your screen can show HDR, but Windows has it off, so games look normal for now. Turn on Use HDR in Windows: Settings, System, Display." : S.hdr === "none" ? "Windows finds no screen that shows HDR, so On looks the same as Off here. 10-bit always asks the PS5 for HDR anyway: more detail in dark scenes, a little less punch." : "On sends HDR when Windows' Use HDR is on for your screen, and asks the PS5 for normal colour when it isn't. 10-bit always asks for HDR either way: more detail in dark scenes, a little less punch on a normal screen."; }, kind: "seg", get options() { return [["off", "Off"], ["on", S.hdr === "off" && hdrMode() === "on" ? "On, off in Windows" : "On"], ...(S.platform === "androidtv" ? [] : [["always", "10-bit always"]])]; } },
    { pc: true, key: "color", label: "Colour", help: "Accurate is exactly what the PS5 sends. Vivid adds a little colour and contrast.", kind: "seg", options: [["accurate", "Accurate"], ["vivid", "Vivid"]] },
    { key: "fit", label: "Shape", help: "Fit keeps the true shape, and shows 1080p pixel for pixel on a screen only a little larger (sharpest). Stretch fills the whole screen: a little too tall and softer on a 16:10 laptop.", kind: "seg", options: [["fit", "Fit"], ["stretch", "Stretch"]] },
    { pc: true, key: "hwcheck", label: "Test this PC and connection", help: "Tests your graphics chip and your connection to the PS5, then suggests settings. You choose whether to use them.", kind: "check" },
    { kind: "expander", key: "tune", label: "More picture settings", help: "Resolution, bitrate, scaling, the video format and the decoder, one by one." },
    { key: "codec", label: "Video format", help: "HEVC looks sharper at the same bitrate, and HDR needs it. H.264 is for older graphics chips.", kind: "seg", options: [["h264", "H.264"], ["h265", "HEVC"]], adv: "tune" },
    { key: "resolution", label: "Stream resolution", help: "What the PS5 sends. 1080p is the most a PS5 streams, to any app. For a 2K picture, use Upscale to.", kind: "seg", options: [[720, "720p"], [1080, "1080p"]], adv: "tune" },
    { key: "bitrate_mbps", get label() { return S.cfg && S.cfg.stream.bitrate_auto ? "Bitrate (at most)" : "Bitrate"; }, get help() { return S.cfg && S.cfg.stream.bitrate_auto ? "Auto bitrate never asks for more than this. Higher is sharper: the PS5 takes up to 100 Mbps and spends it in busy scenes, if your connection carries it." : "Higher is sharper: the PS5 takes up to 100 Mbps and spends it in busy scenes. Lower it if the picture breaks up."; }, kind: "range", values: BITRATE_STEPS, fmt: (v) => `${v} Mbps`, adv: "tune" },
    { pc: true, key: "upscale", label: "Sharpening & scaling", help: "FSR 1.0 is AMD's upscaler and sharpener: the crispest. Steps down by itself on a slow graphics chip.", kind: "seg", options: [["off", "Off"], ["sharp", "Sharp"], ["enhanced", "Enhanced"], ["fsr", "FSR 1.0"]], adv: "tune" },
    { tv: true, key: "upscale", label: "Sharpening & scaling", help: "FSR 1.0, AMD's upscaler and sharpener as on Windows, upscales to your TV's resolution. Standard leaves it to the TV box.", kind: "seg", get options() { const u = S.cfg && S.cfg.stream.upscale; return [[u === "fsr" ? "sharp" : u || "sharp", "Standard"], ["fsr", "FSR 1.0"]]; }, adv: "tune" },
    { pc: true, key: "upscale_to", label: "Upscale to", help: "Upscales the PS5's 1080p to 2K with FSR, never larger than your screen: on a smaller screen it upscales to the screen's size, the most it can show. Steps down by itself if your graphics chip can't keep up.", kind: "seg", options: [["screen", "Screen"], ["1440", "2K"]], adv: "tune" },
    { tv: true, key: "upscale_to", label: "Upscale to", help: "The size FSR builds the picture at, never larger than your TV.", kind: "seg", options: [["screen", "Screen"], ["1440", "2K"]], when: isFsr, adv: "tune" },
    { key: "fsr_denoise", label: "FSR grain filter", help: "On keeps grain and compression noise soft. Off sharpens everything.", kind: "seg", options: [[false, "Off"], [true, "On"]], when: isFsr, adv: "tune" },
    { pc: true, key: "hw_decoder", label: "Video decoder", help: "Hardware decodes on the graphics chip with Vulkan Video, straight into the picture with no extra copy. Software is a last resort for driver problems.", kind: "seg", options: [["auto", "Hardware"], ["none", "Software"]], adv: "tune" },
  ];
  const SMOOTH_ROWS = [
    { pc: true, key: "lag_mode", label: "Feel", get help() { return LAG_HELP[lagOf()]; }, kind: "seg", cards: { competitive: ["Quickest, can tear"], balanced: ["Steady, no tearing"], smooth: ["Smoothest, a little later"], custom: ["Your own mix"] }, get options() { return [...LAG_KEYS.map((k) => [k, LAG_NAMES[k]]), ...(lagOf() === "custom" || hasLagMix() ? [["custom", "Custom"]] : [])]; } },
    { key: "fps", label: "Frame rate", help: "60 for smooth motion. 30 gives each frame twice the data at the same bitrate: clearer in motion, less smooth", kind: "seg", options: [[30, "30"], [60, "60"]] },
    { key: "bitrate_auto", label: "Lower bitrate by itself", help: "Learns the highest bitrate your connection holds, per PS5, at home and through PSN: a drop steps it down 5 Mbps for the reconnect, long clean streams step it back up. Never above the Bitrate setting, never below 15.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { group: "action", key: "learned", label: "Bitrate it learned", help: "The highest bitrate your connection has held so far, for each PS5: at home and through PSN. Start over if your internet or router changed.", kind: "learned", when: () => S.cfg.stream.bitrate_auto && S.cfg.consoles.length > 0 },
    { pc: true, group: "stream", key: "wifi_mode", label: "Pause Wi-Fi scans", help: "While you stream, Windows stops scanning for other networks in the background (each scan briefly takes the adapter off your network: a hitch about once a minute) and puts the adapter in media-streaming mode. Undone automatically when the stream ends. No effect on a cable.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, group: "watchdog", key: "max_recoveries", label: "Reconnect by itself", help: "Within two minutes, before PSRelay stops trying.", kind: "range", min: 0, max: 5, step: 1, fmt: (v) => (v ? `${v} ${v === 1 ? "try" : "tries"}` : "Off") },
    { tv: true, key: "recovery", label: "Recovery", help: "Hides glitches: keeps the last good picture for a moment after a loss, instead of showing smears.", kind: "seg", options: [["off", "Off"], ["smart", "On"], ["strong", "Strong"]] },
    { pc: true, kind: "expander", key: "netadv", label: "More connection settings", help: "Glitch hiding, steadier motion, waiting times and packet size, one by one. The defaults suit most networks." },
    { pc: true, key: "present", label: "Lowest lag", help: "On shows each frame the moment it's ready (about 20 ms sooner here) but can tear in fast motion.", kind: "seg", options: [["smooth", "Off"], ["immediate", "On"]], adv: "netadv" },
    { pc: true, key: "newest", label: "Newest picture first", help: "Shows the PS5's newest picture at each screen refresh, instead of each one waiting its turn. A few milliseconds sooner at 60 fps with no tearing, but motion can skip a little. Needs a recent graphics driver, and turns itself off for the stream if motion gets uneven. Not used with Lowest lag.", kind: "seg", options: [[false, "Off"], [true, "On"]], adv: "netadv" },
    { pc: true, key: "recovery", label: "Recovery", help: "Hides glitches: keeps the last good picture while frames are damaged, instead of showing smears.", kind: "seg", options: [["off", "Off"], ["smart", "On"], ["strong", "Strong"]], adv: "netadv" },
    { pc: true, key: "pacing", label: "Even out the picture", help: "Holds each frame a moment when the network is uneven, so motion stays steady. Not used with Lowest lag. Also called frame pacing.", kind: "seg", options: [["low_latency", "Off"], ["adaptive", "On"]], adv: "netadv" },
    { pc: true, key: "frame_gen", label: "Frame generation", help: "Shows a blended picture between the PS5's frames, so 30 fps moves like 60 on a 60 Hz screen. Each frame shows half a frame later (about 17 ms at 30 fps), and fast motion can look a little doubled. Needs a screen at least twice the frame rate.", kind: "seg", options: [["off", "Off"], ["linear", "On"]], adv: "netadv" },
    { pc: true, group: "watchdog", key: "stall_timeout_s", label: "Reconnect after a freeze", help: "How long the picture may stay frozen, with no video arriving, before PSRelay reconnects. Also called stall detection.", kind: "range", min: 2, max: 10, step: 1, fmt: (v) => `${v} s`, adv: "netadv" },
    { pc: true, group: "watchdog", key: "handshake_timeout_s", label: "Connection timeout", help: "How long to wait for the PS5 to start streaming (waking from rest takes longer).", kind: "range", min: 10, max: 60, step: 5, fmt: (v) => `${v} s`, adv: "netadv" },
    { pc: true, group: "stream", key: "mtu", label: "Packet size", help: "Lower it (to 1450, say) if a router or VPN breaks up large packets. Windows asks for permission, and it goes back when the PC restarts. Also called network MTU.", kind: "range", values: [null, 1400, 1410, 1420, 1430, 1440, 1450, 1460, 1470, 1480, 1490, 1500], fmt: (v) => (v == null ? "Auto" : String(v)), adv: "netadv" },
    { pc: true, key: "boost", label: "Priority boost", help: "Game priority for the stream's threads. Leave on unless another program misbehaves.", kind: "seg", options: [[false, "Off"], [true, "On"]], adv: "netadv" },
    { pc: true, kind: "header", label: "While you play" },
    { pc: true, group: "action", key: "overlay", label: "Overlay", help: "Live numbers over the game: tick the ones you want, and choose where they sit and how big they are.", kind: "try", open: () => GUIDE.openOverlay() },
    { pc: true, group: "action", key: "cc_buttons", label: "Control Center buttons", help: "Choose five of its eight round buttons and their order: quality, sleep timer, mark this moment, sound output and more.", kind: "try", open: () => GUIDE.openButtons() },
  ];
  const SYS_ROWS = [
    { group: "root", key: "on_start", label: "When PSRelay starts", help: "Connect: wakes the PS5 you played last from rest mode and starts the stream, like pressing Connect yourself. You get 5 seconds to cancel.", kind: "seg", options: [["home", "Stay on home"], ["connect", "Connect"]] },
    { pc: true, group: "root", key: "fullscreen", label: "Full screen", help: "Fill the whole screen with PSRelay, like a console. F11 switches it on a keyboard. Streams are always full screen.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { group: "root", key: "settings_view", label: "Settings shown", help: "Simple keeps the ten that matter most. Full shows every setting. Hidden ones keep the values they have.", kind: "seg", options: [["simple", "Simple"], ["full", "Full"]] },
    { kind: "header", label: "Help and updates" },
    { group: "action", key: "help", label: "Help", help: "Blurry, stutters, feels late or won't connect: pick the picture that matches. Also what your PS5 needs, playing away from home, and recent messages.", kind: "try", open: () => GUIDE.openHelp() },
    { group: "update", key: "software_update", label: "Software update", help: "", kind: "update" },
    { pc: true, group: "update", key: "update_access", label: "Update access", help: "", kind: "token", when: () => !!(S.update.has_token || S.update.status === "error") },
    { group: "root", key: "logs_consent", label: "Share stream logs", help: "On: after each stream, its anonymised logs go to PSRelay's developer to find and fix problems. Off: nothing is sent, and logs waiting to be sent are deleted.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, group: "action", key: "diagnostics", label: "Diagnostics report", help: "Everything needed to look into a problem, in one text file: versions, your PC and network, settings, recent streams and the logs. Keys, tokens and account IDs are removed. Saved to your Desktop, ready to send.", kind: "link" },
    { pc: true, key: "latency_test", label: "Latency test", help: "For measuring lag: a square in the corner of the stream lights while you hold a button, PSRelay times each press until the PS5's answer is on screen, and saves per-frame timings with the logs. Leave off to play.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { group: "action", key: "about", label: "About PSRelay", help: "The version, what's new in it, and the projects PSRelay is built on.", kind: "try", open: () => GUIDE.openAbout() },
    { group: "action", key: "reset", label: "Restore defaults", help: "Stream quality and recovery settings go back to PSRelay's defaults.", kind: "action" },
  ];
  const LOOK_ROWS = [
    { group: "root", key: "accent", label: "Colour", help: "Buttons, charts, the animated backgrounds' light and a tint over the dark page.", kind: "swatch", options: Object.keys(THEME.ACCENTS).map((k) => [k, THEME.ACCENTS[k].name]) },
    { group: "root", key: "background", label: "Background", help: "", kind: "link" },
    { group: "root", key: "app_icon", label: "App icon", help: "The S mark in PSRelay's top bar, Settings and launch screen, and on Windows the window and taskbar icon. The PSRelay.exe file icon and the TV launcher icon stay Night.", kind: "seg", options: [["blueprint", "Night"], ["midnight", "Black"], ["paper", "Paper"], ...Object.keys(THEME.ACCENTS).filter((k) => k !== "blue").map((k) => [k, THEME.ACCENTS[k].name])] },
    { group: "root", key: "glow", label: "Glow", help: "The light round what you're on.", kind: "seg", options: [["off", "Off"], ["soft", "Soft"], ["bright", "Bright"]] },
    { group: "root", key: "density", label: "Rows", help: "Compact fits more settings on the screen. Roomy leaves more space between them.", kind: "seg", options: [["compact", "Compact"], ["normal", "Normal"], ["roomy", "Roomy"]] },
    { group: "root", key: "dim_from", label: "Dim at night", help: "From this hour until 7 in the morning, the menus get darker and warmer. The stream's picture never changes.", kind: "seg", get options() { return [[0, "Off"], ...[20, 21, 22, 23].map((h) => [h, LANG.hour(h)])]; } },
    { kind: "header", label: "Reading" },
    { group: "root", key: "language", label: "Language", help: "The words in PSRelay's menus, and in the menu over your game.", kind: "seg", options: LANG.NAMES },
    { group: "root", key: "text_size", label: "Text size", help: "Bigger words in every menu. The Control Center during a stream keeps its size.", kind: "seg", options: [["normal", "Normal"], ["large", "Large"], ["largest", "Very large"]] },
    { group: "root", key: "high_contrast", label: "High contrast", help: "Brighter words, stronger edges and a plain page behind them.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { group: "root", key: "reduce_motion", label: "Reduce motion", help: "On swaps slides and zooms for plain fades and keeps the background still. Off: everything moves.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { group: "root", key: "menu_sounds", label: "Menu sounds", help: "A soft click when you move or choose in menus. Never during a stream.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
  ];
  // The last rows of "Your PS5s".
  const ENG_ROWS = [
    { group: "root", key: "lan_search", label: "Look on this network", help: "PSRelay sends a short discovery message to the devices on your home network to find PS5s, the way Sony's Remote Play app does. Nothing leaves your network. Off: only PS5s you add, and PSN.", short: "Finds PS5s on your home network, like Sony's app.", kind: "seg", options: [["no", "Off"], ["yes", "On"]] },
    { pc: true, group: "root", key: "chiaki_path", label: "Pairing helper (chiaki-ng)", help: "", kind: "text", when: () => !S.chiakiBundled },
  ];

  function getVal(row) {
    if (row.group === "controls") return (S.cfg.controls || {})[row.key];
    if (row.group === "watchdog") return S.cfg.watchdog[row.key];
    if (row.key === "preset") return presetOf();
    if (row.key === "lag_mode") return lagOf();
    if (row.key === "hdr_mode") return hdrMode();
    if (row.key === "codec") return S.cfg.stream.codec === "h264" ? "h264" : "h265";
    if (row.key === "accent") return THEME.accentOf(S.cfg);
    if (row.key === "background") return THEME.backgroundOf(S.cfg);
    if (row.group === "root") return S.cfg[row.key] ?? (row.kind === "seg" ? row.options[0][0] : undefined);
    return S.cfg.stream[row.key];
  }
  function setVal(row, v) {
    if (row.key === "fullscreen") return setFullscreen(v);
    if (row.key === "vibration" || row.key === "light_bar") api.try_controller(row.key === "vibration" ? "vibration" : "light", v); // felt, or seen, at once
    if (row.key === "hdr_mode") { Object.assign(S.cfg.stream, hdrValues(v)); return save(); }
    if (row.key === "lag_mode") {
      if (v === "custom") { if (hasLagMix()) { Object.assign(S.cfg.stream, S.cfg.custom_lag); save(); } return; }
      let extra = null;
      if (lagOf() === "custom") { S.cfg.custom_lag = Object.fromEntries(LAG_MIX.map((k) => [k, S.cfg.stream[k]])); extra = { custom_lag: S.cfg.custom_lag }; }
      Object.assign(S.cfg.stream, lagValues(v)); save(extra); return;
    }
    if (row.key === "preset") {
      if (v === "custom") { if (hasMix()) { Object.assign(S.cfg.stream, S.cfg.custom_mix); save(); } return; }
      let extra = null;
      if (presetOf() === "custom") { S.cfg.custom_mix = Object.fromEntries(MIX_KEYS.map((k) => [k, S.cfg.stream[k]])); extra = { custom_mix: S.cfg.custom_mix }; }
      Object.assign(S.cfg.stream, presetValues(v)); save(extra); return;
    }
    if (["accent", "background", "app_icon", "text_size", "glow", "density", "high_contrast", "hints", "language"].includes(row.key)) { const mark = $(".set-logo"), icon = mark.src; S.cfg[row.key] = v; THEME.apply(S.cfg); if (row.key === "language") paintClock(); if (row.key === "app_icon") MOTION.coin(mark, icon); return save({ [row.key]: v }); }
    if (row.group === "controls") { S.cfg.controls = { ...(S.cfg.controls || {}), [row.key]: v }; return save({ controls: S.cfg.controls }); }
    if (row.group === "watchdog") S.cfg.watchdog[row.key] = v;
    else if (row.key === "logs_consent") { S.cfg.logs_consent = v; api.set_logs_consent(v).then((c) => { if (c) S.cfg = c; toast(v ? "Stream logs will be shared after each stream." : "Stream logs won't be shared, and any still waiting were deleted."); }); return; }
    else if (row.group === "root") { S.cfg[row.key] = v; if (row.key === "menu_sounds" && v) NAV.click("confirm"); if (row.key === "reduce_motion") THEME.apply(S.cfg); if (row.key === "dim_from") showNight(v); }
    else S.cfg.stream[row.key] = v;
    save(row.group === "root" ? { [row.key]: v } : null);
  }

  // From a help page straight to one setting.
  function goTo(cat, key) {
    if (!settingsOpen()) openSettings(cat); else showCat(cat);
    const el = $$(`.set-panel[data-panel="${cat}"] [data-focus]`).find((x) => x._row && x._row.key === key) || $(`.set-panel[data-panel="${cat}"] [data-focus]`);
    if (el) NAV.setFocus(el, { instant: true });
  }

  // ---- which settings aren't the defaults (the setup check leaves those alone), and undoing the last change
  const EVERY_ROW = () => [...PIC_ROWS, ...SMOOTH_ROWS, ...CTRL_ROWS, ...LOOK_ROWS, ...SYS_ROWS];
  // A row's value in a new install: read the same way, from the defaults.
  function defaultOf(row) {
    const now = S.cfg; S.cfg = S.defaults;
    try { return getVal(row); } finally { S.cfg = now; }
  }
  // Quality and Feel stand for several settings: those count only when theirs is Custom.
  const isChanged = (row) => !!S.defaults && ["seg", "range"].includes(row.kind)
    && !(MIX_KEYS.includes(row.key) && presetOf() !== "custom") && !(LAG_MIX.includes(row.key) && lagOf() !== "custom")
    && !(["preset", "lag_mode"].includes(row.key) && getVal(row) === "custom") && getVal(row) !== defaultOf(row);
  const changedRows = () => [...PIC_ROWS, ...SMOOTH_ROWS].filter((r) => onThisDevice(r) && (!r.when || r.when()) && isChanged(r));
  const valueText = (row, v) => { if (row.fmt) return row.fmt(v); const o = (row.options || []).find(([k]) => k === v); return o ? o[1] : String(v); };
  // The bitrates auto bitrate settled on (v2.41): [at home, through PSN], 0 = not yet.
  const learnedOf = (c) => (c ? [c.auto_home_mbps || 0, c.auto_away_mbps || 0] : [0, 0]);
  function openLearned() {
    const m = $("#modal-learned"), any = S.cfg.consoles.some((c) => learnedOf(c).some(Boolean)), close = () => { closeModal(m); rerender(curCat); };
    const top = Math.max(S.cfg.stream.bitrate_mbps, 1);
    const bar = (name, v) => `<div class="ln"><span>${name}</span><i><u style="width:${Math.min(100, (v / top) * 100)}%"></u></i><b>${v ? `${v} Mbps` : "Not yet"}</b></div>`;
    m.innerHTML = `<h2>Bitrate it learned</h2><p>${any ? "What your connection has held so far. Each stream starts from here." : "Nothing yet. PSRelay learns it while you play."}</p>
      <div class="learned">${S.cfg.consoles.map((c) => { const [h, a] = learnedOf(c); return `<h3>${esc(c.name)}</h3>${c.host ? bar("At home", h) : ""}${bar("Through PSN", a)}`; }).join("")}</div>
      <div class="actions"><span class="btn primary" data-focus id="ln-ok">Done</span>${any ? `<span class="btn" data-focus id="ln-again">Start over</span>` : ""}</div>`;
    $("#ln-ok", m).addEventListener("confirm", close);
    if (any) $("#ln-again", m).addEventListener("confirm", async () => {
      const r = await api.forget_bitrate(); if (!r || !r.ok) return toast((r && r.error) || "Couldn't save that.", "warn");
      S.cfg = r.config; close(); toast("Forgotten. Your next stream starts from the Bitrate setting.");
    });
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Back"]], onBack: close, initial: "#ln-ok" });
  }
  // Square puts the last change back, for 8 seconds.
  const UNDO_MS = 8000;
  let undo = null;
  function remember(row, was, prefix) {
    if (row.key === "logs_consent" || prefix === "eng") return;
    const again = undo && undo.row === row; // several steps on one row: back to where they started
    clearTimeout(undo && undo.timer);
    undo = { row, was: again ? undo.was : was, prefix, timer: setTimeout(() => { undo = null; if (settingsOpen()) NAV.renderPrompts(); }, UNDO_MS) };
    if (getVal(row) === undo.was) { clearTimeout(undo.timer); undo = null; }
    NAV.renderPrompts();
  }
  function putBack() {
    if (!undo) return false;
    const u = undo; clearTimeout(u.timer); undo = null;
    if (u.all) { S.wentBack = null; Object.assign(S.cfg.stream, u.all.stream); Object.assign(S.cfg.watchdog, u.all.watchdog); save(); rerender(curCat); NAV.renderPrompts(); toast("Your settings are back"); return true; }
    setVal(u.row, u.was); rerender(u.prefix); NAV.renderPrompts();
    return true;
  }

  function helpOf(row) {
    if (row.key === "chiaki_path") return S.chiakiBundled ? "Used only to pair PS5s on your network. Built in, nothing to install." : S.chiakiFound ? "Used only to pair PS5s on your network (a separately installed chiaki-ng)." : "Pairing a PS5 on your network needs PSRelay's built-in chiaki-ng, which is missing. Re-extract the PSRelay zip, or choose a chiaki.exe folder here.";
    if (row.key === "background") return `${THEME.BACKGROUNDS[getVal(row)].name}. Ten animated backgrounds, or plain black.`;
    if (row.key === "software_update") return `You have v${S.update.current || "?"}. PSRelay checks for new versions each time it starts.`;
    if (row.key === "update_access") return "Only needed while PSRelay's GitHub repository is private: a read-only token lets the updater see new releases.";
    return row.help;
  }
  const firstSentence = (t) => { const m = /^.*?[.!?](?=\s|$)/.exec(t); return m ? m[0] : t; };
  // Quality: more bars lit for more bandwidth.
  const bars = (k) => { const n = PRESET_KEYS.indexOf(k); return n < 0 ? "" : `<svg class="bars" viewBox="0 0 24 24" aria-hidden="true">${[4, 9.3, 14.7, 20].map((x, i) => `<path class="${i < n + 2 ? "up" : ""}" d="M${x} ${17 - i * 4}V21"/>`).join("")}</svg>`; };
  function rowHtml(row, i, prefix) {
    if (row.kind === "header") return `<div class="row-head">${esc(row.label)}</div>`;
    const v = getVal(row);
    let value = "";
    if (row.kind === "range") {
      const txt = row.fmt(v);
      const pct = row.values ? row.values.indexOf(v) / (row.values.length - 1) : (v - row.min) / (row.max - row.min);
      value = `<span class="chev">‹</span>${row.key === "bitrate_mbps" ? `<span class="meter" style="--v:${Math.max(0.02, pct)}"><i></i><b></b></span>` : ""}<span class="said" data-key="${row.key}">${esc(txt)}</span><span class="chev">›</span>`;
      // With the mouse: a slider for an amount, a list for a few values.
      const n = row.values ? row.values.length - 1 : Math.round((row.max - row.min) / row.step), at = Math.max(0, Math.round(pct * n)); // an automatic value can sit between the choices
      if (S.platform !== "androidtv") value += row.key === "bitrate_mbps" || (!row.values && n > 6)
        ? `<span class="m-only m-slide" data-n="${n}" data-at="${at}" style="--v:${Math.max(0, pct)}"><i></i><b></b></span>`
        : `<span class="m-only m-drop" data-n="${n}" data-at="${at}"><span>${esc(txt)}</span>${MOUSE.icons.down}</span>`;
    } else if (row.kind === "swatch") {
      value = `<span class="chev">‹</span><span class="swatches">${row.options.map(([k, name]) => `<span class="swatch ${k === v ? "on" : ""}" title="${name}">${SYM.console(THEME.ACCENTS[k].light)}</span>`).join("")}</span><span style="min-width:62px;text-align:right">${esc(THEME.ACCENTS[v].name)}</span><span class="chev">›</span>`;
    } else if (row.cards) {
      value = `<span class="seg cards">${row.options.map(([ov, ol]) => `<span class="${ov === v ? "on" : ""}">${row.key === "preset" ? bars(ov) : ""}${ol}${row.cards[ov] ? `<small>${row.cards[ov].join("<br>")}</small>` : ""}</span>`).join("")}</span>`;
    } else if (row.key === "light_bar") {
      value = `<span class="chev">‹</span><span class="lamps">${row.options.map(([ov, ol]) => `<i class="${ov === v ? "on" : ""}" title="${ol}" style="--c:${ov ? `#${ov}` : "var(--lit)"}"></i>`).join("")}</span><span style="min-width:62px;text-align:right">${row.options.find(([k]) => k === v)[1]}</span><span class="chev">›</span>`;
    } else if (row.key === "app_icon") {
      value = `<span class="app-icons">${row.options.map(([ov, ol]) => `<span class="${ov === v ? "on" : ""}"><img src="logo-${ov}.svg" alt="${esc(ol)}"></span>`).join("")}</span><span>${(row.options.find(([k]) => k === v) || row.options[0])[1]}</span>`;
    } else if (row.kind === "seg") {
      value = `<span class="chev">‹</span><span class="seg">${row.options.map(([ov, ol]) => `<span class="${ov === v ? "on" : ""}">${ol}</span>`).join("")}</span><span class="chev">›</span>`;
    } else if (row.kind === "text") {
      value = `<span style="max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(v || (S.chiakiBundled ? "Built in, ready" : S.chiakiFound ? "Installed copy" : "Not found. Select to set"))}</span>`;
    } else if (row.kind === "mapping") {
      value = `<span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "update") {
      value = `<span>${esc(updateLabel())}</span><span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "token") {
      value = `<span>${S.update.has_token ? "Token saved" : "Not set"}</span><span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "learned") {
      const [h, a] = learnedOf(S.cfg.consoles[S.cfg.last_console] || S.cfg.consoles[0]);
      value = `<span>${h || a ? [h && `Home ${h}`, a && `PSN ${a}`].filter(Boolean).join(", ") + " Mbps" : "Nothing yet"}</span><span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "link" || row.kind === "check" || row.kind === "try") {
      value = `<span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "expander") {
      const open = S.more[row.key];
      value = `<span>${open ? "Hide" : "Show"}</span><span class="chev" style="opacity:.8;transform:rotate(${open ? -90 : 90}deg)">›</span>`;
    }
    // "Your PS5s" has no side panel: its rows say it themselves.
    const help = prefix === "eng" && helpOf(row), short = help && (row.short || firstSentence(help));
        const helpHtml = !help ? "" : short === help ? `<div class="help">${esc(help)}</div>`
      : `<div class="help"><span class="hs">${esc(short)}</span><span class="hf">${esc(help)}</span></div>`;
    return `<div class="row${row.cards ? " wide" : ""}${S.picking && S.picking.id === `${prefix}-${i}` ? " picking" : ""}" data-focus ${row.kind === "range" || row.kind === "seg" || row.kind === "swatch" ? "data-stepper" : ""} id="${prefix}-${i}">
      ${SYM(row.key)}<div class="r-say"><div class="label">${row.label}</div>${helpHtml}</div>
      <div class="value">${value}</div></div>`;
  }

  // Rows Cross enters (v2.11): more than two choices. A two-way switch still
  // flips on Cross, like a PS5 toggle.
  const picks = (row) => row.kind === "range" || row.kind === "swatch" || (row.kind === "seg" && row.options.length > 2);
  function endPick(cancel) {
    const p = S.picking; if (!p) return false;
    S.picking = null;
    if (!cancel && getVal(p.row) !== p.orig) remember(p.row, p.orig, p.prefix);
    const back = cancel && getVal(p.row) !== p.orig;
    if (back) setVal(p.row, p.orig);
    rerender(p.prefix); if (back) MOTION.recoil($(`#${p.id} .value`));
    return true;
  }
  function step(row, dir) {
    const v = getVal(row);
    let nv = v;
    if (row.kind === "range" && row.values) {
      const i = Math.max(0, row.values.indexOf(v));
      nv = row.values[Math.min(row.values.length - 1, Math.max(0, i + dir))];
    } else if (row.kind === "range") {
      nv = Math.min(row.max, Math.max(row.min, (Number(v) || row.min) + dir * row.step));
    } else if (row.kind === "seg" || row.kind === "swatch") {
      const i = row.options.findIndex(([ov]) => ov === v);
      nv = row.options[(i + dir + row.options.length) % row.options.length][0];
    }
    if (nv !== v) { setVal(row, nv); if (!S.picking) remember(row, v, curCat); return true; }
    return false;
  }

  // Rows that depend on another setting (FSR) or sit under an expander
  // (adv: its key).
  // Rows for a PC only (pc: true) aren't shown on Android TV (v1.65).
  // Rows for Android TV only (tv: true) aren't shown on Windows (v1.67).
  const onThisDevice = (row) => !(row.pc && S.platform === "androidtv") && !(row.tv && S.platform !== "androidtv");
  // "Settings shown: Simple" (v2.40): these, and the way back to Full.
  const SIMPLE = ["preset", "fsr_sharpness", "hdr_mode", "lag_mode", "fps", "mapping", "volume", "mic", "accent", "text_size", "software_update", "help", "settings_view"];
  const rowShown = (row, prefix) => (!row.when || row.when()) && (!row.adv || S.more[row.adv]) && onThisDevice(row) && (prefix === "eng" || row.kind === "header" || S.cfg.settings_view !== "simple" || SIMPLE.includes(row.key));
  function renderList(container, rows, prefix) {
    rows = rows.filter((r) => rowShown(r, prefix)).filter((r, i, a) => r.kind !== "header" || (a[i + 1] && a[i + 1].kind !== "header"));
    const focusedId = NAV.top() && NAV.top().focused && NAV.top().focused.id;
    const lamps = MOTION.lamps(container), said = new Map($$(".said", container).map((el) => [el.dataset.key, el.textContent]));
    container.innerHTML =
      rows.map((r, i) => rowHtml(r, i, prefix)).join("");
    MOTION.slide(container, lamps); requestAnimationFrame(below);
    $$(".said", container).forEach((el) => MOTION.tally(el, said.get(el.dataset.key)));
    rows.forEach((row, i) => {
      const el = container.querySelector(`#${prefix}-${i}`);
      if (!el) return; // a section header
      el._row = row; // for the side panel
      el.addEventListener("step", (e) => { if (!step(row, e.detail)) return; rerender(prefix); if (row.kind === "swatch") MOTION.spread($(`#${el.id} .swatch.on`)); });
      el.addEventListener("confirm", async () => {
        if (row.kind === "text") {
          const v = await OSK.open({ label: row.label, layout: "text", value: getVal(row) || "", placeholder: "C:\\Program Files\\chiaki-ng" });
          if (v !== null) { setVal(row, v.trim()); rerender(prefix); }
        } else if (row.key === "background") {
          openBackgrounds();
        } else if (row.kind === "learned") {
          openLearned();
        } else if (row.kind === "try") {
          row.open();
        } else if (row.kind === "check") {
          openCheck();
        } else if (row.key === "diagnostics") {
          saveReport();
        } else if (row.kind === "expander") {
          const was = MOTION.heights(container);
          S.more[row.key] = !S.more[row.key]; rerender(prefix); MOTION.unfold(container, i, was);
        } else if (row.kind === "action") {
          resetDefaults();
        } else if (row.kind === "mapping") {
          openMapping();
        } else if (row.kind === "update") {
          // Always look again: the result from PSRelay's start can be hours
          // old (a release published since then showed as "latest").
          if (!["checking", "available", "downloading", "installing", "restarting"].includes(S.update.status)) api.check_update();
          openUpdate();
        } else if (row.kind === "token") {
          openToken();
        } else if (row.key === "mtu") {
          const v = await OSK.open({ label: row.label, layout: "pin", value: getVal(row) || "", placeholder: "Auto (leave empty)", max: 4 });
          if (v !== null) { const n = v === "" ? null : Math.max(576, Math.min(1500, +v)); setVal(row, n); rerender(prefix); }
        } else if (picks(row)) {
          // v2.11: Cross enters a row of choices (as on PS5) instead of
          // stepping it, so a stray press can't change a setting.
          if (S.picking && S.picking.id === el.id) return endPick(false);
          else S.picking = { id: el.id, row, orig: getVal(row), prefix };
          rerender(prefix);
        } else if (step(row, 1)) rerender(prefix);
      });
    });
    if (focusedId) { const el = container.querySelector(`#${focusedId}`); if (el) { NAV.setFocus(el, { instant: true, silent: true }); if (LANG.code() !== "en") requestAnimationFrame(() => el.classList.contains("focused") && el.scrollIntoView({ block: "nearest" })); } } // other languages' words arrive after this, and can make the row taller
    if (settingsOpen() && NAV.top().focused) paintSide(NAV.top().focused._row);
  }
  const LEVELS = [["weak", "Weak"], ["medium", "Medium"], ["strong", "Strong"]];
  const dsOn = () => !!(S.cfg && S.cfg.stream.dualsense);
  const CTRL_ROWS = [
    { group: "action", key: "mapping", label: "Button mapping", help: "Choose a button, then press the one you want for it. Saved per controller.", kind: "mapping" },
    { group: "action", key: "pad_test", label: "Controller test", help: "Press anything and it lights up. See where the sticks rest and how far the triggers go.", kind: "try", open: () => TRY.openTest() },
    { group: "action", key: "pads", label: "Your controllers", help: "Every controller connected now, with its battery and how it's connected.", kind: "try", open: () => TRY.openPads() },
    { key: "stick_rest", label: "Stick rest zone", help: "Small stick movements up to here count as none, for a stick that drifts. The controller test shows how much yours needs. Off is most precise.", kind: "seg", options: [[0, "Off"], ...[5, 10, 15, 20].map((n) => [n, `${n}%`])] },
    { group: "root", key: "hints", label: "Button hints", help: "How the buttons look in the menus' hints.", kind: "seg", options: [["outlined", "Outlined"], ["filled", "Filled"], ["names", "Names"]] },
    { pc: true, kind: "header", label: "DualSense" },
    { pc: true, key: "dualsense", label: "DualSense features", help: "With a DualSense connected when the stream starts: the game's haptics, adaptive triggers and light bar. Haptics play best over USB; over Bluetooth they become rumble. Other controllers always get plain rumble.", short: "Haptics, adaptive triggers and light bar from the game.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, key: "vibration", label: "Vibration", help: "How strong the controller shakes. Changing it lets you feel it now; a DualSense on Bluetooth stays still here, but not in a stream. If the PS5's own setting is weaker, that one counts.", kind: "seg", options: LEVELS },
    { pc: true, key: "triggers", label: "Trigger strength", help: "How hard L2 and R2 push back, in games that use it. If the PS5's own setting is weaker, that one counts.", kind: "seg", options: LEVELS, when: () => dsOn() },
    { pc: true, key: "light_bar", label: "Light bar", help: "The DualSense's light while a game doesn't choose one itself.", kind: "seg", options: [["", "PS5's"], ["ffffff", "White"], ["00a8b0", "Teal"], ["7a5cff", "Violet"], ["e0409a", "Rose"], ["ff8a1f", "Orange"], ["30c060", "Green"]], when: () => dsOn() },
    { pc: true, key: "motion", label: "Motion controls", help: "Sends the controller's gyro to the PS5, for games that aim or steer by tilting. Works with a DualSense, DualShock 4 or Switch Pro Controller.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, kind: "header", label: "Sound" },
    { pc: true, key: "volume", label: "Volume", help: "The stream's sound on this PC. Also in the Control Center, while you play.", kind: "range", min: 0, max: 100, step: 5, fmt: (v) => `${v}%` },
    { pc: true, key: "sound", label: "Sound balance", help: "Night makes quiet sounds louder and loud ones softer. Voices lowers the bass and lifts speech.", kind: "seg", options: [["normal", "Normal"], ["night", "Night"], ["voices", "Voices"]] },
    { pc: true, key: "mic", label: "Microphone", help: "Talk in party and game chat. The stream starts with the mic muted: press the DualSense's mic button, or Mic in the Control Center, to talk. A headset avoids the game's sound echoing back.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, key: "mic_device", label: "Which microphone", help: "Automatic uses a DualSense's own when one is plugged in by USB, else Windows' default. If the one you choose isn't there, PSRelay goes back to Automatic.", kind: "range", get values() { const v = S.cfg.stream.mic_device; return [...new Set(["", ...(S.mics || []), ...(v ? [v] : [])])]; }, fmt: (v) => (!v ? "Automatic" : S.mics && !S.mics.includes(v) ? `${v} (not connected)` : v), when: () => S.cfg && S.cfg.stream.mic },
    { pc: true, key: "mic_start", label: "Start with the mic", help: "Muted is how a PS5 starts. On: the mic is live as soon as the stream connects.", kind: "seg", options: [[false, "Muted"], [true, "On"]], when: () => S.cfg && S.cfg.stream.mic },
    { pc: true, group: "action", key: "mic_check", label: "Mic check", help: "See if PSRelay hears you, before you start. Nothing is recorded or sent.", kind: "try", open: () => TRY.openMic(), when: () => S.cfg && S.cfg.stream.mic },
  ];
  NAV.soundsOn = () => !!(S.cfg && S.cfg.menu_sounds);
  // One list a page, and the last rows of "Your PS5s". Drawn again when a setting changes.
  const LISTS = { picture: ["#pic-list", PIC_ROWS], smooth: ["#smooth-list", SMOOTH_ROWS], controls: ["#ctrl-list", CTRL_ROWS], look: ["#look-list", LOOK_ROWS], system: ["#sys-list", SYS_ROWS], eng: ["#eng-list", ENG_ROWS] };
  function rerender(key) { const [sel, rows] = LISTS[key]; if ($(sel)) renderList($(sel), rows, key); }

  const fullLabel = () => (S.cfg && S.cfg.fullscreen ? "Leave full screen" : "Full screen");
  // The button beside the gear shows what a press does. Not on a TV: an app there always fills it.
  function fullIcon() {
    const b = $("#full-icon");
    b.innerHTML = SYM(S.cfg && S.cfg.fullscreen ? "collapse" : "fullscreen"); if (b.title && b.title !== fullLabel()) MOTION.icon($("svg", b), S.cfg.fullscreen);
    b.title = fullLabel(); b.setAttribute("aria-label", b.title);
  }
  async function setFullscreen(on) {
    if (!api || !api.set_fullscreen) return;
    const r = await api.set_fullscreen(!!on);
    if (!r.ok) { MOTION.wrong($(".row.focused .value")); return toast(r.error, "warn"); }
    S.cfg = r.config;
    fullIcon(); NAV.renderPrompts();
  }
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "F11") { ev.preventDefault(); if (S.cfg) setFullscreen(!S.cfg.fullscreen); }
  });

  let saveTimer = 0, saveExtra = {}, saveSeq = 0;
  function save(extra) {
    clearTimeout(saveTimer);
    if (extra && extra.lan_search === "yes") MOTION.seek($(".row.focused .sym"));
    Object.assign(saveExtra, extra); // two changes within the wait are sent together
    const seq = ++saveSeq;
    saveTimer = setTimeout(async () => {
      const more = saveExtra;
      saveExtra = {};
      const res = await api.save_settings({ stream: S.cfg.stream, watchdog: S.cfg.watchdog, ...more });
      if (!res.ok) { MOTION.wrong($(".row.focused .value")); return toast(res.error, "warn"); }
      if (seq === saveSeq) S.cfg = res.config; // else something changed meanwhile, and its own save follows
      // v1.88 (UX laws: feedback loops): a short "Saved" tick on the row changed.
      const fr = NAV.top() && NAV.top().focused;
      if (fr && fr.classList.contains("row")) { fr.classList.remove("saved"); void fr.offsetWidth; fr.classList.add("saved"); clearTimeout(fr._savedT); fr._savedT = setTimeout(() => fr.classList.remove("saved"), 1600); }
      // v2.10: no toast here: it covered the row above, and the tick says it.
    }, 350);
  }
  // Asks first, then resets every stream and reconnect setting to what a new
  // install has (the defaults come from PSRelay itself, so new settings are
  // always included). Consoles, controls and appearance are kept.
  async function resetDefaults() {
    const ok = await askConfirm({
      title: "Restore default settings?",
      body: "Streaming and reconnect settings go back to how they were when PSRelay was installed. Your PS5s, PSN sign-in, button mapping and appearance stay as they are.",
      yes: "Restore defaults",
    });
    if (!ok) return;
    const r = await api.restore_defaults();
    if (!r || !r.ok) return toast((r && r.error) || "Couldn't restore the defaults.", "warn");
    const said = (v, cfg) => { const f = v.row.fmt || ((x) => { const o = (v.row.options || []).find(([k]) => k === x); return o ? o[1] : String(x); }), now = S.cfg; S.cfg = cfg; const t = f(getVal(v.row)); S.cfg = now; return t; };
    const old = S.cfg, seen = new Set();
    clearTimeout(undo && undo.timer); // Square brings them all back, for longer than one setting
    undo = { all: { stream: { ...old.stream }, watchdog: { ...old.watchdog } }, timer: setTimeout(() => { undo = null; if (settingsOpen()) NAV.renderPrompts(); }, 4 * UNDO_MS) };
    const all = [...PIC_ROWS, ...SMOOTH_ROWS].filter((row) => row.key && ["seg", "range"].includes(row.kind) && (!row.group || ["stream", "watchdog"].includes(row.group)) && !(row.pc && S.platform === "androidtv") && !(row.tv && S.platform !== "androidtv") && !seen.has(row.key) && seen.add(row.key));
    S.wentBack = all.map((row) => ({ label: row.label, was: said({ row }, old), now: said({ row }, r.config) })).filter((x) => x.was !== x.now);
    S.cfg = r.config; rerender(curCat);
    MOTION.back([...document.querySelectorAll("#set-side .back li")]);
    NAV.renderPrompts(); toast(MOUSE.on ? "Default settings restored. Undo puts yours back." : "Default settings restored. Square puts yours back.");
  }

  // Asks before anything that can't be undone, on top of whatever dialog is
  // open. Cancel has focus first, so a stray Cross never confirms (the PS5's
  // own Power menu asks too). Resolves true only for the danger button.
  function askConfirm({ title, body, yes, no = "Cancel", safe = false }) {
    const m = $("#modal-confirm");
    const under = [...document.querySelectorAll(".modal.show")].filter((x) => x !== m);
    return new Promise((resolve) => {
      const done = (ok) => { closeModal(m); under.forEach((x) => x.classList.remove("under")); resolve(ok); };
      m.innerHTML = `<h2>${esc(title)}</h2><p>${esc(body)}</p>
        <div class="actions"><span class="btn ${safe ? "primary" : "danger"}" data-focus id="cf-yes">${esc(yes)}</span><span class="btn" data-focus id="cf-no">${esc(no)}</span></div>`;
      $("#cf-yes", m).addEventListener("confirm", () => done(true));
      $("#cf-no", m).addEventListener("confirm", () => done(false));
      under.forEach((x) => x.classList.add("under"));
      openModal(m, { prompts: [["cross", "Select"], ["circle", no]], onBack: () => done(false), initial: safe ? "#cf-yes" : "#cf-no" });
    });
  }

  // ------------------------------------------------------- settings page
  // v2.26: four pages by goal. A row is a name and its value; the panel at
  // the side says what the focused one does and when a change takes effect.
  let curCat = "picture";
  let lastRow = null; // the key of the setting last focused, so Settings reopens on it
  const catEl = (c) => $(`.set-cat[data-cat="${c}"]`);
  function showCat(cat) {
    const order = [...document.querySelectorAll(".set-cat")].map((c) => c.dataset.cat), dir = Math.sign(order.indexOf(cat) - order.indexOf(curCat)), from = catEl(curCat);
    curCat = cat;
    rerender(cat);
    document.querySelectorAll(".set-panel").forEach((p) => (p.hidden = p.dataset.panel !== cat));
    document.querySelectorAll(".set-cat").forEach((c) => c.classList.toggle("current", c.dataset.cat === cat));
    $(".set-panels").scrollTop = 0;
    if (settingsOpen()) MOTION.mark(from, catEl(cat));
    if (settingsOpen()) MOTION.page($(`.set-panel[data-panel="${cat}"]`), dir);
  }
  const settingsOpen = () => $("#settings").classList.contains("show");
  function firstInPanel() { return $(`.set-panel[data-panel="${curCat}"] [data-focus]`); }

  // These also change during a stream, from the Control Center.
  const LIVE = ["fsr_sharpness", "bitrate_mbps", "volume", "mic", "wifi_mode", "recovery"];
  // A picture where one says it sooner than words: a drawn scene, or for
  // the Feel modes, when each frame reaches the screen.
  const art = new Image(); art.src = FIG.scene;
  function sidePic(row) {
    if (row.key === "light_bar") { const c = S.cfg.stream.light_bar || "3d8bff"; return `<div style="--lit:#${c};--lit-glow:#${c}">${PADFIG.draw().replace('class="pf"', 'class="pf part lamp"')}</div>`; }
    // How much a stream can download at most, beside how sharp that looks.
    if (["preset", "bitrate_mbps"].includes(row.key)) {
      return `<div class="sp data">${PICTURES.html(row.key)}</div><p class="gb">Up to ${Math.round(S.cfg.stream.bitrate_mbps * 0.45)} GB an hour</p>`; // Mbps x 3600 / 8 / 1000
    }
    if (row.key === "lag_mode") {
      const lane = (name, xs, cls) => `<div class="${cls}"><span>${name}</span><i><u>${[0, 50].flatMap((at) => xs.map((x) => `<b style="left:${at + x / 2}%"></b>`)).join("")}</u></i></div>`;
      const lanes = { competitive: [2, 19, 41, 55, 80], balanced: [10, 28, 46, 64, 82], smooth: [18, 27, 36, 45, 54, 63, 72, 81, 90] };
      return `<div class="sp lanes" aria-hidden="true">${LAG_KEYS.map((k) => lane(LAG_NAMES[k], lanes[k], k === lagOf() ? "on" : "")).join("")}${feelLine()}</div>`;
    }
    // 30 and 60 frames a second, slowed down four times: the same ball, moved as often.
    if (row.key === "fps") return `<div class="sp lanes fps" aria-hidden="true">${row.options.map(([k, name]) => `<div class="${k === getVal(row) ? "on" : ""}"><span>${name} frames a second</span><i class="f${k}"><em></em></i></div>`).join("")}<small>Slowed down four times</small></div>`;
    if (row.key === "volume") return `<div class="sp vol" aria-hidden="true">${Array.from({ length: 24 }, (_, i) => `<i class="${i < Math.round(getVal(row) / 100 * 24) ? "on" : ""}" style="height:${Math.round(24 + 62 * Math.abs(Math.sin(i * 0.9 + 0.6) * Math.cos(i * 0.37)))}%"></i>`).join("")}</div>`;
    if (row.key === "hdr_mode") return `<svg class="sp sun${getVal(row) && getVal(row) !== "off" ? " on" : ""}" viewBox="0 0 320 180" aria-hidden="true"><defs><radialGradient id="halo"><stop/><stop offset="1"/></radialGradient></defs><circle class="halo" cx="160" cy="96" r="84"/><path class="rays" d="M160 34v-16M116 52l-11-11M204 52l11-11M98 96H82M222 96h16"/><circle class="disc" cx="160" cy="96" r="38"/><path class="hill" d="M0 142q80-46 160-8t160-20v66H0z"/></svg>`;
    if (row.key === "reset") return (S.wentBack || []).length ? `<ul class="back">${S.wentBack.slice(0, 6).map((x) => `<li><span>${esc(x.label)}</span><b>${esc(x.now)}</b></li>`).join("")}${S.wentBack.length > 6 ? `<li><span>and ${S.wentBack.length - 6} more</span></li>` : ""}</ul>` : "";
    if (["present", "pacing", "frame_gen"].includes(row.key)) return `${PICTURES.html(row.key)}<div class="sp lanes" aria-hidden="true">${feelLine()}</div>`;
    if (PICTURES.has(row.key)) return PICTURES.html(row.key);
    if (["mic", "dualsense", "motion"].includes(row.key)) return PADFIG.part(row.key);
    if (!["fsr_sharpness", "color", "fit"].includes(row.key)) return "";
    if (row.key === "fit") return `<div class="sp fits" aria-hidden="true">${row.options.map(([k, name]) => `<div class="${k === getVal(row) ? "on" : ""}"><span class="${k}"><img src="${art.src}" alt=""></span>${name}</div>`).join("")}</div>`;
    let soft = art.src;
    if (row.key === "fsr_sharpness") {
      const cv = document.createElement("canvas"); cv.width = cv.height = 72;
      cv.getContext("2d").drawImage(art, 0, 0, 72, 72); soft = cv.toDataURL();
    }
    if (row.key === "fsr_sharpness") return `<div class="sp wipe" aria-hidden="true"><img src="${soft}" alt=""><img class="sharp" src="${art.src}" alt=""><i></i><span>Light</span><span>Strong</span></div>`;
    return `<div class="sp split ${row.key} ${getVal(row)}" aria-hidden="true"><img src="${soft}" alt=""><img src="${art.src}" alt=""><span>Accurate</span><span>Vivid</span></div>`;
  }
  // One line from quickest to smoothest, with your settings on it.
  function feelLine() {
    const st = S.cfg.stream, x = st.present === "immediate" ? 6 : 30 + (st.pacing === "adaptive" ? 28 : 0) + (st.frame_gen !== "off" ? 34 : 0);
    return `<div class="feel-line"><i><b style="left:${x}%"></b></i><span>Quickest</span><span>Smoothest</span></div>`;
  }
  let sideRow = null, sideVal = null, sideHtml = "";
  function paintSide(row) {
    aboutRow($("#settings"), row && $$(".set-panel .row").find((x) => x._row === row));
    const landed = row !== sideRow, val = row && ["seg", "range"].includes(row.kind) ? getVal(row) : null, changed = landed || val !== sideVal, was = landed ? null : sideVal; sideRow = row; sideVal = val;
    if (landed) S.wentBack = null;
    const help = row && helpOf(row);
    const html = !help ? "" : `${sidePic(row)}<h3>${esc(row.label)}</h3><p>${esc(help)}</p>${
      LIVE.includes(row.key) && S.platform !== "androidtv" ? `<p class="when">Changes at once, also in the Control Center while you play</p>`
        : (!row.group || row.group === "stream" || row.group === "watchdog") && ["seg", "range"].includes(row.kind) ? `<p class="when">From your next stream</p>` : ""}`;
    if (html !== sideHtml || !$("#set-side").innerHTML) $("#set-side").innerHTML = sideHtml = html; // the same picture stays, so its move isn't cut short
    if (landed && row) { MOTION.words($$("#set-side > :is(h3, p)")); MOTION.act($("#set-side .pf"), row.key); MOTION.pad($("#set-side .pf"), row.key); }
    if (changed && row) { MOTION.show($("#set-side"), row.key); PICTURES.show($("#set-side .picture"), row.key, getVal(row), was); }
  }

  // Settings opens on its pages: on the setting you left (this session), or on the list at the left.
  function openSettings(cat) {
    if (!S.cfg || NAV.top().root === $("#settings")) return; // (config not loaded yet: ignore)
    showCat(cat || curCat); paintSide(null);
    if (S.platform !== "androidtv") api.screen_and_mics().then((r) => { S.hdr = r.hdr; S.mics = r.mics; if (settingsOpen() && !S.picking) rerender(curCat); }).catch(() => {});
    $("#settings").classList.add("show");
    const left = !cat && lastRow && $$(`.set-panel[data-panel="${curCat}"] [data-focus]`).find((x) => x._row && x._row.key === lastRow);
    NAV.push({
      root: $("#settings"),
      initial: left ? `#${left.id}` : `.set-cat[data-cat="${curCat}"]`,
      prompts: (el) => el && el.classList.contains("set-cat")
        ? [["cross", "Open"], ["circle", "Home"]]
        // Left / Right change only a row with choices; a row that opens
        // something says so instead of offering a D-pad that does nothing.
        : el && S.picking && S.picking.id === el.id ? [["dpad", "Choose"], ["cross", "Done"], ["circle", "Cancel"]]
        : el && el.dataset.stepper !== undefined ? [["dpad", "Change"], ["cross", el.querySelectorAll(".seg > span").length === 2 ? "Switch" : "Choose"], undo ? ["square", "Undo"] : ["l2r2", "Top / Bottom"], ["circle", "Back"]]
        : [["cross", "Open"], undo ? ["square", "Undo"] : ["l2r2", "Top / Bottom"], ["circle", "Back"]],
      onFocus: (el) => {
        if (el.classList.contains("set-cat")) { if (el.dataset.cat !== curCat) showCat(el.dataset.cat); paintSide(null); }
        else if (el._row) { lastRow = el._row.key; paintSide(el._row); }
        if (S.picking && S.picking.id !== el.id) endPick(false); // moved away: keep the choice
      },
      onPoint: (el) => { if (el._row) paintSide(el._row); },
      onBack: () => {
        if (endPick(true)) return; // Circle while choosing: put the old value back
        if (MOUSE.on || NAV.top().focused.classList.contains("set-cat")) closeSettings(); else NAV.setFocus(catEl(curCat));
      },
      onAction: (a, el) => {
        if (!el) return false;
        const inNav = el.classList.contains("set-cat");
        if (a === "square" && !S.picking) return putBack();
        // L2 / R2 (v1.88, UX laws: Fitts's law): the first / last row of the page.
        if (a === "l2" || a === "r2") {
          const rows = [...document.querySelectorAll(`.set-panel[data-panel="${curCat}"] [data-focus]`)];
          const to = a === "l2" ? rows[0] : rows[rows.length - 1];
          if (to) NAV.setFocus(to);
          return true;
        }
        // L1 / R1: the previous / next category, from anywhere on the page.
        if (a === "l1" || a === "r1") {
          const cats = [...document.querySelectorAll(".set-cat")];
          const to = cats[cats.indexOf(catEl(curCat)) + (a === "r1" ? 1 : -1)];
          if (to) NAV.setFocus(to); else NAV.nudge(catEl(curCat), a === "r1" ? "down" : "up");
          return true;
        }
        if (inNav && (a === "right" || a === "cross")) { const t = firstInPanel(); if (t) NAV.setFocus(t); return true; }
        // Left from a plain row returns to the category list (steppers use Left to change value).
        if (!inNav && a === "left" && el.dataset.stepper === undefined) { NAV.setFocus(catEl(curCat)); return true; }
        return false;
      },
    });
  }
  function closeSettings() {
    $("#settings").classList.remove("show");
    NAV.pop();
    renderConsoles();
  }

  // ------------------------------------------------------------ modals
  function openModal(el, layer) {
    const from = NAV.top() && NAV.top().focused, open = el.classList.contains("show");
    $("#modal-scrim").classList.add("show"); el.classList.add("show");
    // A notice never sits over a dialog (it covered the stream summary's corner).
    holdNotify();
    NAV.push({ root: el, ...layer });
    if (el !== conn.el) AMBIENT.pace(0.35);
    if (!open) MOTION.grow(el, from); // one that only turns its page stays where it is
  }
  function closeModal(el) {
    if (el.classList.contains("show")) MOTION.fold(el);
    el.classList.remove("show");
    if (el === conn.el) document.body.classList.remove("launching");
    if (!document.querySelector(".modal.show")) { $("#modal-scrim").classList.remove("show"); AMBIENT.pace(); }
    if (NAV.top() && NAV.top().root === el) NAV.pop();
  }

  // Permission to look for consoles on the local network. Asked once (the
  // answer is saved, and "Your PS5s" changes it), and again
  // when the user starts a search themselves after saying no (force).
  function askLanSearch(force) {
    const v = S.cfg && S.cfg.lan_search;
    if (v === "yes") return Promise.resolve(true);
    if (v === "no" && !force) return Promise.resolve(false);
    const m = $("#modal-lan");
    return new Promise((resolve) => {
      const done = async (ok) => {
        closeModal(m);
        try { S.cfg = await api.set_lan_search(ok); } catch {}
        renderConsoles();
        if (ok) refreshFound();
        resolve(ok);
      };
      // v1.92 (field guide: modals sparingly, first impressions, goal-gradient):
      // a full page not a pop-up over a live home screen.
      m.innerHTML = `<div class="launch-body"><div class="launch-kicker">Home network</div><h2>Look for your PS5 on this network?</h2>
        <p class="clead">To find PS5s at home, PSRelay sends a short discovery message to the devices on your local network, the way Sony's Remote Play app does. Nothing leaves your network, and nothing is read from the other devices.</p>
        <p class="must" style="color:var(--text-2)">You can change this any time under Your PS5s. Without it, PSRelay connects to the PS5s you add and through PSN.</p>
        <div class="actions"><span class="btn primary" data-focus id="lan-yes">Allow</span><span class="btn" data-focus id="lan-no">Not now</span></div></div>${wayPic()}`;
      $("#lan-yes", m).addEventListener("confirm", () => done(true));
      $("#lan-no", m).addEventListener("confirm", () => done(false));
      openModal(m, { prompts: [["cross", "Select"], ["circle", "Not now"]], onBack: () => done(false) }); MOTION.rings($(".way", m));
    });
  }

  // v1.89: "When PSRelay starts: Connect" (wake and connect on start).
  // A 5-second countdown first, so Circle can stop it (feedback loop, user
  // control); skipped when an update is waiting or there's nothing to connect to.
  function autoConnect() {
    const c = S.cfg.consoles[S.focusIndex];
    if (!c || S.connecting || ["available", "downloading", "installing", "restarting"].includes(S.update && S.update.status)) return Promise.resolve();
    const m = $("#modal-autostart");
    return new Promise((resolve) => {
      let left = 5, timer = null;
      const done = (go) => { clearInterval(timer); closeModal(m); resolve(); if (go) connect(S.focusIndex); };
      m.innerHTML = `<div class="as-ring"><svg viewBox="0 0 72 72" aria-hidden="true"><circle cx="36" cy="36" r="32"/><circle class="done" cx="36" cy="36" r="32" pathLength="100"/></svg><span id="as-left">${left}</span></div>
        <h2>Connecting to ${esc(whole(c.name))}</h2>
        <p>PSRelay wakes it from rest mode if it's asleep. You can turn this off in Settings, PSRelay.</p>
        <div class="actions"><span class="btn primary" data-focus id="as-go">Connect now</span><span class="btn" data-focus id="as-stay">Stay on home</span></div>`;
      $("#as-go", m).addEventListener("confirm", () => done(true));
      $("#as-stay", m).addEventListener("confirm", () => done(false));
      openModal(m, { prompts: [["cross", "Select"], ["circle", "Stay on home"]], onBack: () => done(false) });
      timer = setInterval(() => { left -= 1; const el = $("#as-left", m); if (el) { el.textContent = left; $(".as-ring .done", m).style.strokeDashoffset = 100 * (1 - (left - 1) / 5); } if (left <= 0) done(true); }, 1000);
    });
  }

  // v1.87: asked once; since v2.26 after the first stream, not before anything
  // works. Nothing is sent until the answer is yes. v1.92 (field guide:
  // dark patterns; the user's choice of 9 Dec): a real choice. Share and
  // Don't Share look the same, PSRelay works either way, and Settings > PSRelay
  // changes it later. Circle doesn't pick an answer for the player.
  const logsAnswered = () => !!(S.cfg && (S.cfg.logs_answered || S.cfg.logs_consent));
  function askLogsConsent() {
    const m = $("#modal-consent");
    const tv = S.platform === "androidtv";
    const dev = tv ? "TV" : "PC";
    return new Promise((resolve) => {
      m.innerHTML = `<div class="launch-body">
        <div class="launch-kicker">After your first stream</div>
        <h2>Share anonymous stream logs?</h2>
        <p class="clead">If you share them, PSRelay sends each stream's logs to its developer after the stream ends, so freezes, drops and slow connects can be studied and fixed.</p>
        <div class="cgrid">
          <div class="cbox"><h3>What's sent</h3><ul>
            <li>How the stream went: frame rate, bitrate, lost packets, round trip, reconnects and why it ended</li>
            <li>Your PSRelay settings, which ones you changed and the menu buttons you pressed${tv ? ", plus the first press of each controller button in a stream" : ""}</li>
            <li>This ${dev}'s hardware, network type (cable or Wi-Fi) and ${tv ? "Android" : "Windows"} version</li>
            <li>The app's technical log lines from that stream and, if it crashed, where in the code (never a copy of its memory)</li></ul></div>
          <div class="cbox safe"><h3>What's removed first, on this ${dev}</h3><ul>
            <li>Your PSN account, sign-in tokens and PS5 keys</li>
            <li>PS5 names, this ${dev}'s name${tv ? "" : " and your Windows user name"}</li>
            <li>IP addresses, MAC addresses and email addresses</li></ul></div>
          <div class="cbox"><h3>When and where</h3><ul>
            <li>After a stream ends. Never while you're streaming</li>
            <li>A GitHub repository kept by PSRelay's developer. Its upload key is inside the app, so someone who takes the app apart could read these logs too</li>
            <li>This ${dev} is known only by a random ID</li></ul></div>
        </div>
        <p class="must">PSRelay works the same either way. You can change this any time in Settings, PSRelay.</p>
        <div class="actions"><span class="btn equal" data-focus id="consent-yes">Share stream logs</span><span class="btn equal" data-focus id="consent-no">Don't share</span></div>
      </div>`;
      const answer = async (yes) => {
        try { S.cfg = await api.set_logs_consent(yes); } catch {}
        if (!logsAnswered()) { toast("Couldn't save your answer. Try again.", "warn"); return; }
        closeModal(m); resolve(yes);
      };
      $("#consent-yes", m).addEventListener("confirm", () => answer(true));
      $("#consent-no", m).addEventListener("confirm", () => answer(false));
      openModal(m, { prompts: [["cross", "Select"]], initial: "#consent-yes", onBack: () => {} });
    });
  }

  // One PS5's own menu (Square in "Your PS5s"): its address, a new name, or remove it.
  function openOptions(index) {
    const c = S.cfg.consoles[index], m = $("#modal-options");
    m.innerHTML = `<h2>${esc(c.name)}</h2><p>${c.host ? `${esc(c.host)}, paired as “${esc(c.nickname)}”` : "Added through PSN"}</p>
      <div class="models" role="radiogroup" aria-label="Which PS5 it is">${MODELS.map(([k, n]) => `<div class="model${(c.model || "") === k ? " on" : ""}" data-focus data-model="${k}" role="radio" aria-checked="${(c.model || "") === k}"><img src="${picOf({ model: k })}" alt=""><span>${n}</span></div>`).join("")}</div>
      <div class="actions"><span class="btn" data-focus id="opt-rename">Rename</span><span class="btn danger" data-focus id="opt-remove">Remove</span></div>`;
    $("#opt-rename", m).addEventListener("confirm", async () => {
      const v = await OSK.open({ label: "Name", layout: "text", value: c.name, placeholder: "Living Room PS5", max: 40 });
      if (v === null || v.trim() === c.name) return;
      const r = await api.rename_console(index, v);
      if (!r.ok) return toast(r.error, "warn");
      const now = r.config.consoles[index].name;
      if (S.connectTimes && S.connectTimes[c.name]) S.connectTimes[now] = S.connectTimes[c.name];
      S.cfg = r.config; closeModal(m); renderConsoles(); toast(`Renamed to ${now}`);
      MOTION.write($(`#ps5-${index} b`));
    });
    $("#opt-remove", m).addEventListener("confirm", async () => {
      const ok = await askConfirm({ title: `Remove ${c.name}?`, body: `To play on it from ${here()} again, you'll need to add it again.`, yes: "Remove" });
      if (!ok) return;
      const gone = MOTION.shut($(`#ps5-${index}`));
      S.cfg = await api.remove_console(index); S.focusIndex = 0;
      closeModal(m); renderPs5s(); if (S.cfg.consoles.length) gone();
      if (!S.cfg.consoles.length) closeModal($("#modal-ps5s"));
      renderConsoles(); toast(`Removed ${c.name}`);
    });
    m.querySelectorAll(".model").forEach((el) => el.addEventListener("confirm", async () => {
      S.cfg = await api.set_console_model(index, el.dataset.model);
      m.querySelectorAll(".model").forEach((x) => { x.classList.toggle("on", x === el); x.setAttribute("aria-checked", x === el); });
      renderConsoles();
    }));
    openModal(m, { prompts: (el) => [["cross", el && el.dataset.model !== undefined ? "This is my PS5" : "Select"], ["circle", "Back"]], onBack: () => closeModal(m), initial: "#opt-rename" });
  }

  // ------------------------------------------------------ button mapping
  // v2.18: a full page around a drawing of the pad. The page listens as it
  // opens: the first press only *finds* a button (it lights up on the drawing
  // and its row takes focus), so a wrong press does no harm. Then the usual
  // controls are back: D-pad walks the list, Cross picks what it sends,
  // Square finds another, Circle leaves. Menus always read the pad's own
  // layout, so a mapping can never lock the player out of PSRelay.
  const MAP = { info: null, listening: false, found: null, note: "", last: null };
  // A key's glyph, plus its name unless the glyph already is the name (L1, Options...): never "[L1] L1".
  const mapName = (k, label) => { const g = PADFIG.glyph(k, esc(label)); return g.includes("pf-key") ? g : `${g}<span>${esc(label)}</span>`; };
  const mapLabel = (k) => { const r = MAP.info && MAP.info.rows.find((x) => x.key === k); return r ? r.label : k; };
  const mapDraws = () => !!(MAP.info && PADFIG.has(MAP.info.family));  // DualSense, DualShock 4 and Xbox-style pads; others get the list
  async function openMapping() {
    const m = $("#modal-map");
    m.classList.add("page", "map");
    MAP.info = await api.controller_info();
    MAP.found = null; MAP.note = ""; MAP.last = null;
    MAP.listening = !!(MAP.info && MAP.info.connected);  // it listens as it opens
    renderMapping();
    openModal(m, { prompts: () => mapPrompts(), onBack: () => closeMapping(), onFocus: (el) => mapFocus(el), onPoint: (el) => mapFocus(el),
      onAction: (a) => { if (a === "square" && MAP.info && MAP.info.connected) { mapListen(); return true; } return false; } });
    if (MAP.listening) renderMapping();  // opening focused the first row: listening shows none
    if (MAP.listening) mapListen();
  }
  function closeMapping() {
    if (MAP.listening) api.cancel_remap();
    MAP.listening = false;
    closeModal($("#modal-map"));
  }
  function mapPrompts() {
    if (!MAP.info || !MAP.info.connected) return [["circle", "Back"]];
    if (MAP.listening) return [];  // every pad button is captured while listening
    return [["square", "Find a button"], ["cross", "Change"], ["circle", "Back"]];
  }
  async function mapListen() {
    const r = await api.find_button();
    if (!r.ok) { MAP.listening = false; toast(r.error, "warn"); return renderMapping(); }
    MAP.listening = true; MAP.note = "";
    renderMapping();
  }
  function mapRows() {
    const I = MAP.info;
    const by = Object.fromEntries(I.rows.map((r) => [r.key, r]));
    return PADFIG.GROUPS.map(([g, ks]) => {
      const rows = ks.filter((k) => by[k]).map((k) => { const r = by[k];
        // v2.24: a button this device keeps for itself (PS and the touchpad on a TV) shows, but can't be picked.
        if (r.locked) return `<div class="mp-row locked" data-key="${k}" id="mp-${k}" aria-label="${esc(r.label)}, ${esc(r.locked)}"><div class="c">${mapName(k, r.label)}</div><span></span><div class="c dim"><span>${esc(r.locked)}</span></div><span></span></div>`;
        return `<div class="mp-row" data-focus data-key="${k}" id="mp-${k}" aria-label="${esc(r.label)} sends ${esc(r.sends_label)}${r.custom ? ", changed" : ""}"><div class="c">${mapName(k, r.label)}</div>${ARROW_SVG}<div class="c ${r.custom ? "" : "dim"}">${r.sends ? mapName(r.sends, r.sends_label) : `<span>${esc(r.sends_label)}</span>`}</div>${r.custom ? '<span class="mp-tag">Changed</span>' : "<span></span>"}</div>`; }).join("");
      return rows ? `<div class="mp-grp">${g}</div>${rows}` : "";
    }).join("");
  }
  const ARROW_SVG = `<svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h16M14 7l5 5-5 5" fill="none" stroke="currentColor" stroke-opacity=".5" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const MAP_SAY = `<small class="p-say">Cross chooses what it sends. Square finds another button.</small><small class="m-say">Click to choose what it sends.</small>`;
  function mapCall(k) {
    const r = MAP.info.rows.find((x) => x.key === k);
    if (!r) return [];
    const send = r.custom ? ` ${ARROW_SVG} ${r.sends ? PADFIG.glyph(r.sends, esc(r.sends_label)) : esc(r.sends_label)}` : "";
    return [[k, "", `${mapName(k, r.label)}${send}`]];
  }
  const mapOff = () => ["ps", ...MAP.info.rows.filter((r) => r.locked && r.key !== "ps").map((r) => r.key)];
  function mapDrawing(k) {
    const changed = MAP.info.rows.filter((r) => r.custom).map((r) => r.key);
    // Nothing picked yet: each changed button says what it does now.
    const now = (c) => { const r = MAP.info.rows.find((x) => x.key === c); return [c, "mate now", r.sends ? PADFIG.glyph(r.sends, esc(r.sends_label)) : esc(r.sends_label)]; };
    return PADFIG.draw({ on: k, changed, off: mapOff(), calls: k ? mapCall(k) : changed.map(now), spread: !k, family: MAP.info.family });
  }
  function renderMapping() {
    const m = $("#modal-map");
    const I = MAP.info || {};
    if (!I.connected) {
      m.classList.add("nodraw");
      m.innerHTML = `<div class="mp-head"><h2>Button mapping</h2></div><div class="mp-empty">${PADFIG.draw({})}<h2>Connect the controller you want to set up</h2><p>Plug it in or pair it with Bluetooth, then set it up here.</p></div>`;
      if (NAV.top() && NAV.top().root === m) NAV.renderPrompts();
      return;
    }
    const draws = mapDraws();
    m.classList.toggle("nodraw", !draws);
    const changedN = I.rows.filter((r) => r.custom).length;
    const ask = MAP.listening ? `Press the button you want to change<small class="m-say">Or click it in the list${draws ? " or on the drawing" : ""}.</small><small>${draws ? "Any button counts, the D-pad and shoulders too." : "No drawing for this controller yet, so the list does the pointing."}${document.body.classList.contains("androidtv") ? " The remote's Back button leaves." : ""}</small>`
      : MAP.found ? `${esc(mapLabel(MAP.found))}${MAP_SAY}`
      : `Pick a button<small class="p-say">Square, then press the button you want to change.</small><small class="m-say">Click one in the list or on the drawing.</small>`;
    const note = MAP.note ? `<div class="mp-note">${MAP.note}</div>` : "";
    m.innerHTML = `<div class="mp-head"><h2>Button mapping</h2><span class="mp-count">${esc(I.name)}${changedN ? `, ${changedN} changed` : ", default layout"}</span></div>
      ${draws ? `<div class="mp-stage"><div class="mp-ask">${ask}${note}</div>${mapDrawing(MAP.found)}</div>` : ""}
      <div class="mp-side">${draws ? "" : `<div class="mp-ask" style="margin-top:0">${ask}${note}</div>`}<div class="mp-listhead"><span>Button</span><span></span><span>Sends</span><span></span></div>
      <div class="mp-rows" data-scroll-col>${mapRows()}</div>
      ${I.customised ? `<span class="btn" data-focus id="mp-reset">Restore default layout</span>` : ""}</div>`;
    const stage = $(".mp-stage", m); // the mouse: a button on the drawing is its row
    if (stage) stage.addEventListener("click", (e) => { const k = MOUSE.on && e.target.closest("[data-k]"), el = k && $(`#mp-${k.dataset.k}[data-focus]`, m); if (el) el.click(); });
    I.rows.forEach((r) => { const el = $(`#mp-${r.key}`, m); if (el && !r.locked) el.addEventListener("confirm", () => mapPick(r.key)); });
    const reset = $("#mp-reset", m);
    if (reset) reset.addEventListener("confirm", async () => {
      if (!(await askConfirm({ title: "Restore the default layout?", body: "Every button on this controller goes back to its own job.", yes: "Restore" }))) return;
      const r = await api.reset_mapping(); if (!r.ok) return toast(r.error, "warn");
      const back = MAP.info.rows.filter((x) => x.custom).map((x) => x.key);
      MAP.info = r.info; MAP.found = null; renderMapping(); MOTION.jobs(back.map((k) => $(`#mp-${k} .c:nth-of-type(2)`))); toast("Default layout restored");
    });
    if (NAV.top() && NAV.top().root === m) {
      // While listening nothing is focused: the next press picks the row.
      const want = MAP.listening ? null : (MAP.found && $(`#mp-${MAP.found}`, m)) || (MAP.last && $(`#mp-${MAP.last}`, m)) || m.querySelector(".mp-row[data-focus]");
      if (want) NAV.setFocus(want, { instant: true, silent: true });
      else if (NAV.top().focused) { NAV.top().focused.classList.remove("focused"); NAV.top().focused = null; }
      NAV.renderPrompts();
    }
    requestAnimationFrame(below);
  }
  // Focus on a row lights that button on the drawing (the list and the pad agree).
  function mapFocus(el) {
    const k = el && el.dataset && el.dataset.key;
    // The last button you can pick: show the rows after it too (PS and the touchpad on a TV can't take focus).
    const list = el && el.closest && el.closest(".mp-rows");
    if (list && el === [...list.querySelectorAll(".mp-row[data-focus]")].pop()) list.scrollTop = list.scrollHeight;
    if (!k || MAP.listening) return;
    aboutRow($("#modal-map"), el);
    if (k === MAP.found || !mapDraws()) return;
    MAP.found = k;
    const stage = $("#modal-map .mp-stage");
    if (stage) { stage.querySelector(".pf").outerHTML = mapDrawing(k); MOTION.wire(stage); const a = stage.querySelector(".mp-ask"); if (a && !MAP.listening) a.innerHTML = `${esc(mapLabel(k))}${MAP_SAY}`; }
  }
  async function mapFound(e) {
    if (!MAP.listening) return; // a button was clicked on the page before this one came in
    MAP.listening = false;
    if (!$("#modal-map").classList.contains("show")) return;
    // The press may come from another controller than the one shown: show the one pressed.
    const info = await api.controller_info(); if (info && info.connected) MAP.info = info;
    if (!$("#modal-map").classList.contains("show")) return;  // left the page during that wait: don't listen again
    if (!e.button) {
      // PS (or an input this pad's layout doesn't name) can't be changed: say so and keep listening.
      MAP.note = e.reason === "ps" ? (S.platform === "androidtv" ? `${PADFIG.glyph("ps", "PS")} PS belongs to the TV, so it can't change here. Press another button.` : `${PADFIG.glyph("ps", "PS")} PS stays as it is, so it always reaches the PS5. Press another button.`) : "PSRelay can't change that input. Press another button.";
      MAP.listening = true;  // still listening: the note stays and no row takes focus
      renderMapping();
      api.find_button().then((r) => { if (!r.ok) { MAP.listening = false; toast(r.error, "warn"); renderMapping(); } });
      return;
    }
    MAP.found = e.button; MAP.last = e.button; MAP.note = "";
    renderMapping(); MOTION.key($(".mp-stage", $("#modal-map")), e.button);
  }
  // Choose what the found button sends. Whatever sent that already takes the
  // old job, so no job is ever lost (the swap partner shows on the drawing before it happens).
  function mapPick(key) {
    if (MAP.listening) { api.cancel_remap(); MAP.listening = false; }
    MAP.found = key; MAP.last = key;
    const m = $("#modal-map"), side = $(".mp-side", m);
    const row = MAP.info.rows.find((r) => r.key === key);
    const owner = (t) => MAP.info.rows.find((r) => r.sends === t);
    const choices = PADFIG.GROUPS.map(([g, ks]) => { const c = ks.filter((k) => (MAP.info.targets ? MAP.info.targets.includes(k) : k !== "ps" && MAP.info.rows.some((r) => r.key === k)));
      return c.length ? `<div class="mp-grp">${g}</div><div class="mp-grid">${c.map((k) => `<div class="mp-chip${row.sends === k ? " at" : ""}" data-focus data-send="${k}" id="mpc-${k}" aria-label="${esc(mapLabel(k))}${row.sends === k ? ", now" : ""}">${mapName(k, mapLabel(k))}</div>`).join("")}</div>` : ""; }).join("");
    side.innerHTML = `<div class="mp-pick-title">What should ${esc(row.label)} send?</div><p style="margin:0 0 12px;font-size:var(--fs-2)" id="mp-swapnote"></p><div class="mp-pick" data-scroll-col>${choices}</div>`;
    const pick = $(".mp-pick", side);
    const preview = (t) => {
      const o = owner(t); const mate = o && o.key !== key ? o.key : null;
      // No owner: a job no key here can press (PS or the touchpad on a TV), so the old one goes to no button.
      $("#mp-swapnote").textContent = mate ? `${o.label} takes ${row.label}'s old job, so nothing is lost.` : t === row.sends ? `${row.label} sends this now.` : !o ? `No button sends ${mapLabel(row.sends)} then.` : "";
      const stage = $(".mp-stage", m);
      if (stage) stage.querySelector(".pf").outerHTML = PADFIG.draw({ on: key, mate, off: mapOff(), family: MAP.info.family, calls: [[key, "", mapName(key, row.label)], ...(mate ? [[mate, "mate", `${PADFIG.glyph(mate, esc(o.label))} <small>gets ${esc(row.label)}'s job</small>`]] : [])] });
      MOTION.wire(stage); MOTION.key(stage, key, true);
    };
    pick.querySelectorAll(".mp-chip").forEach((c) => c.addEventListener("confirm", async () => {
      const r = await api.assign_button(key, c.dataset.send);
      if (!r.ok) return toast(r.error, "warn");
      MAP.info = r.info; NAV.pop(); renderMapping();
      const now = MAP.info.rows.find((x) => x.key === key);
      toast(now && now.custom ? `${now.label} now sends ${now.sends_label}` : `${row.label} is back to its own job`);
    }));
    NAV.push({ root: pick, prompts: [["dpad", "Move"], ["cross", "Choose"], ["circle", "Cancel"]], onBack: () => { NAV.pop(); renderMapping(); }, onFocus: (el) => preview(el.dataset.send), onPoint: (el) => preview(el.dataset.send) });
    NAV.setFocus($(`#mpc-${row.sends || key}`, pick) || pick.querySelector("[data-focus]"), { instant: true }); below();
  }

  // ------------------------------------------------------ PSN account
  // v1.89: on the TV, sign in with a phone (like Sony's TV app): a QR code for
  // a page the TV serves on the home network. The TV keyboard page stays as the
  // other way. Windows opens Sony's page in a window, as before.
  const PHONE = { timer: null };
  async function signInPsn() {
    if (!api.psn_phone_start) return api.psn_sign_in();
    const r = await api.psn_phone_start();
    if (!r.ok) return api.psn_sign_in(); // not on a home network: the TV page
    S.psn = { ...S.psn, busy: true };
    openPhoneSignIn(r);
    return { ok: true, phone: true };
  }
  function phoneStep(state) { return { waiting: 0, opened: 1, exchanging: 2, done: 3 }[state] ?? 0; }
  function openPhoneSignIn(r) {
    const m = $("#modal-phone");
    const steps = ["Scan the code with your phone's camera", "Sign in on Sony's page", "Copy the address Sony ends on, and paste it in"];
    const paint = (state) => {
      const at = phoneStep(state);
      const done = $$("#ph-steps .done", m).length;
      $("#ph-steps", m).innerHTML = steps.map((s, i) => `<li class="${i < at ? "done" : i === at ? "now" : ""}"><span class="n">${i < at ? "✓" : i + 1}</span>${s}</li>`).join("");
      MOTION.ticked($$("#ph-steps .done .n", m).slice(done));
      $("#ph-state", m).textContent = state === "exchanging" ? "Signing in…" : state === "opened" ? "Your phone opened the page." : "";
    };
    const stop = (andTv) => {
      clearInterval(PHONE.timer); PHONE.timer = null;
      if (m.classList.contains("show")) closeModal(m);
      api.psn_phone_stop();
      if (andTv) api.psn_sign_in().then((x) => { if (!x.ok) { S.psn = { ...S.psn, busy: false }; toast(x.error, "warn"); } });
      else S.psn = { ...S.psn, busy: false };
      if ($("#pair").classList.contains("show")) renderPair();
    };
    m.innerHTML = `<div class="launch-body ph-grid"><div class="ph-qr"><img alt="QR code" src="${esc(r.qr)}"><div class="ph-url">${esc(r.url)}</div></div>
      <div><div class="launch-kicker">PlayStation Network</div><h2>Sign in with your phone</h2>
      <ol class="steps" id="ph-steps"></ol><p class="ph-state" id="ph-state"></p>
      <p style="font-size:var(--fs-2);color:var(--text-3)">Your phone must be on the same Wi-Fi as this TV. Your password goes only to Sony. PSRelay carries on by itself once you paste the address.</p>
      <div class="actions"><span class="btn" data-focus id="ph-tv">Sign in on this TV instead</span><span class="btn" data-focus id="ph-cancel">Cancel</span></div></div></div>`;
    paint("waiting");
    $("#ph-tv", m).addEventListener("confirm", () => stop(true));
    $("#ph-cancel", m).addEventListener("confirm", () => stop(false));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Cancel"]], onBack: () => stop(false), initial: "#ph-cancel" });
    clearInterval(PHONE.timer);
    MOTION.code($(".ph-qr", m));
    PHONE.timer = setInterval(async () => {
      let st; try { st = await api.psn_phone_state(); } catch { return; }
      if (st.state === "done" || st.state === "stopped") { if (st.state === "done") MOTION.signed($(".ph-qr img", m)); clearInterval(PHONE.timer); PHONE.timer = null; if (m.classList.contains("show")) closeModal(m); return; }
      paint(st.state);
    }, 1000);
  }

  function openPSN() {
    const m = $("#modal-options");
    const P0 = S.psn;
    if (P0.signed_in && P0.remote_ready !== false) {
      m.innerHTML = `<h2>${esc(P0.online_id)}</h2>
        <p>Signed in to PlayStation Network. PSRelay keeps your account ID and an encrypted sign-in for this Windows account. It never sees your password.</p>
        <div class="field"><div class="flabel">Account ID (used for pairing)</div><div class="fvalue" style="font-size:var(--fs-3)">${esc(P0.account_id)}</div></div>
        <div class="actions"><span class="btn primary" data-focus id="ps-copy">Copy account ID</span><span class="btn danger" data-focus id="ps-out">Sign out</span></div>`;
      $("#ps-copy", m).addEventListener("confirm", async () => { try { await navigator.clipboard.writeText(P0.account_id); toast("Account ID copied"); } catch { toast("Couldn't copy. Select the ID above instead.", "warn"); } });
      $("#ps-out", m).addEventListener("confirm", async () => {
        if (!(await askConfirm({ title: "Sign out of PlayStation Network?", body: "To play through PSN or pair a PS5 again, you'll sign in again on Sony's page.", yes: "Sign out" }))) return;
        S.psn = await api.psn_sign_out(); closeModal(m); paintStatuses(); toast("Signed out of PlayStation Network"); });
    } else {
      m.innerHTML = `<h2>${P0.signed_in ? "Sign in once more" : "Sign in to PlayStation Network"}</h2>
        ${P0.signed_in ? `<p>To play through PSN, away from home, PSN needs a sign-in tied to ${here()}. Your earlier sign-in doesn't have that. This is needed once.</p>` : ""}
        <p>${S.platform === "androidtv" ? "You sign in on your phone: scan a code, sign in on Sony's page, and paste the address it ends on." : "Sony's sign-in page opens in a new window. Type your email and password there."} Your password goes only to Sony, never to PSRelay. You only need to do this once.</p>
        <p style="font-size:var(--fs-2);color:var(--text-3)">${S.platform === "androidtv" ? "No phone to hand? You can sign in on the TV instead, with its on-screen keyboard." : "The sign-in page needs a keyboard (or Windows' on-screen keyboard). Everything after it works with the controller again."}</p>
        <div class="ferror" id="ps-err"></div>
        <div class="actions"><span class="btn primary" data-focus id="ps-in">Open sign-in</span><span class="btn" data-focus id="ps-close">Not now</span></div>`;
      $("#ps-in", m).addEventListener("confirm", async () => {
        closeModal(m);
        const r = await signInPsn();
        if (!r.ok) { toast(r.error, "warn"); return; }
        S.psn = { ...S.psn, busy: true }; paintStatuses();
        if (!r.phone) toast("Sign in on Sony's page. PSRelay finishes by itself.", "info", 6000);
      });
    }
    if ($("#ps-close", m)) $("#ps-close", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Back"]], onBack: () => closeModal(m) });
  }

  // ------------------------------------------------ pairing
  // A full-page, step-by-step flow: Find → Link → Pair → Done. Every step is
  // one decision, reachable with the D-pad, and the scan starts by itself.
  const P = { step: "find", scanning: false, found: [], host: "", name: "", pin: "", msg: "", watch: 0 };
  const STEPS = [["find", "Find your PS5"], ["link", "Link code"], ["pair", "Pair"], ["done", "Done"]];
  // Not signed in to PSN: pairing starts with it (v1.42). With
  // PSN, PSRelay pairs by itself and the console can be played from anywhere.
  // v1.88 (UX laws: goal-gradient): the tracker shows the path actually
  // taken. A console added from the PSN account needs no code (Find → Done);
  // until a console is chosen, a signed-in player sees the short path with a
  // note that a link code adds two steps.
  pairSteps.full = () => (P.withPsn ? 5 : 4);
  function pairSteps() {
    const head = P.withPsn ? [["psn", S.psn.signed_in && S.psn.online_id ? `Signed in as ${S.psn.online_id}` : "Sign in"]] : [];
    const coded = ["link", "pair"].includes(P.step) || (P.step === "done" && !P.viaPsn);
    const short = P.viaPsn || (!coded && !P.codePath && (P.withPsn || S.psn.signed_in));
    return short ? [...head, STEPS[0], STEPS[3]] : [...head, ...STEPS];
  }

  // start: "find" (look on this network) or "link" (host known: straight to
  // the code). Without it, signing in to PSN comes first.
  function openAdd(start, host, at) {
    const withPsn = S.chiakiFound && !S.psn.signed_in && !start;
    Object.assign(P, { step: !S.chiakiFound ? "engine" : withPsn ? "psn" : start || "find", withPsn, found: at ? [{ host, name: at.nickname, awake: true }] : [], host: host || "", name: at ? at.name : host ? "PS5" : "", pin: "", msg: "", viaPsn: false, codePath: !!start });
    clearInterval(P.watch);
    $("#pair").classList.add("show"); holdNotify();
    NAV.push({ root: $("#pair"), prompts: [["cross", "Select"], ["circle", "Back"]], onBack: pairBack });
    renderPair();
    if (P.step === "find") scan();
  }
  function closePair() {
    clearInterval(P.watch);
    $("#pair").classList.remove("show");
    if (NAV.top().root === $("#pair")) NAV.pop();
    renderConsoles();
  }
  function pairBack() {
    // Signed in by now: the sign-in step would only send you straight on
    // again (and scan again), so Back from Find leaves pairing.
    const order = P.withPsn && !S.psn.signed_in ? ["psn", "find", "link", "pair"] : ["find", "link", "pair"];
    const i = order.indexOf(P.step);
    if (i > 0 && P.step !== "pair") { const before = P.step; P.step = order[i - 1]; P.msg = ""; renderPair(); turnPage(before); }
    else closePair();
  }
  // The page comes in from the side its step is on, and light runs on to that step.
  function turnPage(before) {
    const keys = ["psn", "find", "link", "pair", "done"], dir = Math.sign(keys.indexOf(P.step) - keys.indexOf(before)), at = pairSteps().findIndex(([k]) => k === P.step);
    MOTION.across($("#pair-body"), dir); if (dir > 0) MOTION.along($$("#pair-steps .pstep"), at);
  }
  function go(step) { const before = P.step; P.step = step; P.msg = ""; renderPair(); turnPage(before); if (step === "done") { MOTION.tick($("#pair-body .tick")); fitQuality(); } }
  // The last set-up step on Windows: the PC check runs and picks the quality,
  // unless you already chose settings of your own.
  async function fitQuality() {
    P.fit = "";
    if (S.platform === "androidtv" || S.cfg.consoles.length !== 1 || changedRows().length) return;
    const say = (x) => { P.fit = x; const el = $("#pd-fit"); if (el) el.textContent = x; };
    say("Testing this PC and its connection for the quality that fits…");
    try {
      const r = await api.run_hw_check(), res = await api.apply_settings(r.recommended);
      if (!res.ok) return say("");
      S.cfg = res.config;
      say(`Chosen for this PC: up to ${S.cfg.stream.bitrate_mbps} Mbps at ${S.cfg.stream.resolution}p. Change it any time under Settings, Picture.`);
    } catch { say(""); }
  }

  async function scan() {
    const allowed = await askLanSearch(true);
    P.scanning = true; renderPair();
    try { P.found = allowed ? await api.discover(true) : []; } catch { P.found = []; }
    P.account = [];
    if (S.psn.signed_in && api.psn_consoles) {
      try { const r = await api.psn_consoles(); P.account = (r.consoles || []).filter((c) => !P.found.some((f) => f.name === c.name)); } catch {}
    }
    P.scanning = false; S.anyPs5 = P.found.length > 0;
    if (P.step === "find") { renderPair(); MOTION.found($$(".pcard", $("#pair-body"))); }
  }

  function renderPair() {
    const el = $("#pair-body");
    if (P.step === "psn" && S.psn.signed_in) { P.step = "find"; setTimeout(scan, 0); } // signed in: carry on
    const steps = pairSteps();
    const idx = steps.findIndex(([k]) => k === P.step);
    $("#pair-steps").innerHTML = steps.map(([k, t], i) => `<span class="pstep ${i < idx ? "done" : i === idx ? "now" : ""}${i === steps.length - 1 ? " end" : ""}"${i === idx ? ' aria-current="step"' : ""}><b></b><span>${t}</span></span>`).join("") +
      (steps.length < pairSteps.full() && !P.viaPsn ? `<span class="alt-path">Pairing with a link code adds 2 steps</span>` : "");
    const paired = new Set(S.cfg.consoles.map((c) => c.host));
    let html = "";
    if (P.step === "psn") {
      html = `<h2>Sign in to PlayStation Network</h2>
        <p class="lead">Recommended. With your PSN account, PSRelay pairs your PS5 by itself and you can also play it away from home. You sign in once, on Sony's own page; PSRelay never sees your password.</p>
        <div class="actions"><span class="btn primary" data-focus id="pn-sign">${S.psn.busy ? "Waiting for Sony's page…" : "Sign in"}</span><span class="btn" data-focus id="pn-skip">Use a link code instead</span></div>
        ${S.psn.busy ? `${SONY}<p class="lead" style="font-size:var(--fs-2);margin-top:20px">Finish signing in on Sony's page. PSRelay carries on by itself.</p>` : ""}
        <div class="next-tile"><div class="db-label">What happens next</div><ol><li>Sony's sign-in page opens</li><li>PSRelay lists the PS5s on your account</li><li>Pick one, and it's paired</li></ol></div>${wayPic()}`;
    } else if (P.step === "engine") {
      html = `<h2>The pairing helper is missing</h2>
        <p class="lead">PSRelay pairs PS5s with its built-in chiaki-ng, which isn't in this copy. That usually means the zip was only partly extracted.</p>
        <p class="lead">Extract the whole PSRelay zip again, or point PSRelay at a chiaki-ng folder under Your PS5s, Pairing helper.</p>
        ${PICTURES.html("chiaki_path")}<div class="actions"><span class="btn primary" data-focus id="pp-recheck">Check again</span><span class="btn" data-focus id="pp-close">Close</span></div>`;
    } else if (P.step === "find") {
      const art = (added, rest) => `<img src="${added ? "console" : "console-off"}.svg"${rests(added && rest ? "warn" : "")} alt="">`;  // its lights are on once it's set up
      const cards = P.found.map((f, i) => `<div class="pcard" data-focus id="pf-${i}">
          <div class="pcard-art">${art(paired.has(f.host), !f.awake)}</div>
          <div class="pcard-name">${esc(f.name)}</div>
          <div class="pcard-sub">${statusDot(f.awake ? "good" : "warn")}${f.awake ? "On" : "Rest mode"}, ${esc(f.host)}</div>
          ${paired.has(f.host) ? `<div class="pcard-tag">Already paired</div>` : ""}</div>`).join("") +
        (P.account || []).map((c, i) => `<div class="pcard" data-focus id="pa-${i}">
          <div class="pcard-art">${art(S.cfg.consoles.some((x) => x.duid === c.duid))}</div>
          <div class="pcard-name">${esc(c.name)}</div>
          <div class="pcard-sub">${c.remote_play ? "On your PSN account" : "Remote Play is off on this PS5"}</div>
          ${S.cfg.consoles.some((x) => x.duid === c.duid) ? `<div class="pcard-tag">Already added</div>` : c.remote_play ? `<div class="pcard-tag do">Add through PSN</div>` : ""}</div>`).join("");
      html = `<h2>Choose your PS5</h2>
        <p class="lead">${P.scanning ? "Looking for PS5s on your network…" : P.found.length ? `These PS5s are on your network. Choose the one to add.${(P.account || []).length ? " PS5s on your PSN account can be added from anywhere, without a code." : ""}` : (P.account || []).length ? "Your PSN PS5s are below. Choose one to add it: it doesn't need to be on this network." : S.psn.signed_in ? "No PS5 answered on this network, and none with Remote Play was found on your PSN account." : "No PS5 answered. Make sure it's on and on this network, or sign in to PSN (Your PS5s, PlayStation account) to add one from anywhere."}</p>
        <div class="pcards">${cards}</div>${P.scanning && !cards ? '<span class="ping" aria-hidden="true"><i></i><i></i><i></i></span>' : ""}
        <div class="actions"><span class="btn" data-focus id="pf-ip">Enter IP address</span><span class="btn" data-focus id="pf-scan">${P.scanning ? "Searching" : "Search again"}</span></div>
        <p class="pf-where">PS5: Settings → Network → Connection Status</p>${P.msg ? `<p class="ferror">${esc(P.msg)}</p>` : ""}`;
    } else if (P.step === "link") {
      const f = P.found.find((x) => x.host === P.host);
      html = `<h2>Link ${esc(P.name || "your PS5")}</h2>
        <div class="plink">
          <div><p class="lead">On your PS5, open these one after another. It then shows an 8-digit code.</p>${GUIDE.menus(["Settings", "System", "Remote Play", "Link Device"])}</div>
          <div>
            <div class="field pcode" data-focus id="pl-code"><div class="flabel">Code shown on your PS5</div><div class="fvalue cells" aria-label="${P.pin ? esc(P.pin) : "Select to enter"}">${Array.from({ length: 8 }, (_, i) => `<span class="cell${i === (P.pin || "").length ? " now" : ""}">${esc((P.pin || "")[i] || "")}</span>`).join("")}</div></div>
            <div class="ferror">${esc(P.msg)}</div>
            ${f && !f.awake ? `<p class="lead" style="color:var(--warn)">This PS5 is in rest mode. Turn it on first. Linking only works while it's on.</p>` : ""}
            ${S.psn.signed_in ? `<p class="lead" style="font-size:var(--fs-2)">Pairing as <b>${esc(S.psn.online_id)}</b>. PSRelay pairs the PS5 itself, with no extra windows.</p>`
              : `<p class="lead" style="font-size:var(--fs-2)">Sign in to PSN first and PSRelay pairs the PS5 by itself. Without it, chiaki-ng's pairing window opens for the last step.</p>
                 <div class="chips" style="margin-bottom:10px"><span class="chip on" data-focus id="pl-psn">${S.psn.busy ? "Signing in…" : "Sign in with PSN"}</span></div>`}
            <div class="actions"><span class="btn primary" data-focus id="pl-next" ${P.pin ? "" : "disabled"}>Pair</span><span class="btn" data-focus id="pl-back">Back</span></div>
          </div>
        </div>`;
    } else if (P.step === "pair" && P.failed) {
      html = `<h2>Couldn't pair with ${esc(P.name || P.host)}</h2>
        ${MOTION.LINK("apart")}<p class="lead" style="color:var(--text)">${esc(P.msg)}</p>
        <div class="actions"><span class="btn primary" data-focus id="pf-again">Try again</span>${P.canWindow ? `<span class="btn" data-focus id="pf-window">Use chiaki-ng's pairing window</span>` : ""}<span class="btn" data-focus id="pp-cancel">Cancel</span></div>`;
    } else if (P.step === "pair") {
      html = `<h2>Pairing with ${esc(P.name || P.host)}</h2>
        ${MOTION.LINK(P.handoff ? "near" : "far")}
        ${P.handoff ? `<p class="lead" style="margin-top:22px">The pairing window has opened. Choose <b>PS5</b>, check the address <b>${esc(P.host)}</b>, then paste the code with <b>Ctrl+V</b> (already copied) and confirm.${P.needsPsn ? " " : ""}</p>
          ${S.psn.signed_in ? `<p class="lead">Your PSN account is already filled in there, because you're signed in. Just the code is needed.</p>` : `<p class="lead">It also asks for your PSN account: sign in with its button, or sign in to PSN in PSRelay first (Your PS5s, PlayStation account) and it's filled in for you.</p>`}
          <p class="lead">PSRelay finishes by itself once the PS5 is paired. Keep this screen open.</p>` : `<p class="lead" style="margin-top:22px">Talking to your PS5…</p>`}
        <div class="actions">${P.handoff ? `<span class="btn" data-focus id="pp-code">Copy code</span>${S.psn.signed_in ? `<span class="btn" data-focus id="pp-acct">Copy account ID</span>` : ""}` : ""}<span class="btn" data-focus id="pp-cancel">Cancel</span></div>`;
    } else if (P.step === "done") {
      html = `<h2 class="paired">${TICK}Paired with ${esc(P.name)}</h2><div class="p-joined">${wayPic(false, S.cfg.consoles[S.focusIndex], true)}${MOTION.LINK("joined")}</div>
        <p class="lead" id="pd-fit" role="status">${esc(P.fit || "")}</p>
        <p class="lead">You're all set. ${esc(P.name)} is on your home screen.${P.viaPsn ? " It connects through PSN, from home or anywhere else. Make sure it's on, or in rest mode with <b>Stay Connected to the Internet</b> and <b>Enable Turning On PS5 from Network</b> turned on (Settings → System → Power Saving → Features Available in Rest Mode)." : ""}</p>
        <div class="actions"><span class="btn primary" data-focus id="pd-connect">Connect now</span><span class="btn" data-focus id="pd-home">Done</span><span class="btn" data-focus id="pd-away">Ready for away from home?</span></div>`;
    }
    el.innerHTML = html;
    wirePair();
    if (P.step === "pair" && P.failed) MOTION.apart($(".link", el));
    if (P.step === "engine") PICTURES.show($(".picture", el), "chiaki_path");
    const first = el.querySelector("[data-focus]:not([disabled])");
    if (first) NAV.setFocus(P.step === "link" && !P.pin ? $("#pl-code") : first, { instant: true });
  }

  function wirePair() {
    const on = (id, f) => { const n = $(id); if (n) n.addEventListener("confirm", f); };
    on("#pp-close", closePair);
    on("#pp-recheck", async () => { const r = await api.refresh_registered(); S.chiakiFound = r.chiaki_found; S.registered = r.registered; if (S.chiakiFound) { go("find"); scan(); } else toast("Still not found.", "warn"); });
    P.found.forEach((f, i) => on(`#pf-${i}`, () => {
      const known = S.cfg.consoles.findIndex((c) => c.host === f.host);
      const pairThis = () => { P.host = f.host; P.name = f.name; P.pin = ""; go("link"); };
      if (known < 0) return pairThis();
      // Already paired: playing it is the likely wish; pairing again stays possible (e.g. after a PS5 reset).
      const m = $("#modal-options");
      m.innerHTML = `<h2>${esc(S.cfg.consoles[known].name)} is already paired</h2><p>It's on your home screen, ready to play. Pair it again only if connecting stopped working, for example after resetting your PS5.</p>
        <div class="actions"><span class="btn primary" data-focus id="ap-connect">Connect</span><span class="btn" data-focus id="ap-again">Pair again</span></div>`;
      $("#ap-connect", m).addEventListener("confirm", () => { closeModal(m); closePair(); connect(known); });
      $("#ap-again", m).addEventListener("confirm", () => { closeModal(m); pairThis(); });
      openModal(m, { prompts: [["cross", "Select"], ["circle", "Back"]], onBack: () => closeModal(m) });
    }));
    on("#pn-sign", async () => { if (S.psn.busy) return; const r = await signInPsn(); if (!r.ok) return toast(r.error, "warn"); S.psn = { ...S.psn, busy: true }; renderPair(); });
    on("#pn-skip", () => { P.codePath = true; go("find"); scan(); });
    on("#pf-scan", () => { if (!P.scanning) scan(); });
    (P.account || []).forEach((c, i) => on(`#pa-${i}`, () => c.remote_play
      ? addThroughPsn(c)
      : toast(`Turn on Remote Play on ${c.name}: Settings → System → Remote Play.`, "info", 7000)));
    on("#pf-ip", async () => {
      const v = await OSK.open({ label: "Your PS5's address", layout: "ip", value: P.host, placeholder: "192.168.1.20", max: 39 });
      if (v === null) return;
      const r = await api.validate_host(v);
      if (r.error) { P.msg = r.error; renderPair(); return MOTION.wrong($("#pf-ip")); }
      P.host = r.value; P.name = P.name || "PS5"; go("link");
    });
    on("#pl-code", async () => {
      const v = await OSK.open({ label: "The code your PS5 shows", layout: "pin", value: P.pin, placeholder: "12345678", max: 8, boxes: 8 });
      if (v === null) return;
      const r = await api.validate_pin(v);
      P.pin = r.value || ""; P.msg = r.error || ""; renderPair(); if (r.error) MOTION.wrong($("#pl-code"));
      if (P.pin) $$("#pl-code .cell").forEach((c) => MOTION.digits(c));
      if (P.pin) NAV.setFocus($("#pl-next"));
    });
    on("#pl-back", () => go("find"));
    on("#pl-next", () => startPairing(false));
    on("#pp-cancel", () => { clearInterval(P.watch); P.failed = false; go("link"); });
    on("#pf-again", () => { P.failed = false; go("link"); });
    on("#pf-window", () => startPairing(true));
    on("#pl-psn", async () => { const r = await signInPsn(); if (!r.ok) return toast(r.error, "warn"); S.psn = { ...S.psn, busy: true }; renderPair(); if (!r.phone) toast("Sign in on Sony's page. PSRelay carries on by itself.", "info", 6000); });
    const copy = async (t, what) => { try { await navigator.clipboard.writeText(t); toast(`${what} copied`); } catch { toast("Couldn't copy", "warn"); } };
    on("#pp-code", () => copy(P.pin, "Code"));
    on("#pp-acct", () => copy(S.psn.account_id, "Account ID"));
    on("#pd-home", closePair);
    on("#pd-away", () => GUIDE.openAway());
    on("#pd-connect", () => { const i = S.cfg.consoles.findIndex((c) => (P.viaPsn ? c.nickname === P.name : c.host === P.host)); closePair(); if (i >= 0) connect(i); });
  }

  // A console on the PSN account, wherever it is: no code and no shared
  // network needed. It pairs over PSN each time it connects.
  async function addThroughPsn(c) {
    P.name = c.name; P.host = ""; P.handoff = false; P.failed = false; P.msg = ""; P.viaPsn = true; go("pair");
    const r = await api.add_psn_console(c.name, c.duid);
    if (!r.ok) { P.msg = r.error; P.failed = true; P.canWindow = false; return renderPair(); }
    S.cfg = r.config;
    S.focusIndex = Math.max(0, S.cfg.consoles.findIndex((x) => x.duid === c.duid));
    P.viaPsn = true; S.newPs5 = S.cfg.consoles[S.focusIndex].name; go("done");
  }

  async function startPairing(useWindow = false) {
    if (!P.pin) return;
    P.handoff = false; P.failed = false; go("pair");
    const before = new Set(S.registered);
    const r = await api.pair_console(P.host, P.pin, useWindow);
    if (r.ok) return finishPairing(r.nickname);
    if (r.error && !r.handoff) { P.msg = r.error; P.failed = true; P.canWindow = !!r.can_use_window; return renderPair(); }
    // The engine has no silent pairing: open its pairing window with the code ready.
    try { await navigator.clipboard.writeText(P.pin); } catch {}
    P.handoff = true; P.needsPsn = !!r.needs_psn; renderPair();
    clearInterval(P.watch);
    let tries = 0;
    P.watch = setInterval(async () => {
      if (P.step !== "pair" || ++tries > 150) return clearInterval(P.watch);
      const rr = await api.refresh_registered();
      const added = rr.registered.filter((n) => !before.has(n));
      if (added.length) { clearInterval(P.watch); S.registered = rr.registered; finishPairing(added[added.length - 1]); }
    }, 2000);
  }

  async function finishPairing(nickname) {
    const name = P.name && P.name !== "PS5" ? P.name : nickname;
    // Added through PSN before: the network pairing replaces that entry.
    const viaPsn = S.cfg.consoles.findIndex((c) => !c.host && (c.nickname === nickname || c.name === name));
    if (viaPsn >= 0) S.cfg = await api.remove_console(viaPsn);
    const existing = S.cfg.consoles.findIndex((c) => c.host === P.host);
    if (existing < 0) {
      const res = await api.add_console(name, P.host, nickname);
      if (!res.ok) { P.msg = res.error; return renderPair(); }
      S.cfg = res.config;
    }
    S.focusIndex = Math.max(0, S.cfg.consoles.findIndex((c) => c.host === P.host));
    P.name = name; S.newPs5 = (S.cfg.consoles[S.focusIndex] || {}).name; go("done");
  }

  // ------------------------------------------------------------ updates
  function updateLabel() {
    const u = S.update;
    switch (u.status) {
      case "checking": return "Checking…";
      case "available": return `v${u.release.version} available`;
      case "current": return "Up to date";
      case "downloading": return `Downloading ${Math.round((u.progress || 0) * 100)}%`;
      case "installing": return "Installing…";
      case "restarting": return "Restarting…";
      case "error": return "Couldn't check";
      default: return "Check now";
    }
  }

  function openUpdate() {
    const m = $("#modal-update");
    const isOpen = m.classList.contains("show");
    const u = S.update;
    const busy = ["checking", "downloading", "installing", "restarting"].includes(u.status);
    let body = "", actions = "";
    if (u.status === "available") {
      body = `<p>PSRelay <b>v${esc(u.release.version)}</b> is ready to install. You have v${esc(u.current)}.</p>
        <div class="up-brings">${S_FILL(1)}${GUIDE.bringsHtml(u.release.notes, u.release.version)}</div>
        ${u.from_source ? `<p class="ferror">You're running from source, so update with <b>git pull</b> instead.</p>` : `<p style="font-size:var(--fs-2);color:var(--text-3)">${S.platform === "androidtv" ? "Android asks you to confirm the install. Your PS5s and settings are kept." : "PSRelay will close, install the update and reopen. Your PS5s and settings are kept."}</p>`}`;
      actions = u.from_source ? `<span class="btn primary" data-focus id="up-close">OK</span>` : `<span class="btn primary" data-focus id="up-install">Install and restart</span><span class="btn" data-focus id="up-close">Later</span>`;
    } else if (u.status === "downloading" || u.status === "installing" || u.status === "restarting") {
      // Drawn again with every bit that arrives, so the arrow picks up where it was.
      body = `${S_FILL(u.status === "downloading" ? u.progress || 0 : 1, u.status === "restarting")}<p>${u.status === "downloading" ? `Downloading v${esc(u.release.version)}…` : u.status === "installing" ? "Checking and unpacking the update…" : "Restarting PSRelay…"}</p>
        <div class="progress"><i style="transform:scaleX(${u.progress || 0})"></i></div>`;
    } else if (u.status === "error") {
      body = `<p class="ferror" style="font-size:var(--fs-3)">${esc(u.error)}</p>`;
      actions = `<span class="btn primary" data-focus id="up-check">Try again</span><span class="btn" data-focus id="up-close">Close</span>`;
    } else if (u.status === "checking") {
      body = `<svg class="seeking" viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="20"/><circle class="run" cx="24" cy="24" r="20" pathLength="100"/><path d="M24 14v18M17 26l7 7 7-7"/></svg><p>Checking GitHub for a newer version…</p>`;
    } else {
      body = `${u.status === "current" ? TICK : ""}<p>${u.status === "current" ? `You're on the latest version, v${esc(u.current)}.` : `You have v${esc(u.current || "")}.`}</p>`;
      actions = `<span class="btn primary" data-focus id="up-check">Check now</span><span class="btn" data-focus id="up-close">Close</span>`;
    }
    const news = m.dataset.status !== u.status; m.dataset.status = u.status;
    m.innerHTML = `<h2>Software update</h2>${body}<div class="actions">${actions}</div>`;
    if (news) { MOTION.tick($(".tick", m)); if (u.status === "available") MOTION.lines($$(".brings :is(h3, li)", m)); }
    const on = (id, f) => { const el = $(id, m); if (el) el.addEventListener("confirm", f); };
    on("#up-close", () => closeModal(m));
    on("#up-check", () => { api.check_update(); });
    on("#up-install", async () => { const r = await api.install_update(); if (!r.ok) toast(r.error, "warn"); });
    if (!isOpen) openModal(m, { prompts: [["cross", "Select"], ["circle", "Close"]], onBack: () => { if (!busy) closeModal(m); } });
    else {
      const first = m.querySelector("[data-focus]");
      if (first && NAV.top().root === m) NAV.setFocus(first, { instant: true, silent: true });
    }
  }

  function openToken() {
    const m = $("#modal-options");
    const has = S.update.has_token;
    m.innerHTML = `<h2>Update access</h2>
      <p>PSRelay's GitHub repository is private, so the updater needs a read-only token to see new releases. Making the repository public removes this step.</p>
      <p style="font-size:var(--fs-2);color:var(--text-2)">On github.com: <b>Settings → Developer settings → Fine-grained tokens → Generate new token</b>. Pick only the PsRelay repository and give it <b>Contents: Read-only</b>. Copy the token, then choose <b>Paste token</b> here. It's stored encrypted for your Windows account.</p>
      <div class="ferror" id="tok-msg"></div>
      <div class="actions"><span class="btn primary" data-focus id="tok-paste">Paste token</span>${has ? `<span class="btn danger" data-focus id="tok-clear">Remove token</span>` : `<span class="btn" data-focus id="tok-close">Close</span>`}</div>`;
    $("#tok-paste", m).addEventListener("confirm", async () => {
      const r = await api.set_token_from_clipboard();
      if (!r.ok) { $("#tok-msg", m).textContent = r.error; return; }
      S.update = { ...S.update, ...r }; closeModal(m); MOTION.unlock(); toast("Token saved. Checking for updates…"); api.check_update(); rerender("system");
    });
    const clear = $("#tok-clear", m);
    if (clear) clear.addEventListener("confirm", async () => {
      if (!(await askConfirm({ title: "Remove the update token?", body: "Update checks that need it stop working until you paste a token again.", yes: "Remove token" }))) return;
      S.update = { ...S.update, ...(await api.clear_token()) }; closeModal(m); toast("Token removed"); rerender("system"); });
    if (!has) $("#tok-close", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Close"]], onBack: () => closeModal(m) });
  }

  // ------------------------------------------- check hardware & Wi-Fi
  const FIELD_LABEL = { resolution: "Resolution", fps: "Frame rate", bitrate_mbps: "Bitrate", codec: "Video codec", mtu: "Packet size" };
  const fmtField = (k, v) => k === "resolution" ? `${v}p` : k === "fps" ? `${v} fps` : k === "bitrate_mbps" ? `${v} Mbps` : k === "codec" ? codecLabel(v) : k === "mtu" ? (v == null ? "Auto" : String(v)) : String(v);
  const REASON_KEY = { bitrate_mbps: "bitrate" };

  function openCheck() {
    const m = $("#modal-check");
    const name = esc((S.cfg.consoles[S.cfg.last_console] || {}).name || "your PS5");
    m.innerHTML = `<h2>Test this PC and connection?</h2>
      <p>PSRelay will read your graphics card and processor models, which network adapter you're on (Wi-Fi band, signal and speed), and send 10 pings to ${name}. It takes a few seconds and changes no settings. The results stay on this PC.</p>
      <div class="actions"><span class="btn primary" data-focus id="ck-start">Start test</span><span class="btn" data-focus id="ck-cancel">Cancel</span></div>`;
    $("#ck-start", m).addEventListener("confirm", () => runCheck(m));
    $("#ck-cancel", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Cancel"]], onBack: () => closeModal(m) });
  }
  // The ping on a dial, 0 to 100 ms: swinging while it measures, then at rest on the result.
  const GAUGE = (state, ms) => `<svg class="gauge ${state}" viewBox="0 0 120 68" aria-hidden="true"><path class="g-back" d="M12 60a48 48 0 0 1 96 0"/><path class="g-good" d="M12 60a48 48 0 0 1 48 -48"/><g class="needle" style="--at:${(-90 + Math.min(100, ms || 0) * 1.8).toFixed(0)}deg"><path d="M60 60V24"/></g><circle cx="60" cy="60" r="4"/></svg>`;
  async function runCheck(m) {
    if (NAV.top() && NAV.top().root === m) NAV.pop();
    m.innerHTML = `<h2>Recommended settings for this PC</h2>
      <p>Looking at your graphics card, your connection to ${esc((S.cfg.consoles[S.cfg.last_console] || {}).name || "your PS5")} and how steady it is. This takes a few seconds.</p>
      <ol class="steps"><li class="now"><span class="n">1</span>Graphics chip and processor</li><li class="now"><span class="n">2</span>Network adapter, band and signal</li><li class="now"><span class="n">3</span>10 pings to your PS5</li></ol>
      ${GAUGE("busy")}
      <p class="ck-time" style="color:var(--text-3);font-size:var(--fs-2)">Testing… <span id="ck-secs">0 s</span></p>`;
    // v1.88 (UX laws: Doherty threshold): what's being checked and a live
    // clock, in place of a bar that only pretended to know the progress.
    const t0 = Date.now(), tick = setInterval(() => { const e = $("#ck-secs", m); if (!e || !m.classList.contains("show")) return clearInterval(tick); e.textContent = `${Math.floor((Date.now() - t0) / 1000)} s`; }, 500);
    openModal(m, { prompts: [["circle", "Cancel"]], onBack: () => closeModal(m) });
    let r;
    try { r = await api.run_hw_check(); } catch (e) { r = null; }
    clearInterval(tick);
    if (!m.classList.contains("show")) return;  // cancelled while running
    if (!r) { m.innerHTML = `<h2>Recommended settings for this PC</h2><p class="ferror">The test couldn't run.</p><div class="actions"><span class="btn" data-focus id="ck-close">Close</span></div>`; $("#ck-close", m).addEventListener("confirm", () => closeModal(m)); NAV.setFocus($("#ck-close", m)); return; }
    const rep = r.report, L = rep.link, lat = rep.latency;
    const gpu = rep.gpus.length ? rep.gpus.map((g) => `${esc(g.name)}${g.hevc === true ? ", HEVC" : g.hevc === false ? ", no HEVC" : ""}`).join("<br>") : "Couldn't read";
    const link = L.kind === "wifi" ? `Wi-Fi${L.band ? " " + esc(L.band) : ""}${L.signal_pct != null ? `, ${L.signal_pct}% signal` : ""}${L.rx_mbps ? `, ${L.rx_mbps} Mbps` : ""}`
      : L.kind === "ethernet" ? `Ethernet${L.speed_mbps ? `, ${L.speed_mbps >= 1000 ? L.speed_mbps / 1000 + " Gbps" : L.speed_mbps + " Mbps"}` : ""}`
      : L.kind === "vpn" ? `VPN (${esc(L.name)})` : "Unknown";
    const ms = lat.ping_ms, ok = rep.gpus.some((g) => g.hevc === true), no = rep.gpus.length && rep.gpus.every((g) => g.hevc === false), sig = L.signal_pct;
    // Three dials: how good each part is, in a word or a number, and lit as far.
    const dials = [
      ["Graphics", ok ? [1, "good", "Great"] : no ? [0.5, "warn", "OK"] : [0, "", "?"], gpu],
      [L.kind === "ethernet" ? "Cable" : L.kind === "vpn" ? "VPN" : "Wi-Fi", L.kind === "ethernet" ? [1, "good", "Great"] : L.kind === "vpn" ? [0.3, "warn", "Slower"] : sig == null ? [0, "", "?"] : sig >= 75 ? [sig / 100, "good", "Great"] : sig >= 50 ? [sig / 100, "warn", "OK"] : [sig / 100, "bad", "Weak"], link],
      ["Delay", ms == null ? [0, "", lat.loss_pct === 100 ? "None" : "?"] : [1 - ms / 150, ms < 40 ? "good" : ms < 90 ? "warn" : "bad", `${Math.round(ms)} ms`], ms != null ? `±${lat.jitter_ms} ms, ${lat.loss_pct}% lost` : lat.loss_pct === 100 ? "No reply from the PS5" : "Not measured (no PS5 added)"],
    ];
    const diff = Object.keys(FIELD_LABEL).filter((k) => r.current[k] !== r.recommended[k]), changes = diff.length;
    m.innerHTML = `<h2>${changes ? "Recommended settings" : "Your settings fit this PC"}</h2>
      <div class="ck-dials">${dials.map(([n, [v, c, w], sub]) => `<div>${dial(v, c, `<b>${w}</b>`)}<b>${n}</b><small>${sub}</small></div>`).join("")}</div>
      ${r.warnings.map((w) => `<p class="ck-warn">${esc(w)}</p>`).join("")}
      <div class="ck-diff">${diff.map((k) => `<div><span>${FIELD_LABEL[k]}<small>${esc(r.reasons[REASON_KEY[k] || k] || "")}</small></span><span>${fmtField(k, r.current[k])} to <b>${fmtField(k, r.recommended[k])}</b></span></div>`).join("")}</div>
      <div class="actions">${changes ? `<span class="btn primary" data-focus id="ck-apply">Apply recommended</span><span class="btn" data-focus id="ck-keep">Keep current</span>` : `<span class="btn primary" data-focus id="ck-keep">Done</span>`}</div>`;
    const apply = $("#ck-apply", m);
    if (apply) apply.addEventListener("confirm", async () => {
      const res = await api.apply_settings(r.recommended);
      if (!res.ok) return toast(res.error, "warn");
      S.cfg = res.config; closeModal(m); rerender("picture"); MOTION.flip($$("#pic-list .row .value"));
      toast("Recommended settings applied. They take effect on your next stream.");
    });
    $("#ck-keep", m).addEventListener("confirm", () => { closeModal(m); if (apply) toast("Kept your current settings."); });
    MOTION.settle($$(".dial .v", m));
    NAV.setFocus(apply || $("#ck-keep", m), { instant: true });
    NAV.top().prompts = [["cross", "Select"], ["circle", "Keep current"]];
    NAV.renderPrompts();
  }

  // A light on the Settings gear while a new version waits.
  function paintGear() {
    const on = S.update.status === "available";
    $("#gear-icon").classList.toggle("lit", on); $("#gear-icon").title = on ? "Settings, update ready" : "Settings";
    catEl("system").classList.toggle("lit", on); // where the update waits
    $("#gear-icon").setAttribute("aria-label", $("#gear-icon").title);
  }

  // ------------------------------------------------- connect + progress
  // Connecting, reconnecting and a failed start are one screen (v2.26): the
  // PS5, what's happening, three steps and the buttons, always in the same
  // places.
  const conn = { el: $("#modal-connect"), index: 0, via: "", step: 0, detail: "" };
  const PHASES = ["Wake", "Connect", "Play"];
  function paintLaunch() {
    const c = S.cfg.consoles[conn.index], old = $("#conn-pic .way.cut");
    if (old) old.remove();
    $("#conn-pic").insertAdjacentHTML("beforeend", wayPic(true, c));
    document.querySelectorAll("#conn-pic .rise img").forEach((im, i) => setPic(im, picOf(c, !i)));
    $("#conn-head").innerHTML = pageHead((S.cfg.consoles[conn.index] || { name: "your PS5" }).name);
  }
  // The three steps: done, the current one (with a word about it) and the rest.
  function paintPhases(at, state, note) {
    const c = S.cfg.consoles[conn.index], f = c && S.found[c.host], asleep = state === "now" && conn.step < 4 && f && !f.awake; // its light breathes while it wakes
    $("#conn-steps").innerHTML = PHASES.map((t, i) => `<li class="${i < at ? "done" : i === at ? `${state}${asleep ? " waking" : ""}` : ""}"><i></i><span>${t}${i === at && note ? `, <small>${esc(note)}</small>` : ""}</span></li>`).join("");
  }
  // This PC (or TV), the way to the PS5, and the PS5: the way is dotted
  // before there is one, and broken when a connection drops or fails.
  function wayPic(cut, c, lit) {
    const tv = S.platform === "androidtv", ps5 = picOf(c, !cut && !lit);
    const screen = tv ? "M18 128Q18 118 28 118H276Q286 118 286 128V278Q286 288 276 288H28Q18 288 18 278Z" : "M66 152H270V278H66Z";
    const body = tv ? "M10 124Q10 110 24 110H280Q294 110 294 124V282Q294 296 280 296H24Q10 296 10 282ZM76 296L66 312M228 296L238 312"
      : "M52 292V152Q52 138 66 138H270Q284 138 284 152V292M24 292H312L318 304Q318 312 308 312H28Q18 312 18 304Z";
    const line = ["M326 232H360", "M426 232H460"];
    return `<svg class="way ${cut ? "cut" : ""}" viewBox="0 0 800 440" aria-hidden="true"><path class="w-body" d="${body}"/><path class="w-screen" d="${screen}"/>${
      cut ? `${line.map((d) => `<path class="w-line" d="${d}"/>`).join("")}<path class="w-dots" d="M372 232H416"/><path class="w-x" d="M379 218L407 246M407 218L379 246"/>` : lit ? `<path class="w-line" d="M326 232H460"/>` : `<path class="w-dots" d="M330 232H466"/>`}<image href="${ps5}" x="486" y="8" width="312" height="417"/></svg>`;
  }
  function connActions(list) {
    $("#conn-actions").innerHTML = list.map(([id, label]) => `<span class="btn${id === "conn-retry" ? " main" : id === "conn-cancel" ? " quiet" : ""}" data-focus id="${id}">${label}</span>`).join("");
    list.forEach(([id, , go]) => $(`#${id}`).addEventListener("confirm", go));
  }
  // via: "psn" goes through PSN this once, whatever the PS5 is set to.
  function connect(index, via) {
    if (S.connecting) return;
    const again = conn.el.classList.contains("fail");
    S.connecting = true;
    S.playedThis = false; S.route = "";
    const c = S.cfg.consoles[index], t0 = Date.now(), way = via === "psn" || consoleStatus(c)[0] === "away" ? "away" : "home";
    Object.assign(conn, { index, via: via || "", step: 0, detail: "", t0 });
    conn.el.classList.remove("rc", "fail", "trying");
    paintLaunch(); paintStep();
    const button = MOTION.box(NAV.top() === base ? $("#btn-connect") : null);
    // v1.92 (field guide: perceived waiting time): an explained wait feels
    // shorter, so the time says how long this console usually takes.
    const tick = () => {
      if (!S.connecting && !conn.el.classList.contains("show")) return clearInterval(conn.timer);
      if (document.body.classList.contains("reconnecting")) return;
      const usual = usualTime(c, S.route || way), s = Math.floor((Date.now() - t0) / 1000), more = conn.detail ? `. ${conn.detail}` : "";
      $("#conn-ring").hidden = !usual; $("#conn-ring").classList.toggle("late", !!usual && s > usual);
      const n = Math.floor(s / 8) % TIPS().length; if (s && s % 8 === 0) { $("#conn-tip").innerHTML = TIPS()[n]; MOTION.words([$("#conn-tip")]); }
      if (usual) { $("#conn-ring b").textContent = s; $("#conn-ring .done").style.strokeDashoffset = 100 - Math.min(100, (s + 1) / usual * 100); }
      $("#conn-text").textContent = usual ? `second${s === 1 ? "" : "s"} so far, ${s > usual ? `longer than the usual ${usual} s` : `usually about ${usual} s`}${more}` : `${s} s so far${more}`;
    };
    clearInterval(conn.timer); tick(); conn.timer = setInterval(tick, 1000);
    connActions([["conn-cancel", "Cancel", cancelConnect]]);
    $("#conn-tip").innerHTML = waitTip();
    openModal(conn.el, { prompts: [["circle", "Cancel"]], onBack: cancelConnect });
    MOTION.stretch(button, $("#conn-steps")); if (again) MOTION.unwind($("#conn-ring .done"));
    document.body.classList.add("launching"); AMBIENT.surge();
    // v2.9: every attempt has a number; the shell stamps it on the events of
    // that stream, so a late event from an earlier attempt can't repaint this one.
    const attempt = S.attempt = (S.attempt || 0) + 1;
    api.connect(index, attempt, conn.via).then((r) => { if (!r.ok && attempt === S.attempt) failConnect(r.error); })
      .catch(() => { if (attempt === S.attempt) failConnect("Something went wrong while connecting. Try again."); });
  }
  // The engine's six steps are three for the player: up to waking the PS5 (or
  // signing in to PSN), connecting, and the picture.
  const phaseOf = (step) => (step < 4 ? 0 : step - 3);
  // A short name never breaks over two lines.
  const whole = (n) => (String(n).length <= 24 ? String(n).replace(/ /g, "\u00a0") : String(n));
  function paintStep() {
    const name = (S.cfg.consoles[conn.index] || {}).name;
    paintPhases(phaseOf(conn.step), "now");
    if (conn.step === 3 && $("#conn-pic").dataset.step !== "3") MOTION.signal($("#conn-steps .now i"), $("#conn-pic .rise"));
    $("#conn-pic").dataset.step = conn.step;
    $("#conn-title").textContent = conn.step === 5 ? "Streaming" : S.route === "away" ? "Connecting through PSN"
      : conn.step === 3 ? `Waking ${whole(name)}` : `Connecting to ${whole(name)}`;
  }
  // An event from an attempt that is over (a late one after Cancel, a failure
  // or Try Again). Events without a number (Android TV's bridge) fall back to
  // "is a connect still running".
  function stale(e) { return e.attempt != null ? e.attempt !== S.attempt : !S.connecting && e.state !== "stopped"; }
  function cancelConnect() { MOTION.sink($("#conn-pic .rise")); api.disconnect("cancelled while connecting"); S.connecting = false; clearInterval(conn.timer); closeModal(conn.el); }
  function failConnect(text, ending) {
    GUIDE.log(text, "", "warn");
    S.connecting = false;
    clearInterval(conn.timer);
    const e = ending || {}, close = () => closeModal(conn.el), lan = S.pairOnLan; S.pairOnLan = null;
    MOTION.sink($("#conn-pic .rise"));
    conn.el.classList.remove("rc", "trying"); conn.el.classList.add("fail");
    MOTION.snap($("#conn-pic .way"));
    $("#conn-title").textContent = e.title || "Couldn't connect";
    const old = $("#conn-pic .why"); if (old) old.remove();
    const said = `${e.title || ""} ${e.detail || text || ""}`;
    $("#conn-pic").insertAdjacentHTML("beforeend", FAILS.fail(FAILS.kindOf(said), S.platform === "androidtv", /through PSN|PSN found/.test(said) ? "away" : S.route, picOf(S.cfg.consoles[conn.index], true)));
    $("#conn-text").textContent = [e.detail || text, e.tip].filter(Boolean).join(" ");
    paintPhases(phaseOf(conn.step), "fail", `stopped after ${Math.round((Date.now() - conn.t0) / 1000)} s`);
    MOTION.fell($("#conn-steps"), phaseOf(conn.step)); MOTION.words([$("#conn-pic")], 300);
    $("#conn-tip").innerHTML = ""; // the Control Center hint means nothing on a failure
    connActions([
      // Found at home: link it on the network once (code from the PS5).
      lan ? ["conn-retry", "Link now", () => { close(); openAdd("link", lan.host, lan); }]
        : ["conn-retry", "Try again", () => { close(); connect(conn.index, conn.via); }],
      ...(!lan && S.psn.signed_in && S.route !== "away" ? [["conn-psn", "Connect through PSN", () => { close(); connect(conn.index, "psn"); }]] : []),
      ...(!lan && conn.step < 5 ? [["conn-rest", "Rest mode help", restHelp]] : []),
    ]);
    const layer = NAV.top(), canReport = S.platform !== "androidtv";
    if (layer.root === conn.el) {
      Object.assign(layer, { prompts: [["cross", "Select"], ...(canReport ? [["square", "Save report"]] : []), ["circle", "Home"]], onBack: close,
        onAction: (a) => { if (a === "square" && canReport) { saveReport(); return true; } return false; } });
      NAV.setFocus($("#conn-retry"));
    }
    NAV.renderPrompts();
  }
  // What to know while you wait, one at a time.
  const TIPS = () => [ccTip(), "A cable is steadier than Wi-Fi, on the PS5 and here.", `Settings, Picture has a test that suggests settings for ${here()}.`].slice(0, S.platform === "androidtv" ? 2 : 3);
  function restHelp() {
    const m = $("#modal-options"), ps5 = S.cfg.consoles[conn.index];
    m.innerHTML = `<h2>Let PSRelay wake your PS5</h2><div class="rest-help">${FAILS.power(picOf(ps5, true))}<div><p><b>Now:</b> if the PS5's light is off, it is fully off. Press its power button once. ${ps5 && ps5.model ? "" : " It's the lower of the two buttons at the front."}</p>
      <p><b>For next time:</b> on the PS5, open Settings, System, Power Saving, then Features Available in Rest Mode. Turn on <b>Stay Connected to the Internet</b> and <b>Enable Turning On PS5 from Network</b>.</p></div></div><div class="actions"><span class="btn" data-focus id="rh-ok">OK</span></div>`;
    $("#rh-ok", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Back"]], onBack: () => closeModal(m) });
  }

  // ------------------------------------------- reconnecting during a stream
  // What happened, a countdown, and a choice to retry now or end the stream.
  // Shown over the stream's place while the engine restarts.
  function showReconnecting(e) {
    const first = !document.body.classList.contains("reconnecting");
    document.body.classList.add("reconnecting");
    if (first) conn.dropReason = "";
    if (e.reason) conn.dropReason = e.reason;
    const early = e.played === false; // no picture yet: still the first connection, not a reconnect
    const wait = e.state === "recovering" && e.retry_in ? Math.ceil(e.retry_in) : 0, most = S.cfg.watchdog.max_recoveries;
    $("#conn-title").textContent = early ? "Trying again" : S.route === "away" ? "Reconnecting through PSN" : "Reconnecting";
    const n = e.recoveries || 0, left = !early && n && most > 1 && most >= n ? most - n + 1 : 0;
    // A dial counts down to the next try, over the break in the line.
    if (!wait || wait > (conn.wait || 0)) conn.wait = wait;
    const d = $("#conn-dial");
    d.innerHTML = wait ? `${dial(wait / conn.wait, "wait", `<b>${wait} s</b>`)}<span>Next try</span>${left ? `<span>${left} ${left === 1 ? "try" : "tries"} left</span>` : ""}` : "";
    const why = (conn.dropReason || (early ? "The PS5 didn't start sending video" : "The connection dropped for a moment")).replace(/\.$/, "");
    if (early) $("#conn-text").innerHTML = `<span>${esc(why)}</span>.`;
    else $("#conn-text").textContent = `${why}. Your game is still running on the PS5.`;
    const way = () => $("#conn-pic .way"), trying = !wait;
    if (!first && trying && !conn.el.classList.contains("trying")) MOTION.reach(way());
    conn.el.classList.toggle("trying", trying);
    paintPhases(1, "now", early ? `try ${n + 1}` : e.recoveries ? `try ${e.recoveries}${most >= e.recoveries ? ` of ${most}` : ""}` : "");
    // (Also when the first connection was still on screen: swap its Cancel
    // for the reconnect choices.)
    if (first || !conn.el.classList.contains("show")) {
      if (conn.el.classList.contains("show")) closeModal(conn.el);
      conn.el.classList.remove("fail"); conn.el.classList.add("rc");
      paintLaunch();
      if (S.playedThis) clearInterval(conn.timer);
      const end = ["rc-end", early ? "Cancel" : "End stream", () => { api.disconnect(`reconnecting screen: ${early ? "Cancel" : "End"}`); endReconnecting(); }];
      // A reconnect PSRelay or you started (v1.69) has no wait to skip.
      connActions(e.manual ? [end] : [["rc-now", "Try now", () => api.retry_now()], end]);
      $("#conn-tip").innerHTML = "";
      // Circle doesn't end the stream here: a Back press mid-reconnect is too
      // easy to make by accident. End stream is one press away.
      openModal(conn.el, { prompts: [["cross", "Select"]], onBack: () => toast(early ? "Still trying. Choose Cancel to stop." : "Still reconnecting. Choose End stream to stop.") });
      NAV.setFocus($("#rc-now") || $("#rc-end"), { instant: true });
      if (first) MOTION.snap(way());
    }
  }
  // The PS5 wants the PIN of the user it logs in as (v2.51): asked here, with the
  // controller, and kept only until this stream ends.
  let pinAsked = 0;
  async function askLoginPin(wrong) {
    const mine = ++pinAsked;
    OSK.close();
    for (;;) {
      const v = await OSK.open({ label: wrong ? "That wasn't the PIN. Try your PS5's login PIN again" : "Your PS5's login PIN", layout: "pin", max: 4, boxes: 4, mask: true, ask: true });
      if (mine !== pinAsked) return; // the connection ended, or it asked again
      if (v === null) { if (document.body.classList.contains("reconnecting")) { api.disconnect("login PIN: Cancel"); endReconnecting(); } else cancelConnect(); return; }
      if (v.length === 4) { api.login_pin(v); return; }
    }
  }
  function dropLoginPin() { if (pinAsked) { pinAsked++; OSK.close(); } }
  function endReconnecting() {
    if (!document.body.classList.contains("reconnecting")) return;
    document.body.classList.remove("reconnecting");
    if (conn.el.classList.contains("show")) closeModal(conn.el);
  }

  // ------------------------------------------------- end-of-stream summary
  const fmtDur = (s) => { s = Math.max(0, Math.round(s || 0)); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return h ? `${h} h ${m} min` : m ? `${m} min ${s % 60 ? (s % 60) + " s" : ""}`.trim() : `${s} s`; };
  function showDebrief(sm) {
    const m = $("#modal-debrief"), canReport = S.platform !== "androidtv";
    let all = false, fixed = "";
    // The question about sharing logs comes once, after the first stream.
    const close = () => { const page = MOTION.box($(".s-page", m)); closeModal(m); if (!logsAnswered() && api.set_logs_consent) askLogsConsent(); else MOTION.home(page, $("#last-stream")); };
    const draw = () => {
      const tips = (sm.tips || []).slice(0, all ? 3 : sm.fix ? 1 : 0);
      m.innerHTML = `<div class="sh-head">${pageHead(sm.console)}</div>
        <div class="s-page">${streamPage(sm, 150, all)}${tips.map((t) => `<p class="say tip">${esc(t)}</p>`).join("")}
        <div class="actions"><span class="btn main" data-focus id="db-done">Done</span><span class="btn" data-focus id="db-again">Play again</span>${
          fixed ? `<span class="btn done-note" role="status">${esc(fixed)}</span>` : sm.fix ? `<span class="btn" data-focus id="db-fix">${esc(sm.fix.label)}</span>` : ""}${all && canReport ? `<span class="btn" data-focus id="db-report">Save report</span>` : ""}</div></div>`;
      $("#db-done", m).addEventListener("confirm", close);
      $("#db-again", m).addEventListener("confirm", () => { closeModal(m); playAgain(sm); });
      if ($("#db-report", m)) $("#db-report", m).addEventListener("confirm", saveReport);
      // The tip's suggested change, in one press (applies to the next stream).
      const fix = $("#db-fix", m);
      if (fix) fix.addEventListener("confirm", async () => {
        const r = await api.apply_settings(sm.fix.stream);
        if (!r || !r.ok) return toast((r && r.error) || "Couldn't change the setting.", "warn");
        S.cfg = r.config;
        // v1.92 (field guide: change blindness): confirmed where the press was,
        // the button becoming the result, not a toast in a far corner.
        fixed = `\u2713 Done: ${sm.fix.label.replace(/^(Set|Use|Switch to) /, "")}, from your next stream`;
        draw(); NAV.setFocus($("#db-done", m), { instant: true });
      });
    };
    if (conn.el.classList.contains("show")) closeModal(conn.el);
    S.playedThis = false;
    draw();
    const G = graphKeys(m, () => "#db-done"); G.point(() => sm);
    // Focus on Done, not Play again: a stray Cross never starts a stream.
    openModal(m, { onFocus: (el) => G.focus(sm, el), prompts: (el) => el && el.id === "s-graph" ? G.prompts(sm) : [["cross", "Select"], ["square", all ? "Fewer numbers" : "Every number"], ["circle", "Home"]], onBack: close, initial: "#db-done",
      onAction: (a, el) => { if (G.on(sm, a, el)) return true; if (a !== "square") return false; all = !all; const id = el && el.id; draw(); if (all) MOTION.unpack(m); NAV.setFocus((id && $(`#${id}`, m)) || $("#db-done", m), { instant: true }); NAV.renderPrompts(); return true; } });
    MOTION.draw(m); MOTION.result(m); if (isBest(sm)) MOTION.sheen($(".s-chart", m));
  }
  // The longest stream so far without a rough patch or a drop, once there are a few to compare.
  function isBest(sm) {
    const clean = (x) => !!x.timeline && !x.reconnects && !roughPatches(x).length, others = played().filter((x) => x.started !== sm.started);
    return clean(sm) && others.length >= 3 && others.every((x) => !clean(x) || x.played_s < sm.played_s);
  }

  function openBackgrounds() {
    const m = $("#modal-options");
    const cur = THEME.backgroundOf(S.cfg);
    m.innerHTML = `<h2>Background</h2><p>${S.cfg.reduce_motion ? "Reduce motion is on, so they all stand still. Turn it off in Settings, PSRelay to see them move." : "Drawn in your colour, and stopped while you stream. Black never moves."}</p>
      <div class="bg-grid" data-scroll-col>${Object.entries(THEME.BACKGROUNDS).map(([k, b]) => `<div class="bg-tile ${k === cur ? "on" : ""}" data-focus data-bg="${k}"><canvas class="bg-prev bgart-${k}" width="400" height="225" aria-hidden="true"></canvas><div class="bg-name">${b.name}</div></div>`).join("")}</div>`;
    m.querySelectorAll(".bg-tile").forEach((t) => {
      AMBIENT.preview($("canvas", t), t.dataset.bg);
      t.addEventListener("confirm", () => { MOTION.opens($("canvas", t)); S.cfg.background = t.dataset.bg; THEME.apply(S.cfg); save({ background: t.dataset.bg }); closeModal(m); rerender("look"); });
    });
    openModal(m, { prompts: [["cross", "Choose"], ["circle", "Back"]], onBack: () => closeModal(m), initial: `[data-bg="${cur}"]`,
      onFocus: (el) => { if (!el.dataset.bg) return; AMBIENT.play($("canvas", el), el.dataset.bg); THEME.apply({ ...S.cfg, background: el.dataset.bg }); } });
    // Leaving without choosing puts the current one back.
    const layer = NAV.top(); const back = layer.onBack; layer.onPoint = layer.onFocus;
    layer.onBack = () => { THEME.apply(S.cfg); back(); };
  }

  async function saveReport() {
    if (!api.diagnostics_save) return;
    toast("Writing the diagnostics report…");
    const r = await api.diagnostics_save();
    if (!r.ok) return toast(r.error, "warn", 7000);
    const seen = MOTION.filed();
    try { await navigator.clipboard.writeText(r.text); } catch {}
    $("#toast").className = "toast";
    await new Promise((go) => setTimeout(go, seen)); // the page is in its folder first
    if (await askConfirm({ title: "Report saved", body: `${r.path.split(/[\\/]/).pop()} is on your Desktop, and its text is copied.`, yes: "Open its folder", no: "Done", safe: true })) api.show_report();
  }

  function setStreaming(on) {
    document.body.classList.toggle("streaming", on);
    on ? AMBIENT.stop() : AMBIENT.start();
  }

  // ------------------------------------------------- events from Python
  PSR.onEvent = (e) => {
    switch (e.type) {
      case "nav": NAV.action(e.action); break;
      case "chiaki":
        S.chiakiFound = e.found; S.chiakiBundled = !!e.bundled; S.registered = e.registered;
        if (!e.found) toast("The pairing helper (chiaki-ng) is missing, so new PS5s can't be paired at home. Re-extract PSRelay.", "warn");
        break;
      case "progress":
        if (stale(e) || !conn.el.classList.contains("show")) break;
        conn.step = e.step; conn.detail = e.detail || "";
        if (!document.body.classList.contains("reconnecting") || e.step === e.steps.length - 1) paintStep(); // another try keeps its own words
        if (e.step === e.steps.length - 1) { MOTION.enter($("#conn-pic .rise")); setTimeout(() => closeModal(conn.el), 500); }
        break;
      case "watchdog":
        if (stale(e)) break;
        if (e.state !== "starting") dropLoginPin();
        if (e.state === "recovering" || (e.state === "starting" && e.recoveries)) showReconnecting(e);
        else if (e.state === "streaming" && document.body.classList.contains("reconnecting")) { MOTION.joined($("#conn-pic .way")); endReconnecting(); }
        if (e.state === "failed") {
          if (!S.playedThis && !conn.el.classList.contains("show")) openModal(conn.el, { prompts: [], onBack: () => closeModal(conn.el) });
          // Played already: the stream summary explains what happened instead.
          if (!S.playedThis) failConnect(e.reason, e.ending);
          setStreaming(false);
        }
        if (e.state === "stopped" || e.state === "failed") document.body.classList.remove("reconnecting");
        if (e.state === "stopped") { S.connecting = false; setStreaming(false); if (conn.el.classList.contains("show")) closeModal(conn.el); }
        renderConsoles();
        // The TV has no summary page, so the question about logs comes here.
        if (e.state === "stopped" && S.platform === "androidtv" && S.playedThis && !logsAnswered()) askLogsConsent();
        break;
      case "login_pin": if (!stale(e)) askLoginPin(e.wrong); break;
      case "debrief": endReconnecting(); showDebrief(e.summary); S.lastSession = e.summary;
        if (e.summary && e.summary.played_s) S.recent = [e.summary, ...(S.recent || [])];
        if (e.connect_times) { S.connectTimes = e.connect_times; paintStatuses(); }
        lastStreamLine();
        break;
      case "stream_mode":
        if (e.on) S.playedThis = true;
        if (e.on && S.route === "away") GUIDE.saw("psn", S.cfg.consoles[conn.index]);
        // In PSRelay: the stream window sits over this page, which stays a plain black stage behind it.
        document.body.classList.toggle("in-app", !!(e.on && e.in_app));
        setStreaming(e.on); if (!e.on) S.connecting = false; break;
      case "closing": MOTION.close(); break;
      case "notice": GUIDE.log(e.text, "", e.level); toast(e.text, e.level, e.long ? 7000 : 0); break;
      case "route":
        S.route = e.mode;
        if (S.connecting && !document.body.classList.contains("reconnecting")) paintStep();
        break;
      case "controller": setController(e); break;
      case "wanted_ps5": playWanted(); break;
      case "config": // changed in the in-stream Control Center
        S.cfg = e.config;
        if (settingsOpen()) rerender(curCat);
        break;
      case "pair_on_lan":
        S.pairOnLan = e;
        break;
      case "pad": TRY.pad(e.state); break;
      case "mic_level": TRY.micLevel(e.v); break;
      case "remap_found":
        mapFound(e);
        break;
      case "psn":
        if (e.status === "signed_in") { S.psn = { signed_in: true, online_id: e.online_id, account_id: e.account_id }; if (!$("#pair").classList.contains("show")) toast(`Signed in as ${e.online_id}`); /* pairing: step 1 says it */ }
        else { S.psn = { ...S.psn, busy: false }; if (e.status === "error") toast(e.error, "warn", 7000); }
        paintStatuses();
        if (S.cfg && !S.cfg.consoles.length) renderConsoles(); // the welcome's sign-in row
        if ($("#pair").classList.contains("show")) { renderPair(); if (e.status === "signed_in" && P.withPsn) MOTION.write($("#pair-steps .pstep span")); }
        else if (e.status === "signed_in" && $("#ps5-psn")) MOTION.write($("#ps5-psn .value"));
        // Closed after the redraw, so focus comes back to the redrawn row (by id).
        if (e.status === "signed_in" && $("#modal-phone").classList.contains("show")) { clearInterval(PHONE.timer); PHONE.timer = null; closeModal($("#modal-phone")); }
        break;
      case "update": {
        const { type, ...u } = e;
        S.update = u; paintGear();
        // Not while the update dialog is open or Settings is on screen: the
        // note covered the dialog's Install button and sent you to the page
        // you were already on.
        if (u.status === "available" && !S.updateToasted && !$("#modal-update").classList.contains("show") && !settingsOpen()) {
          S.updateToasted = true;
          toast(`PSRelay v${u.release.version} is available. Open Settings, PSRelay, Software update.`);
        }
        if ($("#modal-update").classList.contains("show")) openUpdate();
        if (settingsOpen()) rerender("system");
        break;
      }
    }
  };

  // ------------------------------------------------- status bar polling
  async function pollTelemetry() {
    if (document.body.classList.contains("streaming")) return setTimeout(pollTelemetry, 3000);
    try {
      const t = await api.get_telemetry();
      const b = t.battery || {}, was = S.batt; S.batt = b.pct;
      // A level only comes with a controller on Bluetooth: on a cable, or without one, nothing shows.
      $("#battery").innerHTML = b.pct != null ? `${GLYPH.battery(b.pct)}<span>${b.pct}%</span>` : "";
      if (was > 20 && b.pct != null && b.pct <= 20) MOTION.low($("#battery"), was, b.pct); else if (b.pct != null) MOTION.level($("#battery"), was, b.pct);
    } catch {}
    setTimeout(pollTelemetry, 2000);
  }
  // Every 15 s on the home screen (never while streaming), and only with
  // permission: a broadcast plus a message to each console already added.
  async function refreshFound() {
    if (document.body.classList.contains("streaming") || !S.cfg || S.cfg.lan_search !== "yes" || !S.cfg.consoles.length) return;
    try {
      const list = await api.discover();
      const before = JSON.stringify(S.found);
      S.found = {}; list.forEach((d) => (S.found[d.host] = d));
      S.cfg.consoles.forEach((c) => { const f = S.found[c.host]; if (f && !f.awake) GUIDE.saw("rested", c); });
      if (JSON.stringify(S.found) !== before) paintStatuses();
    } catch {}
  }
  async function pollDiscovery() {
    await refreshFound();
    setTimeout(pollDiscovery, 15000);
  }

  // Android TV (v1.65): the same page, with the words that are true there.
  function tvWording() {
    // v2.24: the TV's only Controller and sound row is Button mapping (there's no sound row), so the category is just "Controller".
    const ctl = $('[data-cat="controls"]'); if (ctl) ctl.lastChild.textContent = "Controller";
    const ctp = $('[data-panel="controls"] h2'); if (ctp) ctp.textContent = "Controller";
    const help = (key, text) => { const r = PIC_ROWS.find((x) => x.key === key && !x.pc); if (r) r.help = text; };
    help("resolution", "What the PS5 sends. 1080p is the most this TV app asks for.");
    help("fit", "Fit keeps the true shape. Stretch fills the whole screen.");
  }

  // ------------------------------------------------------------ boot
  NAV.push(base);
  // A PS5's card on the TV's own home screen: straight to connecting.
  async function playWanted() {
    if (!S.cfg || S.connecting || !api.wanted_ps5) return;
    const i = await api.wanted_ps5();
    if (i < 0 || !S.cfg.consoles[i]) return;
    while (NAV.top() !== base && NAV.top().onBack) { const was = NAV.top(); was.onBack(); if (NAV.top() === was) return; }
    S.focusIndex = i; renderConsoles(); connect(i);
  }
  API.then(async (a) => {
    api = a;
    const st = await api.get_state();
    if (st.remembered) recall(st.remembered);
    S.lastSession = st.last_session || null;
    S.recent = st.recent_sessions || []; S.defaults = st.defaults;
    S.connectTimes = st.connect_times || {};
    S.platform = st.platform || "windows"; document.body.classList.toggle("androidtv", S.platform === "androidtv");
    if (S.platform === "androidtv") tvWording();
    LANG.clock(st.clock24); S.cfg = st.config; fullIcon(); paintNight(); paintLink();
    // The very first start takes the system's own choice; from then on the switch in Settings decides.
    // It is also the default, so it counts as changed only when you change it.
    if (S.defaults) S.defaults.reduce_motion = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (S.cfg.reduce_motion == null) { S.cfg.reduce_motion = !!(S.defaults && S.defaults.reduce_motion); save({ reduce_motion: S.cfg.reduce_motion }); }
    THEME.apply(S.cfg); paintClock(); if (S.cfg.reduce_motion) $("#splash").remove(); S.registered = st.registered; S.chiakiFound = st.chiaki_found; S.chiakiBundled = !!st.chiaki_bundled;
    S.version = st.version; $("#app-version").textContent = `v${st.version}`; $("#app-version").classList.toggle("fresh", !!st.updated); $("#app-version").addEventListener("animationend", (e) => e.target.classList.remove("fresh"), { once: true });
    if (st.notice) setTimeout(() => toast(st.notice, "warn", 9000, false), 1200);
    if (api.get_update_state) { try { S.update = await api.get_update_state(); } catch {} paintGear(); }
    S.focusIndex = Math.min(S.cfg.last_console || 0, Math.max(0, S.cfg.consoles.length - 1));
    renderConsoles();
    if (S.cfg.consoles.length && S.cfg.on_start !== "connect") {
      // The PS5 draws itself as the opening S fades, not hidden behind it.
      const lit = $("#splash"), t = lit && lit.getAnimations()[0], go = () => { MOTION.strand($("#splash img"), $("#hero-way svg")); MOTION.open($(".hero-pic"), [$(".topbar"), $("#hero h1"), $("#hero-meta"), $("#hero .play-line"), $("#hero-way"), $("#hero-next"), $("#hero-last"), $("#prompts")].filter(Boolean)); };
      if (t && t.currentTime < t.effect.getTiming().delay) lit.addEventListener("animationstart", go, { once: true }); else go();
    }
    if (st.controller) setController(st.controller);
    if (api.psn_state) { try { S.psn = await api.psn_state(); } catch {} renderConsoles(); }
    NAV.renderPrompts();
    pollTelemetry();
    if (S.platform === "androidtv") await playWanted();
    if (S.cfg.on_start === "connect" && !S.connecting) await autoConnect();
    if (st.updated && GUIDE.newsFor(st.version)) setTimeout(() => NAV.top() === base && !S.connecting && GUIDE.openNews(), 1600);
    // Consoles added on the home network: ask (once) before looking for them.
    if (S.cfg.lan_search === "ask" && S.cfg.consoles.some((c) => c.host)) setTimeout(() => { if (!S.connecting) askLanSearch(false); }, 600);
    setTimeout(pollDiscovery, 300);
  });
})();
