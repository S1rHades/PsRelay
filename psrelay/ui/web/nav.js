// Spatial navigation for controller-only use.
//
// The UI is a stack of layers (screen → drawer → modal → keyboard). Only the
// top layer receives input, so focus can never escape a modal. Each layer
// declares its own button prompts and its own Back behaviour, which keeps
// Circle = back and Cross = confirm on every screen.
//
// Movement is geometric: from the focused element, pick the nearest focusable
// whose centre lies in the pressed direction, weighting off-axis distance
// more heavily so rows and columns feel "sticky" the way PS5 menus do.
// An element can override that with data-up / data-down / data-left / data-right="#id".
// Elements with data-stepper consume Left/Right to change their value.
(function () {
  const layers = [];
  const listeners = { change: [] };

  function top() { return layers[layers.length - 1]; }

  function focusables(layer) {
    return Array.from(layer.root.querySelectorAll("[data-focus]")).filter((el) => {
      if (el.hasAttribute("disabled") || el.closest("[hidden],[data-inactive]")) return false;
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    });
  }

  function setFocus(el, opts = {}) {
    const layer = top();
    if (!layer || !el) return;
    const from = layer.focused;
    // The ring sits 5 px outside the item, so its corners need 5 px more to run parallel.
    const r = parseFloat(getComputedStyle(el).borderTopLeftRadius);
    el.style.setProperty("--ring-r", `${r ? r + 5 : 4}px`);
    if (!opts.instant && !opts.mouse) MOTION.focus(from, el);
    if (from && from !== el) from.classList.remove("focused");
    layer.focused = el;
    if (!MOUSE.on) el.classList.add("focused");
    // v1.92 (field guide: WCAG 4.1.2, screen readers): the focused item also
    // gets the browser's focus, with a role, a name and its value, so Narrator
    // or TalkBack reads what the ring is on. preventScroll: the code below
    // decides scrolling, as before.
    aria(el);
    if (document.activeElement !== el) { try { el.focus({ preventScroll: true }); } catch {} }
    if (from !== el) MOTION.wake(el, opts.instant);
    MOTION.glide(el);
    // Focus that follows the mouse never scrolls: scrolling would slide the
    // next item under the pointer and the focus would chase it.
    if (!opts.mouse && el.closest("[data-scroll-col]")) el.scrollIntoView({ block: "nearest", behavior: opts.instant ? "auto" : "smooth" });
    if (!opts.silent) { listeners.change.forEach((f) => f(el, layer)); if (!opts.instant) click("move"); }
    if (layer.onFocus) layer.onFocus(el);
    if (typeof layer.prompts === "function" || MOUSE.on) NAV.renderPrompts();
  }

  // Role, name and value for the item in focus (and again after a step).
  function aria(el) {
    if (!el || !el.setAttribute) return;
    if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "-1");
    const stepper = el.dataset.stepper !== undefined;
    if (!el.getAttribute("role")) el.setAttribute("role", stepper ? "slider" : "button");
    const label = el.querySelector(".label, .name, .pcard-name, .set-cat-name");
    const help = el.querySelector(".help .hf, .help, .sub, .pcard-sub");
    if (label && !el.hasAttribute("aria-label")) {
      el.setAttribute("aria-label", label.textContent.trim());
    }
    if (help) el.setAttribute("aria-description", help.textContent.trim());
    if (stepper) {
      const on = el.querySelector(".seg .on, .swatch.on");
      const val = on ? (on.textContent || on.title || "").trim() : (el.querySelector(".value") || el).textContent.replace(/[‹›]/g, "").trim();
      el.setAttribute("aria-valuetext", val);
    }
    const exp = el.querySelector(".value > span:first-child");
    if (!stepper && exp && /^(Show|Hide)$/.test(exp.textContent.trim())) el.setAttribute("aria-expanded", exp.textContent.trim() === "Hide" ? "true" : "false");
  }

  // v1.92 (field guide: interaction states, pressed within 100 ms): Cross
  // gives the focused item a short visible press, even when what it opens
  // takes a moment.
  function pressed(el) {
    if (!el) return;
    el.classList.remove("pressed"); void el.offsetWidth;
    el.classList.add("pressed");
    clearTimeout(el._pressT); el._pressT = setTimeout(() => el.classList.remove("pressed"), 140);
  }

  // Optional menu sounds (Settings > PSRelay, off by default). A short
  // synthesised tick, so there's no audio file to ship. Never while streaming.
  let actx = null;
  function click(kind) {
    if (!NAV.soundsOn || !NAV.soundsOn() || document.body.classList.contains("streaming")) return;
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      const t = actx.currentTime, o = actx.createOscillator(), g = actx.createGain();
      o.type = "sine";
      o.frequency.setValueAtTime(kind === "confirm" ? 880 : kind === "back" ? 440 : 660, t);
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(kind === "move" ? 0.035 : 0.06, t + 0.005);
      g.gain.exponentialRampToValueAtTime(0.0001, t + (kind === "move" ? 0.05 : 0.09));
      o.connect(g).connect(actx.destination);
      o.start(t); o.stop(t + 0.1);
    } catch {}
  }

  function centre(r) { return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }

  function move(dir) {
    const layer = top();
    if (!layer) return;
    const cur = layer.focused && layer.root.contains(layer.focused) ? layer.focused : null;
    const all = focusables(layer);
    if (!cur) { if (all[0]) setFocus(all[0]); return; }

    if ((dir === "left" || dir === "right") && cur.dataset.stepper !== undefined) {
      cur.dispatchEvent(new CustomEvent("step", { detail: reading(dir, cur) === "left" ? -1 : 1 }));
      return;
    }
    const override = cur.dataset[reading(dir, cur)];
    if (override) {
      const target = layer.root.querySelector(override);
      if (target) { setFocus(target); return; }
    }
    const ra = cur.getBoundingClientRect();
    const a = centre(ra);
    let best = null, bestScore = Infinity;
    // Up/Down stay inside a [data-nav-group] (e.g. a Settings list): going
    // past its end stops there instead of jumping to another column.
    const group = (dir === "up" || dir === "down") && cur.closest("[data-nav-group]");
    for (const el of group ? all.filter((e) => group.contains(e)) : all) {
      if (el === cur) continue;
      const rb = el.getBoundingClientRect();
      // Left/Right stay on the same row: the target must overlap vertically.
      if ((dir === "left" || dir === "right") && (rb.bottom <= ra.top + 4 || rb.top >= ra.bottom - 4)) continue;
      const b = centre(rb);
      const dx = b.x - a.x, dy = b.y - a.y;
      let primary, ortho;
      if (dir === "left") { primary = -dx; ortho = Math.abs(dy); }
      if (dir === "right") { primary = dx; ortho = Math.abs(dy); }
      if (dir === "up") { primary = -dy; ortho = Math.abs(dx); }
      if (dir === "down") { primary = dy; ortho = Math.abs(dx); }
      if (primary <= 4) continue;
      const score = primary + ortho * 2.4;
      if (score < bestScore) { bestScore = score; best = el; }
    }
    if (best) setFocus(best);
    else if (layer.onEdge) layer.onEdge(reading(dir, cur));
    else nudge(cur, dir);
  }

  // Nothing that way: the focused item bumps the edge (120 ms, 4 px), so a
  // press never looks ignored. Reduced motion: a brief brightness flash.
  function nudge(el, dir) {
    if (!el) return;
    el.classList.remove("nudge-up", "nudge-down", "nudge-left", "nudge-right");
    void el.offsetWidth; // restart the animation
    el.classList.add(`nudge-${dir}`);
    clearTimeout(el._nudgeT);
    el._nudgeT = setTimeout(() => el.classList.remove(`nudge-${dir}`), 160);
  }

  function push(layer) {
    // layer: { root, prompts: [[glyph, label]...], onBack, onAction(action) → bool, initial }
    if (NAV.woke) NAV.woke();
    if (top() && top().focused) top().focused.classList.remove("focused");
    layers.push(layer);
    const first = (layer.initial && layer.root.querySelector(layer.initial)) || focusables(layer)[0];
    if (first) setFocus(first, { instant: true });
    NAV.renderPrompts();
  }

  function pop() {
    const layer = layers.pop();
    if (layer && layer.focused) layer.focused.classList.remove("focused");
    const t = top();
    // The item focused before may have been redrawn meanwhile (e.g. a list
    // refreshed while a dialog was open): find its replacement by id rather
    // than jumping to the first item on the page.
    if (t && t.focused && !t.root.contains(t.focused) && t.focused.id) {
      const again = document.getElementById(t.focused.id);
      if (again && t.root.contains(again)) t.focused = again;
    }
    if (t && t.focused && t.root.contains(t.focused)) setFocus(t.focused, { instant: true, silent: true });
    else if (t) { const f = focusables(t)[0]; if (f) setFocus(f, { instant: true }); }
    NAV.renderPrompts();
    return layer;
  }

  function action(name) {
    const layer = top();
    if (!layer) return;
    if (!MOUSE.on) document.body.classList.add("hide-cursor");
    if (NAV.woke && NAV.woke()) return; // the home screen was resting: the press only brings it back
    if (MOUSE.press(name)) return;
    MOTION.press();
    const pressedHint = MOTION.hint(name);
    act(layer, name);
    pressedHint();
  }
  // Arabic runs from right to left, so Left there is what Right is here: the next
  // choice, or back to the list on that side. A graph keeps its direction.
  const SWAP = { left: "right", right: "left" };
  const reading = (dir, el) => (SWAP[dir] && LANG.rtl() && !(el && el.closest('[dir="ltr"]')) ? SWAP[dir] : dir);
  function act(layer, name) {
    // With the mouse Back leaves the page, whatever was clicked on it last.
    if (!(MOUSE.on && name === "circle") && layer.onAction && layer.onAction(reading(name, layer.focused), layer.focused) === true) return;
    switch (name) {
      case "up": case "down": case "left": case "right": move(name); break;
      case "cross":
        click("confirm");
        pressed(layer.focused);
        if (layer.focused) layer.focused.dispatchEvent(new CustomEvent("confirm", { bubbles: true }));
        break;
      case "circle": if (layer.onBack) { click("back"); layer.onBack(); } break;
    }
  }

  // Keyboard fallback, mirroring the controller.
  const KEYS = {
    ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
    Enter: "cross", " ": "cross", Escape: "circle", Backspace: "circle",
    q: "l1", e: "r1", t: "triangle", s: "square", Tab: "options", PageUp: "l2", PageDown: "r2",
  };
  document.addEventListener("keydown", (ev) => {
    if (ev.target.tagName === "INPUT") return; // typing in the mouse's text field (osk.js)
    if (NAV.keyHook && NAV.keyHook(ev) === true) { ev.preventDefault(); return; }
    const a = KEYS[ev.key];
    if (a) { ev.preventDefault(); action(a); }
  });
  document.addEventListener("mousemove", () => { document.body.classList.remove("hide-cursor"); if (NAV.woke) NAV.woke(); });
  document.addEventListener("mouseover", (ev) => {
    const el = ev.target.closest && ev.target.closest("[data-focus]");
    const layer = top();
    if (MOUSE.on) return MOUSE.over(el, layer);
    if (!document.body.classList.contains("androidtv")) return; // a PC: the pointer chooses nothing by being there
    if (el && layer && layer.root.contains(el) && el !== layer.focused) setFocus(el, { silent: false, mouse: true });
  });
  // A click or a tap that brings the resting home screen back does nothing else either.
  let waking = false;
  document.addEventListener("pointerdown", () => { waking = !!(NAV.woke && NAV.woke()); }, true);
  document.addEventListener("click", (ev) => { if (waking) ev.stopImmediatePropagation(); waking = false; }, true);
  document.addEventListener("click", (ev) => {
    const el = ev.target.closest && ev.target.closest("[data-focus]");
    const layer = top();
    if (el && layer && layer.root.contains(el)) {
      MOUSE.set(true);
      setFocus(el, { mouse: true });
      // Settings with a value (data-stepper): the mouse does what Left/Right
      // does on the controller. ‹ goes back, › forward, and clicking one of
      // the options (Off / On, a colour) picks it. Anywhere else on the row
      // steps forward, like Cross.
      if (el.dataset.stepper !== undefined) {
        const chev = ev.target.closest(".chev");
        if (chev && el.contains(chev)) {
          const chevs = [...el.querySelectorAll(".chev")];
          el.dispatchEvent(new CustomEvent("step", { detail: chevs.indexOf(chev) === 0 && chevs.length > 1 ? -1 : 1 }));
          return;
        }
        const opt = ev.target.closest(".seg > span, .swatches > .swatch, .app-icons > span, .lamps > i");
        if (opt && el.contains(opt)) {
          const all = [...opt.parentElement.children], n = all.indexOf(opt) - all.findIndex((x) => x.classList.contains("on"));
          if (n) el.dispatchEvent(new CustomEvent("step", { detail: n })); // straight there: one change, one save, one Undo
          return;
        }
        if (MOUSE.on && MOUSE.value(ev, el)) return;
      }
      act(layer, "cross"); // all that Cross does, also what a page does with it itself
    }
  });

  window.NAV = {
    push, pop, top, action, setFocus, move, focusables, nudge, click, aria,
    soundsOn: null,
    woke: null,
    onChange(f) { listeners.change.push(f); },
    keyHook: null,
    promptsEl: null,
    renderPrompts() {
      const el = NAV.promptsEl;
      const layer = top();
      if (!el || !layer) return;
      const p = typeof layer.prompts === "function" ? layer.prompts(layer.focused) : layer.prompts || [];
      MOUSE.paint(layer, p);
      // Each prompt is also a button: with a mouse (or no controller at all)
      // clicking it does exactly what pressing that button would.
      // Without a controller the bar is for the mouse: plain buttons, no
      // key hints. "Select" and D-pad hints are left out (click the item
      // itself), and Back comes first, on the left, where people look for it.
      if (document.body.classList.contains("no-pad")) {
        const shown = p.filter(([g]) => g !== "cross" && g !== "dpad");
        shown.sort((a, b) => (b[0] === "circle") - (a[0] === "circle"));
        el.innerHTML = shown.map(([g, label]) => `<span class="prompt mouse${g === "circle" ? " back" : ""}" role="button" data-act="${g}">${g === "circle" ? '<span class="back-arrow">‹</span>' : ""}<span>${label}</span></span>`).join("");
        return;
      }
      // (A TV's remote has no key for some: those prompts are left out.)
      el.innerHTML = p.filter(([g]) => GLYPH[g] !== "").map(([g, label]) => `<span class="prompt" role="button" data-act="${g}">${GLYPH[g] || ""}${GLYPH.family === "remote" && label === "Back" ? "" : `<span>${label}</span>`}</span>`).join("");
    },
  };
  document.addEventListener("click", (ev) => {
    const p = ev.target.closest && ev.target.closest("[data-act]");
    if (!p) return;
    ev.stopPropagation(); MOUSE.set(true);
    const on = p.closest("[data-focus]"); if (on) setFocus(on, { mouse: true, silent: true }); // the one it belongs to
    if (top()) act(top(), p.dataset.act); document.body.classList.remove("hide-cursor");
  }, true);
  // The mouse's Back side button works as Circle. A right-click opens the menu
  // of what it's on, where there is one, and does nothing elsewhere (on a TV it's Back).
  document.addEventListener("mouseup", (ev) => { if (ev.button === 3) { ev.preventDefault(); action("circle"); } });
  document.addEventListener("contextmenu", (ev) => { ev.preventDefault();
    if (document.body.classList.contains("androidtv")) { if (top() && top().onBack) top().onBack(); return; }
    const own = ev.target.closest("[data-focus]"), more = own && own.querySelector(".m-round.more"); if (more) more.click();
  });
})();
