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
// A container with data-mem="name" (a row of cards, games, streams) remembers
// the item focus left it from; Up or Down back into it lands there (v2.9).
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
    if (layer.focused && layer.focused !== el) { layer.focused.classList.remove("focused"); remember(layer, layer.focused, el); }
    layer.focused = el;
    el.classList.add("focused");
    // v1.92 (field guide: WCAG 4.1.2, screen readers): the focused item also
    // gets the browser's focus, with a role, a name and its value, so Narrator
    // or TalkBack reads what the ring is on. preventScroll: the code below
    // decides scrolling, as before.
    aria(el);
    if (document.activeElement !== el) { try { el.focus({ preventScroll: true }); } catch {} }
    // Focus that follows the mouse never scrolls: scrolling would slide the
    // next item under the pointer and the focus would chase it.
    const row = opts.mouse ? null : el.closest("[data-scroll-row]");
    if (opts.mouse) {
      // nothing to scroll
    } else if (row) {
      // Keep the focused card in view without a layout-thrashing scrollIntoView.
      const left = el.offsetLeft - row.clientWidth / 2 + el.clientWidth / 2;
      row.scrollTo({ left: Math.max(0, left), behavior: opts.instant ? "auto" : "smooth" });
    } else if (el.closest("[data-scroll-col]")) {
      el.scrollIntoView({ block: "nearest", behavior: opts.instant ? "auto" : "smooth" });
    }
    if (!opts.silent) { listeners.change.forEach((f) => f(el, layer)); if (!opts.instant) click("move"); }
    if (layer.onFocus) layer.onFocus(el);
    if (typeof layer.prompts === "function") NAV.renderPrompts();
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

  // Optional menu sounds (Settings > Appearance, off by default). A short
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

  // Row memory: by key (id, else data-stream), because rows are rebuilt.
  function memKey(el) { return el.id ? `#${CSS.escape(el.id)}` : el.dataset.stream !== undefined ? `[data-stream="${el.dataset.stream}"]` : ""; }
  function remember(layer, from, to) {
    const row = from.closest && from.closest("[data-mem]");
    if (!row || row.contains(to)) return;
    const k = memKey(from);
    if (k) (layer.mem = layer.mem || {})[row.dataset.mem] = k;
  }
  function recall(layer, cur, target, all) {
    const row = target && target.closest("[data-mem]");
    if (!row || row.contains(cur) || !layer.mem || !layer.mem[row.dataset.mem]) return target;
    const back = row.querySelector(layer.mem[row.dataset.mem]);
    return back && all.includes(back) ? back : target;
  }

  function centre(r) { return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; }

  function move(dir) {
    const layer = top();
    if (!layer) return;
    const cur = layer.focused && layer.root.contains(layer.focused) ? layer.focused : null;
    const all = focusables(layer);
    if (!cur) { if (all[0]) setFocus(all[0]); return; }

    if ((dir === "left" || dir === "right") && cur.dataset.stepper !== undefined) {
      cur.dispatchEvent(new CustomEvent("step", { detail: dir === "left" ? -1 : 1 }));
      return;
    }
    const vert = dir === "up" || dir === "down";
    const override = cur.dataset[dir];
    if (override) {
      const target = layer.root.querySelector(override);
      if (target) { setFocus(vert ? recall(layer, cur, target, all) : target); return; }
    }
    const ra = cur.getBoundingClientRect();
    const a = centre(ra);
    let best = null, bestScore = Infinity;
    // Up/Down stay inside a [data-nav-group] (e.g. a Settings list): going
    // past its end stops there instead of jumping to another column.
    const group = (dir === "up" || dir === "down") && cur.closest("[data-nav-group]");
    // Up/Down leave a [data-scroll-row] (the game row): never sideways to a
    // tile of the same row because the focused one is drawn bigger (v2.4).
    const row = (dir === "up" || dir === "down") && cur.closest("[data-scroll-row]");
    for (const el of group ? all.filter((e) => group.contains(e)) : all) {
      if (el === cur || (row && row.contains(el))) continue;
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
    if (best) setFocus(vert ? recall(layer, cur, best, all) : best);
    else if (layer.onEdge) layer.onEdge(dir);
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
    document.body.classList.add("hide-cursor");
    if (layer.onAction && layer.onAction(name, layer.focused) === true) return;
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
    if (NAV.keyHook && NAV.keyHook(ev) === true) { ev.preventDefault(); return; }
    const a = KEYS[ev.key];
    if (a) { ev.preventDefault(); action(a); }
  });
  document.addEventListener("mousemove", () => document.body.classList.remove("hide-cursor"));
  document.addEventListener("mouseover", (ev) => {
    const el = ev.target.closest && ev.target.closest("[data-focus]");
    const layer = top();
    if (el && layer && layer.root.contains(el) && el !== layer.focused) setFocus(el, { silent: false, mouse: true });
  });
  document.addEventListener("click", (ev) => {
    const el = ev.target.closest && ev.target.closest("[data-focus]");
    const layer = top();
    if (el && layer && layer.root.contains(el)) {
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
        const opt = ev.target.closest(".seg > span, .swatches > .swatch");
        if (opt && el.contains(opt)) {
          const all = [...opt.parentElement.children];
          const from = all.findIndex((x) => x.classList.contains("on"));
          const to = all.indexOf(opt);
          if (from >= 0 && to !== from) {
            // One step at a time, so each row's own rules (and saving) apply.
            for (let i = 0; i < Math.abs(to - from); i++) el.dispatchEvent(new CustomEvent("step", { detail: to > from ? 1 : -1 }));
          } else if (from < 0) {
            el.dispatchEvent(new CustomEvent("step", { detail: 1 }));
          }
          return;
        }
      }
      el.dispatchEvent(new CustomEvent("confirm", { bubbles: true }));
    }
  });

  window.NAV = {
    // A row was rebuilt for something else (another console's games): drop its memory.
    forget(name) { for (const l of layers) if (l.mem) delete l.mem[name]; },
    push, pop, top, action, setFocus, move, focusables, nudge, click, aria,
    soundsOn: null,
    onChange(f) { listeners.change.push(f); },
    keyHook: null,
    promptsEl: null,
    renderPrompts() {
      const el = NAV.promptsEl;
      const layer = top();
      if (!el || !layer) return;
      const p = typeof layer.prompts === "function" ? layer.prompts(layer.focused) : layer.prompts || [];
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
      el.innerHTML = p.map(([g, label]) => `<span class="prompt" role="button" data-act="${g}">${GLYPH[g] || ""}<span>${label}</span></span>`).join("");
    },
  };
  document.addEventListener("click", (ev) => {
    const p = ev.target.closest && ev.target.closest(".prompt[data-act]");
    if (p) { ev.stopPropagation(); action(p.dataset.act); document.body.classList.remove("hide-cursor"); }
  }, true);
  // The mouse's Back side button and a right-click work as Circle (Back).
  document.addEventListener("mouseup", (ev) => { if (ev.button === 3) { ev.preventDefault(); action("circle"); } });
  document.addEventListener("contextmenu", (ev) => { ev.preventDefault(); if (top() && top().onBack) top().onBack(); });
})();
