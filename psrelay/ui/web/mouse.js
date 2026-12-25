// The mouse (v2.48): moving it turns the menus into ordinary PC menus. A click
// chooses, pointing at something changes nothing, and what only had a button
// hint gets a button. A controller button or an arrow key brings the focus
// ring and the hints back. The TV never leaves the controller's way.
//
// The markup for both ways is in the page: .m-only and .m-say show with the
// mouse, .p-say without it (style.css, "The mouse"). Anything with data-act
// does what that controller button would.
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const body = document.body, M = { on: false };
  const icon = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
  const ICONS = { back: icon("M14.5 5.5L8 12l6.5 6.5"), next: icon("M9.5 5.5L16 12l-6.5 6.5"), close: icon("M6 6l12 12M18 6L6 18"), more: icon("M5.5 12h.01M12 12h.01M18.5 12h.01"), down: icon("M6 9.5l6 6 6-6") };
  M.icons = ICONS;
  // A round button that shows with the mouse only.
  M.round = (look, act, name, cls = "") => `<span class="m-only m-round ${look} ${cls}" role="button" data-act="${act}" title="${name}" aria-label="${name}">${ICONS[look]}</span>`;

  // ---- On and off
  let x = null, y = 0; // where it was when the controller was last used
  document.addEventListener("mousemove", (e) => {
    if (M.on) return;
    if (x === null) { x = e.clientX; y = e.clientY; }
    else if (Math.abs(e.clientX - x) + Math.abs(e.clientY - y) > 12) M.set(true); // a nudged table isn't the mouse
  });
  M.set = (on) => {
    if (M.on === on || body.classList.contains("androidtv")) return;
    M.on = on; x = null;
    body.classList.toggle("mouse", on);
    const l = NAV.top(); shut();
    if (!l) return;
    if (on) { if (l.focused) l.focused.classList.remove("focused"); }
    else {
      const el = l.focused && l.root.contains(l.focused) ? l.focused : NAV.focusables(l)[0];
      if (el) { NAV.setFocus(el, { instant: true, silent: true }); el.getAnimations({ subtree: true }).forEach((a) => a instanceof CSSTransition && a.finish()); } // the ring is there at once
    }
    NAV.renderPrompts();
  };

  // Pointing at a setting shows its help, and at a button in Button mapping or
  // a background what it is. The icon moves; nothing is chosen.
  let wait = 0;
  M.over = (el, layer) => {
    clearTimeout(wait);
    if (!el || !layer || !layer.root.contains(el)) return;
    if (layer.onPoint) wait = setTimeout(() => M.on && NAV.top() === layer && el.isConnected && layer.onPoint(el), 80);
    MOTION.wake(el);
  };

  const textAt = (row, i) => row.fmt(row.values ? row.values[i] : row.min + i * row.step);
  // ---- A click on a setting. True: nothing more to do.
  const jump = (el, n) => { if (n) el.dispatchEvent(new CustomEvent("step", { detail: n })); };
  M.value = (ev, el) => {
    if (ev.target.closest(".m-slide")) return true;
    if ($(".m-drop", el)) { drop(el); return true; }
    return el.querySelectorAll(".seg > span").length !== 2; // beside the choices of a longer row: no accidents. A switch flips.
  };

  // A list of values, opened under its button.
  let menu = null, eaten = false;
  function drop(el) {
    const at = $(".m-drop", el), row = el._row, now = +at.dataset.at;
    const all = Array.from({ length: +at.dataset.n + 1 }, (_, i) => textAt(row, i));
    const z = parseFloat(getComputedStyle(body).zoom) || 1, r = at.getBoundingClientRect(), m = document.createElement("div");
    m.className = "m-menu"; m.setAttribute("role", "listbox");
    all.forEach((t, i) => { const d = document.createElement("div"); d.textContent = t; d.setAttribute("role", "option"); d.setAttribute("aria-selected", i === now); m.append(d); });
    body.append(m);
    const w = Math.max(m.offsetWidth, r.width / z), h = m.offsetHeight, up = r.bottom / z + h + 16 > innerHeight / z;
    Object.assign(m.style, { minWidth: `${w}px`, left: `${Math.max(12, Math.min(innerWidth / z - w - 12, LANG.rtl() ? r.left / z : r.right / z - w))}px`, top: `${up ? Math.max(12, r.top / z - h - 6) : r.bottom / z + 6}px` });
    menu = { m, i: now, pick: (i) => { shut(); jump(el, i - now); } };
    light(0); m.classList.add("show");
    m.addEventListener("click", (e) => { e.stopPropagation(); const i = [...m.children].indexOf(e.target); if (i >= 0) menu.pick(i); });
    m.addEventListener("mousemove", (e) => { const i = [...m.children].indexOf(e.target); if (i >= 0 && menu) light(i - menu.i, true); });
  }
  function light(d, still) {
    const c = [...menu.m.children]; menu.i = Math.max(0, Math.min(c.length - 1, menu.i + d));
    c.forEach((o, i) => o.classList.toggle("at", i === menu.i)); if (!still) c[menu.i].scrollIntoView({ block: "nearest" });
  }
  function shut() { if (!menu) return false; const { m } = menu; menu = null; m.remove(); return true; }
  // A click beside an open list only closes it. (The side button is Back: M.press closes it.)
  document.addEventListener("pointerdown", (e) => { if (e.button !== 3) eaten = !!menu && !menu.m.contains(e.target) && shut(); }, true);
  document.addEventListener("click", (e) => { if (eaten) e.stopImmediatePropagation(); eaten = false; }, true);
  document.addEventListener("wheel", (e) => { if (menu && !menu.m.contains(e.target)) shut(); }, { passive: true });

  // A press while the mouse is in charge. True: it has done its work. Back and
  // full screen are safe without a ring; anything else first brings it back.
  M.press = (name) => {
    if (menu) {
      if (name === "up" || name === "down") light(name === "up" ? -1 : 1);
      else if (name === "cross") menu.pick(menu.i); else shut();
      return true;
    }
    if (!M.on) x = null;
    if (!M.on || name === "circle" || name === "options") return false;
    M.set(false); return true;
  };

  // ---- Sliders: drag, or click along the line. Saved when you let go.
  document.addEventListener("pointerdown", (e) => {
    const s = e.button === 0 && e.target.closest && e.target.closest(".m-slide"); if (!s) return;
    const el = s.closest(".row"), row = el._row, n = +s.dataset.n, was = +s.dataset.at; let i = was;
    const at = (ev) => {
      const r = s.getBoundingClientRect(), k = (ev.clientX - r.left) / r.width;
      i = Math.round(Math.max(0, Math.min(1, LANG.rtl() ? 1 - k : k)) * n);
      s.style.setProperty("--v", i / n); $(".said", el).textContent = textAt(row, i);
    };
    const end = (ev) => {
      removeEventListener("pointermove", at); removeEventListener("pointerup", end); removeEventListener("pointercancel", end); s.classList.remove("held");
      if (ev.type === "pointercancel") { i = was; s.style.setProperty("--v", was / n); }
      if (el.isConnected) { NAV.setFocus(el, { mouse: true, silent: true }); jump(el, i - was); }
    };
    e.preventDefault(); s.classList.add("held"); at(e);
    addEventListener("pointermove", at); addEventListener("pointerup", end); addEventListener("pointercancel", end);
  });

  // ---- Buttons for what only had a hint: Back or a cross to close, and the
  // hints' own words (Every number, Compare, Undo, Save report).
  M.paint = (layer, prompts) => {
    if (!M.on || !layer) return;
    const r = layer.root, says = Object.fromEntries(prompts), head = $(":scope > .set-head, :scope > .h-head > div", r);
    if (head) { if (!$(":scope > .m-back", head)) head.insertAdjacentHTML("afterbegin", M.round("back", "circle", "Back", "m-back")); }
    else if (r.matches(".modal:not(.launch, .confirm)") && !$(":scope > .m-x", r)) r.insertAdjacentHTML("beforeend", M.round("close", "circle", "Close", "m-x"));
    const host = r.id === "settings" ? head : $(".actions, .mp-head", r);
    if (!host || r.id === "modal-ps5s") return;
    const want = ["square", "triangle", ...(r.classList.contains("fail") ? ["circle"] : [])].filter((g) => says[g]);
    const html = want.map((g) => `<span class="m-only m-tool" role="button" data-act="${g}">${says[g]}</span>`).join("");
    if (host._tools === html && (!html || $(":scope > .m-tool", host))) return;
    host._tools = html; host.querySelectorAll(":scope > .m-tool").forEach((e) => e.remove());
    host.insertAdjacentHTML("beforeend", html);
  };
  window.MOUSE = M;
})();
