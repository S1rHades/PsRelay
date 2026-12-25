// Try things before a stream (v2.40): the controller test, the list of
// controllers and the microphone. app.js opens them from Settings.
window.TRYOUT = function (U) {
  const { $, esc, S, api, openModal, closeModal, toast } = U;
  const tv = () => S.platform === "androidtv";
  const RESTS = [0, 5, 10, 15, 20];

  // ---- controller test: the drawing lights what you press
  const T = { rest: { l: [], r: [] }, hold: 0 };
  const off = (v) => Math.min(100, Math.round(Math.hypot(v[0], v[1])));
  // A stick at rest reads the same for a second. Where it stays then is its drift.
  function settle(side, v, now) {
    const q = T.rest[side]; q.push([now, v]);
    while (q.length > 1 && now - q[0][0] > 1000) q.shift();
    const still = now - q[0][0] > 700 && q.every(([, p]) => Math.abs(p[0] - v[0]) < 3 && Math.abs(p[1] - v[1]) < 3);
    if (still && off(v) < 35) T[side] = off(v);
  }
  const stickSvg = (side) => `<svg viewBox="-60 -60 120 120" aria-hidden="true"><circle r="50" class="edge"/><circle r="${S.cfg.stream.stick_rest / 2}" class="rest"/><path d="M-50 0H50M0 -50V50" class="axis"/><circle r="7" class="at" id="ct-${side}"/></svg>`;
  function say() {
    const worst = Math.max(T.l ?? 0, T.r ?? 0), set = S.cfg.stream.stick_rest;
    if (T.l === undefined && T.r === undefined) return "Let go of both sticks for a second to see where they rest.";
    if (worst < 3) return "Both sticks rest in the middle.";
    const fits = RESTS.find((r) => r > worst);
    return worst < set ? `A stick rests ${worst}% off the middle. Your rest zone of ${set}% hides it.`
      : `A stick rests ${worst}% off the middle. ${fits ? `Set Stick rest zone to ${fits}% to hide it.` : "That is more than a rest zone can hide."}`;
  }
  async function openTest() {
    const m = $("#modal-tryout"), info = await api.controller_info();
    if (!info || !info.connected) return toast("Connect a controller first.", "warn");
    if (!(await api.watch_controller(true))) return toast("Finish your stream first.", "warn");
    T.l = T.r = undefined; T.rest = { l: [], r: [] };
    m.className = "modal page tryout test"; m.setAttribute("aria-label", "Controller test");
    m.innerHTML = `<div class="mp-head"><h2>Controller test</h2><span class="mp-count">${esc(info.name)}</span></div>
      <div class="ct-pad">${PADFIG.has(info.family) ? PADFIG.draw({ family: info.family }) : `<div class="ct-names" id="ct-names"></div>`}</div>
      <div class="ct-side"><div class="ct-sticks"><div>${stickSvg("l")}<b>Left stick</b><small id="ct-lt"></small></div><div>${stickSvg("r")}<b>Right stick</b><small id="ct-rt"></small></div></div>
        ${["L2", "R2"].map((n) => `<div class="ct-trig"><b>${n}</b><i><u id="ct-${n}"></u></i><span id="ct-${n}t">0%</span></div>`).join("")}
        <p id="ct-say">${say()}</p></div>`;
    openModal(m, { prompts: [["circle", document.body.classList.contains("no-pad") ? "Back" : "Hold to leave"]], onBack: close });
  }
  function close() {
    clearTimeout(T.hold); T.hold = 0;
    api.watch_controller(false);
    closeModal($("#modal-tryout"));
  }
  function pad(st) {
    const m = $("#modal-tryout");
    if (!m.classList.contains("show") || !m.classList.contains("test")) return;
    if (!st) { close(); return toast("The controller was disconnected.", "warn"); }
    m.querySelectorAll(".pf g[data-k]").forEach((g) => g.classList.toggle("on", st.on.includes(g.dataset.k)));
    const names = $("#ct-names"); if (names) names.textContent = st.on.map((k) => PADFIG.names[k] || k.toUpperCase()).join(", ") || "Press anything";
    for (const s of ["l", "r"]) {
      $(`#ct-${s}`).style.transform = `translate(${st[s][0] / 2}px, ${st[s][1] / 2}px)`;
      settle(s, st[s], performance.now());
      $(`#ct-${s}t`).textContent = T[s] === undefined ? `${off(st[s])}%` : `${off(st[s])}%, rests at ${T[s]}%`;
    }
    ["L2", "R2"].forEach((n, i) => { const v = Math.max(0, st.t[i]); $(`#ct-${n}`).style.transform = `scaleX(${v / 100})`; $(`#ct-${n}t`).textContent = `${v}%`; });
    $("#ct-say").textContent = say();
    // Every button lights here, so leaving takes a held Circle.
    if (!st.on.includes("circle")) { clearTimeout(T.hold); T.hold = 0; } else if (!T.hold) T.hold = setTimeout(close, 800);
  }

  // ---- every controller that is connected
  async function openPads() {
    const m = $("#modal-tryout"), list = await api.controllers();
    m.className = "modal tryout pads"; m.setAttribute("aria-label", "Your controllers");
    const how = (p) => [p.bluetooth === true ? "Bluetooth" : p.bluetooth === false ? "Cable" : "", p.pct == null ? "" : tv() ? `battery ${p.pct}%` : `battery ${p.pct > 70 ? "full" : p.pct > 30 ? "half" : p.pct > 10 ? "low" : "almost empty"}`].filter(Boolean).join(", ");
    m.innerHTML = `<h2>Your controllers</h2><p>${list.length > 1 ? "All of them work in a stream, as one player." : list.length ? "This one is ready to play." : "None is connected. Plug one in, or pair it over Bluetooth."}</p>
      <div class="list">${list.map((p) => `<div class="ctl${p.used ? " used" : ""}">${PADFIG.has(p.family) ? PADFIG.draw({ family: p.family }) : ""}<div><b>${esc(p.name || "Controller")}</b><small>${esc(how(p))}</small></div>${p.pct == null ? "" : GLYPH.battery(p.pct)}${p.used && list.length > 1 ? "<span>Used last</span>" : ""}</div>`).join("")}</div>
      <div class="actions"><span class="btn" data-focus id="pads-ok">Done</span></div>`;
    $("#pads-ok", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { onBack: () => closeModal(m) });
  }

  // ---- microphone: bars that move with your voice
  const N = 24;
  const M = { bars: [], top: 0, timer: 0 };
  async function openMic() {
    const m = $("#modal-tryout"), r = await api.mic_check(true);
    if (!r.ok) return toast(r.error, "warn", 6000);
    M.bars = Array(N).fill(0); M.top = 0;
    m.className = "modal tryout mic"; m.setAttribute("aria-label", "Mic check");
    m.innerHTML = `<h2>Mic check</h2><p>${esc(r.name)}</p><div class="mic-bars" aria-hidden="true">${"<i></i>".repeat(N)}</div><p id="mc-say" role="status">Say something.</p>
      <p class="quiet">Nothing is recorded or sent. In a stream you still start muted, unless you changed that.</p><div class="actions"><span class="btn" data-focus id="mc-ok">Done</span></div>`;
    const end = () => { clearTimeout(M.timer); api.mic_check(false); closeModal(m); };
    $("#mc-ok", m).addEventListener("confirm", end);
    openModal(m, { onBack: end });
    M.timer = setTimeout(() => { if (M.top < 45) $("#mc-say").textContent = M.top < 8 ? "Nothing heard. Check the mic isn't muted in Windows, or on the controller." : "Very quiet. Move closer, or raise the level in Windows' sound settings."; }, 5000);
  }
  function micLevel(v) {
    const m = $("#modal-tryout");
    if (!m.classList.contains("show") || !m.classList.contains("mic")) return;
    M.bars.push(v); M.bars.shift();
    M.top = Math.max(M.top, v);
    m.querySelectorAll(".mic-bars i").forEach((el, i) => { el.style.transform = `scaleY(${Math.max(0.04, M.bars[i] / 100)})`; });
    if (M.top >= 45) $("#mc-say").textContent = "PSRelay hears you.";
  }

  // Each asks PSRelay first, and they share one pop-up: a second press meanwhile would open another over it.
  let busy = false;
  const once = (open) => async () => { if (busy) return; busy = true; try { await open(); } finally { busy = false; } };
  return { openTest: once(openTest), openPads: once(openPads), openMic: once(openMic), pad, micLevel };
};
