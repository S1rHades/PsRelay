// PSRelay main window.
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  let api = null;
  const S = { more: {}, cfg: null, registered: [], chiakiFound: "", tab: "consoles", found: {}, focusIndex: 0, connecting: false, update: { status: "idle" }, updateToasted: false, psn: { signed_in: false } };

  // ------------------------------------------------------------------ chrome
  $("#gear-icon").innerHTML = GLYPH.gear;
  $("#net-ico").innerHTML = GLYPH.signal;
  $("#gear-icon").setAttribute("data-focus", "");
  $("#fs-icon").setAttribute("data-focus", "");
  function paintFs() {
    const on = !!(S.cfg && S.cfg.fullscreen);
    $("#fs-icon").innerHTML = on ? GLYPH.collapse : GLYPH.expand;
    $("#fs-icon").title = on ? "Exit full screen (F11)" : "Full screen (F11)";
  }
  paintFs();
  NAV.promptsEl = $("#prompts");
  // Clicking outside a dialog closes it, like Circle.
  $("#modal-scrim").addEventListener("click", () => NAV.action("circle"));

  function tickClock() {
    const d = new Date();
    $("#clock").textContent = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    setTimeout(tickClock, (60 - d.getSeconds()) * 1000 + 50);
  }
  tickClock();

  let toastTimer = 0;
  // v1.92 (field guide: change blindness, feedback loops): a confirmation
  // shows where the player is looking, just under (or over) the focused item,
  // not in a far corner. Notices about nothing in particular (near = false)
  // keep the top-right spot.
  function toast(text, level = "info", ms = 2200, near = true) {
    const t = $("#toast");
    t.textContent = text; t.className = `toast show ${level}`;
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
    clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.className = "toast"), ms);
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
  function notify(title, sub, icon) {
    if (document.body.classList.contains("streaming")) return;
    notifyLast = [title, sub, icon];
    if (fullPageUp()) {
      const first = !notifyLater;
      notifyLater = [title, sub, icon];
      if (first) {
        const wait = setInterval(() => {
          if (document.body.classList.contains("streaming")) { clearInterval(wait); notifyLater = null; return; }
          if (fullPageUp()) return;
          clearInterval(wait); const n = notifyLater; notifyLater = null; notify(...n);
        }, 1000);
      }
      return;
    }
    const n = $("#notify");
    // Controller notifications show the controller drawing on its own (no tile).
    n.innerHTML = `<div class="n-ico${icon ? "" : " pad"}">${icon || '<img src="pad.png" alt="">'}</div><div><div class="n-title">${esc(title)}</div>${sub ? `<div class="n-sub">${esc(sub)}</div>` : ""}</div>`;
    n.classList.remove("show"); void n.offsetWidth; n.classList.add("show");
    clearTimeout(notifyTimer); notifyTimer = setTimeout(() => n.classList.remove("show"), 4000);
  }
  function setController(info) {
    if (!info) return;
    S.pad = info;
    const fam = info.family || "generic";
    // No controller: the prompt bar turns into mouse buttons (Back on the left).
    GLYPH.setFamily(info.connected ? fam : "keyboard");
    document.body.classList.toggle("no-pad", !info.connected);
    NAV.renderPrompts(); // mouse buttons without a controller, button hints with one
    $("#battery").title = info.connected ? `${info.name || FAMILY_LABEL[fam]} connected` : "No controller";
    const key = info.connected ? info.name || fam : null;
    if (key !== lastPad) {
      if (info.connected) notify(`${FAMILY_LABEL[fam]} connected`, info.pct != null ? `Battery ${info.pct}%` : info.name && FAMILY_LABEL[fam] === "Controller" ? info.name : "Ready to play");
      else if (lastPad) notify("Controller disconnected", "Use the mouse or keyboard, or connect a controller.");
    }
    lastPad = key;
    NAV.renderPrompts();
    if ($("#hero-hint").innerHTML) $("#hero-hint").innerHTML = ccTip();
    const m = $("#modal-check"); if (m.classList.contains("show")) NAV.renderPrompts();
  }

  // There is one screen (Consoles); everything else lives under the gear.
  function showTab() {
    const first = $(`#card-${S.focusIndex}`) || $(".card");
    if (first && !NAV.top().focused) NAV.setFocus(first, { instant: true });
  }

  // ------------------------------------------------------------ consoles
  function renderConsoles() {
    const cons = S.cfg.consoles;
    $("#console-count").textContent = cons.length ? String(cons.length) : "";
    $("#console-count").hidden = !cons.length;
    $("#carousel").innerHTML =
      cons.map((c, i) => {
        const status = consoleStatus(c);
        return `<div class="card" id="card-${i}" data-focus data-index="${i}" data-down="#btn-connect">
          <div class="console-art"><img class="ps5-art" src="console.png" alt=""></div>
          <div><div class="name">${esc(c.name)}</div><div class="sub">${statusMark(status[0])}${status[1]}</div></div>
        </div>`;
      }).join("") +
      `<div class="card add" id="card-add" data-focus data-index="add" data-down="#btn-connect"><div class="plus">+</div><div class="name">Add console</div></div>`;
    $("#carousel").querySelectorAll(".card").forEach((card) => card.addEventListener("confirm", () => {
      card.dataset.index === "add" ? openAdd() : connect(+card.dataset.index);
    }));
    const target = $(`#card-${Math.min(S.focusIndex, cons.length - 1)}`) || $("#card-add");
    // A refresh (e.g. a console's status changed) must not move focus away
    // from what the user is on: only re-focus a card if a card had focus.
    const cur = NAV.top() === base ? NAV.top().focused : null;
    const hadCard = !S.rendered || !cur || !document.body.contains(cur) || cur.classList.contains("card");
    S.rendered = true; // the first render always lands on your console
    if (NAV.top() === base && hadCard) NAV.setFocus(target, { instant: true, silent: true });
    updateHero(target);
    if (cur && document.body.contains(cur) && !hadCard && cur.id === "btn-connect") NAV.setFocus($("#btn-connect"), { instant: true, silent: true });
  }

  // v2.13: the relay contact from the icon. Closed onto the amber dot when the
  // console is on (a link can be made now), open in rest mode.
  const relayMark = (on) => `<svg class="relay ${on ? "on" : "open"}" viewBox="0 0 28 14" aria-hidden="true"><circle cx="4" cy="7" r="2.5"/><path d="${on ? "M6.5 7H19" : "M6.5 7 17 1.5"}"/><circle class="c" cx="23" cy="7" r="3"/></svg>`;
  const statusMark = (cls) => cls === "good" ? relayMark(true) : cls === "warn" ? relayMark(false) : `<span class="dot ${cls}"></span>`;
  function consoleStatus(c) {
    const f = c.host ? S.found[c.host] : null;
    return c.route === "psn" ? (S.psn.signed_in ? ["away", "Via PSN"] : ["", "Sign in to PSN"])
      : f ? (f.awake ? ["good", "On"] : ["warn", "Rest mode"])
      : c.route === "home" ? ["", "Not found yet"]
      : S.psn.signed_in ? ["away", c.host ? "Away, via PSN" : "Via PSN"] : ["", c.host ? "Not found yet" : "Sign in to PSN"];
  }
  // v2.4: the PSN sign-in state arrives after the cards are drawn; repaint
  // each card's status word (and the console's chips) without redrawing the
  // row, so a signed-in PSN console no longer reads "Sign in to PSN".
  function paintStatuses() {
    if (!S.cfg) return;
    S.cfg.consoles.forEach((c, i) => {
      const sub = $(`#card-${i} .sub`); if (!sub) return;
      const st = consoleStatus(c); sub.innerHTML = `${statusMark(st[0])}${esc(st[1])}`;
    });
    const c = S.cfg.consoles[S.focusIndex];
    if (c && !$("#hero").classList.contains("on-game") && $(`#card-${S.focusIndex}`)) paintConsoleHero(c);
  }
  // How to reach the Control Center once the game is up (v1.42); on the home
  // screen too since v1.88 (UX laws: recognition over recall).
  function ccTip() {
    const name = { ps5: "Options", ps4: "Options", xbox: "Menu" }[GLYPH.family] || "Start";
    return S.platform === "androidtv" ? `During the stream, hold ${GLYPH.options} <b>${name}</b> or press <b>Back</b> for the stream menu.`
      : GLYPH.family === "keyboard" ? "During the stream, press <b>Esc</b> for the Control Center."
      : `During the stream, hold ${GLYPH.options} <b>${name}</b> for the Control Center.`;
  }

  // ------------------------------------------- v2.2: streams, minute by minute
  // The user's glass-dashboard redesign (11 Dec): one dot ring for a verdict,
  // a filled line for "how has it been", a strip with one cell a minute, and
  // the last three streams on Home with every stream behind See all.
  const GRADE_PCT = { Excellent: 0.95, Good: 0.8, Fair: 0.55, Poor: 0.3 };
  const gradeCls = (g) => `g-${String(g || "none").toLowerCase()}`;
  // The launch and reconnect clock: smaller on a TV at 1.4x (v2.9).
  const launchRing = () => (document.body.classList.contains("androidtv") ? 280 : 420);
  function dotRing(size, frac, cls, inner = "", dots = 36) {
    const c = size / 2, r = size / 2 - Math.max(5, size / 22), d = Math.min(6.5, Math.max(2.2, size / 34));
    let s = "";
    for (let i = 0; i < dots; i++) {
      const a = (135 + (i * 270) / (dots - 1)) * Math.PI / 180;
      s += `<circle cx="${(c + r * Math.cos(a)).toFixed(1)}" cy="${(c + r * Math.sin(a)).toFixed(1)}" r="${d.toFixed(1)}"${frac > 0 && i / (dots - 1) <= frac + 1e-6 ? ' class="on"' : ""}/>`;
    }
    return `<span class="ring ${cls}" style="width:${size}px;height:${size}px"><svg viewBox="0 0 ${size} ${size}" aria-hidden="true">${s}</svg>${inner ? `<span class="ring-in">${inner}</span>` : ""}</span>`;
  }
  // v2.13 (Night relay): the connect clock's ring is one thin solid arc, not
  // dots: the screen's one bright thing. Colour by class, like the dot rings.
  function arcRing(size, frac, cls) {
    const c = size / 2, sw = Math.max(4, size / 70), r = c - sw, L = 2 * Math.PI * r, f = Math.max(0, Math.min(1, frac));
    return `<span class="ring arc ${cls}" style="width:${size}px;height:${size}px"><svg viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle class="trk" cx="${c}" cy="${c}" r="${r}" stroke-width="${sw}"/><circle class="val" cx="${c}" cy="${c}" r="${r}" stroke-width="${sw}" stroke-dasharray="${(L * f).toFixed(1)} ${L.toFixed(1)}" transform="rotate(-90 ${c} ${c})"/></svg></span>`;
  }
  // A small ring for a list: a tick when it went well, "!" when it didn't
  // (v2.1's lesson: no words inside small rings; the word sits beside it).
  const gradeRing = (g, size) => dotRing(size, GRADE_PCT[g] || 0, gradeCls(g), `<b aria-hidden="true">${g === "Fair" || g === "Poor" ? "!" : "✓"}</b>`, size > 70 ? 28 : 20);
  // The verdict in words, shared by the summary and the tiles.
  // Going down to Recent streams slides the home screen up, the way a
  // console's home screen moves to its second row; up again slides it back.
  // v2.3: the game row too, on a short screen (a TV at 1.4x): it slides up
  // just enough for the row and the line under it to show.
  // v2.23: the art panel is part of the home screen. It starts level with
  // the console cards, ends above the game row, and the cards and title stop
  // before it; with too little room (a small window) it is left out.
  function fitArt() {
    const cv = $("#game-bg"), scr = $("#screen-consoles"), car = $("#carousel"), row = $("#hero-actions");
    if (!cv || !scr || !car || !row) return;
    const absTop = (x) => { let t = 0; for (let e = x; e && e !== scr; e = e.offsetParent) t += e.offsetTop; return t; };
    const cs = getComputedStyle(scr), ccs = getComputedStyle(car);
    const top = car.offsetTop + parseFloat(ccs.paddingTop);
    const games = $("#games");
    const bottom = absTop(row) + (games ? parseFloat(getComputedStyle(games).paddingTop) : 0) - 24;
    const right = parseFloat(getComputedStyle(cv).right) || 0;
    const size = Math.floor(Math.min(S.platform === "androidtv" ? 300 : 380, scr.clientWidth * 0.26, bottom - top));
    const fits = size >= 150;
    cv.classList.toggle("tight", !fits);
    if (fits) { cv.style.top = `${top}px`; cv.style.width = `${size}px`; }
    const room = fits && cv.classList.contains("show") ? size + right + 24 : 0; // from the screen's right edge
    const padR = parseFloat(cs.paddingRight), padL = parseFloat(cs.paddingLeft);
    scr.style.setProperty("--art-clip", room ? `${room - padR}px` : "");
    scr.style.setProperty("--art-max", room ? `${scr.clientWidth - padL - room}px` : "");
  }
  window.addEventListener("resize", () => { fitArt(); const f = NAV.top() && NAV.top().focused; if (f && f.closest("[data-scroll-row]")) NAV.setFocus(f, { instant: true, silent: true }); });

  function homeDown(on, el, focus) {
    const scr = $("#screen-consoles"), last = el || $("#hero-last");
    let lift = 0;
    const absTop = (x) => { let t = 0; for (let e = x; e && e !== scr; e = e.offsetParent) t += e.offsetTop; return t; };
    if (on && last && !last.hidden) {
      const top = absTop(last);
      let extra = el ? ($("#hero-hint") ? $("#hero-hint").offsetHeight + 40 : 40) : 24;
      // v2.4: from the game row, Recent streams' heading and first stream
      // show under it too (they had gone below the screen's edge in v2.3).
      const rec = el && $("#hero-last"), first = rec && !rec.hidden && rec.querySelector("[data-stream]");
      if (first) extra = absTop(first) + first.offsetHeight + 24 - (top + last.offsetHeight);
      lift = Math.min(top + last.offsetHeight + extra - scr.clientHeight, $("#carousel").offsetTop + $("#carousel").offsetHeight);
      // v2.9: whatever has focus always clears the prompt bar (See all sat under it).
      if (focus) { const bar = $("#prompts"); lift = Math.max(lift, absTop(focus) + focus.offsetHeight + (bar ? bar.offsetHeight : 0) + 16 - scr.clientHeight); }
    }
    scr.style.transform = lift > 0 ? `translateY(${-Math.round(lift)}px)` : "";
    // v2.23: the art panel moves with the screen; once the lift would cut
    // most of it off under the top bar, it fades instead of showing a sliver.
    const cv = $("#game-bg");
    if (cv) cv.classList.toggle("lifted", lift > cv.offsetTop + cv.offsetHeight * 0.4);
  }
  function verdict(sm, short) {
    const dur = fmtDur(sm.played_s), g = sm.grade;
    if (short) return g === "Excellent" || g === "Good" ? `${dur}, smooth` : g === "Fair" ? `${dur}, rough patches` : g === "Poor" ? `${dur}, rough connection` : dur;
    return g === "Excellent" || g === "Good" ? `${dur} of smooth play` : g === "Fair" ? `${dur} played, with some rough patches` : g === "Poor" ? `${dur} played on a rough connection` : `${dur} played`;
  }
  function startedAt(sm) {
    const d = sm && sm.started ? new Date(sm.started.replace(" ", "T")) : null;
    return d && !isNaN(d) ? d : null;
  }
  function whenText(sm, withTime = true) {
    const d = startedAt(sm);
    if (!d) return "";
    const today = d.toDateString() === new Date().toDateString();
    const day = today ? "Today" : d.toLocaleDateString([], { day: "numeric", month: "short" });
    return withTime ? `${day}, ${d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : day;
  }
  const routeText = (sm) => (sm.route === "away" ? "Through PSN" : "Home network");
  // Each minute's cell: red when it reconnected, amber when frames were lost
  // or the frame rate fell under 90% of the target, green otherwise.
  function minuteCells(sm) {
    const tl = sm.timeline; if (!tl || !tl.mbps) return [];
    const step = (tl.step_min || 1) * 60, tgt = sm.fps_target || 60;
    const bad = new Set((tl.drops || []).map((d) => Math.floor(d.at_s / step)));
    return tl.mbps.map((m, i) => {
      if (bad.has(i)) return "bad";
      if (m == null && tl.fps[i] == null) return "none";
      return (tl.lost[i] || 0) > 0 || (tl.fps[i] != null && tl.fps[i] < tgt * 0.9) ? "warn" : "good";
    });
  }
  // The filled line (Mbps), the dashed PS5 aim, amber rough patches and red
  // reconnect marks. Drawn in a 1000 x H box stretched to the width.
  function sessionChart(sm, h, mini) {
    const tl = sm.timeline; if (!tl || !tl.mbps || tl.mbps.length < 2) return "";
    const v = tl.mbps.map((x) => x || 0), n = v.length, W = 1000;
    const top = Math.max(5, ...v, ...(tl.aim || []).map((x) => x || 0)) * 1.2;
    const X = (i) => (i / (n - 1)) * W, Y = (x) => h - (x / top) * h;
    const line = v.map((x, i) => `${X(i).toFixed(1)},${Y(x).toFixed(1)}`).join(" ");
    const cells = minuteCells(sm);
    let o = `<svg class="chart" viewBox="0 0 ${W} ${h}" preserveAspectRatio="none" style="height:${h}px" aria-hidden="true">`;
    o += `<polygon points="0,${h} ${line} ${W},${h}" class="area"/>`;
    cells.forEach((c, i) => { if (c === "warn" && !mini) o += `<rect x="${(X(i) - W / n / 2).toFixed(1)}" y="0" width="${(W / n).toFixed(1)}" height="${h}" class="rough"/>`; });
    o += `<polyline points="${line}" class="line" vector-effect="non-scaling-stroke"/>`;
    const aim = (tl.aim || []).map((x, i) => (x ? `${X(i).toFixed(1)},${Y(x).toFixed(1)}` : null)).filter(Boolean);
    if (aim.length > 1) o += `<polyline points="${aim.join(" ")}" class="aim" vector-effect="non-scaling-stroke"/>`;
    const step = (tl.step_min || 1) * 60;
    (tl.drops || []).forEach((d) => { const x = X(Math.min(n - 1, d.at_s / step)).toFixed(1); o += `<line x1="${x}" x2="${x}" y1="0" y2="${h}" class="drop" vector-effect="non-scaling-stroke"/>`; });
    return o + "</svg>";
  }
  function chartAxis(sm) {
    const d = startedAt(sm), tl = sm.timeline; if (!d || !tl) return "";
    const total = (tl.mbps.length - 1) * (tl.step_min || 1) * 60;
    const t = (k) => new Date(d.getTime() + (sm.connect_s || 0) * 1000 + (total * k) / 4 * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return `<div class="axis">${[0, 1, 2, 3, 4].map((k) => `<span>${t(k)}</span>`).join("")}</div>`;
  }
  function dropNotes(sm) {
    const tl = sm.timeline, d = startedAt(sm); if (!tl || !(tl.drops || []).length) return "";
    return `<div class="drops">${tl.drops.slice(0, 4).map((x) => `<span><i class="mark bad"></i>Reconnected${d ? ` at ${new Date(d.getTime() + ((sm.connect_s || 0) + x.at_s) * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : ""}, ${fmtDur(x.len_s)}</span>`).join("")}</div>`;
  }
  const stripHtml = (sm) => { const c = minuteCells(sm); return c.length ? `<div class="strip" aria-hidden="true">${c.map((x) => `<i class="${x}"></i>`).join("")}</div>` : ""; };
  // The minute-by-minute box (summary, details sheet).
  function timelineBox(sm) {
    if (!sm.timeline || !sm.timeline.mbps || sm.timeline.mbps.length < 2)
      return `<div class="tl-box empty"><span>No minute-by-minute record for this stream (streams before v2.2, or under a minute).</span></div>`;
    return `<div class="tl-box"><div class="tl-head"><span>Bitrate, minute by minute, in Mbps</span><span class="legend"><i class="k-aim"></i>PS5 aimed for<i class="k-rough"></i>rough patch<i class="k-drop"></i>reconnect</span></div>
      ${sessionChart(sm, 170)}${chartAxis(sm)}<div class="tl-strip"><span>Each minute</span>${stripHtml(sm)}</div>${dropNotes(sm)}</div>`;
  }
  // The numbers, with their band word beside amber/red (WCAG 1.4.1).
  function statTiles(sm) {
    const tgt = sm.fps_target || 60;
    const fpsW = sm.fps_avg == null ? "" : sm.fps_avg >= tgt * 0.95 ? ["good", "Smooth"] : sm.fps_avg >= tgt * 0.8 ? ["warn", "A little low"] : ["bad", "Low"];
    const rttW = sm.rtt_ms == null ? "" : sm.rtt_ms < 40 ? ["good", "Great"] : sm.rtt_ms < 80 ? ["good", "Good"] : sm.rtt_ms < 120 ? ["warn", "OK"] : ["bad", "Slow"];
    const upm = sm.unrepaired_per_min;
    const frW = upm == null ? "" : upm <= 0.2 ? ["good", "Rare"] : upm <= 1 ? ["warn", "Some"] : ["bad", "Many"];
    const t = (label, value, unit, sub, w) => `<div class="st-tile"><div class="db-label">${label}</div><div class="st-val">${value ?? "—"}${value != null && unit ? `<small>${unit}</small>` : ""}</div><div class="db-sub">${w ? `<b class="${w[0]}">${w[0] === "good" ? "●" : "▲"} ${w[1]}</b>, ` : ""}${sub}</div></div>`;
    return `<div class="st-grid">${t("Frame rate", sm.fps_avg, "fps", `target ${tgt}${sm.fps_min != null ? `, lowest ${sm.fps_min}` : ""}`, fpsW)}${t("Round trip", sm.rtt_ms != null ? Math.round(sm.rtt_ms) : null, "ms", "to your PS5 and back", rttW)}${upm != null ? t("Freezes", upm, "/ min", "short pauses while repaired", frW) : t("Frames lost", sm.frames_lost, "", "in the whole stream", "")}${t("Bitrate", sm.mbps_avg, "Mbps", `${sm.settings && sm.settings.bitrate_mbps ? `set to ${sm.settings.bitrate_mbps}` : ""}${sm.ps_target_mbps ? `, PS5 aimed for ${sm.ps_target_mbps}` : ""}`, "")}</div>`;
  }
  function morePills(sm) {
    const st = sm.settings || {}, loss = sm.loss_avg_pct ?? sm.loss_max_pct;
    const p = [loss != null ? `Packet loss ${loss}%` : "", `Reconnects ${sm.reconnects || 0}${sm.reconnects ? ", automatic" : ""}`, sm.pc_ms != null ? `PC latency ${sm.pc_ms} ms` : "",
      sm.connect_s != null ? `Connected in ${Math.round(sm.connect_s)} s` : "", [sm.resolution ? sm.resolution.replace("x", " × ") : "", st.codec ? codecLabel(st.codec) : "", sm.decode ? `${sm.decode === "hw" ? "hardware" : "software"} decode` : ""].filter(Boolean).join(", ")].filter(Boolean);
    return `<div class="pills">${p.map((x) => `<span class="pill">${esc(x)}</span>`).join("")}</div>`;
  }
  // A stream as a tile (Home) or a row (history): ring, grade word, when,
  // the verdict, a small chart and three numbers.
  function streamTile(sm, i, row) {
    const nums = [[sm.fps_avg ?? "—", "fps"], [sm.rtt_ms != null ? Math.round(sm.rtt_ms) : "—", "ms"], [sm.reconnects || 0, sm.reconnects === 1 ? "reconnect" : "reconnects"]];
    return `<div class="${row ? "s-row" : "s-tile"}" data-focus data-stream="${i}" role="button" aria-label="${esc(`${sm.grade || ""} stream, ${whenText(sm)}, ${verdict(sm, true)}`)}">
      ${gradeRing(sm.grade, row ? 52 : 64)}
      <div class="s-txt"><div class="s-when"><b class="${gradeCls(sm.grade)}">${esc(sm.grade || "Stream")}</b>, ${esc(row ? whenText(sm).split(", ").pop() : whenText(sm))}</div><div class="s-title">${esc(row ? fmtDur(sm.played_s) : verdict(sm, true))}</div>${row ? "" : `<div class="s-route">${routeText(sm)}</div>`}</div>
      ${row ? `<div class="s-route">${routeText(sm)}</div>` : ""}
      <div class="s-spark">${sessionChart(sm, row ? 40 : 44, true)}</div>
      <div class="s-nums">${nums.map(([v, u]) => `<span><b>${esc(String(v))}</b><small>${row && u.startsWith("reconnect") ? "rec." : u}</small></span>`).join("")}</div>
      ${row ? "" : `<div class="s-more" aria-hidden="true">Details \u2304</div>`}
    </div>`;
  }

  // Home: the last three streams, then See all.
  function lastStreamLine() {
    const el = $("#hero-last");
    if (!el) return;
    const all = (S.recent || []).filter((x) => x.played_s);
    if (!all.length && S.lastSession && S.lastSession.played_s) all.push(S.lastSession);
    if (!all.length) {
      // v2.13: an empty state instead of nothing, so new players know what will appear here.
      el.innerHTML = `<div class="empty-note">${window.FIG ? FIG.reel : ""}<div><b>No streams yet</b><span>After your first stream, its picture, smoothness and lag show up here, minute by minute.</span></div></div>`;
      el.hidden = false; return;
    }
    const total = all.reduce((a, x) => a + (x.played_s || 0), 0);
    el.innerHTML = `<div class="recent-head"><span class="section-title">Recent streams</span><span class="recent-sum">${all.length} stream${all.length === 1 ? "" : "s"}, ${fmtDur(total)} played</span></div>
      <div class="recent-row" data-mem="recent">${all.slice(0, 3).map((x, i) => streamTile(x, i)).join("")}</div>
      ${all.length > 3 ? `<div class="recent-all"><span class="btn" data-focus id="recent-all">See all ${all.length} streams</span></div>` : ""}`;
    el.hidden = false;
    el.querySelectorAll("[data-stream]").forEach((t) => t.addEventListener("confirm", () => openStream(all, +t.dataset.stream)));
    const sa = $("#recent-all", el); if (sa) sa.addEventListener("confirm", openHistory);
  }

  // One stream's details: a sheet that opens from its tile. Left and right
  // move to the next or previous stream.
  function openStream(list, i) {
    const m = $("#modal-stream");
    const draw = () => {
      const sm = list[i];
      m.innerHTML = `<div class="sheet-head">${streamTile(sm, i).replace('data-focus', 'data-focus id="sheet-tile"')}<span class="sheet-hide">Hide ⌃</span></div>
        <div class="sheet-body">${timelineBox(sm)}${statTiles(sm)}${morePills(sm)}</div>
        <div class="sheet-foot">${list.length > 1 ? `${i + 1} of ${list.length}, left and right for ${i === 0 ? "older" : "newer or older"} streams` : ""}</div>`;
      const t = $("#sheet-tile", m); t.addEventListener("confirm", () => closeModal(m));
      NAV.setFocus(t, { instant: true });
    };
    const was = document.activeElement;
    openModal(m, { prompts: [["cross", "Hide"], ...(list.length > 1 ? [["dpad", "Other streams"]] : []), ["circle", "Back"]], onBack: () => closeModal(m),
      onAction: (a) => {
        if ((a === "left" || a === "right") && list.length > 1) { const j = i + (a === "right" ? 1 : -1); if (j >= 0 && j < list.length) { i = j; draw(); } return true; }
        if (a === "up" || a === "down") return true; // nothing else to focus
        return false;
      } });
    draw();
    void was;
  }

  // Every stream: a full page, the last 30 days on the left, the streams by
  // day on the right. L1 / R1 change the filter (the PS5's tab buttons).
  function openHistory() {
    const m = $("#modal-history");
    const FILTERS = [["all", "All"], ["away", "Through PSN"], ["home", "Home network"]];
    let f = 0;
    const draw = () => {
      const all = (S.recent || []).filter((x) => x.played_s);
      const list = all.filter((x) => FILTERS[f][0] === "all" || (x.route === "away") === (FILTERS[f][0] === "away"));
      const since = Date.now() - 30 * 864e5, month = all.filter((x) => { const d = startedAt(x); return d && d.getTime() >= since; });
      const played = month.reduce((a, x) => a + (x.played_s || 0), 0), longest = month.reduce((a, x) => Math.max(a, x.played_s || 0), 0);
      const grades = ["Excellent", "Good", "Fair", "Poor"].map((g) => [g, month.filter((x) => x.grade === g).length]);
      const hours = played / 3600, rec = month.reduce((a, x) => a + (x.reconnects || 0), 0);
      const rtts = month.slice().reverse().map((x) => x.rtt_ms).filter((x) => x != null);
      const rttLine = rtts.length > 1 ? sessionChart({ timeline: { mbps: rtts, aim: [], fps: [], lost: [], drops: [] } }, 80, true) : "";
      let day = "", rows = "";
      list.forEach((x) => { const d = whenText(x, false); if (d !== day) { rows += `<div class="h-day">${esc(d)}</div>`; day = d; } rows += streamTile(x, all.indexOf(x), true); });
      m.innerHTML = `<div class="h-head"><div><div class="launch-kicker">${esc(S.cfg && S.cfg.consoles[S.focusIndex] ? S.cfg.consoles[S.focusIndex].name : "PSRelay")}</div><h2>Stream history</h2></div>
          <div class="h-filter">${GLYPH.l1}${FILTERS.map(([, n], k) => `<span class="pill${k === f ? " sel" : ""}">${n}</span>`).join("")}${GLYPH.r1}</div></div>
        <div class="h-body"><aside class="h-sum"><div class="db-label">Last 30 days</div><div class="h-big">${fmtDur(played)}</div><div class="db-sub">${month.length} stream${month.length === 1 ? "" : "s"}${longest ? `, longest ${fmtDur(longest)}` : ""}</div>
          <div class="db-label h-gap">Grades</div><div class="h-mix">${grades.filter(([, c]) => c).map(([g, c]) => `<i class="${gradeCls(g)}" style="flex:${c}"></i>`).join("")}</div>
          <div class="h-mix-key">${grades.map(([g, c]) => `<span><b class="${gradeCls(g)}">${c}</b> ${g}</span>`).join("")}</div>
          ${rttLine ? `<div class="db-label h-gap">Round trip, stream by stream</div>${rttLine}<div class="db-sub">average ${Math.round(rtts.reduce((a, b) => a + b, 0) / rtts.length)} ms</div>` : ""}
          <div class="db-label h-gap">Reconnects</div><div class="h-rec"><b>${hours > 0 ? (rec / hours).toFixed(1) : "0"}</b> per hour of play</div></aside>
          <div class="h-list" data-scroll-col>${rows || `<div class="h-empty">No streams ${FILTERS[f][0] === "away" ? "through PSN" : "on the home network"} yet.</div>`}</div></div>`;
      m.querySelectorAll("[data-stream]").forEach((t) => t.addEventListener("confirm", () => openStream(all, +t.dataset.stream)));
      const first = m.querySelector("[data-stream]");
      NAV.setFocus(first || m, { instant: true });
    };
    openModal(m, { prompts: [["cross", "Details"], ["l1", "Filter"], ["circle", "Back"]], onBack: () => closeModal(m),
      onAction: (a) => { if (a === "l1" || a === "r1") { f = (f + (a === "r1" ? 1 : FILTERS.length - 1)) % FILTERS.length; draw(); return true; } return false; } });
    draw();
  }

  // ------------------------------------------------------ v2.3: the game row
  // Focus a console and its games line up under it: Console home first (what
  // Connect always did: wake it, stop at its own home screen), then your
  // games, most recent first, then All games. The focused game's art fills
  // the background, blurred; its name and stats replace the console's.
  // Remote Play can't start a game by itself, so Play streams and then
  // presses the buttons on the console's home screen for you (core/launch.py).
  const ROW_MAX = 8;
  const GAMES = { rows: {}, focus: {}, detail: {} };
  const gameKey = (g) => `game-${String(g.id).replace(/[^\w-]/g, "_")}`;
  function agoText(iso) {
    const d = iso ? new Date(iso) : null; if (!d || isNaN(d)) return "";
    const days = Math.floor((Date.now() - d.getTime()) / 864e5);
    return days <= 0 ? "today" : days === 1 ? "yesterday" : days < 7 ? `${days} days ago` : d.toLocaleDateString([], { day: "numeric", month: "short" });
  }
  // v2.13 (Night relay): the focused game's art as a sharp panel on the
  // right, drawn once into a small canvas at its own size (PSN gives a square
  // icon; a small one is not blown up), instead of a blurred full-screen wash.
  const ART_PX = 380;
  function gameBackdrop(src) {
    const cv = $("#game-bg"); if (!cv) return;
    if (!src) { cv.classList.remove("show"); cv.dataset.src = ""; fitArt(); return; }
    if (cv.dataset.src === src) { cv.classList.add("show"); fitArt(); return; }
    cv.dataset.src = src;
    const img = new Image();
    img.onload = () => {
      if (cv.dataset.src !== src) return;
      const px = Math.min(ART_PX, 2 * Math.max(img.width, img.height)); // at most twice its own size
      cv.width = ART_PX; cv.height = ART_PX;
      const ctx = cv.getContext("2d"); ctx.clearRect(0, 0, ART_PX, ART_PX);
      const r = px / Math.max(img.width, img.height), w = img.width * r, h = img.height * r;
      ctx.drawImage(img, (ART_PX - w) / 2, (ART_PX - h) / 2, w, h);
      cv.classList.add("show");
      fitArt();
    };
    img.src = src;
  }
  function gameTile(g, i) {
    const art = g.icon ? `<img src="${g.icon}" alt="" draggable="false">` : `<span class="g-plain" style="--h:${[...g.name].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 360, 7)}"></span>`;
    const seenOnly = g.progress == null && g.seen_here && !g.icon;
    const badge = g.pinned ? "Pinned" : i === 0 ? (seenOnly ? "Last seen" : "Last played") : seenOnly ? "Seen in your streams" : "";
    return `<div class="g-tile" data-focus data-game="${esc(String(g.id))}" id="${gameKey(g)}" role="button" aria-label="${esc(`${g.name}${g.progress != null ? `, trophies ${g.progress}%` : ""}`)}">${art}${badge ? `<span class="g-badge">${badge}</span>` : ""}<span class="g-name">${esc(g.name)}</span></div>`;
  }
  function gameRowHtml(row, index) {
    const home = `<div class="g-tile g-home" data-focus id="btn-connect" role="button" aria-label="Console home: wake it and stop at its home screen"><span class="g-ico" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M3 11 12 4l9 7"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5h4v5"/></svg></span><span class="g-home-l">${S.connecting ? "Resume stream" : "Console home"}</span><span class="g-home-s">${S.connecting ? "" : "Just wake it"}</span></div>`;
    if (!row) return home + Array.from({ length: 5 }, () => `<div class="g-tile g-ghost" aria-hidden="true"></div>`).join("");
    const list = row.games || [];
    let o = home + list.slice(0, ROW_MAX).map(gameTile).join("");
    if (list.length > ROW_MAX) o += `<div class="g-tile g-all" data-focus id="games-all" role="button" aria-label="All games, ${list.length}">${list.slice(ROW_MAX, ROW_MAX + 3).map((g) => (g.icon ? `<img src="${g.icon}" alt="">` : `<span class="g-plain"></span>`)).join("")}<b>+${list.length - ROW_MAX}</b></div>`;
    if (row.source !== "psn") o += `<div class="g-tile g-offer" data-focus id="games-psn" role="button"><b>${row.signed_in ? "Your games list" : "See all your games"}</b><span>${row.signed_in ? (row.scope ? "PSN didn't let this sign-in read your games. Sign in again in Settings." : "Couldn't load it from PSN yet. Square on a game, or here, tries again.") : "Sign in to PSN for your full list, cover art and trophies."}</span></div>`;
    void index;
    return o;
  }
  // The text under the row for what's focused.
  function gameInfo(el, c) {
    const row = GAMES.rows[S.focusIndex];
    const g = el && el.dataset.game !== undefined && row ? row.games.find((x) => String(x.id) === el.dataset.game) : null;
    $("#hero").classList.toggle("on-game", !!g);
    if (!g) { consoleArt(S.focusIndex); paintConsoleHero(c); fitArt(); return; }
    gameBackdrop(g.icon);
    $("#hero-name").textContent = g.name;
    const latest = GAMES.detail[g.id] != null ? GAMES.detail[g.id] : g.latest;
    const stat = (k, v, extra = "") => `<span class="g-stat"><span class="k">${k}</span><span class="v">${v}</span>${extra}</span>`;
    $("#hero-meta").innerHTML = [
      g.last_played ? stat(g.seen_here && g.progress == null ? "Last seen running" : "Last played", esc(agoText(g.last_played))) : "",
      g.progress != null ? stat("Trophies", `${g.progress}%`, `<span class="g-bar" aria-hidden="true"><i style="width:${Math.max(2, g.progress)}%"></i></span>`) : "",
      latest ? stat("Latest trophy", `<i class="g-cup" aria-hidden="true"></i>${esc(latest)}`) : "",
      stat("On", esc(c.name)),
    ].join("");
    const auto = g.home_pos === 0;
    $("#hero-hint").innerHTML = `Wakes ${esc(c.name)} and ${auto ? "opens" : "takes you to"} ${esc(g.name)}${auto ? "" : " on its home screen; press Cross there to start it"}.${S.connectTimes && S.connectTimes[c.name] ? ` Usually about ${S.connectTimes[c.name] + (auto ? 8 : 6)} s.` : ""}`;
    fitArt();
    if (S.psn.signed_in && g.latest === "" && GAMES.detail[g.id] == null && row.source === "psn") {
      GAMES.detail[g.id] = "";
      api.game_detail(g.id).then((d) => { GAMES.detail[g.id] = (d && d.latest) || ""; const f = NAV.top() && NAV.top().focused; if (d && d.latest && f && f.dataset.game === String(g.id)) gameInfo(f, c); }).catch(() => {});
    }
  }
  async function loadGames(index, keep) {
    if (!api.games) return;
    try {
      const row = await api.games(index);
      if (!row || index !== S.focusIndex) return;
      GAMES.rows[index] = row;
      const f = NAV.top() && NAV.top().focused, was = f && f.closest && f.closest("#games") ? f.id : null;
      paintGames(index);
      if (keep && was && $(`#${was}`) && NAV.top().root.contains($(`#${was}`))) NAV.setFocus($(`#${was}`), { instant: true, silent: true });
    } catch {}
  }
  function paintGames(index) {
    const host = $("#games"); if (!host) return;
    if (S.gamesFor !== index) { NAV.forget("games"); S.gamesFor = index; }
    host.innerHTML = gameRowHtml(GAMES.rows[index], index);
    const c = S.cfg.consoles[index];
    $("#btn-connect").addEventListener("confirm", () => connect(index));
    host.querySelectorAll("[data-game]").forEach((t) => t.addEventListener("confirm", () => playGame(index, t.dataset.game)));
    const all = $("#games-all"); if (all) all.addEventListener("confirm", () => openAllGames(index));
    const psnT = $("#games-psn"); if (psnT) psnT.addEventListener("confirm", () => { if (S.psn.signed_in && !GAMES.rows[index].scope) { api.games_refresh(); toast("Loading your games from PSN"); } else openSettings("consoles"); });
    void c;
    // v2.13: with the console focused, the art panel shows its last-played game.
    if (!$("#hero").classList.contains("on-game")) consoleArt(index);
  }
  function consoleArt(index) {
    const row = GAMES.rows[index], g = row && row.games && row.games.find((x) => x.icon);
    gameBackdrop(g ? g.icon : "");
  }
  function findGame(index, id) { const row = GAMES.rows[index]; return row ? row.games.find((x) => String(x.id) === String(id)) : null; }
  function playGame(index, id) {
    const g = findGame(index, id); if (!g) return;
    connect(index, { id: g.id, name: g.name, home_pos: g.home_pos, icon: g.icon });
  }
  // Square on a game: Play first, then the rarer choices (Hick's law).
  function openGameOptions(index, id) {
    const g = findGame(index, id), row = GAMES.rows[index]; if (!g) return;
    const m = $("#modal-game");
    const upd = row.updated ? agoText(new Date(row.updated * 1000).toISOString()) : "";
    const items = [["play", "Play"], ["home", "Open console home instead"], ["pin", g.pinned ? "Pinned to the front" : "Pin to the front of the row"], ["hide", "Hide from this row"],
      ...(row.hidden ? [["unhide", `Show Hidden Games (${row.hidden})`]] : []), ...(S.psn.signed_in ? [["refresh", "Refresh games list"]] : [])];
    m.innerHTML = `<div class="launch-kicker">${esc(g.name)}</div><div class="list">${items.map(([k, t]) => `<div class="row" data-focus data-act="${k}"><div class="label">${esc(t)}</div>${k === "refresh" && upd ? `<div class="value">Updated ${esc(upd)}</div>` : ""}</div>`).join("")}</div>
      <p class="g-note">${row.source === "psn" ? "Your games come from your PSN account's trophy list. PSRelay can't see what's installed, so a game you've deleted may still show here." : "These are games PSRelay saw running on this console during your streams."}</p>`;
    const run = async (k) => {
      closeModal(m);
      if (k === "play") return playGame(index, id);
      if (k === "home") return connect(index);
      if (k === "pin") { await api.game_pin(g.id); toast(`${g.name} is first in the row`); }
      if (k === "hide") { await api.game_hide(g.id); toast(`Hid ${g.name}. Square → Show Hidden Games brings it back.`); }
      if (k === "unhide") { await api.games_unhide(); toast("Hidden games are back"); }
      if (k === "refresh") { api.games_refresh(); toast("Refreshing your games"); return; }
      await loadGames(index); NAV.setFocus($(`#${gameKey(g)}`) || $("#btn-connect"), { instant: true });
    };
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Close"]], onBack: () => closeModal(m) });
    m.querySelectorAll("[data-act]").forEach((r) => r.addEventListener("confirm", () => run(r.dataset.act)));
    NAV.setFocus(m.querySelector("[data-act]"), { instant: true });
  }
  // All games: the whole list as a grid page.
  function openAllGames(index) {
    const row = GAMES.rows[index], m = $("#modal-games"), c = S.cfg.consoles[index];
    m.innerHTML = `<div class="h-head"><div><div class="launch-kicker">${esc(c.name)}</div><h2>All games</h2></div><div class="db-sub">${row.games.length} games</div></div>
      <div class="g-grid" data-scroll-col>${row.games.map(gameTile).join("")}</div>`;
    m.querySelectorAll("[data-game]").forEach((t) => t.addEventListener("confirm", () => { closeModal(m); playGame(index, t.dataset.game); }));
    openModal(m, { prompts: [["cross", "Play"], ["square", "Game options"], ["circle", "Back"]], onBack: () => closeModal(m),
      onAction: (a, el) => { if (a === "square" && el && el.dataset.game !== undefined) { closeModal(m); openGameOptions(index, el.dataset.game); return true; } return false; } });
    NAV.setFocus(m.querySelector("[data-game]"), { instant: true });
  }

  function paintConsoleHero(c) {
    const f = c.host ? S.found[c.host] : null;
    const s = S.cfg.stream;
    $("#hero-name").textContent = c.name;
    // v1.88 (UX laws: visual hierarchy): status first, then the Quality
    // preset, then the numbers. The IP address is in Console Options.
    const stt = consoleStatus(c);
    $("#hero-meta").innerHTML = `<span class="chip"><span class="dot ${stt[0]}"></span>${esc(stt[1])}</span><span class="chip">Quality: ${PRESET_NAMES[presetOf()]}</span><span class="chip spec"><span>${s.resolution}p</span><span>${s.fps} fps</span><span>${s.bitrate_auto !== false ? "up to " : ""}${s.bitrate_mbps} Mbps</span><span>${codecLabel(s.codec)}</span></span>${c.route === "psn" ? `<span class="chip note">Connects through PSN (chosen in Console Options)</span>` : c.route === "home" ? (f && !f.awake ? `<span class="chip note">In rest mode: PSRelay wakes it</span>` : `<span class="chip note">Home network only</span>`) : `${f && !f.awake ? `<span class="chip note">In rest mode: PSRelay wakes it</span>` : ""}${!f && S.psn.signed_in ? `<span class="chip note">${c.host ? "Away: connects" : "Connects"} through PSN</span>` : ""}`}`;
    $("#hero-hint").innerHTML = ccTip();
  }

  function updateHero(card) {
    if (!card || !card.classList.contains("card")) return;
    const isAdd = card.dataset.index === "add";
    const c = isAdd ? null : S.cfg.consoles[+card.dataset.index];
    if (!isAdd) S.focusIndex = +card.dataset.index;
    if (isAdd) {
      $("#hero-name").textContent = S.cfg.consoles.length ? "Add a console" : "No consoles yet";
      $("#hero-meta").innerHTML = S.cfg.consoles.length
        ? "<span>Stream from another PS5 on your network.</span>"
        : `${window.FIG ? `<span class="empty-fig">${FIG.stands}</span>` : ""}<span>Pair your PS5 once. PSRelay then finds it at home and through PSN.</span>`;
      $("#hero-actions").innerHTML = `<span class="btn primary" id="btn-connect" data-focus data-add data-up="#card-add">Add console</span>`;
      $("#hero-hint").innerHTML = "";
      if ($("#hero-last")) $("#hero-last").hidden = true;
      $("#btn-connect").addEventListener("confirm", openAdd);
    } else {
      paintConsoleHero(c);
      // v2.3: the row: Console home (the old Connect button, same id), then games.
      const f0 = NAV.top() && NAV.top().focused, keep = f0 && f0.closest && f0.closest("#games") ? f0.id : null;
      $("#hero-actions").innerHTML = `<div class="games" id="games" data-scroll-row data-mem="games"></div>`;
      paintGames(+card.dataset.index);
      if (keep && $(`#${keep}`)) NAV.setFocus($(`#${keep}`), { instant: true, silent: true });
      loadGames(+card.dataset.index);
      consoleArt(+card.dataset.index);
      $("#hero").classList.remove("on-game");
      lastStreamLine();
    }
    fitArt();
  }

  const base = {
    root: $(".app"),
    // Triangle moves to the Settings gear from anywhere on the home screen;
    // Start (Options) switches full screen; Square opens the focused
    // console's own menu.
    prompts: (el) => {
      const onConsole = el && el.classList.contains("card") && el.dataset.index !== "add";
      if (el && el.id === "gear-icon") return [["cross", "Open settings"], ["circle", "Back"]];
      if (el && el.id === "fs-icon") return [["cross", S.cfg && S.cfg.fullscreen ? "Exit full screen" : "Full screen"], ["circle", "Back"]];
      // v2.2: a recent stream opens its details; See all opens the history.
      if (el && el.dataset.stream !== undefined) return [["cross", "Details"], ["circle", "Back"], ["triangle", "Settings"]];
      if (el && el.id === "recent-all") return [["cross", "See all"], ["circle", "Back"], ["triangle", "Settings"]];
      // v2.3: the game row.
      if (el && el.dataset.game !== undefined) return [["cross", "Play"], ["square", "Game options"], ["l1", "Consoles"], ["circle", "Back"], ["triangle", "Settings"]];
      if (el && el.id === "games-all") return [["cross", "All games"], ["circle", "Back"], ["triangle", "Settings"]];
      if (el && el.id === "games-psn") return [["cross", S.psn.signed_in ? "Try again" : "Sign in"], ["circle", "Back"], ["triangle", "Settings"]];
      if (el && el.id === "btn-connect" && el.closest("#games")) return [["cross", S.connecting ? "Resume stream" : "Connect"], ["square", "Console options"], ["l1", "Consoles"], ["circle", "Back"], ["triangle", "Settings"]];
      // The hero's button says what it does (Add Console under the Add card).
      const adding = el && (el.dataset.index === "add" || el.dataset.add !== undefined);
      return [["cross", adding ? "Add" : S.connecting ? "Resume stream" : "Connect"], ...(onConsole ? [["square", "Console options"]] : []),
        ...(S.platform === "androidtv" ? [] : [["options", S.cfg && S.cfg.fullscreen ? "Exit full screen" : "Full screen"]]), ["triangle", "Settings"]];
    },
    onFocus: (el) => {
      if (el.classList.contains("card")) updateHero(el);
      else if (el.closest("#games")) gameInfo(el, S.cfg.consoles[S.focusIndex]);
      else if (el.closest("#hero-last")) gameInfo(null, S.cfg.consoles[S.focusIndex]);
      if (el.closest("#games")) homeDown(true, $("#games"));
      else homeDown(!!el.closest("#hero-last"), undefined, el);
    },
    // Circle on the gear returns to the console you were on.
    onBack: () => { const f = NAV.top().focused; if (f && (f.id === "gear-icon" || f.id === "fs-icon")) NAV.setFocus($(`#card-${S.focusIndex}`) || $("#card-add"));
      else if (f && (f.dataset.stream !== undefined || f.id === "recent-all")) NAV.setFocus($("#btn-connect") || $(`#card-${S.focusIndex}`));
      else if (f && f.closest("#games")) NAV.setFocus($(`#card-${S.focusIndex}`)); },
    onAction: (a, el) => {
      // PS5: Triangle jumps focus to the Settings gear; Cross then opens it.
      if (a === "triangle") { NAV.setFocus($("#gear-icon")); return true; }
      if (a === "square" && el && el.classList.contains("card") && el.dataset.index !== "add") { openOptions(+el.dataset.index); return true; }
      // v2.3: Square on a game: its options; on Console home: the console's.
      if (a === "square" && el && el.dataset.game !== undefined) { openGameOptions(S.focusIndex, el.dataset.game); return true; }
      if (a === "square" && el && el.id === "btn-connect" && el.closest("#games")) { openOptions(S.focusIndex); return true; }
      // L1 / R1: the previous or next console, from anywhere on its row.
      if ((a === "l1" || a === "r1") && S.cfg && S.cfg.consoles.length > 1) {
        const n = S.cfg.consoles.length, i = (S.focusIndex + (a === "r1" ? 1 : n - 1)) % n, card = $(`#card-${i}`);
        if (card) { updateHero(card); const t = $("#btn-connect"); NAV.setFocus(el && el.closest("#games") && t ? t : card); }
        return true;
      }
      if (a === "options" && S.platform === "androidtv") return true; // a TV app is always full screen
      if (a === "options") { if (S.cfg) setFullscreen(!S.cfg.fullscreen).then(() => NAV.renderPrompts()); return true; }
      return false;
    },
  };
  $("#gear-icon").addEventListener("confirm", () => openSettings());
  $("#fs-icon").addEventListener("confirm", () => S.cfg && setFullscreen(!S.cfg.fullscreen));

  // ------------------------------------------------------- stream settings
  const codecLabel = (c) => ({ h264: "H.264", h265: "HEVC", h265_hdr: "HEVC HDR" })[c] || c;
  // PSRelay's engine streams everything; chiaki-ng only pairs consoles.
  // The Streaming page (v1.42, v1.88): Quality first, the few rows players
  // change often, then Picture tuning (an expander) for everything else.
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
    custom: "Your own mix, set under Picture tuning. Try a preset: Custom brings your mix back.",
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
  // Recovery, Frame generation), which stay rows of their own under Picture
  // tuning. A mix that matches no mode is Custom and is kept while the
  // player tries a mode (config custom_lag), as the Quality presets do.
  const LAG_KEYS = ["competitive", "balanced", "smooth"];
  const LAG_NAMES = { competitive: "Lowest lag", balanced: "Balanced", smooth: "Smoothest", custom: "Custom" };
  const LAG_HELP = {
    competitive: "Each frame the moment it's ready: about 20 ms sooner than Balanced, but fast motion can tear. For shooters and fighting games.",
    balanced: "No tearing, a steady rhythm on an uneven network, glitches hidden. Right for most games.",
    smooth: "Adds frame generation (30 fps moves like 60) and stronger glitch hiding, for slower games. About 17 ms more lag at 30 fps.",
    custom: "Your own mix, set under Picture tuning. Try a mode: Custom brings your mix back.",
  };
  const LAG_SHORT = {
    competitive: "About 20 ms sooner, but fast motion can tear.",
    balanced: "No tearing, steady rhythm, glitches hidden.",
    smooth: "30 fps moves like 60, about 17 ms more lag.",
    custom: "Your own mix, set under Picture tuning.",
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
  const STREAM_ROWS = [
    // v1.88 (UX laws: Hick, Miller, progressive disclosure): one Quality choice up front,
    // the rest one step down under Picture tuning. Sound and controller rows live in Controller & Sound.
    { key: "preset", label: "Quality", get help() { return PRESET_HELP[presetOf()]; }, kind: "seg", get options() { return [...PRESET_KEYS.map((k) => [k, PRESET_NAMES[k]]), ...(presetOf() === "custom" || hasMix() ? [["custom", "Custom"]] : [])]; } },
    { key: "fps", label: "Frame rate", help: "60 for smooth motion. 30 gives each frame twice the data at the same bitrate: clearer in motion, less smooth", kind: "seg", options: [[30, "30"], [60, "60"]] },
    { key: "codec", label: "Video codec", help: "HEVC looks sharper at the same bitrate. HDR needs an HDR screen.", kind: "seg", options: [["h264", "H.264"], ["h265", "HEVC"], ["h265_hdr", "HEVC HDR"]] },
    { pc: true, key: "hdr", label: "HDR output", help: "With HEVC HDR: Auto sends HDR to your screen when Windows' Use HDR is on for it, toned to its brightness. Off (or an SDR screen) converts HDR to SDR so it never looks washed out.", short: "Auto sends HDR when Windows' Use HDR is on.", kind: "seg", options: [["auto", "Auto"], ["off", "Off"]], when: () => S.cfg && S.cfg.stream.codec === "h265_hdr" },
    { key: "fit", label: "Picture fit", help: "Fit keeps the true shape, and shows 1080p pixel for pixel on a screen only a little larger (sharpest). Stretch fills the whole screen: a little too tall and softer on a 16:10 laptop.", short: "Fit keeps the true shape. Stretch fills the screen.", kind: "seg", options: [["fit", "Fit"], ["stretch", "Stretch"]] },
    // v1.95 (UX laws: Hick, Tesler, Jakob: named latency modes are familiar; Occam: Lowest lag moved under Picture tuning, one row each).
    { pc: true, key: "lag_mode", label: "Latency mode", get help() { return LAG_HELP[lagOf()]; }, get short() { return LAG_SHORT[lagOf()]; }, kind: "seg", get options() { return [...LAG_KEYS.map((k) => [k, LAG_NAMES[k]]), ...(lagOf() === "custom" || hasLagMix() ? [["custom", "Custom"]] : [])]; } },
    { pc: true, key: "hwcheck", label: "Recommended settings for this PC", help: "Tests your graphics chip and your connection to the PS5, then suggests settings. You choose whether to use them.", kind: "check" },
    { kind: "expander", key: "tune", label: "Picture tuning", help: "Resolution, bitrate, upscaling, sharpening, colour, recovery and lag, one by one." },
    { key: "resolution", label: "Stream resolution", help: "What the PS5 sends. 1080p is the most a PS5 streams, to any app. For a 2K picture, use Upscale to.", kind: "seg", options: [[720, "720p"], [1080, "1080p"]], adv: "tune" },
    { key: "bitrate_mbps", get label() { return S.cfg && S.cfg.stream.bitrate_auto ? "Bitrate (at most)" : "Bitrate"; }, get help() { return S.cfg && S.cfg.stream.bitrate_auto ? "Auto bitrate never asks for more than this. Higher is sharper: the PS5 takes up to 100 Mbps and spends it in busy scenes, if your connection carries it." : "Higher is sharper: the PS5 takes up to 100 Mbps and spends it in busy scenes. Lower it if the picture breaks up."; }, kind: "range", values: BITRATE_STEPS, fmt: (v) => `${v} Mbps`, adv: "tune" },
    { key: "bitrate_auto", label: "Auto bitrate", help: "Learns the highest bitrate your connection holds, per console, at home and through PSN: a drop steps it down 5 Mbps for the reconnect, long clean streams step it back up. Never above the Bitrate setting, never below 15.", short: "Learns the most your connection holds, per console.", kind: "seg", options: [[false, "Off"], [true, "On"]], adv: "tune" },
    { pc: true, key: "upscale_to", label: "Upscale to", help: "Upscales the PS5's 1080p to 2K with FSR, never larger than your screen: on a smaller screen it upscales to the screen's size, the most it can show. Steps down by itself if your graphics chip can't keep up.", short: "Upscales the PS5's 1080p with FSR.", kind: "seg", options: [["screen", "Screen"], ["1440", "2K"]], adv: "tune" },
    { pc: true, key: "upscale", label: "Sharpening & scaling", help: "FSR 1.0 is AMD's upscaler and sharpener: the crispest. Steps down by itself on a slow graphics chip.", short: "FSR is AMD's upscaler and sharpener: the crispest.", kind: "seg", options: [["off", "Off"], ["sharp", "Sharp"], ["enhanced", "Enhanced"], ["fsr", "FSR 1.0"]], adv: "tune" },
    { pc: true, key: "fsr_sharpness", label: "FSR strength", help: "Stronger shows more detail, but also more compression blocks.", kind: "range", values: [0, 0.2, 0.5, 1, 1.5, 2], fmt: (v) => ({ 0: "Strongest", 0.2: "Strong (AMD default)", 0.5: "Medium", 1: "Light", 1.5: "Lighter", 2: "Lightest" })[v] ?? String(v), when: isFsr, adv: "tune" },
    { pc: true, key: "fsr_denoise", label: "FSR grain filter", help: "On keeps grain and compression noise soft. Off sharpens everything.", kind: "seg", options: [[false, "Off"], [true, "On"]], when: isFsr, adv: "tune" },
    { tv: true, key: "upscale", label: "Sharpening & scaling", help: "FSR 1.0, AMD's upscaler and sharpener as on Windows, upscales to your TV's resolution. Standard leaves it to the TV box.", short: "FSR is AMD's upscaler and sharpener: the crispest.", kind: "seg", get options() { const u = S.cfg && S.cfg.stream.upscale; return [[u === "fsr" ? "sharp" : u || "sharp", "Standard"], ["fsr", "FSR 1.0"]]; }, adv: "tune" },
    { tv: true, key: "upscale_to", label: "Upscale to", help: "The size FSR builds the picture at, never larger than your TV.", short: "Upscales the PS5's 1080p with FSR.", kind: "seg", options: [["screen", "Screen"], ["1440", "2K"]], when: isFsr, adv: "tune" },
    { tv: true, key: "fsr_sharpness", label: "FSR strength", help: "Stronger shows more detail, but also more compression blocks.", kind: "range", values: [0, 0.2, 0.5, 1, 1.5, 2], fmt: (v) => ({ 0: "Strongest", 0.2: "Strong (AMD default)", 0.5: "Medium", 1: "Light", 1.5: "Lighter", 2: "Lightest" })[v] ?? String(v), when: isFsr, adv: "tune" },
    { tv: true, key: "fsr_denoise", label: "FSR grain filter", help: "On keeps grain and compression noise soft. Off sharpens everything.", kind: "seg", options: [[false, "Off"], [true, "On"]], when: isFsr, adv: "tune" },
    { pc: true, key: "hdr_sdr", label: "On a screen without HDR", help: "With HEVC HDR on a screen where Windows' Use HDR is off. Ask for SDR gives the brightest picture. Keep 10-bit still asks the PS5 for HDR and converts it here: more detail in dark scenes, a little less punch.", short: "Keep 10-bit: more detail in dark scenes.", kind: "seg", options: [["sdr", "Ask for SDR"], ["10bit", "Keep 10-bit"]], when: () => S.cfg && S.cfg.stream.codec === "h265_hdr", adv: "tune" },
    { pc: true, key: "color", label: "Picture colour", help: "Accurate is exactly what the PS5 sends. Vivid adds a little colour and contrast.", kind: "seg", options: [["accurate", "Accurate"], ["vivid", "Vivid"]], adv: "tune" },
    { pc: true, key: "recovery", label: "Recovery", help: "Hides glitches: keeps the last good picture while frames are damaged, instead of showing smears.", short: "Hides glitches by keeping the last good picture.", kind: "seg", options: [["off", "Off"], ["smart", "On"], ["strong", "Strong"]], adv: "tune" },
    { tv: true, key: "recovery", label: "Recovery", help: "Hides glitches: keeps the last good picture for a moment after a loss, instead of showing smears.", short: "Hides glitches by keeping the last good picture.", kind: "seg", options: [["off", "Off"], ["smart", "On"], ["strong", "Strong"]], adv: "tune" },
    { pc: true, key: "overlay", label: "Performance overlay", help: "Live numbers in the corner of the stream. Also in the Control Center.", kind: "seg", options: [["off", "Off"], ["top", "Top line"], ["side", "Side"]], adv: "tune" },
    // v1.94 (UX laws: Kano and default effect: a delighter, off by default; Jakob: a familiar name for it; the cost said up front).
    { pc: true, key: "present", label: "Lowest lag", help: "On shows each frame the moment it's ready (about 20 ms sooner here) but can tear in fast motion.", short: "About 20 ms sooner, but fast motion can tear.", kind: "seg", options: [["smooth", "Off"], ["immediate", "On"]], adv: "tune" },
    { pc: true, key: "frame_gen", label: "Frame generation", help: "Shows a blended picture between the PS5's frames, so 30 fps moves like 60 on a 60 Hz screen. Each frame shows half a frame later (about 17 ms at 30 fps), and fast motion can look a little doubled. Needs a screen at least twice the frame rate.", short: "Blends in-between pictures: 30 fps moves like 60.", kind: "seg", options: [["off", "Off"], ["linear", "On"]], adv: "tune" },
    { pc: true, key: "pacing", label: "Frame pacing", help: "Adaptive evens out an uneven network with a little buffering. Only used in Smooth mode.", kind: "seg", options: [["adaptive", "Adaptive"], ["low_latency", "Off"]], adv: "tune" },
    { pc: true, key: "boost", label: "Priority boost", help: "Game priority for the stream's threads. Leave on unless another program misbehaves.", kind: "seg", options: [[false, "Off"], [true, "On"]], adv: "tune" },
    { pc: true, key: "latency_test", label: "Latency test", help: "For measuring lag: a square in the corner of the stream lights while you hold a button, PSRelay times each press until the PS5's answer is on screen, and saves per-frame timings with the logs. Leave off to play.", short: "Times each press until the PS5's answer is on screen.", kind: "seg", options: [[false, "Off"], [true, "On"]], adv: "tune" },
  ];
  const ADV_ROWS = [
    { group: "root", key: "lan_search", label: "Look for consoles on this network", help: "PSRelay sends a short discovery message to the devices on your home network to find PS5s, the way Sony's Remote Play app does. Nothing leaves your network. Off: only consoles you add, and PSN.", short: "Finds PS5s on your home network, like Sony's app.", kind: "seg", options: [["no", "Off"], ["yes", "On"]] },
    { pc: true, group: "stream", key: "wifi_mode", label: "Wi-Fi mode", help: "While you stream, Windows stops scanning for other networks in the background (each scan briefly takes the adapter off your network: a hitch about once a minute) and puts the adapter in media-streaming mode. Undone automatically when the stream ends. No effect on a cable.", short: "Stops Windows' Wi-Fi scans, which cause a hitch a minute.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, group: "stream", key: "hw_decoder", label: "Video decoder", help: "Hardware decodes on the graphics chip with Vulkan Video, straight into the picture with no extra copy. Software is a last resort for driver problems.", short: "Hardware decodes on the graphics chip. Software is a fallback.", kind: "seg", options: [["auto", "Hardware"], ["none", "Software"]] },
    { pc: true, group: "stream", key: "mtu", label: "Network MTU", help: "Lower (e.g. 1450) stops packet fragmentation on some routers or VPNs. Needs admin; resets on reboot.", kind: "range", values: [null, 1400, 1410, 1420, 1430, 1440, 1450, 1460, 1470, 1480, 1490, 1500], fmt: (v) => (v == null ? "Auto" : String(v)), adv: "netadv" },
    { pc: true, group: "watchdog", key: "stall_timeout_s", label: "Stall detection", help: "Reconnect when no video arrives for this long.", kind: "range", min: 2, max: 10, step: 1, fmt: (v) => `${v} s`, adv: "netadv" },
    { pc: true, group: "watchdog", key: "handshake_timeout_s", label: "Connection timeout", help: "How long to wait for the console to start streaming (waking from rest takes longer).", short: "How long to wait for the console to start streaming.", kind: "range", min: 10, max: 60, step: 5, fmt: (v) => `${v} s`, adv: "netadv" },
    { pc: true, group: "watchdog", key: "max_recoveries", label: "Auto-reconnect attempts", help: "Within two minutes, before PSRelay stops trying.", kind: "range", min: 0, max: 5, step: 1, fmt: (v) => (v ? String(v) : "Off"), adv: "netadv" },
    { pc: true, kind: "expander", key: "netadv", label: "Timeouts and MTU", help: "Connection timeouts, reconnect attempts and MTU. The defaults suit most networks." },
    // Only when the built-in copy is missing (UX laws: Occam's razor).
    { pc: true, group: "root", key: "chiaki_path", label: "Pairing helper (chiaki-ng)", help: "", kind: "text", when: () => !S.chiakiBundled },
    { group: "root", key: "accent", label: "Colour", help: "Highlights, buttons and the animated background's light.", short: "Highlights and buttons.", kind: "swatch", options: Object.keys(THEME.ACCENTS).map((k) => [k, THEME.ACCENTS[k].name]) },
    { group: "root", key: "background", label: "Background", help: "", kind: "link" },
    { group: "root", key: "app_icon", label: "App icon", help: "The relay-switch mark in PSRelay's top bar, Settings and launch screen, and on Windows the window and taskbar icon. The PSRelay.exe file icon and the TV launcher icon stay Blueprint.", short: "The mark in the app and on the taskbar.", kind: "seg", options: [["blueprint", "Blueprint"], ["midnight", "Midnight"], ["paper", "Paper"]] },
    { group: "root", key: "on_start", label: "When PSRelay starts", help: "Connect: wakes the console you played last from rest mode and starts the stream, like pressing Connect yourself. You get 5 seconds to cancel with Circle.", short: "Connect wakes your last console and starts the stream.", kind: "seg", options: [["home", "Stay on home"], ["connect", "Connect"]] },
    { group: "root", key: "reduce_motion", label: "Reduce motion", help: "On swaps slides and zooms for plain fades and keeps the background still. Off follows your system's setting.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { group: "root", key: "menu_sounds", label: "Menu sounds", help: "A soft click when you move or choose in menus. Never during a stream.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, group: "root", key: "fullscreen", label: "Full screen", help: "Fill the whole screen with PSRelay, like a console. F11 switches it on a keyboard. Streams are always full screen.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, group: "action", key: "diagnostics", label: "Diagnostics report", help: "Everything needed to look into a problem, in one text file: versions, your PC and network, settings, recent streams and the logs. Keys, tokens and account IDs are removed. Saved to your Desktop and copied, ready to share.", short: "One text file with everything needed to look into a problem.", kind: "link" },
    { group: "update", key: "software_update", label: "Software update", help: "", kind: "update" },
    { pc: true, group: "update", key: "update_access", label: "Update access", help: "", kind: "token", when: () => !!(S.update.has_token || S.update.status === "error") },
    { group: "root", key: "logs_consent", label: "Share stream logs", help: "On: after each stream, its anonymised logs go to PSRelay's developer to find and fix problems. Off: nothing is sent, and logs waiting to be sent are deleted.", short: "Anonymised logs after each stream, to find and fix problems.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { group: "action", key: "reset", label: "Restore defaults", help: "Stream quality and recovery settings go back to PSRelay's defaults.", kind: "action" },
  ];

  function getVal(row) {
    if (row.group === "controls") return (S.cfg.controls || {})[row.key];
    if (row.group === "watchdog") return S.cfg.watchdog[row.key];
    if (row.key === "preset") return presetOf();
    if (row.key === "lag_mode") return lagOf();
    if (row.key === "accent") return S.cfg.accent || "blue";
    if (row.key === "background") return S.cfg.background || "animated";
    if (row.group === "root") return S.cfg[row.key] ?? (row.kind === "seg" ? row.options[0][0] : undefined);
    return S.cfg.stream[row.key];
  }
  function setVal(row, v) {
    if (row.key === "fullscreen") return setFullscreen(v);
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
    if (row.key === "accent" || row.key === "background" || row.key === "app_icon") { S.cfg[row.key] = v; THEME.apply(S.cfg); return save({ [row.key]: v }); }
    if (row.group === "controls") { S.cfg.controls = { ...(S.cfg.controls || {}), [row.key]: v }; return save({ controls: S.cfg.controls }); }
    if (row.group === "watchdog") S.cfg.watchdog[row.key] = v;
    else if (row.key === "logs_consent") { S.cfg.logs_consent = v; api.set_logs_consent(v).then((c) => { if (c) S.cfg = c; toast(v ? "Stream logs will be shared after each stream." : "Stream logs won't be shared, and any still waiting were deleted."); }); return; }
    else if (row.group === "root") { S.cfg[row.key] = v; if (row.key === "menu_sounds" && v) NAV.click("confirm"); if (row.key === "reduce_motion") THEME.apply(S.cfg); }
    else S.cfg.stream[row.key] = v;
    save(row.group === "root" ? { [row.key]: v } : null);
  }

  const firstSentence = (t) => { const m = /^.*?[.!?](?=\s|$)/.exec(t); return m ? m[0] : t; };
  function rowHtml(row, i, prefix) {
    if (row.kind === "header") return `<div class="row-head">${esc(row.label)}</div>`;
    const v = getVal(row);
    let value = "";
    if (row.kind === "range") {
      const txt = row.fmt(v);
      const pct = row.values ? row.values.indexOf(v) / (row.values.length - 1) : (v - row.min) / (row.max - row.min);
      value = `<span class="chev">‹</span>${row.key === "bitrate_mbps" ? `<span class="meter"><i style="transform:scaleX(${Math.max(0.02, pct)})"></i></span>` : ""}<span style="min-width:74px;text-align:right">${esc(txt)}</span><span class="chev">›</span>`;
    } else if (row.kind === "swatch") {
      value = `<span class="chev">‹</span><span class="swatches">${row.options.map(([k, name]) => `<span class="swatch ${k === v ? "on" : ""}" title="${name}" style="background:${THEME.ACCENTS[k].accent}"></span>`).join("")}</span><span style="min-width:62px;text-align:right">${esc(THEME.ACCENTS[v].name)}</span><span class="chev">›</span>`;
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
    } else if (row.kind === "link" || row.kind === "check") {
      value = `<span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "expander") {
      const open = S.more[row.key];
      value = `<span>${open ? "Hide" : "Show"}</span><span class="chev" style="opacity:.8;transform:rotate(${open ? -90 : 90}deg)">›</span>`;
    }
    let help = row.help;
    if (row.key === "chiaki_path") help = S.chiakiBundled ? "Used only to pair consoles on your network; streaming is PSRelay's own engine. Built in, nothing to install." : S.chiakiFound ? "Used only to pair consoles on your network (a separately installed chiaki-ng). Streaming is PSRelay's own engine." : "Pairing a console on your network needs PSRelay's built-in chiaki-ng, which is missing. Re-extract the PSRelay zip, or choose a chiaki.exe folder here.";
    if (row.key === "background") help = `${THEME.BACKGROUNDS[getVal(row)].name}. Choose from animated or still backgrounds.`;
    if (row.key === "software_update") help = `You have v${S.update.current || "?"}. PSRelay checks for new versions each time it starts.`;
    if (row.key === "update_access") help = "Only needed while PSRelay's GitHub repository is private: a read-only token lets the updater see new releases.";
    // v1.92 (field guide: cognitive load, line length): unfocused rows show
    // one complete short sentence (row.short, or the help's first sentence),
    // never a line cut off mid-word; the focused row shows all of it.
    const short = help && (row.short || firstSentence(help));
    const helpHtml = !help ? "" : short === help ? `<div class="help">${esc(help)}</div>`
      : `<div class="help"><span class="hs">${esc(short)}</span><span class="hf">${esc(help)}</span></div>`;
    return `<div class="row${S.picking && S.picking.id === `${prefix}-${i}` ? " picking" : ""}" data-focus ${row.kind === "range" || row.kind === "seg" || row.kind === "swatch" ? "data-stepper" : ""} id="${prefix}-${i}">
      <div><div class="label">${row.label}</div>${helpHtml}</div>
      <div class="value">${value}</div></div>`;
  }

  // Rows Cross enters (v2.11): more than two choices. A two-way switch still
  // flips on Cross, like a PS5 toggle.
  const picks = (row) => row.kind === "range" || row.kind === "swatch" || (row.kind === "seg" && row.options.length > 2);
  function endPick(cancel) {
    const p = S.picking; if (!p) return false;
    S.picking = null;
    if (cancel && getVal(p.row) !== p.orig) setVal(p.row, p.orig);
    rerender(p.prefix);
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
    if (nv !== v) { setVal(row, nv); return true; }
    return false;
  }

  // Rows that depend on another setting (FSR) or sit under an expander
  // (adv: "tune" = Picture tuning, adv: "netadv" = Network's Advanced).
  // Rows for a PC only (pc: true) aren't shown on Android TV (v1.65).
  // Rows for Android TV only (tv: true) aren't shown on Windows (v1.67).
  const rowShown = (row) => (!row.when || row.when()) && (!row.adv || S.more[row.adv]) && !(row.pc && S.platform === "androidtv") && !(row.tv && S.platform !== "androidtv");
  function renderList(container, rows, prefix) {
    rows = rows.filter(rowShown).filter((r, i, a) => r.kind !== "header" || (a[i + 1] && a[i + 1].kind !== "header"));
    const focusedId = NAV.top() && NAV.top().focused && NAV.top().focused.id;
    container.innerHTML =
      rows.map((r, i) => rowHtml(r, i, prefix)).join("");
    rows.forEach((row, i) => {
      const el = container.querySelector(`#${prefix}-${i}`);
      if (!el) return; // a section header
      el.addEventListener("step", (e) => { if (step(row, e.detail)) rerender(prefix); });
      el.addEventListener("confirm", async () => {
        if (row.kind === "text") {
          const v = await OSK.open({ layout: "text", value: getVal(row) || "", placeholder: "C:\\Program Files\\chiaki-ng" });
          if (v !== null) { setVal(row, v.trim()); rerender(prefix); }
        } else if (row.key === "background") {
          openBackgrounds();
        } else if (row.kind === "check") {
          openCheck();
        } else if (row.key === "diagnostics") {
          saveReport();
        } else if (row.kind === "expander") {
          S.more[row.key] = !S.more[row.key]; rerender(prefix);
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
          const v = await OSK.open({ layout: "pin", value: getVal(row) || "", placeholder: "Auto (leave empty)", max: 4 });
          if (v !== null) { const n = v === "" ? null : Math.max(576, Math.min(1500, +v)); setVal(row, n); rerender(prefix); }
        } else if (picks(row)) {
          // v2.11: Cross enters a row of choices (as on PS5) instead of
          // stepping it, so a stray press can't change a setting.
          if (S.picking && S.picking.id === el.id) S.picking = null;
          else S.picking = { id: el.id, row, orig: getVal(row), prefix };
          rerender(prefix);
        } else if (step(row, 1)) rerender(prefix);
      });
    });
    if (focusedId) { const el = container.querySelector(`#${focusedId}`); if (el) NAV.setFocus(el, { instant: true, silent: true }); }
  }
  const CTRL_ROWS = [
    { group: "action", key: "mapping", label: "Button mapping", help: "Choose a button, then press the one you want for it. Saved per controller.", kind: "mapping" },
    { kind: "header", label: "Sound" },
    { pc: true, key: "volume", label: "Volume", help: "The stream's sound on this PC. Also in the Control Center, while you play.", kind: "range", min: 0, max: 100, step: 5, fmt: (v) => `${v}%` },
    { pc: true, key: "mic", label: "Microphone", help: "Talk in party and game chat. The stream starts with the mic muted: press the DualSense's mic button, or Mic in the Control Center, to talk. Uses a DualSense's own mic when one is plugged in by USB, else Windows' default microphone. A headset avoids the game's sound echoing back.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, key: "mic_start", label: "Start with the mic", help: "Muted is how a PS5 starts. On: the mic is live as soon as the stream connects.", kind: "seg", options: [[false, "Muted"], [true, "On"]], when: () => S.cfg && S.cfg.stream.mic },
    { pc: true, kind: "header", label: "Controller" },
    { pc: true, key: "dualsense", label: "DualSense features", help: "With a DualSense connected when the stream starts: the game's haptics, adaptive triggers and light bar. Haptics play best over USB; over Bluetooth they become rumble. Other controllers always get plain rumble.", short: "Haptics, adaptive triggers and light bar from the game.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
    { pc: true, key: "motion", label: "Motion controls", help: "Sends the controller's gyro to the PS5, for games that aim or steer by tilting. Works with a DualSense, DualShock 4 or Switch Pro Controller.", kind: "seg", options: [[false, "Off"], [true, "On"]] },
  ];
  const pick = (keys) => keys.map((k) => ADV_ROWS.find((r) => r.key === k));
  const NET_ROWS = pick(["wifi_mode", "hw_decoder", "netadv", "mtu", "stall_timeout_s", "handshake_timeout_s", "max_recoveries"]);
  NAV.soundsOn = () => !!(S.cfg && S.cfg.menu_sounds);
  const LOOK_ROWS = pick(["accent", "background", "app_icon", "reduce_motion", "menu_sounds"]);
  const SYS_ROWS = pick(["diagnostics", "logs_consent", "software_update", "update_access", "reset"]);
  const ENG_ROWS = pick(["on_start", "lan_search", "chiaki_path"]);
  const LISTS = { ctrl: ["#ctrl-list", CTRL_ROWS], st: ["#stream-list", STREAM_ROWS], net: ["#net-list", NET_ROWS], sys: ["#sys-list", SYS_ROWS], look: ["#look-list", LOOK_ROWS], eng: ["#eng-list", ENG_ROWS] };
  function rerender(prefix) {
    if (prefix === "adv") { ["net", "sys"].forEach(rerender); renderConsolesPanel(); return; }
    if (prefix === "cons") return renderConsolesPanel();
    const [sel, rows] = LISTS[prefix];
    if ($(sel)) renderList($(sel), rows, prefix);
  }

  async function setFullscreen(on) {
    if (!api || !api.set_fullscreen) return;
    const r = await api.set_fullscreen(!!on);
    if (!r.ok) return toast(r.error, "warn");
    S.cfg = r.config;
    paintFs(); NAV.renderPrompts();
  }
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "F11") { ev.preventDefault(); if (S.cfg) setFullscreen(!S.cfg.fullscreen); }
  });

  let saveTimer = 0;
  function save(extra) {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      const res = await api.save_settings({ stream: S.cfg.stream, watchdog: S.cfg.watchdog, ...(extra || {}) });
      if (!res.ok) return toast(res.error, "warn");
      S.cfg = res.config;
      // v1.88 (UX laws: feedback loops): a short "Saved" tick on the row changed.
      const fr = NAV.top() && NAV.top().focused;
      if (fr && fr.classList.contains("row")) { fr.classList.remove("saved"); void fr.offsetWidth; fr.classList.add("saved"); clearTimeout(fr._savedT); fr._savedT = setTimeout(() => fr.classList.remove("saved"), 1600); }
      // Once per visit to Settings, not on every D-pad step.
      // v2.10: no toast here: it covered the row above, and the tick says it.
      updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
    }, 350);
  }
  // Asks first, then resets every stream and reconnect setting to what a new
  // install has (the defaults come from PSRelay itself, so new settings are
  // always included). Consoles, controls and appearance are kept.
  async function resetDefaults() {
    const ok = await askConfirm({
      title: "Restore default settings?",
      body: "Streaming and reconnect settings go back to how they were when PSRelay was installed. Your consoles, PSN sign-in, button mapping and appearance stay as they are.",
      yes: "Restore defaults",
    });
    if (!ok) return;
    const r = await api.restore_defaults();
    if (!r || !r.ok) return toast((r && r.error) || "Couldn't restore the defaults.", "warn");
    S.cfg = r.config; rerender("st"); rerender("adv");
    toast("Default settings restored");
  }

  // Asks before anything that can't be undone, on top of whatever dialog is
  // open. Cancel has focus first, so a stray Cross never confirms (the PS5's
  // own Power menu asks too). Resolves true only for the danger button.
  function askConfirm({ title, body, yes }) {
    const m = $("#modal-confirm");
    const under = [...document.querySelectorAll(".modal.show")].filter((x) => x !== m);
    return new Promise((resolve) => {
      const done = (ok) => { closeModal(m); under.forEach((x) => x.classList.remove("under")); resolve(ok); };
      m.innerHTML = `<h2>${esc(title)}</h2><p>${esc(body)}</p>
        <div class="actions"><span class="btn danger" data-focus id="cf-yes">${esc(yes)}</span><span class="btn" data-focus id="cf-no">Cancel</span></div>`;
      $("#cf-yes", m).addEventListener("confirm", () => done(true));
      $("#cf-no", m).addEventListener("confirm", () => done(false));
      under.forEach((x) => x.classList.add("under"));
      openModal(m, { prompts: [["cross", "Select"], ["circle", "Cancel"]], onBack: () => done(false), initial: "#cf-no" });
    });
  }

  // ------------------------------------------------------- settings page
  let curCat = "streaming";
  let lastRow = null; // the setting last focused, so Settings reopens on it
  const catEl = (c) => $(`.set-cat[data-cat="${c}"]`);
  function showCat(cat) {
    curCat = cat;
    document.querySelectorAll(".set-panel").forEach((p) => (p.hidden = p.dataset.panel !== cat));
    document.querySelectorAll(".set-cat").forEach((c) => c.classList.toggle("current", c.dataset.cat === cat));
    $(".set-panels").scrollTop = 0;
  }
  function firstInPanel() { return $(`.set-panel[data-panel="${curCat}"] [data-focus]`); }

  function renderConsolesPanel() {
    const box = $("#cons-list");
    if (!box || !S.cfg) return;
    const cons = S.cfg.consoles;
    const P0 = S.psn;
    const acct = `<div class="row" data-focus id="cp-psn"><div><div class="label">PlayStation account</div><div class="help">${P0.signed_in && P0.remote_ready === false ? `<span class="hs">Sign in once more to play through PSN.</span><span class="hf">Sign in once more to play through PSN, away from home. Your earlier sign-in is missing the PC ID PSN connections need.</span>` : P0.signed_in ? `<span class="hs">Used for pairing and playing away from home.</span><span class="hf">Used for pairing and for playing through PSN, away from home. You stay signed in.</span>` : "Sign in once on Sony's page. Pairing then needs only the code from your PS5."}</div></div><div class="value">${P0.busy ? "<span>Signing in…</span>" : P0.signed_in ? `<span class="badge-pill">Signed in as ${esc(P0.online_id)}</span>` : "<span>Sign in</span>"}<span class="chev" style="opacity:.8">›</span></div></div>`;
    box.innerHTML = acct + cons.map((c, i) => {
      const f = c.host ? S.found[c.host] : null;
      const pill = f ? (f.awake ? `<span class="badge-pill">On</span>` : `<span class="badge-pill warn">Rest mode</span>`) : "";
      return `<div class="row" data-focus id="cp-${i}"><div><div class="label">${esc(c.name)}</div><div class="help">${c.host ? `${esc(c.host)}, paired as “${esc(c.nickname)}”` : "Added from your PSN account, connects through PSN"}</div></div><div class="value">${pill}<span class="chev" style="opacity:.8">›</span></div></div>`;
    }).join("") +
      `<div class="row" data-focus id="cp-pair"><div><div class="label">Pair a new console</div><div class="help">Find your PS5, link it with the code it shows, done.</div></div><div class="value"><span class="chev" style="opacity:.8">›</span></div></div>` +
      `<div class="section-title" style="margin-top:26px">Start-up and home network</div><div class="list" id="eng-list"></div>`;
    cons.forEach((_, i) => $(`#cp-${i}`, box).addEventListener("confirm", () => openOptions(i)));
    $("#cp-pair", box).addEventListener("confirm", openAdd);
    $("#cp-psn", box).addEventListener("confirm", openPSN);
    rerender("eng");
    // Redrawn under the focus (e.g. a sign-in finishing): keep it on the same row.
    const L = NAV.top();
    if (L && L.root === $("#settings") && L.focused && !document.body.contains(L.focused) && L.focused.id) {
      const again = document.getElementById(L.focused.id);
      if (again) NAV.setFocus(again, { instant: true, silent: true });
    }
  }

  function openSettings(cat) {
    S.savedNoted = false;
    if (!S.cfg || NAV.top().root === $("#settings")) return; // (config not loaded yet: ignore)
    ["ctrl", "st", "net", "sys", "look"].forEach(rerender); renderConsolesPanel();
    showCat(cat || curCat);
    $("#settings").classList.add("show");
    NAV.push({
      root: $("#settings"),
      // Back where you left off (this session), or on the category.
      initial: lastRow && $(`.set-panel[data-panel="${curCat}"] #${lastRow}`) ? `#${lastRow}` : `.set-cat[data-cat="${curCat}"]`,
      prompts: (el) => el && el.classList.contains("set-cat")
        ? [["cross", "Open"], ["circle", "Back"]]
        // Left / Right change only a row with choices; a row that opens
        // something says so instead of offering a D-pad that does nothing.
        : el && S.picking && S.picking.id === el.id ? [["dpad", "Choose"], ["cross", "Done"], ["circle", "Cancel"]]
        : el && el.dataset.stepper !== undefined ? [["dpad", "Change"], ["cross", el.closest(".row") && el.querySelector(".seg") && el.querySelectorAll(".seg > span").length <= 2 ? "Switch" : "Choose"], ["l2r2", "Top / Bottom"], ["circle", "Back"]]
        : [["cross", "Open"], ["l2r2", "Top / Bottom"], ["circle", "Back"]],
      onFocus: (el) => {
        if (el.classList.contains("set-cat")) { if (el.dataset.cat !== curCat) showCat(el.dataset.cat); }
        else if (el.id) lastRow = el.id;
        if (S.picking && S.picking.id !== el.id) endPick(false); // moved away: keep the choice
      },
      onBack: () => {
        if (endPick(true)) return; // Circle while choosing: put the old value back
        const f = NAV.top().focused;
        if (f && !f.classList.contains("set-cat")) NAV.setFocus(catEl(curCat));
        else closeSettings();
      },
      onAction: (a, el) => {
        if (!el) return false;
        const inNav = el.classList.contains("set-cat");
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
    updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
    renderConsoles();
  }
  // Kept for callers elsewhere in this file.
  const openDrawer = () => openSettings();

  // ------------------------------------------------------------ modals
  function openModal(el, layer) {
    $("#modal-scrim").classList.add("show"); el.classList.add("show");
    // A notice never sits over a dialog (it covered the stream summary's corner).
    holdNotify();
    NAV.push({ root: el, ...layer });
  }
  function closeModal(el) {
    el.classList.remove("show");
    if (!document.querySelector(".modal.show")) $("#modal-scrim").classList.remove("show");
    if (NAV.top() && NAV.top().root === el) NAV.pop();
  }

  // Permission to look for consoles on the local network. Asked once (the
  // answer is saved, and Settings → Consoles & Pairing changes it), and again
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
      // a full page like the logs page, not a pop-up over a live home screen;
      // right after the logs page it's step 2 of the same setup.
      const steps = S.setupSteps && S.setupSteps.length > 1
        ? `<div class="psteps consent-steps">${S.setupSteps.map((n, i) => `<span class="pstep ${n === "Home network" ? "now" : i < S.setupSteps.indexOf("Home network") ? "done" : ""}"><b>${i + 1}</b>${n}</span>`).join("")}</div>`
        : `<div class="launch-kicker">Home network</div>`;
      m.innerHTML = `<div class="launch-body">${steps}<h2>Look for your PS5 on this network?</h2>
        <p class="clead">To find PlayStation consoles at home, PSRelay sends a short discovery message to the devices on your local network, the way Sony's Remote Play app does. Nothing leaves your network, and nothing is read from the other devices.</p>
        <p class="must" style="color:var(--text-2)">You can change this any time in Settings, Consoles &amp; Pairing. Without it, PSRelay connects to the consoles you add and through PSN.</p>
        <div class="actions"><span class="btn primary" data-focus id="lan-yes">Allow</span><span class="btn" data-focus id="lan-no">Not now</span></div></div>`;
      $("#lan-yes", m).addEventListener("confirm", () => done(true));
      $("#lan-no", m).addEventListener("confirm", () => done(false));
      openModal(m, { prompts: [["cross", "Select"], ["circle", "Not now"]], onBack: () => done(false) });
    });
  }

  // v1.89: "When PSRelay starts: Connect" (wake and connect on start).
  // A 5-second countdown first, so Circle can stop it (feedback loop, user
  // control); skipped when an update is waiting or there's nothing to connect to.
  function autoConnect() {
    const c = S.cfg.consoles[S.focusIndex];
    if (!c || S.connecting || !logsAnswered() || ["available", "downloading", "installing", "restarting"].includes(S.update && S.update.status)) return Promise.resolve();
    const m = $("#modal-autostart");
    return new Promise((resolve) => {
      let left = 5, timer = null;
      const done = (go) => { clearInterval(timer); closeModal(m); resolve(); if (go) connect(S.focusIndex); };
      m.innerHTML = `<div class="as-ring"><span id="as-left">${left}</span></div>
        <h2>Connecting to ${esc(c.name)}</h2>
        <p>PSRelay wakes it from rest mode if it's asleep. You can turn this off in Settings → Consoles and pairing.</p>
        <div class="actions"><span class="btn primary" data-focus id="as-go">Connect now</span><span class="btn" data-focus id="as-stay">Stay on home</span></div>`;
      $("#as-go", m).addEventListener("confirm", () => done(true));
      $("#as-stay", m).addEventListener("confirm", () => done(false));
      openModal(m, { prompts: [["cross", "Select"], ["circle", "Stay on home"]], onBack: () => done(false) });
      timer = setInterval(() => { left -= 1; const el = $("#as-left", m); if (el) el.textContent = left; if (left <= 0) done(true); }, 1000);
    });
  }

  // v1.87: the first page on first launch, shown once. v1.92 (field guide:
  // dark patterns; the user's choice of 9 Dec): a real choice. Share and
  // Don't Share look the same, PSRelay works either way, and Settings > System
  // changes it later. Circle doesn't pick an answer for the player.
  const logsAnswered = () => !!(S.cfg && (S.cfg.logs_answered || S.cfg.logs_consent));
  function askLogsConsent() {
    const m = $("#modal-consent");
    const tv = S.platform === "androidtv";
    const dev = tv ? "TV" : "PC";
    return new Promise((resolve) => {
      // v1.88 (UX laws: goal-gradient, common region, Miller, peak-end) and
      // v1.92: honest steps for the path this player is on: a new install
      // adds a PS5 next; an update with home consoles asks about the network.
      const ss = S.setupSteps = ["Stream logs", ...(!S.cfg || !S.cfg.consoles.length ? ["Add your PS5", "Play"] : S.cfg.lan_search === "ask" && S.cfg.consoles.some((c) => c.host) ? ["Home network"] : [])];
      const steps = ss.length < 2 ? `<div class="launch-kicker">Welcome to PSRelay</div>` : `<div class="psteps consent-steps">${ss.map((n, i) => `<span class="pstep ${i ? "" : "now"}"><b>${i + 1}</b>${n}</span>`).join("")}</div>`;
      m.innerHTML = `<div class="launch-body">
        ${steps}
        <h2>Share anonymous stream logs?</h2>
        <p class="clead">If you share them, PSRelay sends each stream's logs to its developer after the stream ends, so freezes, drops and slow connects can be studied and fixed.</p>
        <div class="cgrid">
          <div class="cbox"><h3>What's sent</h3><ul>
            <li>How the stream went: frame rate, bitrate, lost packets, round trip, reconnects and why it ended</li>
            <li>Your PSRelay settings, which ones you changed and the menu buttons you pressed${tv ? ", plus the first press of each controller button in a stream" : ""}</li>
            <li>This ${dev}'s hardware, network type (cable or Wi-Fi) and ${tv ? "Android" : "Windows"} version</li>
            <li>The app's technical log lines from that stream</li></ul></div>
          <div class="cbox safe"><h3>What's removed first, on this ${dev}</h3><ul>
            <li>Your PSN account, sign-in tokens and console keys</li>
            <li>Console names, this ${dev}'s name${tv ? "" : " and your Windows user name"}</li>
            <li>IP addresses, MAC addresses and email addresses</li></ul></div>
          <div class="cbox"><h3>When and where</h3><ul>
            <li>After a stream ends. Never while you're streaming</li>
            <li>A GitHub repository kept by PSRelay's developer. Its upload key is inside the app, so someone who takes the app apart could read these logs too</li>
            <li>This ${dev} is known only by a random ID</li></ul></div>
        </div>
        <p class="must">PSRelay works the same either way. You can change this any time in Settings, System.</p>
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

  function openOptions(index) {
    const c = S.cfg.consoles[index];
    const m = $("#modal-options");
    // Connect via: Automatic, Home network (needs a console paired on it) or PSN.
    const routes = c.host ? [["auto", "Automatic"], ["home", "Home network"], ["psn", "PSN"]] : [["auto", "Automatic"], ["psn", "PSN"]];
    const routeHelp = {
      auto: "Looks for it on your home network first, then connects through PSN if it isn't there.",
      home: "Only on your home network. Never goes through PSN.",
      psn: "Always through PSN, from anywhere. Skips the search on your home network, so it connects sooner away from home.",
    };
    const cur = routes.some(([k]) => k === c.route) ? c.route : "auto";
    m.innerHTML = `<h2>${esc(c.name)}</h2><p>${c.host ? `${esc(c.host)}, paired as “${esc(c.nickname)}”` : "Added through PSN"}</p>
      <div class="list" style="margin:14px 0 4px"><div class="row" data-focus data-stepper id="opt-route"><div><div class="label">Connect via</div><div class="help" id="opt-route-help">${routeHelp[cur]}</div></div>
        <div class="value"><span class="chev" style="opacity:.8">‹</span><span id="opt-route-val">${routes.find(([k]) => k === cur)[1]}</span><span class="chev" style="opacity:.8">›</span></div></div></div>
      <div class="actions"><span class="btn primary" data-focus id="opt-connect">Connect</span><span class="btn" data-focus id="opt-cancel">Cancel</span><span class="btn danger" data-focus id="opt-remove">Remove</span></div>`;
    const routeRow = $("#opt-route", m);
    const step = async (dir) => {
      const i = routes.findIndex(([k]) => k === (S.cfg.consoles[index].route || "auto"));
      const next = routes[(Math.max(0, i) + dir + routes.length) % routes.length][0];
      S.cfg = await api.set_console_route(index, next);
      $("#opt-route-val", m).textContent = routes.find(([k]) => k === next)[1];
      $("#opt-route-help", m).textContent = routeHelp[next];
      renderConsoles();
    };
    routeRow.addEventListener("confirm", () => step(1));
    routeRow.addEventListener("step", (e) => step(e.detail < 0 ? -1 : 1));
    $("#opt-connect", m).addEventListener("confirm", () => { closeModal(m); connect(index); });
    $("#opt-remove", m).addEventListener("confirm", async () => {
      const ok = await askConfirm({ title: `Remove ${c.name}?`, body: `To play on it from ${here()} again, you'll need to add it again.`, yes: "Remove" });
      if (!ok) return;
      S.cfg = await api.remove_console(index); S.focusIndex = 0; closeModal(m); renderConsoles(); toast(`Removed ${c.name}`);
    });
    $("#opt-cancel", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["dpad", "Change"], ["cross", "Select"], ["circle", "Back"]], onBack: () => closeModal(m) });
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
    openModal(m, { prompts: () => mapPrompts(), onBack: () => closeMapping(), onFocus: (el) => mapFocus(el),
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
  function mapCall(k) {
    const r = MAP.info.rows.find((x) => x.key === k);
    if (!r) return [];
    const send = r.custom ? ` ${ARROW_SVG} ${r.sends ? PADFIG.glyph(r.sends, esc(r.sends_label)) : esc(r.sends_label)}` : "";
    return [[k, "", `${mapName(k, r.label)}${send}`]];
  }
  const mapOff = () => ["ps", ...MAP.info.rows.filter((r) => r.locked && r.key !== "ps").map((r) => r.key)];
  function mapDrawing(k) {
    const changed = MAP.info.rows.filter((r) => r.custom).map((r) => r.key);
    return PADFIG.draw({ on: k, changed, off: mapOff(), calls: k ? mapCall(k) : [], family: MAP.info.family });
  }
  function renderMapping() {
    const m = $("#modal-map");
    const I = MAP.info || {};
    if (!I.connected) {
      m.classList.add("nodraw");
      m.innerHTML = `<div class="mp-head"><h2>Button mapping</h2></div><div class="mp-empty">${PADFIG.draw({})}<h2>Connect the controller you want to set up</h2><p>Plug it in or pair it with Bluetooth, then open this page again.</p></div>`;
      if (NAV.top() && NAV.top().root === m) NAV.renderPrompts();
      return;
    }
    const draws = mapDraws();
    m.classList.toggle("nodraw", !draws);
    const changedN = I.rows.filter((r) => r.custom).length;
    const ask = MAP.listening ? `Press the button you want to change<small>${draws ? "Any button counts, the D-pad and shoulders too." : "No drawing for this controller yet, so the list does the pointing."}${document.body.classList.contains("androidtv") ? " The remote's Back button leaves." : ""}</small>`
      : MAP.found ? `${esc(mapLabel(MAP.found))}<small>Cross chooses what it sends. Square finds another button.</small>`
      : `Pick a button<small>Square, then press the button you want to change.</small>`;
    const note = MAP.note ? `<div class="mp-note">${MAP.note}</div>` : "";
    m.innerHTML = `<div class="mp-head"><h2>Button mapping</h2><span class="mp-count">${esc(I.name)}${changedN ? `, ${changedN} changed` : ", default layout"}</span></div>
      ${draws ? `<div class="mp-stage"><div class="mp-ask">${ask}${note}</div>${mapDrawing(MAP.found)}</div>` : ""}
      <div class="mp-side">${draws ? "" : `<div class="mp-ask" style="margin-top:0">${ask}${note}</div>`}<div class="mp-listhead"><span>Button</span><span></span><span>Sends</span><span></span></div>
      <div class="mp-rows" data-scroll-col>${mapRows()}</div>
      ${I.customised ? `<span class="btn" data-focus id="mp-reset">Restore default layout</span>` : ""}</div>`;
    I.rows.forEach((r) => { const el = $(`#mp-${r.key}`, m); if (el && !r.locked) el.addEventListener("confirm", () => mapPick(r.key)); });
    const reset = $("#mp-reset", m);
    if (reset) reset.addEventListener("confirm", async () => {
      if (!(await askConfirm({ title: "Restore the default layout?", body: "Every button on this controller goes back to its own job.", yes: "Restore" }))) return;
      const r = await api.reset_mapping(); if (!r.ok) return toast(r.error, "warn");
      MAP.info = r.info; MAP.found = null; renderMapping(); toast("Default layout restored");
    });
    if (NAV.top() && NAV.top().root === m) {
      // While listening nothing is focused: the next press picks the row.
      const want = MAP.listening ? null : (MAP.found && $(`#mp-${MAP.found}`, m)) || (MAP.last && $(`#mp-${MAP.last}`, m)) || m.querySelector(".mp-row[data-focus]");
      if (want) NAV.setFocus(want, { instant: true, silent: true });
      else if (NAV.top().focused) { NAV.top().focused.classList.remove("focused"); NAV.top().focused = null; }
      NAV.renderPrompts();
    }
  }
  // Focus on a row lights that button on the drawing (the list and the pad agree).
  function mapFocus(el) {
    const k = el && el.dataset && el.dataset.key;
    // The last button you can pick: show the rows after it too (PS and the touchpad on a TV can't take focus).
    const list = el && el.closest && el.closest(".mp-rows");
    if (list && el === [...list.querySelectorAll(".mp-row[data-focus]")].pop()) list.scrollTop = list.scrollHeight;
    if (!k || MAP.listening || k === MAP.found || !mapDraws()) return;
    MAP.found = k;
    const stage = $("#modal-map .mp-stage");
    if (stage) { stage.querySelector(".pf").outerHTML = mapDrawing(k); const a = stage.querySelector(".mp-ask"); if (a && !MAP.listening) a.innerHTML = `${esc(mapLabel(k))}<small>Cross chooses what it sends. Square finds another button.</small>`; }
  }
  async function mapFound(e) {
    MAP.listening = false;
    if (!$("#modal-map").classList.contains("show")) return;
    // The press may come from another controller than the one shown: show the one pressed.
    const info = await api.controller_info(); if (info && info.connected) MAP.info = info;
    if (!$("#modal-map").classList.contains("show")) return;  // left the page during that wait: don't listen again
    if (!e.button) {
      // PS (or an input this pad's layout doesn't name) can't be changed: say so and keep listening.
      MAP.note = e.reason === "ps" ? (S.platform === "androidtv" ? `${PADFIG.glyph("ps", "PS")} PS belongs to the TV, so it can't change here. Press another button.` : `${PADFIG.glyph("ps", "PS")} PS stays as it is, so it always reaches the console. Press another button.`) : "PSRelay can't change that input. Press another button.";
      MAP.listening = true;  // still listening: the note stays and no row takes focus
      renderMapping();
      api.find_button().then((r) => { if (!r.ok) { MAP.listening = false; toast(r.error, "warn"); renderMapping(); } });
      return;
    }
    MAP.found = e.button; MAP.last = e.button; MAP.note = "";
    renderMapping();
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
      return c.length ? `<div class="mp-grp">${g}</div><div class="mp-grid">${c.map((k) => `<div class="mp-chip" data-focus data-send="${k}" id="mpc-${k}" aria-label="${esc(mapLabel(k))}${row.sends === k ? ", now" : ""}">${mapName(k, mapLabel(k))}${row.sends === k ? '<span class="now">now</span>' : ""}</div>`).join("")}</div>` : ""; }).join("");
    side.innerHTML = `<div class="mp-pick-title">What should ${esc(row.label)} send?</div><p style="margin:0 0 12px;font-size:var(--fs-2)" id="mp-swapnote"></p><div class="mp-pick" data-scroll-col>${choices}</div>`;
    const pick = $(".mp-pick", side);
    const preview = (t) => {
      const o = owner(t); const mate = o && o.key !== key ? o.key : null;
      // No owner: a job no key here can press (PS or the touchpad on a TV), so the old one goes to no button.
      $("#mp-swapnote").textContent = mate ? `${o.label} takes ${row.label}'s old job, so nothing is lost.` : t === row.sends ? `${row.label} sends this now.` : !o ? `No button sends ${mapLabel(row.sends)} then.` : "";
      const stage = $(".mp-stage", m);
      if (stage) stage.querySelector(".pf").outerHTML = PADFIG.draw({ on: key, mate, off: mapOff(), family: MAP.info.family, calls: [[key, "", mapName(key, row.label)], ...(mate ? [[mate, "mate", `${PADFIG.glyph(mate, esc(o.label))} <small>gets ${esc(row.label)}'s job</small>`]] : [])] });
    };
    pick.querySelectorAll(".mp-chip").forEach((c) => c.addEventListener("confirm", async () => {
      const r = await api.assign_button(key, c.dataset.send);
      if (!r.ok) return toast(r.error, "warn");
      MAP.info = r.info; NAV.pop(); renderMapping();
      const now = MAP.info.rows.find((x) => x.key === key);
      toast(now && now.custom ? `${now.label} now sends ${now.sends_label}` : `${row.label} is back to its own job`);
    }));
    NAV.push({ root: pick, prompts: [["dpad", "Move"], ["cross", "Choose"], ["circle", "Cancel"]], onBack: () => { NAV.pop(); renderMapping(); }, onFocus: (el) => preview(el.dataset.send) });
    NAV.setFocus($(`#mpc-${row.sends || key}`, pick) || pick.querySelector("[data-focus]"), { instant: true });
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
      $("#ph-steps", m).innerHTML = steps.map((s, i) => `<li class="${i < at ? "done" : i === at ? "now" : ""}"><span class="n">${i < at ? "✓" : i + 1}</span>${s}</li>`).join("");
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
    PHONE.timer = setInterval(async () => {
      let st; try { st = await api.psn_phone_state(); } catch { return; }
      if (st.state === "done" || st.state === "stopped") { clearInterval(PHONE.timer); PHONE.timer = null; if (m.classList.contains("show")) closeModal(m); return; }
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
        <div class="actions"><span class="btn primary" data-focus id="ps-copy">Copy account ID</span><span class="btn danger" data-focus id="ps-out">Sign out</span><span class="btn" data-focus id="ps-close">Close</span></div>`;
      $("#ps-copy", m).addEventListener("confirm", async () => { try { await navigator.clipboard.writeText(P0.account_id); toast("Account ID copied"); } catch { toast("Couldn't copy. Select the ID above instead.", "warn"); } });
      $("#ps-out", m).addEventListener("confirm", async () => {
        if (!(await askConfirm({ title: "Sign out of PlayStation Network?", body: "To play through PSN or pair a console again, you'll sign in again on Sony's page.", yes: "Sign out" }))) return;
        S.psn = await api.psn_sign_out(); closeModal(m); renderConsolesPanel(); paintStatuses(); toast("Signed out of PlayStation Network"); });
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
        S.psn = { ...S.psn, busy: true }; renderConsolesPanel();
        if (!r.phone) toast("Sign in on Sony's page. PSRelay finishes by itself.", "info", 6000);
      });
    }
    $("#ps-close", m).addEventListener("confirm", () => closeModal(m));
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

  function openAdd() {
    const withPsn = S.chiakiFound && !S.psn.signed_in;
    Object.assign(P, { step: !S.chiakiFound ? "engine" : withPsn ? "psn" : "find", withPsn, found: [], host: "", name: "", pin: "", msg: "", viaPsn: false, codePath: false });
    $("#pair").classList.add("show"); holdNotify();
    NAV.push({ root: $("#pair"), prompts: [["cross", "Select"], ["circle", "Back"]], onBack: pairBack });
    renderPair();
    if (P.step === "find") scan();
  }
  function closePair() {
    clearInterval(P.watch);
    $("#pair").classList.remove("show");
    if (NAV.top().root === $("#pair")) NAV.pop();
    renderConsoles(); if ($("#settings").classList.contains("show")) renderConsolesPanel();
  }
  function pairBack() {
    // Signed in by now: the sign-in step would only send you straight on
    // again (and scan again), so Back from Find leaves pairing.
    const order = P.withPsn && !S.psn.signed_in ? ["psn", "find", "link", "pair"] : ["find", "link", "pair"];
    const i = order.indexOf(P.step);
    if (i > 0 && P.step !== "pair") { P.step = order[i - 1]; P.msg = ""; renderPair(); }
    else closePair();
  }
  function go(step) { P.step = step; P.msg = ""; renderPair(); }

  async function scan() {
    const allowed = await askLanSearch(true);
    P.scanning = true; renderPair();
    try { P.found = allowed ? await api.discover(true) : []; } catch { P.found = []; }
    P.account = [];
    if (S.psn.signed_in && api.psn_consoles) {
      try { const r = await api.psn_consoles(); P.account = (r.consoles || []).filter((c) => !P.found.some((f) => f.name === c.name)); } catch {}
    }
    P.scanning = false;
    if (P.step === "find") renderPair();
  }

  function renderPair() {
    const el = $("#pair-body");
    if (P.step === "psn" && S.psn.signed_in) { P.step = "find"; setTimeout(scan, 0); } // signed in: carry on
    const steps = pairSteps();
    const idx = steps.findIndex(([k]) => k === P.step);
    $("#pair-steps").innerHTML = steps.map(([k, t], i) => `<span class="pstep ${i < idx ? "done" : i === idx ? "now" : ""}"><b>${i < idx ? "✓" : i + 1}</b>${t}</span>`).join("") +
      (steps.length < pairSteps.full() && !P.viaPsn ? `<span class="pstep alt-path">Pairing with a link code adds 2 steps</span>` : "");
    const paired = new Set(S.cfg.consoles.map((c) => c.host));
    let html = "";
    if (P.step === "psn") {
      html = `<h2>Sign in to PlayStation Network</h2>
        <p class="lead">Recommended. With your PSN account, PSRelay pairs your PS5 by itself and you can also play it away from home. You sign in once, on Sony's own page; PSRelay never sees your password.</p>
        <div class="actions"><span class="btn primary" data-focus id="pn-sign">${S.psn.busy ? "Waiting for Sony's page…" : "Sign in"}</span><span class="btn" data-focus id="pn-skip">Use a link code instead</span></div>
        ${S.psn.busy ? `<p class="lead" style="font-size:var(--fs-2);margin-top:20px">Finish signing in on Sony's page. PSRelay carries on by itself.</p>` : ""}
        <div class="next-tile"><div class="db-label">What happens next</div><ol><li>Sony's sign-in page opens</li><li>PSRelay lists the PS5s on your account</li><li>Pick one, and it's paired</li></ol></div>`;
    } else if (P.step === "engine") {
      html = `<h2>The pairing helper is missing</h2>
        <p class="lead">PSRelay pairs consoles with its built-in chiaki-ng, which isn't in this copy. That usually means the zip was only partly extracted.</p>
        <p class="lead">Extract the whole PSRelay zip again, or point PSRelay at a chiaki-ng folder in Settings → Consoles and pairing.</p>
        <div class="actions"><span class="btn primary" data-focus id="pp-recheck">Check again</span><span class="btn" data-focus id="pp-close">Close</span></div>`;
    } else if (P.step === "find") {
      const cards = P.found.map((f, i) => `<div class="pcard" data-focus id="pf-${i}">
          <div class="pcard-art">${GLYPH.console}</div>
          <div class="pcard-name">${esc(f.name)}</div>
          <div class="pcard-sub"><span class="dot ${f.awake ? "good" : "warn"}"></span>${f.awake ? "On" : "Rest mode"}, ${esc(f.host)}</div>
          ${paired.has(f.host) ? `<div class="pcard-tag">Already paired</div>` : ""}</div>`).join("") +
        (P.account || []).map((c, i) => `<div class="pcard alt" data-focus id="pa-${i}">
          <div class="pcard-art">${GLYPH.console}</div>
          <div class="pcard-name">${esc(c.name)}</div>
          <div class="pcard-sub">${c.remote_play ? "On your PSN account" : "Remote Play is off on this PS5"}</div>
          ${S.cfg.consoles.some((x) => x.duid === c.duid) ? `<div class="pcard-tag">Already added</div>` : c.remote_play ? `<div class="pcard-tag">Add through PSN</div>` : ""}</div>`).join("");
      html = `<h2>Choose your PS5</h2>
        <p class="lead">${P.scanning ? "Looking for PlayStation consoles on your network…" : P.found.length ? `These consoles are on your network. Choose the one to pair.${(P.account || []).length ? " Consoles on your PSN account can be added from anywhere, without a code." : ""}` : (P.account || []).length ? "Your PSN consoles are below. Choose one to add it: it doesn't need to be on this network." : S.psn.signed_in ? "No console answered on this network, and none with Remote Play was found on your PSN account." : "No console answered. Make sure it's on and on this network, or sign in to PSN (Settings → Consoles and pairing) to add a console from anywhere."}</p>
        <div class="pcards">${cards}
          <div class="pcard alt" data-focus id="pf-ip"><div class="pcard-art big"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h1M9.5 10h1M13 10h1M16.5 10h1M6 14h1M8.5 14h7M16.5 14h1"/></svg></div><div class="pcard-name">Enter IP address</div><div class="pcard-sub">PS5: Settings → Network → Connection Status</div></div>
          <div class="pcard alt" data-focus id="pf-scan"><div class="pcard-art big">${P.scanning ? "…" : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/></svg>'}</div><div class="pcard-name">${P.scanning ? "Searching" : "Search again"}</div></div>
        </div>${P.msg ? `<p class="ferror">${esc(P.msg)}</p>` : ""}`;
    } else if (P.step === "link") {
      const f = P.found.find((x) => x.host === P.host);
      html = `<h2>Link ${esc(P.name || "your PS5")}</h2>
        <div class="plink">
          <ol class="phow">
            <li>On your PS5, open <b>Settings</b></li>
            <li>Go to <b>System → Remote Play</b></li>
            <li>Choose <b>Link device</b>. Your PS5 shows an 8-digit code</li>
          </ol>
          <div>
            <div class="field pcode" data-focus id="pl-code"><div class="flabel">Code shown on your PS5</div><div class="fvalue ${P.pin ? "" : "placeholder"}">${P.pin ? esc(P.pin.replace(/(\d{4})(\d{4})/, "$1 $2")) : "Select to enter"}</div></div>
            <div class="ferror">${esc(P.msg)}</div>
            ${f && !f.awake ? `<p class="lead" style="color:var(--warn)">This console is in rest mode. Turn it on first. Linking only works while it's on.</p>` : ""}
            ${S.psn.signed_in ? `<p class="lead" style="font-size:var(--fs-2)">Pairing as <b>${esc(S.psn.online_id)}</b>. PSRelay pairs the console itself, with no extra windows.</p>`
              : `<p class="lead" style="font-size:var(--fs-2)">Sign in to PSN first and PSRelay pairs the console by itself. Without it, chiaki-ng's pairing window opens for the last step.</p>
                 <div class="chips" style="margin-bottom:10px"><span class="chip on" data-focus id="pl-psn">${S.psn.busy ? "Signing in…" : "Sign in with PSN"}</span></div>`}
            <div class="actions"><span class="btn primary" data-focus id="pl-next" ${P.pin ? "" : "disabled"}>Pair</span><span class="btn" data-focus id="pl-back">Back</span></div>
          </div>
        </div>`;
    } else if (P.step === "pair" && P.failed) {
      html = `<h2>Couldn't pair with ${esc(P.name || P.host)}</h2>
        <p class="lead" style="color:var(--text)">${esc(P.msg)}</p>
        <div class="actions"><span class="btn primary" data-focus id="pf-again">Try again</span>${P.canWindow ? `<span class="btn" data-focus id="pf-window">Use chiaki-ng's pairing window</span>` : ""}<span class="btn" data-focus id="pp-cancel">Cancel</span></div>`;
    } else if (P.step === "pair") {
      html = `<h2>Pairing with ${esc(P.name || P.host)}</h2>
        <div class="progress" style="max-width:640px"><i style="transform:scaleX(${P.handoff ? 0.7 : 0.4});transition:transform 1.2s"></i></div>
        ${P.handoff ? `<p class="lead" style="margin-top:22px">The pairing window has opened. Choose <b>PS5</b>, check the address <b>${esc(P.host)}</b>, then paste the code with <b>Ctrl+V</b> (already copied) and confirm.${P.needsPsn ? " " : ""}</p>
          ${S.psn.signed_in ? `<p class="lead">Your PSN account is already filled in there, because you're signed in. Just the code is needed.</p>` : `<p class="lead">It also asks for your PSN account: sign in with its button, or sign in to PSN in PSRelay first (Settings → Consoles &amp; Pairing) and it's filled in for you.</p>`}
          <p class="lead">PSRelay finishes by itself once the console is paired. Keep this screen open.</p>` : `<p class="lead" style="margin-top:22px">Talking to your PS5…</p>`}
        <div class="actions">${P.handoff ? `<span class="btn" data-focus id="pp-code">Copy code</span>${S.psn.signed_in ? `<span class="btn" data-focus id="pp-acct">Copy account ID</span>` : ""}` : ""}<span class="btn" data-focus id="pp-cancel">Cancel</span></div>`;
    } else if (P.step === "done") {
      html = `<h2>Paired with ${esc(P.name)}</h2>
        <p class="lead">You're all set. ${esc(P.name)} is on your home screen.${P.viaPsn ? " It connects through PSN, from home or anywhere else. Make sure it's on, or in rest mode with <b>Stay Connected to the Internet</b> and <b>Enable Turning On PS5 from Network</b> turned on (Settings → System → Power Saving → Features Available in Rest Mode)." : ""}</p>
        <div class="actions"><span class="btn primary" data-focus id="pd-connect">Connect now</span><span class="btn" data-focus id="pd-home">Done</span></div>`;
    }
    el.innerHTML = html;
    wirePair();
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
        <div class="actions"><span class="btn primary" data-focus id="ap-connect">Connect</span><span class="btn" data-focus id="ap-again">Pair again</span><span class="btn" data-focus id="ap-cancel">Cancel</span></div>`;
      $("#ap-connect", m).addEventListener("confirm", () => { closeModal(m); closePair(); connect(known); });
      $("#ap-again", m).addEventListener("confirm", () => { closeModal(m); pairThis(); });
      $("#ap-cancel", m).addEventListener("confirm", () => closeModal(m));
      openModal(m, { prompts: [["cross", "Select"], ["circle", "Back"]], onBack: () => closeModal(m) });
    }));
    on("#pn-sign", async () => { if (S.psn.busy) return; const r = await signInPsn(); if (!r.ok) return toast(r.error, "warn"); S.psn = { ...S.psn, busy: true }; renderPair(); });
    on("#pn-skip", () => { P.codePath = true; go("find"); scan(); });
    on("#pf-scan", () => { if (!P.scanning) scan(); });
    (P.account || []).forEach((c, i) => on(`#pa-${i}`, () => c.remote_play
      ? addThroughPsn(c)
      : toast(`Turn on Remote Play on ${c.name}: Settings → System → Remote Play.`, "info", 7000)));
    on("#pf-ip", async () => {
      const v = await OSK.open({ layout: "ip", value: P.host, placeholder: "192.168.1.20", max: 39 });
      if (v === null) return;
      const r = await api.validate_host(v);
      if (r.error) { P.msg = r.error; return renderPair(); }
      P.host = r.value; P.name = P.name || "PS5"; go("link");
    });
    on("#pl-code", async () => {
      const v = await OSK.open({ layout: "pin", value: P.pin, placeholder: "12345678", max: 9 });
      if (v === null) return;
      const r = await api.validate_pin(v);
      P.pin = r.value || ""; P.msg = r.error || ""; renderPair();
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
    P.viaPsn = true; go("done");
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
    P.name = name; go("done");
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
    const notes = u.release && u.release.notes ? u.release.notes.split("\n").filter((l) => l.trim()).slice(0, 8) : [];
    // v2.13: the release notes' Markdown as headings and bullets, not raw "- ".
    const inline = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    const notesHtml = (ls) => {
      let h = "", ul = false;
      for (const l of ls) {
        const t = l.trim(), li = /^[-*]\s+/.test(t);
        if (li && !ul) { h += '<ul style="margin:4px 0 8px;padding-left:22px">'; ul = true; }
        if (!li && ul) { h += "</ul>"; ul = false; }
        h += li ? `<li>${inline(t.replace(/^[-*]\s+/, ""))}</li>` : `<div style="font-weight:600;color:var(--text);margin-top:4px">${inline(t.replace(/^#+\s*/, ""))}</div>`;
      }
      return h + (ul ? "</ul>" : "");
    };
    let body = "", actions = "";
    if (u.status === "available") {
      body = `<p>PSRelay <b>v${esc(u.release.version)}</b> is ready to install. You have v${esc(u.current)}.</p>
        <div style="max-height:190px;overflow:hidden;color:var(--text-2);font-size:var(--fs-2);line-height:1.6;margin-bottom:8px">${notesHtml(notes)}</div>
        ${u.from_source ? `<p class="ferror">You're running from source, so update with <b>git pull</b> instead.</p>` : `<p style="font-size:var(--fs-2);color:var(--text-3)">${S.platform === "androidtv" ? "Android asks you to confirm the install. Your consoles and settings are kept." : "PSRelay will close, install the update and reopen. Your consoles and settings are kept."}</p>`}`;
      actions = u.from_source ? `<span class="btn primary" data-focus id="up-close">OK</span>` : `<span class="btn primary" data-focus id="up-install">Install and restart</span><span class="btn" data-focus id="up-close">Later</span>`;
    } else if (u.status === "downloading" || u.status === "installing" || u.status === "restarting") {
      body = `<p>${u.status === "downloading" ? `Downloading v${esc(u.release.version)}…` : u.status === "installing" ? "Checking and unpacking the update…" : "Restarting PSRelay…"}</p>
        <div class="progress"><i style="transform:scaleX(${u.progress || 0})"></i></div>`;
    } else if (u.status === "error") {
      body = `<p class="ferror" style="font-size:var(--fs-3)">${esc(u.error)}</p>`;
      actions = `<span class="btn primary" data-focus id="up-check">Try again</span><span class="btn" data-focus id="up-close">Close</span>`;
    } else if (u.status === "checking") {
      body = `<p>Checking GitHub for a newer version…</p><div class="progress"><i style="transform:scaleX(.35)"></i></div>`;
    } else {
      body = `<p>${u.status === "current" ? `You're on the latest version, v${esc(u.current)}.` : `You have v${esc(u.current || "")}.`}</p>`;
      actions = `<span class="btn primary" data-focus id="up-check">Check now</span><span class="btn" data-focus id="up-close">Close</span>`;
    }
    m.innerHTML = `<h2>Software update</h2>${body}<div class="actions">${actions}</div>`;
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
      <div class="actions"><span class="btn primary" data-focus id="tok-paste">Paste token</span>${has ? `<span class="btn danger" data-focus id="tok-clear">Remove token</span>` : ""}<span class="btn" data-focus id="tok-close">Close</span></div>`;
    $("#tok-paste", m).addEventListener("confirm", async () => {
      const r = await api.set_token_from_clipboard();
      if (!r.ok) { $("#tok-msg", m).textContent = r.error; return; }
      S.update = { ...S.update, ...r }; closeModal(m); toast("Token saved. Checking for updates…"); api.check_update(); rerender("adv");
    });
    const clear = $("#tok-clear", m);
    if (clear) clear.addEventListener("confirm", async () => {
      if (!(await askConfirm({ title: "Remove the update token?", body: "Update checks that need it stop working until you paste a token again.", yes: "Remove token" }))) return;
      S.update = { ...S.update, ...(await api.clear_token()) }; closeModal(m); toast("Token removed"); rerender("adv"); });
    $("#tok-close", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Close"]], onBack: () => closeModal(m) });
  }

  // ------------------------------------------- check hardware & Wi-Fi
  const FIELD_LABEL = { resolution: "Resolution", fps: "Frame rate", bitrate_mbps: "Bitrate", codec: "Video codec", mtu: "Network MTU" };
  const fmtField = (k, v) => k === "resolution" ? `${v}p` : k === "fps" ? `${v} fps` : k === "bitrate_mbps" ? `${v} Mbps` : k === "codec" ? codecLabel(v) : k === "mtu" ? (v == null ? "Auto" : String(v)) : String(v);
  const REASON_KEY = { bitrate_mbps: "bitrate" };

  function openCheck() {
    const m = $("#modal-check");
    const name = esc((S.cfg.consoles[S.cfg.last_console] || {}).name || "your console");
    m.innerHTML = `<h2>Check this PC?</h2>
      <p>PSRelay will read your graphics card and processor models, which network adapter you're on (Wi-Fi band, signal and speed), and send 10 pings to ${name}. It takes a few seconds, changes nothing, and nothing is sent anywhere.</p>
      <div class="actions"><span class="btn primary" data-focus id="ck-start">Start check</span><span class="btn" data-focus id="ck-cancel">Cancel</span></div>`;
    $("#ck-start", m).addEventListener("confirm", () => runCheck(m));
    $("#ck-cancel", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Cancel"]], onBack: () => closeModal(m) });
  }
  async function runCheck(m) {
    if (NAV.top() && NAV.top().root === m) NAV.pop();
    m.innerHTML = `<h2>Recommended settings for this PC</h2>
      <p>Looking at your graphics card, your connection to ${esc((S.cfg.consoles[S.cfg.last_console] || {}).name || "your console")} and how steady it is. This takes a few seconds.</p>
      <ol class="steps"><li class="now"><span class="n">1</span>Graphics chip and processor</li><li class="now"><span class="n">2</span>Network adapter, band and signal</li><li class="now"><span class="n">3</span>10 pings to your console</li></ol>
      <p class="ck-time" style="color:var(--text-3);font-size:var(--fs-2)">Checking… <span id="ck-secs">0 s</span></p>`;
    // v1.88 (UX laws: Doherty threshold): what's being checked and a live
    // clock, in place of a bar that only pretended to know the progress.
    const t0 = Date.now(), tick = setInterval(() => { const e = $("#ck-secs", m); if (!e || !m.classList.contains("show")) return clearInterval(tick); e.textContent = `${Math.floor((Date.now() - t0) / 1000)} s`; }, 500);
    openModal(m, { prompts: [["circle", "Cancel"]], onBack: () => closeModal(m) });
    let r;
    try { r = await api.run_hw_check(); } catch (e) { r = null; }
    clearInterval(tick);
    if (!m.classList.contains("show")) return;  // cancelled while running
    if (!r) { m.innerHTML = `<h2>Recommended settings for this PC</h2><p class="ferror">The check couldn't run.</p><div class="actions"><span class="btn" data-focus id="ck-close">Close</span></div>`; $("#ck-close", m).addEventListener("confirm", () => closeModal(m)); NAV.setFocus($("#ck-close", m)); return; }
    const rep = r.report, L = rep.link, lat = rep.latency;
    const gpu = rep.gpus.length ? rep.gpus.map((g) => `${esc(g.name)}${g.hevc === true ? ", HEVC ✓" : g.hevc === false ? ", no HEVC" : ""}`).join("<br>") : "Couldn't read";
    const link = L.kind === "wifi" ? `Wi-Fi${L.band ? " " + esc(L.band) : ""}${L.signal_pct != null ? `, ${L.signal_pct}% signal` : ""}${L.rx_mbps ? `, ${L.rx_mbps} Mbps` : ""}`
      : L.kind === "ethernet" ? `Ethernet${L.speed_mbps ? `, ${L.speed_mbps >= 1000 ? L.speed_mbps / 1000 + " Gbps" : L.speed_mbps + " Mbps"}` : ""}`
      : L.kind === "vpn" ? `VPN (${esc(L.name)})` : "Unknown";
    const latTxt = lat.ping_ms != null ? `${lat.ping_ms} ms, ±${lat.jitter_ms} ms, ${lat.loss_pct}% loss` : lat.loss_pct === 100 ? "No reply from the console" : "Not measured (no console added)";
    const rows = Object.keys(FIELD_LABEL).map((k) => {
      const cur = r.current[k], rec = r.recommended[k], same = cur === rec;
      return `<tr><td>${FIELD_LABEL[k]}</td><td style="color:var(--text-2)">${fmtField(k, cur)}</td><td style="font-weight:600;${same ? "" : "color:#9ccaff"}">${fmtField(k, rec)}${same ? " ✓" : ""}</td></tr>
        <tr><td></td><td colspan="2" style="font-size:var(--fs-1);color:var(--text-3);padding-bottom:8px">${esc(r.reasons[REASON_KEY[k] || k] || "")}</td></tr>`;
    }).join("");
    const changes = Object.keys(FIELD_LABEL).filter((k) => r.current[k] !== r.recommended[k]).length;
    m.innerHTML = `<h2>Recommended settings</h2>
      <div style="display:grid;grid-template-columns:110px 1fr;gap:6px 14px;font-size:var(--fs-2);margin:6px 0 14px">
        <span style="color:var(--text-3)">Graphics</span><span>${gpu}</span>
        <span style="color:var(--text-3)">Processor</span><span>${rep.cpu_cores || "?"} cores${rep.cpu_ghz ? `, ${rep.cpu_ghz} GHz` : ""}</span>
        <span style="color:var(--text-3)">Connection</span><span>${link}</span>
        <span style="color:var(--text-3)">Latency</span><span>${latTxt}</span>
      </div>
      ${r.warnings.map((w) => `<p class="ferror" style="color:var(--warn);margin:0 0 8px">${esc(w)}</p>`).join("")}
      <div style="max-height:250px;overflow:auto"><table style="width:100%;border-collapse:collapse;font-size:var(--fs-2)">
        <tr style="color:var(--text-3);font-size:var(--fs-2)"><td></td><td>Current</td><td>Recommended</td></tr>${rows}
      </table></div>
      <div class="actions">${changes ? `<span class="btn primary" data-focus id="ck-apply">Apply recommended</span><span class="btn" data-focus id="ck-keep">Keep current</span>` : `<span class="btn primary" data-focus id="ck-keep">Done: already optimal</span>`}</div>`;
    const apply = $("#ck-apply", m);
    if (apply) apply.addEventListener("confirm", async () => {
      const res = await api.apply_settings(r.recommended);
      if (!res.ok) return toast(res.error, "warn");
      S.cfg = res.config; closeModal(m); rerender("st"); rerender("adv");
      updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
      toast("Recommended settings applied. They take effect on your next stream.");
    });
    $("#ck-keep", m).addEventListener("confirm", () => { closeModal(m); if (apply) toast("Kept your current settings."); });
    NAV.setFocus(apply || $("#ck-keep", m), { instant: true });
    NAV.top().prompts = [["cross", "Select"], ["circle", "Keep current"]];
    NAV.renderPrompts();
  }

  // ------------------------------------------------- connect + progress
  const conn = { el: $("#modal-connect"), steps: [], step: -1 };
  function connect(index, game) {
    if (S.connecting) return;
    S.connecting = true;
    S.playedThis = false;
    conn.step = -1;
    const kc = S.cfg.consoles[index];
    // v2.3: a game from the row: the screen says which, over its art.
    $("#conn-title").textContent = game ? `Opening ${game.name}` : `Connecting to ${kc.name}`;
    $("#conn-kicker").textContent = game ? `${kc.name}, ${game.home_pos === 0 ? "starts it once the picture is up" : "takes you to it on the console's home screen"}` : !kc.host || kc.route === "psn" ? "Through PSN" : "";
    gameBackdrop(game && game.icon ? game.icon : "");
    THEME.drawOn($("#conn-mark"));
    const t0 = Date.now();
    clearInterval(conn.timer);
    // v1.92 (field guide: perceived waiting time): an explained wait feels
    // shorter, so the timer says how long this console usually takes.
    const usual = S.connectTimes && S.connectTimes[kc.name];
    const tick = () => { if (!S.connecting && !conn.el.classList.contains("show")) return clearInterval(conn.timer); if (document.body.classList.contains("reconnecting")) return; const s = Math.floor((Date.now() - t0) / 1000); $("#conn-elapsed").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; $("#conn-usual").textContent = usual ? `usually about ${usual} s` : ""; };
    $("#conn-clock-cap").textContent = "elapsed";
    conn.el.classList.remove("rc");
    $("#conn-tiles").innerHTML = connTiles(kc);
    tick(); conn.timer = setInterval(tick, 1000);
    $("#conn-detail").textContent = ""; $("#conn-detail").className = "conn-detail";
    $("#conn-actions").innerHTML = `<span class="btn" data-focus id="conn-cancel">Cancel</span>`;
    $("#conn-cancel").addEventListener("confirm", cancelConnect);
    renderSteps(["Starting the streaming engine", "Loading your settings", "Checking your network", "Waking your PS5", "Connecting to console", "Streaming"], 0);
    $("#conn-tip").innerHTML = ccTip();
    openModal(conn.el, { prompts: [["circle", "Cancel"]], onBack: cancelConnect });
    // v2.9: every attempt has a number; the shell stamps it on the events of
    // that stream, so a late event from an earlier attempt can't repaint this one.
    const attempt = S.attempt = (S.attempt || 0) + 1;
    api.connect(index, game ? { id: game.id, name: game.name, home_pos: game.home_pos } : null, attempt).then((r) => { if (!r.ok && attempt === S.attempt) failConnect(r.error); });
  }
  // v2.2: the steps as capsules (done: a tick; now: filling), the current
  // step in words above them, and the clock ring filling as they finish.
  // v2.10: drawn icons (engine, settings, network, power, link, play), same stroke as Settings'.
  const svgI = (d) => `<svg viewBox="0 0 24 24">${d}</svg>`;
  const STEP_ICON = [
    svgI('<path d="M4 12h3l2-5 4 10 2-5h5"/>'),
    svgI('<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>'),
    svgI('<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.8 16a4.8 4.8 0 0 1 6.4 0"/>'),
    svgI('<path d="M12 3v8"/><path d="M7.5 6.5a7 7 0 1 0 9 0"/>'),
    svgI('<path d="M7 7h11l-3-3M17 17H6l3 3"/>'),
    svgI('<path d="M8 5l11 7-11 7z"/>'),
  ];
  const TICK = svgI('<path d="M5 12.5l4.5 4.5L19 7.5"/>');
  function renderSteps(steps, current) {
    conn.steps = steps; conn.step = current;
    const short = (t) => t.replace(/^Starting the streaming engine$/i, "Engine").replace(/^(Starting the |Loading your |Checking your |Waking your |Connecting to |Connecting )/i, "").replace(/^\w/, (c) => c.toUpperCase());
    $("#conn-steps").innerHTML = steps.map((t, i) => `<li class="${i < current ? "done" : i === current ? "now" : ""}"><span class="cap" aria-hidden="true">${i < current ? TICK : STEP_ICON[i] || i + 1}</span><span class="cap-l">${esc(short(t))}</span></li>`).join("");
    $("#conn-now").innerHTML = steps[current] ? `<span>${esc(steps[current])}. Step ${current + 1} of ${steps.length}</span>` : "";
    const frac = Math.min(1, (current + (current < steps.length - 1 ? 0.5 : 1)) / steps.length);
    $("#conn-bar").style.transform = `scaleX(${frac})`;
    $("#conn-ring").innerHTML = arcRing(launchRing(), frac, "g-accent");
  }
  // What's already known while it connects: network, picture, controller,
  // and how the last stream went (peak-end: start from a good memory).
  function connTiles(c) {
    const s = S.cfg.stream, L = (S.recent || [])[0] || S.lastSession;
    const ping = S.ping;
    const tile = (label, value, sub) => `<div class="c-tile"><div class="db-label">${label}</div><div class="c-val">${value}</div><div class="db-sub">${sub}</div></div>`;
    return [
      ping != null ? tile("Network", `${ping}<small>ms</small>`, `<b class="${ping > 20 ? "warn" : "good"}">\u25CF ${ping > 20 ? "OK" : "Good"}</b>, to your PS5`) : tile("Network", !c.host || c.route === "psn" ? "Through PSN" : "Home", "found when connecting"),
      tile("Picture", `${s.resolution}p, ${s.fps}`, `${s.bitrate_auto !== false ? "up to " : ""}${s.bitrate_mbps} Mbps, ${codecLabel(s.codec)}`),
      S.pad && S.pad.connected ? tile("Controller", esc(FAMILY_LABEL[S.pad.family] || "Controller"), S.pad.pct != null ? `<span class="c-bat"><i style="width:${S.pad.pct}%"></i></span>battery ${S.pad.pct}%` : "ready") : tile("Controller", "None", "mouse and keyboard work too"),
      L && L.played_s ? `<div class="c-tile c-last">${gradeRing(L.grade, 48)}<div><div class="db-label"><b class="${gradeCls(L.grade)}">${esc(L.grade || "")}</b> last time</div><div class="c-val sm">${fmtDur(L.played_s)}</div><div class="db-sub">${esc(whenText(L, false))}${L.connect_s != null ? `, connected in ${Math.round(L.connect_s)} s` : ""}</div></div></div>` : "",
    ].join("");
  }
  // An event from an attempt that is over (a late one after Cancel, a failure
  // or Try Again). Events without a number (Android TV's bridge) fall back to
  // "is a connect still running".
  function stale(e) { return e.attempt != null ? e.attempt !== S.attempt : !S.connecting && e.state !== "stopped"; }
  function cancelConnect() { api.disconnect("cancelled while connecting"); S.connecting = false; clearInterval(conn.timer); closeModal(conn.el); }
  function failConnect(text, ending) {
    S.connecting = false;
    clearInterval(conn.timer);
    $("#conn-title").textContent = ending && ending.title ? ending.title : "Couldn't connect";
    const d = $("#conn-detail");
    d.className = "conn-detail bad";
    $("#conn-tip").innerHTML = ""; // the Control Center hint means nothing on a failure
    // v2.13: the step that failed turns red, so the tracker shows where it stopped.
    const cur = $("#conn-steps li.now"); if (cur) { cur.classList.remove("now"); cur.classList.add("fail"); }
    $("#conn-tiles").innerHTML = ""; $("#conn-now").innerHTML = "";
    $("#conn-ring").innerHTML = arcRing(launchRing(), 1, "g-poor"); $("#conn-clock-cap").textContent = "stopped after"; $("#conn-usual").textContent = "";
    d.innerHTML = ending ? `${esc(ending.detail || text)}${ending.tip ? `<div class="conn-tip try"><div class="db-label">Try this</div>${esc(ending.tip)}</div>` : ""}` : esc(text);
    const lan = S.pairOnLan; S.pairOnLan = null;
    $("#conn-actions").innerHTML = lan
      ? `<span class="btn primary" data-focus id="conn-retry">Link now</span><span class="btn" data-focus id="conn-close">Close</span>`
      : `<span class="btn primary" data-focus id="conn-retry">Try again</span><span class="btn" data-focus id="conn-close">Close</span>`;
    $("#conn-retry").addEventListener("confirm", () => {
      closeModal(conn.el);
      if (!lan) return connect(S.focusIndex);
      // Found at home: link it on the network once (code from the PS5).
      openAdd(); clearInterval(P.watch);
      Object.assign(P, { found: [{ host: lan.host, name: lan.nickname, awake: true }], host: lan.host, name: lan.name, pin: "" }); go("link");
    });
    $("#conn-close").addEventListener("confirm", () => closeModal(conn.el));
    if (NAV.top().root === conn.el) NAV.setFocus($("#conn-retry"));
    NAV.top().prompts = [["cross", "Select"], ["circle", "Close"]];
    NAV.top().onBack = () => closeModal(conn.el);
    NAV.renderPrompts();
  }

  // ------------------------------------------- reconnecting during a stream
  // Same full-screen screen as connecting: what happened, a countdown, and a
  // choice to retry now or end the stream. Shown over the stream's place
  // while the engine restarts.
  function showReconnecting(e) {
    const c = S.cfg && S.cfg.consoles[S.focusIndex];
    const first = !document.body.classList.contains("reconnecting");
    document.body.classList.add("reconnecting");
    conn.el.classList.add("rc");
    // v2.13: the relay contact, open: the link is down but the game is held.
    $("#conn-kicker").innerHTML = `${relayMark(false)}Link open, game held${S.route === "away" ? ", reconnecting through PSN" : ""}`;
    // v2.2: what matters first: the game is held; then why it dropped.
    $("#conn-title").textContent = "Holding your game";
    if (first) { conn.dropReason = ""; conn.wait0 = 0; conn.recent = null; conn.played = 0; }
    if (e.reason) conn.dropReason = e.reason;
    if (e.recent_mbps && e.recent_mbps.length) conn.recent = e.recent_mbps;
    if (e.played_s) conn.played = e.played_s;
    $("#conn-now").innerHTML = `<span>${esc(conn.dropReason || "The stream dropped")}. Your game keeps running on ${esc(c ? c.name : "your PS5")}.</span>`;
    $("#conn-detail").className = "conn-detail";
    $("#conn-detail").textContent = "";
    const st = e.state === "recovering" ? 1 : 2;
    $("#conn-steps").innerHTML = ["Stream was running", e.manual ? "Closing the old session" : "Waiting", `Connecting again${e.recoveries ? ` (attempt ${e.recoveries})` : ""}`]
      .map((t, i) => `<li class="${i < st ? "done" : i === st ? "now" : ""}"><span class="cap" aria-hidden="true">${i < st ? "\u2713" : i + 1}</span><span class="cap-l">${esc(t)}</span></li>`).join("");
    // The clock: a countdown to the next try (skippable: Retry Now, WCAG 2.2.1).
    const wait = e.state === "recovering" && e.retry_in ? Math.ceil(e.retry_in) : 0;
    if (wait > conn.wait0) conn.wait0 = wait;
    $("#conn-clock-cap").textContent = wait ? "retrying in" : "connecting";
    $("#conn-elapsed").textContent = wait ? `${wait} s` : "\u2026";
    $("#conn-usual").textContent = e.recoveries ? `attempt ${e.recoveries}` : "";
    $("#conn-ring").innerHTML = arcRing(launchRing(), wait && conn.wait0 ? wait / conn.wait0 : 1, wait ? "g-fair" : "g-accent");
    $("#conn-bar").style.transform = `scaleX(${e.state === "starting" ? 0.66 : 0.33})`;
    // The minute before the drop (Mbps, every 5 s), when the app has it.
    const r = conn.recent;
    $("#conn-tiles").innerHTML = r && r.length > 1 ? `<div class="c-tile c-wide"><div class="db-label">The minute before the drop, in Mbps${conn.played ? `<span>${fmtDur(conn.played)} played</span>` : ""}</div>${sessionChart({ timeline: { mbps: r, aim: [], fps: [], lost: [], drops: [] } }, document.body.classList.contains("androidtv") ? 56 : 90, true)}<div class="axis"><span>1 min ago</span><span>the drop</span></div></div>` : "";
    // (Also when the first connection was still on screen: swap its Cancel
    // for the reconnect choices.)
    if (first || !conn.el.classList.contains("show")) {
      if (conn.el.classList.contains("show")) closeModal(conn.el);
      // Still connecting (never played): the clock keeps counting from the
      // first attempt instead of freezing on the retry screen (2 Dec).
      if (S.playedThis) clearInterval(conn.timer);
      // A reconnect PSRelay or you started (v1.69) has no wait to skip.
      $("#conn-actions").innerHTML = e.manual ? `<span class="btn primary" data-focus id="rc-end">End stream</span>`
        : `<span class="btn primary" data-focus id="rc-now">Retry now</span><span class="btn" data-focus id="rc-end">End stream</span>`;
      $("#conn-tip").innerHTML = "Circle won't end the stream here, so a stray press can't lose your game.";
      if ($("#rc-now")) $("#rc-now").addEventListener("confirm", () => api.retry_now());
      $("#rc-end").addEventListener("confirm", () => { api.disconnect("reconnecting screen: End"); endReconnecting(); });
      // Circle doesn't end the stream here: a Back press mid-reconnect is too
      // easy to make by accident. End Stream is one press away.
      openModal(conn.el, { prompts: [["cross", "Select"]], onBack: () => toast("Still reconnecting. Choose End Stream to stop.") });
      NAV.setFocus($("#rc-now") || $("#rc-end"), { instant: true });
    }
  }
  function endReconnecting() {
    if (!document.body.classList.contains("reconnecting")) return;
    document.body.classList.remove("reconnecting");
    if (conn.el.classList.contains("show")) closeModal(conn.el);
  }

  // ------------------------------------------------- end-of-stream summary
  const fmtDur = (s) => { s = Math.max(0, Math.round(s || 0)); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return h ? `${h} h ${m} min` : m ? `${m} min ${s % 60 ? (s % 60) + " s" : ""}`.trim() : `${s} s`; };
  const ENDING_ICON = { user: "✓", normal: "✓", console: "i", network: "!", error: "!", crash: "!" };
  function showDebrief(sm) {
    const m = $("#modal-debrief");
    const e = sm.ending || { kind: "normal", title: "The stream ended" };
    // v1.92 (field guide: WCAG 1.4.1, colour never alone): an amber or red
    // number also says so in a word, with a drawn mark.
    const WORDS = { "Frame rate": ["A little low", "Low"], "Packet loss": ["Some", "High"], Freezes: ["Some", "Many"], Reconnects: ["Some", "Many"] };
    const mark = (cls) => cls === "warn" ? `<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M6 1.5 11 10.5H1z" fill="currentColor"/></svg>` : `<svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M6 3.5v3.2M6 8.2v.3" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>`;
    const tile = (label, value, sub, cls = "") => {
      const w = (cls === "warn" || cls === "bad") && WORDS[label] ? `<b class="db-word">${mark(cls)}${WORDS[label][cls === "warn" ? 0 : 1]}</b>` : "";
      return `<div class="db-tile ${cls}"><div class="db-label">${label}</div><div class="db-value">${value ?? '<span class="db-na">Not measured</span>'}</div>${sub || w ? `<div class="db-sub">${w}${w && sub ? ", " : ""}${sub || ""}</div>` : ""}</div>`;
    };
    const loss = sm.loss_avg_pct ?? sm.loss_max_pct;
    const lossCls = loss == null ? "" : loss <= 0.5 ? "good" : loss <= 2 ? "warn" : "bad";
    const upm = sm.unrepaired_per_min;
    const st = sm.settings || {};
    // v1.88 (UX laws: peak-end, visual hierarchy, Miller, progressive
    // disclosure): the verdict in words first, four numbers, the other four
    // behind Square. Problems keep their own card with what to do.
    const grade = sm.grade && sm.grade !== "None" ? sm.grade : "";
    const dur = fmtDur(sm.played_s);
    const headline = !sm.played_s ? esc(e.title)
      : grade === "Excellent" || grade === "Good" ? `${dur} of smooth play`
      : grade === "Fair" ? `${dur} played, with some rough patches`
      : grade === "Poor" ? `${dur} played on a rough connection` : `${dur} played`;
    const nrc = sm.reconnects || 0;
    const problem = !(e.kind === "user" || e.kind === "normal");
    const story = [problem ? "" : e.title + ".",
      nrc ? `PSRelay reconnected ${nrc === 1 ? "once" : `${nrc} times`} by itself.` : "",
      sm.connect_s != null ? `Connected in ${Math.round(sm.connect_s)} s.` : ""].filter(Boolean).join(" ");
    // v2.2 (the user's redesign): a full page. The verdict in a dot ring,
    // the stream minute by minute, four tiles; the rest behind Square.
    sm.settings = sm.settings || st;
    m.innerHTML = `
      <div class="db-head">
        ${grade ? dotRing(176, GRADE_PCT[grade] || 0, gradeCls(grade), `<span class="db-word">${grade}</span><small>stream</small>`) : ""}
        <div class="db-title"><div class="db-kicker">${esc(sm.console)}, ${sm.route === "away" ? "through PSN" : "home network"}${sm.engine && sm.engine !== "psrelay" ? ", chiaki-ng" : ""}</div>
          <h2>${headline}</h2><div class="db-meta">${esc(story)}</div></div>
      </div>
      ${problem ? `<div class="db-end k-${e.kind}"><div class="db-end-ico">${ENDING_ICON[e.kind] || "!"}</div>
        <div><div class="db-end-title">${esc(e.title)}</div>${e.detail ? `<div class="db-end-detail">${esc(e.detail)}</div>` : ""}${e.tip ? `<div class="db-end-tip">${esc(e.tip)}</div>` : ""}</div></div>` : ""}
      ${sm.played_s ? timelineBox(sm) : ""}
      ${statTiles(sm)}
      <div class="db-more" id="db-more" hidden>
        <div class="db-grid">
        ${tile("Picture", sm.resolution ? sm.resolution.replace("x", " × ") : `${st.resolution || "?"}p`, `${codecLabel(st.codec || "")}${sm.decode ? `, ${sm.decode === "hw" ? "hardware" : "software"} decode` : ""}${sm.upscaled_to ? `, upscaled to ${sm.upscaled_to === 2160 ? "4K" : "2K"}` : ""}${st.upscale_to && st.upscale_to !== "screen" && sm.upscaled_to != null && String(sm.upscaled_to) !== st.upscale_to ? ` (stepped down from ${st.upscale_to === "2160" ? "4K" : "2K"})` : ""}`)}
        ${tile("Packet loss", loss != null ? `${loss}%` : null, loss == null ? "" : sm.loss_avg_pct != null ? "average" : "highest", lossCls)}
        ${tile("Reconnects", sm.reconnects ?? 0, sm.reconnects ? "automatic" : "none needed", sm.reconnects ? "warn" : "good")}
        ${sm.pc_ms != null ? tile("PC latency", `${sm.pc_ms} ms`, sm.decode === "sw" && sm.decode_ms != null ? `decode ${sm.decode_ms} ms, after the network` : "from the network to your screen") : tile("Connect time", sm.connect_s != null ? `${sm.connect_s} s` : null, "until the first frame")}
        </div>
      </div>
      <div class="db-hint" id="db-hint">${GLYPH.square}<span>All numbers (picture, packet loss, reconnects, ${sm.pc_ms != null ? "PC latency" : "connect time"}) and Save Report</span></div>
      ${(sm.tips || []).length ? `<ul class="db-tips">${sm.tips.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>` : ""}
      <div class="actions"><span class="btn primary" data-focus id="db-again">Play again</span><span class="btn" data-focus id="db-done">Done</span>${sm.fix ? `<span class="btn" data-focus id="db-fix">${esc(sm.fix.label)}</span>` : ""}<span class="btn" data-focus id="db-report" hidden>Save report</span></div>`;
    $("#db-done", m).addEventListener("confirm", () => closeModal(m));
    // The tip's suggested change, in one press (applies to the next stream).
    const fix = $("#db-fix", m);
    if (fix) fix.addEventListener("confirm", async () => {
      const r = await api.apply_settings(sm.fix.stream);
      if (!r || !r.ok) return toast((r && r.error) || "Couldn't change the setting.", "warn");
      S.cfg = r.config;
      // v1.92 (field guide: change blindness): confirmed where the press was,
      // the button becoming the result, not a toast in a far corner.
      const ok = document.createElement("span");
      ok.className = "btn done-note"; ok.setAttribute("role", "status");
      ok.textContent = `\u2713 Done: ${sm.fix.label.replace(/^Set /, "").replace(/^Use /, "").replace(/^Switch to /, "")}, from your next stream`;
      fix.replaceWith(ok); NAV.setFocus($("#db-done", m), { instant: true });
    });
    $("#db-again", m).addEventListener("confirm", () => { closeModal(m); connect(S.focusIndex); });
    $("#db-report", m).addEventListener("confirm", saveReport);
    if (conn.el.classList.contains("show")) closeModal(conn.el);
    S.playedThis = false;
    // Focus on Done, not Play Again: a stray Cross never starts a stream.
    const more = () => { const d = $("#db-more", m); d.hidden = !d.hidden; $("#db-report", m).hidden = d.hidden; $("#db-hint", m).hidden = !d.hidden; };
    openModal(m, { prompts: [["cross", "Select"], ["square", "All numbers"], ["circle", "Close"]], onBack: () => closeModal(m), initial: "#db-done",
      onAction: (a) => { if (a === "square") { more(); return true; } return false; } });
  }

  function openBackgrounds() {
    const m = $("#modal-options");
    const cur = S.cfg.background || "animated";
    m.innerHTML = `<h2>Background</h2><p>Animated is the original. Still backgrounds use no animation at all.</p>
      <div class="bg-grid">${Object.entries(THEME.BACKGROUNDS).map(([k, b]) => `<div class="bg-tile ${k === cur ? "on" : ""}" data-focus data-bg="${k}"><div class="bg-prev bgart-${k}"></div><div class="bg-name">${b.name}</div></div>`).join("")}</div>`;
    m.querySelectorAll(".bg-tile").forEach((t) => {
      t.addEventListener("confirm", () => { S.cfg.background = t.dataset.bg; THEME.apply(S.cfg); save({ background: t.dataset.bg }); closeModal(m); rerender("look"); });
    });
    openModal(m, { prompts: [["cross", "Choose"], ["circle", "Back"]], onBack: () => closeModal(m), initial: `[data-bg="${cur}"]`,
      onFocus: (el) => { if (el.dataset.bg) THEME.apply({ ...S.cfg, background: el.dataset.bg }); } });
    // Leaving without choosing puts the current one back.
    const layer = NAV.top(); const back = layer.onBack;
    layer.onBack = () => { THEME.apply(S.cfg); back(); };
  }

  async function saveReport() {
    if (!api.diagnostics_save) return;
    toast("Writing the diagnostics report…");
    const r = await api.diagnostics_save();
    if (!r.ok) return toast(r.error, "warn", 7000);
    try { await navigator.clipboard.writeText(r.text); } catch {}
    toast(`Saved to your Desktop (${r.path.split(/[\\/]/).pop()}) and copied. Attach the file, or paste it into the chat.`, "info", 9000);
  }

  function setStreaming(on) {
    document.body.classList.toggle("streaming", on);
    on ? AMBIENT.stop() : AMBIENT.start();
  }

  // ------------------------------------------------- events from Python
  PSR.onEvent = (e) => {
    switch (e.type) {
      case "nav": NAV.action(e.action); break;
      case "games": loadGames(S.focusIndex, true); break; // v2.3: the list or its art arrived
      case "chiaki":
        S.chiakiFound = e.found; S.chiakiBundled = !!e.bundled; S.registered = e.registered;
        if (!e.found) toast("The pairing helper (chiaki-ng) is missing, so new consoles can't be paired at home. Re-extract PSRelay.", "warn");
        break;
      case "progress":
        if (stale(e) || !conn.el.classList.contains("show")) break;
        renderSteps(e.steps, e.step);
        $("#conn-detail").textContent = e.detail || "";
        if (e.step === e.steps.length - 1) {
          $("#conn-title").textContent = "Streaming";
          setTimeout(() => closeModal(conn.el), 500);
        }
        break;
      case "watchdog":
        if (stale(e)) break;
        if (e.state === "recovering" || (e.state === "starting" && e.recoveries)) showReconnecting(e);
        else if (e.state === "streaming" && document.body.classList.contains("reconnecting")) endReconnecting();
        if (e.state === "failed") {
          if (!S.playedThis && !conn.el.classList.contains("show")) openModal(conn.el, { prompts: [], onBack: () => closeModal(conn.el) });
          // Played already: the stream summary explains what happened instead.
          if (!S.playedThis) failConnect(e.reason, e.ending);
          setStreaming(false);
        }
        if (e.state === "stopped" || e.state === "failed") document.body.classList.remove("reconnecting");
        if (e.state === "stopped") { S.connecting = false; setStreaming(false); if (conn.el.classList.contains("show")) closeModal(conn.el); }
        updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
        break;
      case "debrief": endReconnecting(); showDebrief(e.summary); S.lastSession = e.summary;
        if (e.summary && e.summary.played_s) S.recent = [e.summary, ...(S.recent || [])];
        lastStreamLine();
        if (e.summary && e.summary.connect_s > 0) { S.connectTimes = S.connectTimes || {}; const was = S.connectTimes[e.summary.console]; S.connectTimes[e.summary.console] = Math.max(1, Math.round(was ? (was * 2 + e.summary.connect_s) / 3 : e.summary.connect_s)); }
        break;
      case "stream_mode":
        if (e.on) S.playedThis = true;
        // In PSRelay: the stream window sits over this page, which stays a plain black stage behind it.
        document.body.classList.toggle("in-app", !!(e.on && e.in_app));
        setStreaming(e.on); if (!e.on) S.connecting = false; break;
      case "notice": toast(e.text, e.level, e.long ? 7000 : 2200); break;
      case "route":
        S.route = e.mode;
        if (e.mode === "away") $("#conn-title").textContent = "Connecting through PSN";
        break;
      case "controller": setController(e); break;
      case "config": // changed in the in-stream Control Center
        S.cfg = e.config; paintFs();
        if ($("#settings").classList.contains("show")) { rerender("st"); rerender("adv"); }
        break;
      case "pair_on_lan":
        S.pairOnLan = e;
        break;
      case "remap_found":
        mapFound(e);
        break;
      case "psn":
        if (e.status === "signed_in") { S.psn = { signed_in: true, online_id: e.online_id, account_id: e.account_id }; if (!$("#pair").classList.contains("show")) toast(`Signed in as ${e.online_id}`); /* pairing: step 1 says it */ }
        else { S.psn = { ...S.psn, busy: false }; if (e.status === "error") toast(e.error, "warn", 7000); }
        paintStatuses();
        if ($("#settings").classList.contains("show")) renderConsolesPanel();
        if ($("#pair").classList.contains("show")) renderPair();
        // Closed after the redraw, so focus comes back to the redrawn row (by id).
        if (e.status === "signed_in" && $("#modal-phone").classList.contains("show")) { clearInterval(PHONE.timer); PHONE.timer = null; closeModal($("#modal-phone")); }
        break;
      case "update": {
        const { type, ...u } = e;
        S.update = u;
        // Not while the update dialog is open or Settings is on screen: the
        // note covered the dialog's Install button and sent you to the page
        // you were already on.
        if (u.status === "available" && !S.updateToasted && !$("#modal-update").classList.contains("show") && !$("#settings").classList.contains("show")) {
          S.updateToasted = true;
          toast(`PSRelay v${u.release.version} is available. Open Settings → System → Software update.`);
        }
        if ($("#modal-update").classList.contains("show")) openUpdate();
        if ($("#settings").classList.contains("show")) rerender("sys");
        break;
      }
    }
  };

  // ------------------------------------------------- status bar polling
  async function pollTelemetry() {
    if (document.body.classList.contains("streaming")) return setTimeout(pollTelemetry, 3000);
    try {
      const t = await api.get_telemetry();
      const b = t.battery || {};
      $("#battery").innerHTML = b.connected ? `${GLYPH.battery(b.pct, b.wired)}<span>${b.wired ? "" : b.pct != null ? b.pct + "%" : ""}</span>` : `<span style="color:var(--text-3)">No controller</span>`;
      const c = S.cfg && S.cfg.consoles[S.focusIndex];
      const f = c && S.found[c.host];
      const dot = $("#net-badge .dot");
      S.ping = t.ping_ms;
      if (t.ping_ms != null) {
        dot.className = `dot ${t.loss_pct > 2 || t.ping_ms > 20 ? "warn" : "good"}`;
        $("#net-text").textContent = `${t.ping_ms} ms`;
      } else if (f) {
        dot.className = `dot ${f.awake ? "good" : "warn"}`;
        $("#net-text").textContent = f.awake ? "Console on" : "Rest mode";
      } else {
        dot.className = "dot"; $("#net-text").textContent = !c ? "No console" : c.host ? "Searching" : S.psn.signed_in ? "Via PSN" : "Not signed in";
      }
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
      if (JSON.stringify(S.found) !== before && NAV.top() === base && S.tab === "consoles") renderConsoles();
    } catch {}
  }
  async function pollDiscovery() {
    await refreshFound();
    setTimeout(pollDiscovery, 15000);
  }

  // Android TV (v1.65): the same page, with the words that are true there.
  function tvWording() {
    const lead = (panel, html) => { const p = $(`[data-panel="${panel}"] .lead`); if (p) p.innerHTML = html; };
    lead("streaming", "Pick a Quality and PSRelay handles the rest. Everything else is under <b>Picture tuning</b>.");
    // v1.88: the TV's only network row (looking for consoles) is under Consoles & Pairing now,
    // so the Network category would be empty; and there's no sound row on the TV.
    $('[data-cat="network"]').remove(); $('[data-panel="network"]').remove();
    // v2.24: the TV's only Controller and sound row is Button mapping (there's no sound row), so the category is just "Controller".
    const ctl = $('[data-cat="controls"]'); if (ctl) ctl.lastChild.textContent = "Controller";
    const ctp = $('[data-panel="controls"] h2'); if (ctp) ctp.textContent = "Controller";
    lead("controls", "Change what each button sends, for the controller in your hand. During a stream, hold <b>Options</b> or press <b>Back</b> for the stream menu.");
    lead("consoles", "Your consoles and pairing a new one. Pairing is built into PSRelay.");
    const help = (key, text) => { const r = STREAM_ROWS.find((x) => x.key === key && !x.pc); if (r) r.help = text; };
    help("resolution", "What the PS5 sends. 1080p is the most this TV app asks for.");
    help("fit", "Fit keeps the true shape. Stretch fills the whole screen.");
  }

  // ------------------------------------------------------------ boot
  NAV.push(base);
  showTab();
  API.then(async (a) => {
    api = a;
    const st = await api.get_state();
    S.lastSession = st.last_session || null;
    S.recent = st.recent_sessions || [];
    S.connectTimes = st.connect_times || {};
    S.platform = st.platform || "windows"; document.body.classList.toggle("androidtv", S.platform === "androidtv");
    if (S.platform === "androidtv") tvWording();
    if (S.platform === "androidtv") { const fs = $("#fs-icon"); fs.style.display = "none"; fs.removeAttribute("data-focus"); } // a TV app is always full screen
    S.cfg = st.config; THEME.apply(S.cfg); if (!S.markDrawn) { S.markDrawn = true; THEME.drawOn($("#brand-mark")); } paintFs(); S.registered = st.registered; S.chiakiFound = st.chiaki_found; S.chiakiBundled = !!st.chiaki_bundled;
    $("#app-version").textContent = `v${st.version}`;
    if (st.notice) setTimeout(() => toast(st.notice, "warn", 9000, false), 1200);
    if (api.get_update_state) { try { S.update = await api.get_update_state(); } catch {} }
    S.focusIndex = Math.min(S.cfg.last_console || 0, Math.max(0, S.cfg.consoles.length - 1));
    renderConsoles();
    if (st.controller) setController(st.controller);
    if (api.psn_state) { try { S.psn = await api.psn_state(); } catch {} paintStatuses(); }
    NAV.renderPrompts();
    if (!logsAnswered() && api.set_logs_consent) {
      await askLogsConsent();
      // First launch: step 2 of setup is adding a console (pairing starts by itself).
      if (!S.cfg.consoles.length) openAdd();
    }
    pollTelemetry();
    if (S.cfg.on_start === "connect") await autoConnect();
    // Consoles added on the home network: ask (once) before looking for them.
    if (S.cfg.lan_search === "ask" && S.cfg.consoles.some((c) => c.host)) setTimeout(() => { if (!S.connecting) askLanSearch(false).then(() => { S.setupSteps = null; }); }, S.setupSteps ? 0 : 600);
    setTimeout(pollDiscovery, 300);
  });
})();
