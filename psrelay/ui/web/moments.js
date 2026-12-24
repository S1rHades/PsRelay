// More menu motion (v2.38), for the pages: home, Your PS5s, pairing,
// connecting, after a stream, Settings and notices. The rules are motion.js's:
// it says something, takes 500 ms at most, is never waited for, and does not
// run with Reduce motion or while streaming. Only transforms, opacity and clips
// move, so the page is laid out once and the graphics chip does the rest.
(function () {
  const { on, still, play, box, zoomOf, trace, travel, digits } = MOTION.kit;
  const all = (root, q) => (root ? [...root.querySelectorAll(q)] : []);
  const after = (a, f) => a.finished.catch(() => {}).then(f);
  const SVG = "http://www.w3.org/2000/svg";
  const shape = (svg, name, set, cls) => { const el = document.createElementNS(SVG, name); el.setAttribute("class", cls); for (const k in set) el.setAttribute(k, set[k]); svg.append(el); return el; };

  // A copy that stays where `el` was, over the page, takes no input and says nothing.
  function ghost(el) {
    const r = box(el); if (!r) return null;
    const k = zoomOf(el), g = el.cloneNode(true);
    for (const x of [g, ...g.querySelectorAll("[id], [data-focus]")]) { x.removeAttribute("id"); x.removeAttribute("data-focus"); x.classList.remove("focused"); }
    const step = el.closest("[data-step]"); if (step) g.dataset.step = step.dataset.step; // how far its lights had risen
    g.setAttribute("aria-hidden", "true");
    Object.assign(g.style, { position: "fixed", margin: 0, zIndex: 280, pointerEvents: "none", inset: "auto", left: `${r.left / k}px`, top: `${r.top / k}px`, width: `${r.width / k}px`, height: `${r.height / k}px` });
    document.body.append(g);
    return g;
  }
  // The part of `el` that lies over the box `r`, as a clip.
  function over(el, r, round = 16) {
    const all = el.getBoundingClientRect(), k = zoomOf(el), px = (v) => `${Math.max(0, v / k).toFixed(1)}px`;
    return `inset(${px(r.top - all.top)} ${px(all.right - r.right)} ${px(all.bottom - r.bottom)} ${px(r.left - all.left)} round ${round}px)`;
  }
  const FULL = "inset(0px 0px 0px 0px round 0px)";

  // 73, 74, 118. A page opens out of the item that opened it, and folds back into it.
  function bloom(el, from) { if (on() && from && box(el)) play(el, [{ clipPath: over(el, from), opacity: 0.4 }, { opacity: 1, offset: 0.4 }, { clipPath: FULL, opacity: 1 }], 320); }
  function furl(el, to) { if (on() && to && box(el)) play(el, [{ clipPath: FULL, opacity: 1 }, { clipPath: over(el, to), opacity: 1, offset: 0.8 }, { clipPath: over(el, to), opacity: 0 }], 260); }

  // 55. Before the first PS5: light draws the way from this screen to it.
  function first(way) {
    const dots = on() && way && way.querySelector(".w-dots"); if (!dots) return;
    const p = shape(way, "path", { d: dots.getAttribute("d") }, "w-line");
    trace(p, 480, { delay: 200 });
    after(play(p, [{ opacity: 1 }, { opacity: 0 }], 400, { delay: 1100, fill: "both" }), () => p.remove());
  }
  // 69. The way to the PS5 lights up when it is found; when it is lost the light goes out over the dots.
  function way(svg, lit) {
    const p = on() && svg && svg.querySelector(lit ? ".w-lit" : ".w-dots"); if (!p) return;
    if (lit) return trace(p, 460);
    const old = shape(svg, "path", { d: p.getAttribute("d") }, "w-lit");
    after(play(old, [{ opacity: 1 }, { opacity: 0 }], 360, { fill: "forwards" }), () => old.remove());
  }
  // 65. The S that opens PSRelay stretches into that way.
  function strand(mark, svg) {
    const p = svg && svg.querySelector(".w-lit"), a = on() && box(mark), b = p && box(p.parentElement); if (!a || !b) return;
    const w = b.width * 0.5, x = b.left + b.width * 0.72, y = b.top + b.height * 0.55, k = zoomOf(mark);
    const end = `translate(${(x - a.left - a.width / 2) / k}px, ${(y - a.top - a.height / 2) / k}px) scale(${(w / a.width).toFixed(3)}, 0.02)`;
    play(mark, [{ transform: "none", opacity: 1 }, { transform: end, opacity: 1, offset: 0.85 }, { transform: end, opacity: 0 }], 440, { fill: "forwards", easing: "ease-in-out" });
    trace(p, 300, { delay: 360 });
  }
  // 70, 120. A number rolls to its new value.
  function tally(el, was) { const now = el && el.textContent; if (!on() || was == null || was === now) return; el.textContent = was; digits(el, now); if (was.length !== now.length) play(el, [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], 180); }
  // 72, 114. One sweep of light across it.
  function sheen(el) {
    if (!on() || !box(el)) return;
    const s = document.createElement("i"); s.className = "sheen"; s.setAttribute("aria-hidden", "true"); el.append(s);
    after(play(s.appendChild(document.createElement("i")), [{ transform: "translateX(-100%)" }, { transform: "translateX(100%)" }], 500, { easing: "ease-in-out" }), () => s.remove());
  }
  // 75. The dotted line where the first stream will go draws itself.
  function sketch(svg) { if (on() && svg) play(svg, [{ clipPath: "inset(-10px 100% -10px 0)" }, { clipPath: "inset(-10px 0 -10px 0)" }], 500, { easing: "ease-out" }); }
  // 76. The full screen symbol's corners move apart, or together.
  function icon(svg, out) { if (on() && svg) play(svg, [{ transform: `scale(${out ? 0.6 : 1.4})` }, { transform: `scale(${out ? 1.12 : 0.9})`, offset: 0.6 }, { transform: "none" }], 320); }
  // 77. The light in the battery moves to its new level.
  function level(el, was, now) {
    const p = on() && was != null && was !== now && el.querySelector(".lit, .low"); if (!p) return;
    p.style.transformOrigin = "5px 0"; play(p, [{ transform: `scaleX(${(was / Math.max(1, now)).toFixed(2)})` }, { transform: "none" }], 500);
  }
  // 79. After a rest the item you are on comes back first, the others in turn.
  function rouse(els) { if (on()) els.filter(Boolean).forEach((el, i) => play(el, [{ opacity: 0 }, { opacity: 1 }], 260, { delay: i * 80, fill: "backwards" })); }
  // 80. The PS5 you choose goes from its card to its place on home. lift(img) before the page changes, and what it gives back after.
  function lift(img) {
    const g = on() && ghost(img); if (!g) return () => {};
    g.remove();
    return (to) => {
      const a = parseFloat(g.style.left), t = parseFloat(g.style.top), b = box(to), k = zoomOf(to); if (!b || getComputedStyle(to).visibility === "hidden") return;
      document.body.append(g);
      const h = parseFloat(g.style.height), s = b.height / k / h, x = b.left / k + b.width / k / 2 - (a + parseFloat(g.style.width) / 2), y = b.top / k + b.height / k / 2 - (t + h / 2);
      play(to, [{ opacity: 0 }, { opacity: 0 }], 400);
      after(play(g, [{ transform: "none" }, { transform: `translate(${x}px, ${y}px) scale(${s})` }], 400), () => g.remove());
    };
  }
  // 81. Cards arrive one after another; 85. a new one comes in last, from the side.
  function deal(cards, fresh = -1) {
    if (on()) cards.forEach((el, i) => play(el, [{ opacity: 0, transform: i === fresh ? "translateX(90px)" : "translateY(18px)" }, { opacity: 1, transform: "none" }], i === fresh ? 420 : 240, { delay: i === fresh ? 160 + cards.length * 40 : 60 + i * 45, fill: "backwards" }));
  }
  // 83. The card turns over: its back is the menu to rename or remove it.
  function turn(card, menu) {
    if (!on() || !box(card)) return;
    menu.getAnimations().forEach((a) => a.effect.pseudoElement || a.cancel()); // instead of growing out of the card
    play(card, [{ transform: "perspective(700px) rotateY(0)" }, { transform: "perspective(700px) rotateY(90deg)" }], 160, { easing: "ease-in" });
    play(menu, [{ transform: "translate(-50%, -50%) perspective(1200px) rotateY(-90deg)", opacity: 0 }, { transform: "translate(-50%, -50%) perspective(1200px) rotateY(-90deg)", opacity: 1, offset: 0.35 }, { transform: "translate(-50%, -50%) perspective(1200px) rotateY(0)", opacity: 1 }], 420, { easing: "ease-out" });
  }
  // 59, 84. A PS5 goes to sleep (its lights sink) or wakes up (they brighten).
  function state(pic, dot, awake) {
    if (!on() || !pic) return;
    if (dot) play(dot, [{ transform: "scale(2)", opacity: 0.4 }, { transform: "none", opacity: 1 }], 400);
    if (awake) return void play(pic, [{ filter: "brightness(0.5)" }, { filter: "brightness(1.4)", offset: 0.6 }, { filter: "none" }], 480);
    play(pic, [{ filter: "none" }, { filter: "brightness(0.4) saturate(0.2)", offset: 0.6 }, { filter: "none" }], 500, { easing: "ease-in-out" });
  }
  // 82. Add a PS5: style.css turns its plus into a PS5 while you are on it.

  // 86. Pairing's pages follow its steps, 87. and light runs on to the next one.
  function across(panel, dir) { if (on() && dir) [...panel.children].slice(0, 6).forEach((el, i) => play(el, [{ opacity: 0, transform: `translateX(${56 * dir}px)` }, { opacity: 1, transform: "none" }], 260, { delay: i * 24, fill: "backwards" })); }
  function along(steps, at) {
    const from = on() && steps[at - 1], to = steps[at]; if (!from || !to) return;
    play(from, [{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" }], 320, { pseudoElement: "::after", easing: "ease-in-out" });
    play(to.querySelector("b"), [{ transform: "none" }, { transform: "scale(1.45)", offset: 0.5 }, { transform: "none" }], 260, { delay: 280 });
  }
  // 60. A code or an address that isn't right shakes once.
  function wrong(el) { if (on() && box(el)) play(el, [0, -9, 8, -6, 4, 0].map((x) => ({ transform: `translateX(${x}px)` })), 320, { easing: "linear" }); }
  // 91. The light moves on to the next empty box of a code.
  let cell = null;
  function next(el) {
    const r = box(el), was = cell; cell = r; if (!on() || !r || !was || Math.abs(was.top - r.top) > 2 || was.left === r.left) return;
    play(el, [{ transform: `translateX(${(was.left - r.left) / zoomOf(el)}px)` }, { transform: "none" }], 140, { pseudoElement: "::after" });
  }
  // 92, 93. A link in two halves (style.css moves them closer): paired, they
  // meet in a ring of light; when pairing fails they spring apart.
  const LINK = (stage) => `<svg class="link" data-stage="${stage}" viewBox="0 0 320 120" aria-hidden="true"><g><path d="M150 38H118a22 22 0 0 0 0 44H150"/></g><g class="b"><path d="M170 38H202a22 22 0 0 1 0 44H170"/></g></svg>`;
  function apart(svg) {
    if (!on() || !svg) return;
    all(svg, "g path").forEach((p, i) => { const d = i ? 1 : -1; play(p, [{ transform: `translateX(${-d * 30}px)` }, { transform: `translateX(${d * 22}px) rotate(${d * 6}deg)`, offset: 0.5 }, { transform: `translateX(${-d * 6}px)`, offset: 0.75 }, { transform: "none" }], 500); });
  }
  // 97. Rings go out from this screen over the drawing until they touch the PS5.
  function rings(svg) {
    if (!on() || !svg) return;
    for (let i = 0; i < 3; i++) { const c = shape(svg, "circle", { cx: 168, cy: 215, r: 300 }, "w-ring"); after(play(c, [{ transform: "scale(0.35)", opacity: 0 }, { opacity: 0.9, offset: 0.2 }, { transform: "none", opacity: 0 }], 1300, { delay: 250 + i * 320, fill: "both", easing: "ease-out" }), () => c.remove()); }
  }
  // 98. A step that is done ticks itself off.
  function ticked(els) { if (on()) els.forEach((el) => play(el, [{ transform: "scale(0.2)", opacity: 0 }, { transform: "scale(1.5)", opacity: 1, offset: 0.6 }, { transform: "none", opacity: 1 }], 320)); }

  // 100. The wake signal: a light goes over to the PS5 and rings out there.
  function signal(from, pic) {
    const a = on() && box(from), b = a && box(pic); if (!b) return;
    const el = document.createElement("i"); el.className = "pulse"; el.setAttribute("aria-hidden", "true"); document.body.append(el);
    const k = el.getBoundingClientRect().width / 100 || 1, at = (x, y, s) => `translate(${x / k - 50}px, ${y / k - 50}px) scale(${s})`; // 100 px wide in the style sheet
    const x = b.left + b.width * 0.4, y = b.top + b.height * 0.5;
    after(play(el, [{ transform: at(a.right, a.top, 0.12), opacity: 1 }, { transform: at(x, y, 0.12), opacity: 1, offset: 0.5 }, { transform: at(x, y, 3), opacity: 0 }], 900, { easing: "ease-in-out" }), () => el.remove());
  }
  // 101. The PS5 opens up as the game comes.
  function enter(pic) { const g = on() && ghost(pic); if (g) after(play(g, [{ transform: "none", opacity: 1 }, { transform: "scale(2.6)", opacity: 0 }], 460, { easing: "ease-in" }), () => g.remove()); }
  // 102, 124. Words that change fade over instead of jumping.
  function words(els, delay = 0) { if (on()) els.forEach((el) => play(el, [{ opacity: 0 }, { opacity: 1 }], 200, { delay, fill: "backwards" })); }
  // 104, 105. Cancelled, or it failed: the PS5's lights sink back down.
  function sink(pic) {
    const g = on() && ghost(pic); if (!g) return;
    all(g, ".lights, .pad").forEach((p) => play(p, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(12%)" }], 340, { fill: "forwards" }));
    after(play(g, [{ opacity: 1 }, { opacity: 1, offset: 0.6 }, { opacity: 0 }], 460, { fill: "forwards" }), () => g.remove());
  }
  // The step that failed flares, then the ones before it go dark one by one.
  function fell(steps, at) {
    if (!on()) return;
    all(steps, "i").slice(0, at + 1).reverse().forEach((el, i) => play(el, [{ filter: "none" }, { filter: "brightness(1.8)", offset: 0.35 }, { filter: "none" }], 320, { delay: i * 110 }));
  }
  // 106. Try again: the ring unwinds before it starts over.
  function unwind(ring) { if (on() && ring) play(ring, [{ strokeDashoffset: 0 }, { strokeDashoffset: 100 }], 360); }
  // 108. Back in the game: the broken line joins, green for a moment.
  function joined(pic) {
    if (still() || !pic) return;
    const g = ghost(pic); if (!g) return;
    g.classList.add("joined");
    all(g, ".w-line").forEach((p, i) => play(p, [{ transform: "none" }, { transform: `translateX(${i ? -33 : 33}px)` }], 240, { fill: "forwards" }));
    after(play(g, [{ opacity: 1 }, { opacity: 1, offset: 0.7 }, { opacity: 0 }], 500, { fill: "forwards" }), () => g.remove());
  }

  // 58, 109 to 112. The result fills up: its bars, the dial, the three bars,
  // the last two weeks, and the drops falling into the graph.
  function result(root) {
    if (!on() || !root) return;
    all(root, ".s-top .g-bars i.on").forEach((el, i) => play(el, [{ transform: "scaleY(0)" }, { transform: "none" }], 220, { delay: 120 + i * 90, fill: "backwards" }));
    MOTION.settle(all(root, ".s-top .dial .v"));
    all(root, ".feel b").forEach((el, i) => play(el, [{ transform: "scaleX(0)" }, { transform: "none" }], 340, { delay: 100 + i * 80, fill: "backwards" }));
    all(root, ".weeks i").forEach((el, i) => play(el, [{ transform: "scaleY(0)" }, { transform: "none" }], 260, { delay: i * 18, fill: "backwards" }));
    all(root, ".s-chart .drop").forEach((el, i) => play(el, [{ transform: "translateY(-110%)" }, { transform: "none" }], 240, { delay: 360 + i * 70, fill: "backwards", easing: "ease-in" }));
  }
  // 113. The smaller numbers open out from the four main ones.
  function unpack(root) {
    const t = all(root, ".n-tile"); if (!on() || t.length < 5) return;
    t.slice(4).forEach((el, i) => { const a = box(t[i % 4]), b = box(el); if (a && b) play(el, [{ opacity: 0, transform: `translateY(${(a.top - b.top) / zoomOf(el)}px)` }, { opacity: 1, transform: "none" }], 320, { fill: "backwards" }); });
  }
  // 115. Streams that don't fit slide out first, then the rest close up. sift(list) before the list is drawn again, and what it gives back after.
  function sift(list) {
    if (!on() || !list) return () => {};
    const was = new Map(all(list, "[data-key]").map((el) => [el.dataset.key, { r: box(el), g: null, el }]).filter(([, x]) => x.r && x.r.top < innerHeight));
    for (const x of was.values()) { x.g = ghost(x.el); if (x.g) x.g.remove(); }
    return (now) => {
      const here = new Set();
      all(now, "[data-key]").forEach((el) => { here.add(el.dataset.key); const x = was.get(el.dataset.key), b = box(el); if (!b || b.top > innerHeight) return; const d = x ? (x.r.top - b.top) / zoomOf(el) : 0; if (!x || Math.abs(d) > 1) play(el, x ? [{ transform: `translateY(${d}px)` }, { transform: "none" }] : [{ opacity: 0 }, { opacity: 1 }], 260, { delay: 120, fill: "backwards" }); });
      for (const [k, x] of was) if (!here.has(k) && x.g) { document.body.append(x.g); after(play(x.g, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateX(-70px)" }], 140, { fill: "forwards" }), () => x.g.remove()); }
    };
  }

  // 56. The light of the settings page you are on slides to the next one.
  function mark(from, to) {
    const a = on() && from && from !== to && box(from), b = a && box(to); if (!b) return;
    play(to, [{ transform: `translateY(${(a.top - b.top) / zoomOf(to)}px)` }, { transform: "none" }], 220, { pseudoElement: "::after" });
  }
  // 118. Back to the tiles: the page folds into its own.
  function tile(from, el) { const to = on() && from && box(el); if (to) travel(from, to, "card", 320); }
  // 122. Cancel: the value springs back to what it was.
  function recoil(el) { if (on() && el) play(el, [14, -8, 4, 0].map((x) => ({ transform: `translateX(${x}px)` })), 260, { easing: "ease-out" }); }
  // 135. Recommended settings: each value that changed turns over to its new one.
  function flip(els) { if (on()) els.forEach((el, i) => play(el, [{ transform: "perspective(500px) rotateX(-90deg)" }, { transform: "none" }], 280, { delay: 80 + i * 90, fill: "backwards" })); }

  // 147. Sound rises over the drawn controller's microphone; 149. its triggers push back.
  function pad(fig, key) {
    if (!on() || !fig) return;
    if (key === "mic") {
      const el = document.createElement("div"); el.className = "voice"; el.setAttribute("aria-hidden", "true"); el.innerHTML = "<i></i>".repeat(9); fig.append(el);
      const ends = [...el.children].map((b, i) => play(b, [0.1, 0.9, 0.35, 1, 0.5, 0.8, 0.1].map((v) => ({ transform: `scaleY(${v * (1 - Math.abs(i - 4) * 0.17)})` })), 1400, { easing: "ease-in-out", delay: i * 25, fill: "both" }).finished);
      Promise.allSettled(ends).then(() => el.remove());
    }
    if (key === "dualsense") all(fig, "[data-k=l2], [data-k=r2]").forEach((g) => play(g, [{ transform: "none" }, { transform: "translateY(9px)", offset: 0.35 }, { transform: "translateY(6px)", offset: 0.5 }, { transform: "translateY(10px)", offset: 0.65 }, { transform: "none" }], 500));
  }
  // 150. On Button mapping a press lights that button on the drawing; 151. the
  // one you are changing has a ring round it, pulsing for five seconds.
  function key(stage, k, asking) {
    const g = stage && stage.querySelector(`.pf-svg g[data-k="${k}"]`); if (!g || (!asking && !on())) return;
    const b = g.getBBox(), svg = g.ownerSVGElement;
    all(svg, ".asks").forEach((c) => c.remove());
    const c = shape(svg, "circle", { cx: b.x + b.width / 2, cy: b.y + b.height / 2, r: Math.max(16, Math.min(40, Math.max(b.width, b.height) / 2 + 5)) }, asking ? "asks" : "asks hit");
    if (!asking) after(play(c, [{ transform: "scale(0.7)", opacity: 1 }, { transform: "scale(1.6)", opacity: 0 }], 380), () => c.remove());
  }
  // 152. Back to the default layout: each changed button's job returns from where it was.
  function jobs(rows) { if (on()) rows.filter((el) => box(el)).forEach((el, i) => play(el, [{ opacity: 0, transform: `translateY(${i % 2 ? 44 : -44}px)` }, { opacity: 1, transform: "none" }], 320, { delay: i * 50, fill: "backwards" })); }
  // 153. A controller connects on that page: a cable reaches the drawing, then its lights come on.
  function plug(fig) {
    const svg = on() && fig && fig.querySelector(".pf-svg"); if (!svg) return;
    const wire = shape(svg, "path", { d: "M300 -60C300 -20 300 0 300 40" }, "pf-cable");
    trace(wire, 260); after(play(wire, [{ opacity: 1 }, { opacity: 0 }], 200, { delay: 420, fill: "both" }), () => wire.remove());
    play(svg, [{ filter: "brightness(0.45)" }, { filter: "brightness(0.45)", offset: 0.5 }, { filter: "brightness(1.6)", offset: 0.75 }, { filter: "none" }], 500);
  }
  // 157. Rings go out from the symbol while PSRelay looks on this network.
  function seek(sym) {
    const r = on() && box(sym); if (!r) return;
    for (let i = 0; i < 2; i++) { const el = document.createElement("i"); el.className = "pulse"; el.setAttribute("aria-hidden", "true"); document.body.append(el); const k = el.getBoundingClientRect().width / 100 || 1, at = `translate(${(r.left + r.width / 2) / k - 50}px, ${(r.top + r.height / 2) / k - 50}px)`; after(play(el, [{ transform: `${at} scale(0.2)`, opacity: 0.9 }, { transform: `${at} scale(0.9)`, opacity: 0 }], 480, { delay: i * 160, fill: "both", easing: "ease-out" }), () => el.remove()); }
  }
  // 159. What's new arrives line by line.
  function lines(els) { if (on()) els.slice(0, 10).forEach((el, i) => play(el, [{ opacity: 0, transform: "translateX(22px)" }, { opacity: 1, transform: "none" }], 240, { delay: 80 + i * 45, fill: "backwards" })); }
  // 162. The update code is accepted: a key turns.
  function unlock() {
    if (!on()) return;
    const el = document.createElement("div"); el.className = "arrive unlock"; el.setAttribute("aria-hidden", "true"); // the toast says it
    el.innerHTML = '<svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="50"/><path d="M53 42a10 10 0 1 1 14 0M53 42V88M67 42V88M53 88H67M67 66H78M67 77H75"/></svg>'; document.body.append(el);
    play(el.querySelector("path"), [{ transform: "none" }, { transform: "rotate(90deg)" }], 380, { delay: 140, fill: "both", easing: "ease-in-out" });
    after(play(el, [{ opacity: 0 }, { opacity: 1, offset: 0.15 }, { opacity: 1, offset: 0.8 }, { opacity: 0 }], 900, { easing: "linear" }), () => el.remove());
  }

  // 61. A notice opens from a dot of light. 177. The one that was there moves up and shrinks. 178. A warning pulses once.
  function notice(n, older) {
    if (!on() || !box(n)) return;
    if (older) { document.body.append(older); after(play(older, [{ transform: "none", opacity: 1 }, { transform: "translateY(-46px) scale(0.8)", opacity: 0 }], 300, { fill: "forwards" }), () => older.remove()); }
    // The box itself widens, so its lit edge is closed all the way round in every frame.
    const { width, height } = getComputedStyle(n);
    play(n, [{ width: height, scale: "0.3", opacity: 0, overflow: "hidden" }, { width: height, scale: "1", opacity: 1, overflow: "hidden", offset: 0.3 }, { width, scale: "1", opacity: 1, overflow: "hidden" }], 460);
    [...n.children].forEach((el) => play(el, [{ opacity: 0 }, { opacity: 1 }], 180, { delay: 120, fill: "backwards" }));
  }
  const older = (n) => { const g = on() && n.classList.contains("show") && ghost(n); if (g) g.remove(); return g || null; };
  function warn(el) { if (on()) play(el, [{ boxShadow: "0 0 0 0 var(--warn-a2)" }, { boxShadow: "0 0 0 14px transparent" }], 480, { delay: 120 }); }

  Object.assign(MOTION, { bloom, furl, first, way, strand, tally, sheen, sketch, icon, level, rouse, lift, deal, turn, state, across, along, wrong, next, LINK, apart, rings, ticked, signal, enter, words, sink, fell, unwind, joined, result, unpack, sift, mark, tile, recoil, flip, pad, key, jobs, plug, seek, lines, unlock, notice, older, warn });
})();
