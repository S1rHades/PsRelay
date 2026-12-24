// Menu motion (v2.37). Every movement here says something: where the focus
// went, what changed, where a page or a pop-up came from. All of it is short
// (500 ms at most), never waited for, and skipped with Reduce motion and while
// streaming. The page is complete without it: each call only animates from the
// old state to what is already on screen.
(function () {
  const EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
  const quiet = window.matchMedia ? matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };
  const on = () => !quiet.matches && !document.body.classList.contains("reduce-motion") && !document.body.classList.contains("streaming") && !document.hidden;
  const play = (el, frames, ms, more) => el.animate(frames, { duration: ms, easing: EASE, ...more });
  const box = (el) => { const r = el && el.isConnected && el.getBoundingClientRect(); return r && r.width && r.height ? r : null; };
  // Screen pixels to one CSS pixel (the page is zoomed on large screens).
  const zoomOf = (el) => (el.offsetWidth ? el.getBoundingClientRect().width / el.offsetWidth : 1) || 1;

  // A line that draws itself.
  function trace(p, ms, more) {
    const len = p && p.getTotalLength ? p.getTotalLength() : 0;
    if (len) play(p, [{ strokeDasharray: `${len} ${len}`, strokeDashoffset: len }, { strokeDasharray: `${len} ${len}`, strokeDashoffset: 0 }], ms, { fill: "backwards", ...more });
  }

  // A box drawn in ::before (the focus ring, a switch's lit part) moves here
  // from `from`. Its edges move, not its scale, so the line keeps its weight
  // and the corners stay round: it is out of the page's flow and has nothing in it.
  const EDGES = ["top", "right", "bottom", "left"];
  const rest = (el) => { const s = getComputedStyle(el, "::before"); return EDGES.map((k) => parseFloat(s[k]) || 0); };
  const corner = (el, r) => `${Math.min(parseFloat(getComputedStyle(el, "::before").borderTopLeftRadius) || 0, r.height / 2)}px`;
  // Where the ::before box of `el` is now, in screen pixels, also mid-move.
  function lit(el) {
    const r = box(el); if (!r) return null;
    const k = zoomOf(el), [t, ri, b, l] = rest(el);
    return { top: r.top + t * k, right: r.right - ri * k, bottom: r.bottom - b * k, left: r.left + l * k, radius: corner(el, r) };
  }
  function carry(from, el, ms) {
    const r = box(el); if (!from || !r) return null;
    const k = zoomOf(el), end = rest(el), px = (v) => `${v}px`;
    const start = [(from.top - r.top) / k, (r.right - from.right) / k, (r.bottom - from.bottom) / k, (from.left - r.left) / k];
    const at = (v, radius) => ({ ...Object.fromEntries(EDGES.map((e, i) => [e, px(v[i])])), borderRadius: radius });
    return play(el, [at(start, from.radius), at(end, corner(el, r))], ms, { pseudoElement: "::before" });
  }

  // 1. The focus ring glides from the last item to this one.
  function focus(from, el) {
    const was = on() && from && from !== el && lit(from); if (!was) return;
    play(from, [{ opacity: 0 }, { opacity: 0 }], 200, { pseudoElement: "::before" }); // one ring, never two
    play(el, [{ opacity: 1 }, { opacity: 1 }], 200, { pseudoElement: "::before" });
    carry(was, el, 200);
    // 46. Holding a direction: the ring leaves a tail of light behind it.
    const r = box(el), dx = r.left - was.left, dy = r.top - was.top, side = Math.abs(dx) > Math.abs(dy), d = -Math.sign(side ? dx : dy), now = performance.now();
    if (now - moved < 170) play(el, [{ offset: 0, boxShadow: [14, 32, 54].map((far, i) => `${side ? d * far : 0}px ${side ? 0 : d * far}px ${12 + i * 6}px ${-i * 5}px var(--${i ? "glow" : "accent-2"})`).join(", ") }], 260, { pseudoElement: "::before" });
    moved = now;
  }
  let moved = 0;

  // 53. A name too long for its place slides past once while you are on it. A
  // list that is drawn again meanwhile picks the slide up where it was.
  let slid = null;
  function glide(el) {
    const own = on() && el.classList.contains("ps5-card") && el.querySelector("b"), now = performance.now();
    const far = own ? own.scrollWidth - own.clientWidth : 0;
    if (far < 2) { slid = null; return; }
    if (!slid || slid.name !== own.textContent) slid = { name: own.textContent, at: now };
    const ms = Math.min(4500, 1400 + far * 14), done = now - slid.at; if (done > ms) return;
    const x = `${-far - 2}px`;
    own.animate([{ textIndent: 0 }, { textIndent: 0, offset: 0.2 }, { textIndent: x, offset: 0.75 }, { textIndent: x, offset: 0.92 }, { textIndent: 0 }], { duration: ms, easing: "linear" }).currentTime = done;
  }

  // 2. A switch's lit part slides to the new choice, then glows once.
  // 11. On the Quality cards the signal bars fill up instead.
  // lamps(root) before a redraw, slide(root, what it gave) after it.
  const segs = (root) => [...root.querySelectorAll(".seg > .on")].map((el) => [(el.closest("[id]") || root).id, el]);
  const lamps = (root) => (on() ? new Map(segs(root).map(([id, el]) => [id, { at: [...el.parentElement.children].indexOf(el), box: lit(el) }])) : null);
  function slide(root, was) {
    if (!was) return;
    for (const [id, el] of segs(root)) {
      const old = was.get(id);
      if (!old || old.at === [...el.parentElement.children].indexOf(el)) continue;
      if (el.parentElement.classList.contains("cards")) {
        el.querySelectorAll(".bars .up").forEach((p, i) => play(p, [{ transform: "scaleY(0)" }, { transform: "none" }], 220, { delay: i * 60, fill: "backwards" }));
        continue;
      }
      carry(old.box, el, 180);
      play(el, [{ boxShadow: "0 0 0 0 var(--glow)" }, { boxShadow: "0 0 0 10px transparent" }], 320, { delay: 160 });
    }
  }

  // 3. A setting's symbol moves once when you land on it: a needle swings, a
  // hand goes round, rays turn; the rest draw their lit part again.
  const TURN = { hdr_mode: [-45, "12px 12px"], hwcheck: [-100, "12px 15px"], latency_test: [-360, "12px 13.5px"], handshake_timeout_s: [-360, "12px 12px"], max_recoveries: [-180, "12px 12px"], reset: [120, "12px 12px"], gear: [-60, "12px 12px"] };
  const WHOLE = ["max_recoveries", "reset", "gear"];
  function wake(el) {
    const svg = on() && el.querySelector(".sym"); if (!svg) return;
    const part = svg.querySelector(".lit-part"), turn = TURN[svg.dataset.sym];
    if (turn) {
      const what = WHOLE.includes(svg.dataset.sym) ? svg : part;
      if (what === part) part.style.transformOrigin = turn[1];
      return void play(what, [{ transform: `rotate(${turn[0]}deg)` }, { transform: "none" }], 480);
    }
    for (const p of part.children) {
      if (p.hasAttribute("stroke-dasharray") || !p.getTotalLength || p.getTotalLength() < 2) play(part, [{ opacity: 0.1 }, { opacity: 1 }], 360);
      else trace(p, 460);
    }
  }

  // 4. A settings page comes in from the side you're heading to (dir 1 = from
  // below), its rows just after one another.
  function page(panel, dir) {
    if (!on() || !dir) return;
    const all = [...panel.querySelectorAll("h2, .row, .row-head")].slice(0, 10);
    (dir > 0 ? all : all.reverse()).forEach((el, i) => play(el, [{ opacity: 0, transform: `translateY(${28 * dir}px)` }, { opacity: 1, transform: "none" }], 240, { delay: i * 24, fill: "backwards" }));
  }

  // 5. A stream's graph draws from start to end while its numbers count up.
  function draw(root) {
    if (!on()) return;
    const ms = 500, chart = root.querySelector(".s-chart .chart"), note = root.querySelector(".s-chart .axis b");
    if (chart) play(chart, [{ clipPath: "inset(-20px 100% -20px 0)" }, { clipPath: "inset(-20px 0 -20px 0)" }], ms, { easing: "ease-out" });
    // 39. A rough patch lights up and its minutes lift out of the graph.
    root.querySelectorAll(".s-chart .rough").forEach((el) => play(el, [{ transform: "scaleY(0)" }, { transform: "none" }], 260, { delay: ms * 0.8, fill: "backwards" }));
    if (note) play(note, [{ opacity: 0, transform: "translate(-50%, 14px)" }, { opacity: 1, transform: "translate(-50%, 0)" }], 260, { delay: ms * 0.8, fill: "backwards" });
    const nums = [...root.querySelectorAll(".n-tile .n")].map((n) => n.firstChild).filter((n) => n && n.nodeType === 3 && /^\s*\d+(\.\d+)?\s*$/.test(n.data))
      .map((node) => { const end = node.data, v = end.trim(); return { node, end, to: +v, dec: (v.split(".")[1] || "").length }; });
    if (!nums.length) return;
    const t0 = performance.now();
    (function count(now) {
      const k = Math.max(0, Math.min(1, (now - t0) / ms)), done = k === 1 || !on();
      for (const { node, end, to, dec } of nums) node.data = done ? end : `${(to * (1 - (1 - k) ** 2)).toFixed(dec)} `;
      if (!done && nums[0].node.isConnected) requestAnimationFrame(count);
    })(t0);
  }

  // A light that goes from one box on screen to another, then fades out.
  function travel(from, to, cls, ms) {
    const g = document.createElement("div"); g.className = `morph ${cls}`; g.setAttribute("aria-hidden", "true");
    document.body.append(g);
    const k = g.getBoundingClientRect().width / 100 || 1; // it is 100 px wide in the style sheet
    const at = (r) => ({ left: `${r.left / k}px`, top: `${r.top / k}px`, width: `${r.width / k}px`, height: `${r.height / k}px` });
    play(g, [{ ...at(from), opacity: 1 }, { ...at(to), opacity: 1, offset: 0.75 }, { ...at(to), opacity: 0 }], ms).finished.catch(() => {}).then(() => g.remove());
  }

  // 6. Connect stretches into the connecting steps. `from` is the button's box
  // before the page changed.
  function stretch(from, steps) {
    const to = on() && from && box(steps); if (!to) return;
    travel(from, { left: to.left, top: to.top, width: to.width, height: 4 * zoomOf(steps) }, "", 440);
    play(steps, [{ opacity: 0 }, { opacity: 1 }], 160, { delay: 280, fill: "backwards" });
  }

  // 7. A pop-up grows out of the item that opened it, and folds back into it.
  const floats = (el) => !["launch", "side", "page"].some((c) => el.classList.contains(c));
  function between(el, item) {
    const r = box(item), all = box(document.getElementById("modal-scrim")); if (!r || !all || !el.offsetWidth) return null;
    const k = zoomOf(item), dx = (r.left + r.width / 2 - all.left - all.width / 2) / k, dy = (r.top + r.height / 2 - all.top - all.height / 2) / k;
    const fit = (a, b) => Math.max(0.15, Math.min(1, a / k / b)).toFixed(3);
    return `translate(calc(-50% + ${dx.toFixed(1)}px), calc(-50% + ${dy.toFixed(1)}px)) scale(${fit(r.width, el.offsetWidth)}, ${fit(r.height, el.offsetHeight)})`;
  }
  const PLACE = "translate(-50%, -50%)";
  function grow(el, item) {
    el._from = item;
    const at = on() && item && floats(el) && between(el, item); if (!at) return;
    play(el, [{ transform: at, opacity: 0.3 }, { opacity: 1, offset: 0.4 }, { transform: PLACE, opacity: 1 }], 280);
    // The words come in once the box is near its size, so they never look squashed.
    for (const c of el.children) play(c, [{ opacity: 0 }, { opacity: 1 }], 140, { delay: 110, fill: "backwards" });
  }
  function fold(el) {
    let item = el._from; el._from = null;
    if (item && !item.isConnected && item.id) item = document.getElementById(item.id); // drawn again meanwhile
    const at = on() && item && floats(el) && between(el, item); if (!at) return;
    play(el, [{ transform: PLACE, opacity: 1 }, { transform: at, opacity: 0 }], 180);
    for (const c of el.children) play(c, [{ opacity: 1 }, { opacity: 0 }, { opacity: 0 }], 180);
  }

  // 8. A controller that arrives: light runs round its outline in the middle
  // of the home screen, then it shrinks into the notice at the top. It takes
  // no input, and the first press sends it away. then() shows the notice.
  let away = null;
  function arrive(svg, words, then) {
    if (!on()) return then();
    if (away) away();
    const el = document.createElement("div"); el.className = "arrive"; el.setAttribute("aria-hidden", "true"); // the notice is read out
    el.innerHTML = `${svg}<b></b>`; el.lastChild.textContent = words;
    document.body.append(el);
    const pad = el.firstChild;
    play(el, [{ opacity: 0 }, { opacity: 1 }], 160);
    for (const p of pad.querySelectorAll("path, circle, rect")) if (!p.hasAttribute("stroke-dasharray")) trace(p, 500, { easing: "ease-in-out" });
    let timer = 0;
    away = (fast) => {
      clearTimeout(timer); away = null; then();
      const a = box(pad), b = !fast && box(document.querySelector("#notify .n-ico")), k = zoomOf(el);
      if (a && b) play(pad, [{ transform: "none" }, { transform: `translate(${(b.left + b.width / 2 - a.left - a.width / 2) / k}px, ${(b.top + b.height / 2 - a.top - a.height / 2) / k}px) scale(${b.width / a.width})` }], 360, { fill: "forwards" });
      play(el, [{ opacity: 1, background: "none" }, { opacity: 1, background: "none", offset: a && b ? 0.7 : 0 }, { opacity: 0, background: "none" }], a && b ? 360 : 120, { fill: "forwards" }).finished.catch(() => {}).then(() => el.remove());
    };
    timer = setTimeout(away, 1500);
  }
  // 48. One that leaves: its light runs out from the edges to the middle.
  function depart(svg) {
    if (!on()) return;
    if (away) away(true);
    const el = document.createElement("div"); el.className = "arrive depart"; el.setAttribute("aria-hidden", "true"); // the notice is read out
    el.innerHTML = `<div>${svg}</div><div>${svg}</div>`; document.body.append(el);
    let timer = 0;
    away = () => { clearTimeout(timer); away = null; play(el, [{ opacity: 1 }, { opacity: 0 }], 140, { fill: "forwards" }).finished.catch(() => {}).then(() => el.remove()); };
    play(el, [{ opacity: 0 }, { opacity: 1 }], 120);
    play(el.lastChild, [{ clipPath: "circle(75% at 50% 50%)" }, { clipPath: "circle(0% at 50% 50%)" }], 460, { delay: 120, fill: "both", easing: "ease-in" });
    timer = setTimeout(away, 800);
  }
  const press = () => { if (away) away(true); };

  // 9. The hint of the button you press dips and lights up in its own colour.
  // hint(name) before the press acts, and what it gives back after: when the
  // press changed the hints, a copy finishes the move where the old one was.
  const HINT = { up: "dpad", down: "dpad", left: "dpad", right: "dpad", r1: "l1" };
  function hint(name) {
    const none = () => {}, g = on() && document.querySelector(`#prompts .prompt[data-act="${HINT[name] || name}"] :is(.glyph, .glyph-pill)`), r = g && box(g);
    if (!r) return none;
    const mark = g.lastElementChild || g, s = getComputedStyle(mark), lit = s.stroke && s.stroke !== "none" ? s.stroke : s.fill && mark !== g ? s.fill : s.color;
    return () => {
      let el = g;
      if (!on()) return;
      if (!g.isConnected) {
        el = g.cloneNode(true); el.classList.add("hint-copy"); el.setAttribute("aria-hidden", "true"); document.body.append(el);
        const k = el.getBoundingClientRect().height / 24 || 1; // .hint-copy is 24 px high
        el.style.left = `${r.left / k}px`; el.style.top = `${r.top / k}px`;
      }
      const glow = `drop-shadow(0 0 7px ${lit})`, a = play(el, [{ transform: "none", filter: "none", opacity: 1 }, { transform: "scale(0.8)", filter: glow, opacity: 1, offset: 0.3 }, { transform: "none", filter: el === g ? "none" : glow, opacity: el === g ? 1 : 0 }], 260);
      if (el !== g) a.finished.catch(() => {}).then(() => el.remove());
    };
  }

  // 10. L1 / R1 on home: this PS5 leaves to one side as the next comes in from
  // the other. Connect stays where it is. leave(hero) before, and what it
  // gives back after.
  const MOVES = ["h1", ".meta", ".hero-pic"];
  let gone = null;
  function leave(hero, dir) {
    const r = on() && box(hero); if (!r) return () => {};
    if (gone) gone.remove();
    const old = gone = hero.cloneNode(true), k = zoomOf(hero);
    for (const el of [old, ...old.querySelectorAll("[id]")]) el.removeAttribute("id");
    for (const el of old.querySelectorAll("[data-focus]")) el.removeAttribute("data-focus");
    old.classList.add("hero-gone"); old.setAttribute("aria-hidden", "true");
    Object.assign(old.style, { left: `${r.left / k}px`, top: `${r.top / k}px`, width: `${r.width / k}px`, height: `${r.height / k}px` });
    return () => {
      document.body.append(old);
      const at = (d) => ({ opacity: 0, transform: `translateX(${d * 90}px)` }), here = { opacity: 1, transform: "none" };
      for (const q of MOVES) {
        play(old.querySelector(q), [here, at(-dir)], 180, { fill: "forwards", easing: "ease-in" }).finished.catch(() => {}).then(() => old.remove());
        play(hero.querySelector(q), [at(dir), here], 260, { delay: 90, fill: "backwards" });
      }
    };
  }

  // 12. The PS5s a search found light up one after another.
  function found(cards) {
    if (!on()) return;
    cards.slice(0, 5).forEach((el, i) => {
      play(el, [{ opacity: 0, transform: "scale(0.92)" }, { opacity: 1, transform: "none" }], 260, { delay: i * 60, fill: "backwards" });
      const pic = el.querySelector("img");
      if (pic) play(pic, [{ filter: "drop-shadow(0 0 0 transparent)" }, { filter: "drop-shadow(0 0 14px var(--glow))" }, { filter: "drop-shadow(0 0 0 transparent)" }], 400, { delay: 100 + i * 60 });
    });
  }

  // 13. The code's digits drop in one by one; the tick of a finished pairing draws itself.
  function digits(el) {
    if (!on() || !el) return;
    const text = el.textContent; el.textContent = "";
    let i = 0;
    for (const ch of text) {
      if (ch === " ") { el.append(" "); continue; }
      const s = document.createElement("span"); s.textContent = ch; s.style.display = "inline-block"; el.append(s);
      play(s, [{ opacity: 0, transform: "translateY(-14px)" }, { opacity: 1, transform: "none" }], 180, { delay: i++ * 40, fill: "backwards" });
    }
  }
  const tick = (svg) => { if (on() && svg) trace(svg.querySelector("path"), 380, { delay: 100 }); };

  // 14. Button mapping: the line to the picked button draws, and when two
  // buttons swap jobs a light runs from the one to the other.
  function wire(stage) {
    const lines = on() && stage ? [...stage.querySelectorAll(".pf-leader")] : []; if (!lines.length) return;
    lines.forEach((p) => trace(p, 200));
    if (lines.length < 2) return;
    const [a, b] = lines.map((p) => p.getPointAtLength(0)), p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("class", "pf-wire"); p.setAttribute("d", `M${a.x} ${a.y}Q${(a.x + b.x) / 2} ${Math.min(a.y, b.y) - 50} ${b.x} ${b.y}`);
    lines[0].parentNode.append(p);
    trace(p, 300);
    play(p, [{ opacity: 1 }, { opacity: 1, offset: 0.7 }, { opacity: 0 }], 500).finished.catch(() => {}).then(() => p.remove());
  }

  // 15. A new colour goes out over the page as a ring of light from its dot.
  let wave = null;
  function spread(dot) {
    const r = on() && dot && box(dot); if (!r) return;
    if (wave) wave.remove();
    const el = wave = document.createElement("div"); el.className = "spread"; el.setAttribute("aria-hidden", "true"); document.body.append(el);
    const k = el.getBoundingClientRect().width / 200 || 1; // 200 px wide
    el.style.left = `${(r.left + r.width / 2) / k - 100}px`; el.style.top = `${(r.top + r.height / 2) / k - 100}px`;
    play(el, [{ transform: "scale(0.1)", opacity: 0.6 }, { transform: `scale(${(Math.hypot(innerWidth, innerHeight) / k / 100).toFixed(1)})`, opacity: 0 }], 500, { easing: "ease-out" }).finished.catch(() => {}).then(() => el.remove());
  }

  // 16. Back home after a stream: its page shrinks into the line that keeps it.
  function home(from, line) {
    const to = on() && from && box(line); if (!to) return;
    travel(from, to, "card", 420);
    play(line, [{ opacity: 0 }, { opacity: 1 }], 160, { delay: 260, fill: "backwards" });
  }

  // 17. A PS5 in rest mode that comes on while home is up: its light and the
  // console brighten. (While connecting, the Wake step's light breathes: style.css.)
  function awake(dot, pic) {
    if (!on()) return;
    if (dot) play(dot, [{ transform: "scale(1.8)", opacity: 0.4 }, { transform: "none", opacity: 1 }], 400);
    if (pic) play(pic, [{ filter: "brightness(0.45)" }, { filter: "brightness(1.35)", offset: 0.6 }, { filter: "none" }], 500);
  }

  // 18. The way to the PS5 breaks, and reaches out again when the next try
  // starts. The picture is gone then, so this may run in the middle of a stream.
  const still = () => quiet.matches || document.body.classList.contains("reduce-motion") || document.hidden;
  function snap(way) {
    const x = !still() && way && way.querySelector(".w-x"); if (!x) return;
    play(x, [{ transform: "scale(0.2)", opacity: 0 }, { transform: "scale(1.5)", opacity: 1, offset: 0.4 }, { transform: "none", opacity: 1 }], 380);
    way.querySelectorAll(".w-line").forEach((p, i) => play(p, [{ transform: `translateX(${i ? -33 : 33}px)` }, { transform: "none" }], 300));
  }
  function reach(way) {
    if (still() || !way) return;
    way.querySelectorAll(".w-line").forEach((p, i) => play(p, [{ transform: "none" }, { transform: `translateX(${i ? -14 : 14}px)`, offset: 0.5 }, { transform: "none" }], 500));
  }

  // 51. A try that failed: its light flares orange and goes out.
  function spent(lamp) {
    if (still() || !lamp) return;
    play(lamp, [{ background: "var(--accent-2)", transform: "none", opacity: 1 }, { background: "var(--warn)", transform: "scale(1.15)", opacity: 1, offset: 0.4 }, { background: "var(--w3)", transform: "none", opacity: 1 }], 420);
  }

  // 43. Home or PSN: the way to that PS5 draws itself again.
  const route = (svg) => { if (on() && svg) svg.querySelectorAll(".r-lit").forEach((p) => trace(p, 420)); };

  // 45. The background you choose opens from its tile to the whole screen.
  function opens(tile) {
    const r = on() && box(tile); if (!r) return;
    const el = document.createElement("canvas"); el.className = `opens ${tile.className}`; el.width = tile.width; el.height = tile.height; el.setAttribute("aria-hidden", "true");
    el.getContext("2d").drawImage(tile, 0, 0); document.body.append(el);
    const all = el.getBoundingClientRect(), k = zoomOf(el), at = `translate(${(r.left - all.left) / k}px, ${(r.top - all.top) / k}px) scale(${r.width / all.width}, ${r.height / all.height})`;
    play(el, [{ transform: at, opacity: 1, easing: "ease-in-out" }, { transform: "none", opacity: 1, offset: 0.65 }, { transform: "none", opacity: 0 }], 500, { easing: "linear" }).finished.catch(() => {}).then(() => el.remove());
  }

  // 49. A new name writes itself behind a point of light.
  function write(el) {
    const r = on() && box(el); if (!r) return;
    const words = document.createRange(); words.selectNodeContents(el);
    const t = words.getBoundingClientRect(), k = zoomOf(el), from = Math.max(r.left, t.left), to = Math.min(r.right, t.right), nib = document.createElement("i");
    nib.className = "nib"; nib.setAttribute("aria-hidden", "true"); Object.assign(nib.style, { left: `${from / k}px`, top: `${r.top / k}px`, height: `${r.height / k}px` });
    document.body.append(nib);
    play(el, [{ clipPath: `inset(-8px ${(r.right - from) / k}px -8px 0)` }, { clipPath: `inset(-8px ${(r.right - to) / k}px -8px 0)` }], 480, { easing: "linear" });
    play(nib, [{ opacity: 1, transform: "none" }, { opacity: 1, transform: `translateX(${(to - from) / k}px)`, offset: 0.92 }, { opacity: 0, transform: `translateX(${(to - from) / k}px)` }], 500, { easing: "linear" }).finished.catch(() => {}).then(() => nib.remove());
  }

  // 52. A saved report: its lines gather on a page, and the page drops into a folder.
  function filed() {
    if (!on()) return;
    if (away) away(true);
    const el = document.createElement("div"); el.className = "arrive filed"; el.setAttribute("aria-hidden", "true"); // the notice is read out
    el.innerHTML = `<svg viewBox="0 0 200 230"><path class="f-body" d="M10 118q0-8 8-8h44l14 16h106q8 0 8 8v78q0 8-8 8H18q-8 0-8-8z"/><g class="f-page"><rect x="52" y="8" width="96" height="124" rx="7"/>${[62, 48, 66, 40, 56].map((w, i) => `<path class="f-line" d="M66 ${32 + i * 18}h${w}"/>`).join("")}</g><path class="f-body" d="M10 146H190V212q0 8-8 8H18q-8 0-8-8z"/><path class="f-tick" d="M84 184l12 12L120 172"/></svg>`;
    document.body.append(el);
    const q = (s) => [...el.querySelectorAll(s)];
    play(el, [{ opacity: 0 }, { opacity: 1 }], 140);
    q(".f-line").forEach((p, i) => play(p, [{ opacity: 0, transform: `translateX(${i % 2 ? 90 : -90}px)` }, { opacity: 1, transform: "none" }], 300, { delay: 80 + i * 50, fill: "backwards" }));
    play(q(".f-page")[0], [{ transform: "none" }, { transform: "translateY(-8px)", offset: 0.3 }, { transform: "translateY(84px)" }], 420, { delay: 620, fill: "forwards", easing: "ease-in-out" });
    trace(q(".f-tick")[0], 260, { delay: 1040 });
    let timer = 0;
    away = () => { clearTimeout(timer); away = null; play(el, [{ opacity: 1 }, { opacity: 0 }], 160, { fill: "forwards" }).finished.catch(() => {}).then(() => el.remove()); };
    timer = setTimeout(away, 1600);
  }

  // 54. Closing PSRelay: the screen folds into one line of light, which goes
  // out. The window closes by itself (app.py), whether or not this ran.
  function close() {
    if (!on()) return;
    const el = document.createElement("div"); el.className = "closing"; el.setAttribute("aria-hidden", "true"); el.innerHTML = "<i></i><i></i><b></b>"; document.body.append(el);
    const [top, bottom, line] = el.children;
    for (const half of [top, bottom]) play(half, [{ transform: "scaleY(0)" }, { transform: "none" }], 200, { fill: "both", easing: "ease-in" });
    play(line, [{ opacity: 0, transform: "none" }, { opacity: 1, transform: "none", offset: 0.5 }, { opacity: 1, transform: "scaleX(0.01)", offset: 0.95 }, { opacity: 0, transform: "scaleX(0)" }], 380, { fill: "both", easing: "ease-in" });
    setTimeout(() => el.remove(), 2000); // still open: something kept the window
  }

  // 19. In Settings the drawn controller does what the setting does.
  function act(pad, key) {
    const svg = on() && pad && pad.querySelector(".pf-svg"); if (!svg) return;
    if (key === "motion") play(svg, [{ transform: "rotate(-9deg)" }, { transform: "rotate(9deg)", offset: 0.45 }, { transform: "rotate(-9deg)" }], 500, { easing: "ease-in-out" });
    else if (key === "dualsense") play(svg, Array.from({ length: 9 }, (_, i) => ({ transform: i % 8 ? `translate(${i % 2 ? 4 : -4}px, ${i % 4 < 2 ? 1 : -1}px)` : "none" })), 400, { easing: "linear" });
    else svg.querySelectorAll(".lit, .lit-glow").forEach((p) => play(p, [{ opacity: 0.15 }, { opacity: 1, offset: 0.3 }, { opacity: 0.3, offset: 0.55 }, { opacity: 1 }], 500));
  }

  // 22. A removed PS5 slides away and the rows under it close the gap.
  // shut(el) before the list is drawn again, and what it gives back after.
  function shut(el) {
    const r = on() && el && box(el), next = r && el.nextElementSibling && box(el.nextElementSibling); if (!next) return () => {};
    const at = [...el.parentElement.children].indexOf(el), list = el.parentElement, k = zoomOf(el), old = el.cloneNode(true);
    old.removeAttribute("id"); old.removeAttribute("data-focus"); old.classList.remove("focused"); old.setAttribute("aria-hidden", "true");
    Object.assign(old.style, { position: "fixed", margin: 0, zIndex: 280, pointerEvents: "none", left: `${r.left / k}px`, top: `${r.top / k}px`, width: `${r.width / k}px`, height: `${r.height / k}px` });
    return () => {
      document.body.append(old);
      play(old, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateX(70px)" }], 220, { fill: "forwards", easing: "ease-in" }).finished.catch(() => {}).then(() => old.remove());
      for (const row of [...list.children].slice(at)) play(row, [{ opacity: 0, transform: `translateY(${(next.top - r.top) / k}px)` }, { opacity: 1, transform: "none" }], 260, { delay: 160, fill: "backwards" });
    };
  }

  // 24. The home screen rests: the clock grows out of its corner. app.js
  // decides when; without motion it only changes places.
  function doze(from, to) {
    const a = on() && box(from), b = a && box(to); if (!b) return;
    const k = zoomOf(to);
    play(to, [{ opacity: 1, transform: `translate(${(a.right - b.right) / k}px, ${(a.bottom - b.bottom) / k}px) scale(${a.height / b.height})` }, { opacity: 1, transform: "none" }], 500);
  }

  // 25. PSRelay opens: light draws the PS5 and the menu comes in around it.
  function open(img, around) {
    const r = on() && box(img); if (!r) return;
    around.forEach((el) => play(el, [{ opacity: 0 }, { opacity: 1 }], 300, { delay: 400, fill: "backwards" }));
    play(img, [{ opacity: 0 }, { opacity: 1 }], 200, { delay: 600, fill: "backwards" });
    if (getComputedStyle(img).visibility === "hidden") return; // a 3D background is the picture then
    // console-draw.svg is console.svg with every line drawing itself (500 ms), as an
    // image, because a page opened from a file may not read an SVG's text.
    const el = document.createElement("img"); el.className = "drawing"; el.alt = "";
    el.src = "console-draw.svg"; document.body.append(el);
    const k = el.getBoundingClientRect().width / 100 || 1; // 100 px wide in the style sheet
    Object.assign(el.style, { left: `${r.left / k}px`, top: `${r.top / k}px`, width: `${r.width / k}px`, height: `${r.height / k}px` });
    play(el, [{ opacity: 1 }, { opacity: 0 }], 200, { delay: 650, fill: "forwards" }).finished.catch(() => {}).then(() => el.remove());
  }

  // 29. The battery just got low: its light drains to where it is now, then blinks twice.
  function low(el, was, pct) {
    const p = on() && el.querySelector(".low"); if (!p) return;
    p.style.transformOrigin = "5px 0";
    play(p, [{ transform: `scaleX(${(was / Math.max(1, pct)).toFixed(2)})` }, { transform: "none" }], 500);
    play(p, [{ opacity: 1 }, { opacity: 0.15 }, { opacity: 1 }, { opacity: 0.15 }, { opacity: 1 }], 500, { delay: 500, easing: "linear" });
  }

  // 30. Only the digits of the clock that changed roll up. The old one is
  // drawn by the style sheet, so the clock's text is always the time.
  function roll(el, text) {
    const was = el.textContent; el.textContent = text;
    if (!on() || was === text || was.length !== text.length || !/\d/.test(was) || !box(el)) return;
    el.textContent = "";
    [...text].forEach((ch, i) => {
      if (ch === was[i]) return void el.append(ch);
      const s = document.createElement("span"); s.className = "roll"; s.textContent = ch; s.dataset.was = was[i]; el.append(s);
      play(s, [{ transform: "translateY(100%)" }, { transform: "none" }], 420);
      play(s, [{ opacity: 1 }, { opacity: 0 }], 420, { pseudoElement: "::before", fill: "forwards" });
    });
  }

  // 31 to 34. The picture beside a setting shows what the choice does, when
  // you land on it and when it changes.
  function show(side, key) {
    if (!on() || !side) return;
    const q = (s) => [...side.querySelectorAll(s)];
    if (key === "volume") q(".vol .on").forEach((b, i) => play(b, [{ transform: "scaleY(0.35)" }, { transform: "scaleY(1.12)", offset: 0.6 }, { transform: "none" }], 260, { delay: i * 8, fill: "backwards" }));
    if (key === "hdr_mode") {
      q(".sun.on .rays").forEach((p) => play(p, [{ transform: "scale(0.5) rotate(-30deg)", opacity: 0 }, { transform: "none", opacity: 1 }], 480));
      q(".sun.on .halo").forEach((p) => play(p, [{ transform: "scale(0.3)", opacity: 0 }, { transform: "scale(1.15)", opacity: 1, offset: 0.6 }, { transform: "none", opacity: 1 }], 500));
    }
    if (key === "fsr_sharpness") {
      q(".wipe .sharp").forEach((p) => play(p, [{ clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0 0 0)" , offset: 0.55 }, { clipPath: "inset(0 0 0 50%)" }], 500, { easing: "ease-in-out" }));
      q(".wipe i").forEach((p) => play(p, [{ transform: "translateX(-50%)" }, { transform: "translateX(50%)", offset: 0.55 }, { transform: "none" }], 500, { easing: "ease-in-out" }));
    }
    if (key === "color") q(".vivid img + img").forEach((p) => play(p, [{ clipPath: "circle(0% at 50% 50%)" }, { clipPath: "circle(75% at 50% 50%)" }], 500, { easing: "ease-out" }));
    if (key === "fit") q(".fits .on img").forEach((p) => play(p, [{ transform: p.parentElement.className === "stretch" ? "scaleY(0.76)" : "scaleY(1.31)" }, { transform: "none" }], 420));
  }

  // 35. Hidden rows unfold under their row, one behind the other, and fold
  // away again. unfold(rows, at, before) after the redraw: `at` is the row
  // that opened them, `before` what heights() gave.
  const heights = (list) => (on() ? [...list.children].map((el) => el.getBoundingClientRect().top) : null);
  function unfold(list, at, before) {
    if (!on() || !before) return;
    const rows = [...list.children], more = rows.length - before.length, k = zoomOf(rows[at]);
    if (more > 0) rows.slice(at + 1, at + 1 + more).forEach((el, i) => play(el, [{ opacity: 0, transform: "translateY(-40px)" }, { opacity: 1, transform: "none" }], 240, { delay: Math.min(i, 7) * 35, fill: "backwards" }));
    const next = rows[at + 1 + Math.max(0, more)], was = before[at + 1 + Math.max(0, -more)]; if (!next || was == null) return;
    const far = Math.max(-160, Math.min(160, (was - next.getBoundingClientRect().top) / k)); // rows far away only need to come from the right side
    for (const el of rows.slice(at + 1 + Math.max(0, more))) play(el, [{ transform: `translateY(${far}px)`, opacity: 0.2 }, { transform: "none", opacity: 1 }], 280);
  }

  // 36. After Restore defaults each setting that went back comes home in turn.
  function back(rows) {
    if (on()) rows.forEach((el, i) => play(el, [{ opacity: 0, transform: "translateX(28px)" }, { opacity: 1, transform: "none" }], 240, { delay: i * 90, fill: "backwards" }));
  }

  // 37. One stream's graph bends into the next one's. shape(root) before,
  // bend(root, was) after; with no graph before, it draws itself instead.
  const dots = (p) => p.getAttribute("points").trim().split(/\s+/).map((q) => q.split(",").map(Number));
  const shape = (root) => { const p = on() && root.querySelector(".s-chart .line"); return p ? dots(p) : null; };
  function bend(root, was) {
    const p = on() && root.querySelector(".s-chart .line"); if (!p) return;
    if (!was) return draw(root);
    const area = root.querySelector(".s-chart .area"), to = dots(p), end = p.getAttribute("points"), full = area.getAttribute("points"), h = p.ownerSVGElement.viewBox.baseVal.height;
    const from = to.map((_, i) => { const at = (i / (to.length - 1)) * (was.length - 1), a = Math.floor(at), b = Math.min(was.length - 1, a + 1); return was[a][1] + (was[b][1] - was[a][1]) * (at - a); });
    root.querySelectorAll(".s-chart :is(.aim, .drop, .rough, .axis)").forEach((el) => play(el, [{ opacity: 0 }, { opacity: 1 }], 200, { delay: 260, fill: "backwards" }));
    const t0 = performance.now();
    (function step(now) {
      const k = Math.max(0, Math.min(1, (now - t0) / 360)), e = 1 - (1 - k) ** 3;
      if (k === 1 || !on()) { p.setAttribute("points", end); area.setAttribute("points", full); return; }
      const line = to.map(([x, y], i) => `${x},${(from[i] + (y - from[i]) * e).toFixed(1)}`).join(" ");
      p.setAttribute("points", line); area.setAttribute("points", `0,${h} ${line} 1000,${h}`);
      if (p.isConnected) requestAnimationFrame(step);
    })(t0);
  }

  // 38. Each dial fills up to what was measured.
  const settle = (els) => { if (on()) els.forEach((el, i) => play(el, [{ strokeDasharray: "0 100" }, { strokeDasharray: getComputedStyle(el).strokeDasharray }], 420, { delay: i * 60, fill: "backwards" })); };

  // 40. Full screen: four corners run out to the edges, or come back in.
  function corners(out) {
    if (!on()) return;
    const el = document.createElement("div"); el.className = "corners"; el.setAttribute("aria-hidden", "true"); el.innerHTML = "<i></i><i></i><i></i><i></i>";
    document.body.append(el);
    const small = { transform: "scale(0.6)" }, big = { transform: "scale(0.98)" };
    play(el, out ? [{ ...small, opacity: 0 }, { ...small, opacity: 1, offset: 0.15 }, { ...big, opacity: 1, offset: 0.8 }, { ...big, opacity: 0 }] : [{ ...big, opacity: 0 }, { ...big, opacity: 1, offset: 0.15 }, { ...small, opacity: 1, offset: 0.8 }, { ...small, opacity: 0 }], 500, { easing: "ease-in-out" }).finished.catch(() => {}).then(() => el.remove());
  }

  // 41. The sign-in code builds up square by square, and folds into a tick
  // when the phone is done.
  function code(qr) {
    if (!on() || !qr) return;
    const N = 9, el = document.createElement("div"); el.className = "qr-tiles"; el.setAttribute("aria-hidden", "true"); el.innerHTML = "<i></i>".repeat(N * N);
    qr.append(el);
    const all = [...el.children].map((t, i) => play(t, [{ opacity: 1 }, { opacity: 0 }], 120, { delay: ((i % N) + Math.floor(i / N)) * 16 + ((i * 37) % 11) * 12, fill: "both" }).finished);
    Promise.allSettled(all).then(() => el.remove());
  }
  function signed(img) {
    const r = on() && box(img); if (!r) return;
    const el = document.createElement("div"); el.className = "signed"; el.setAttribute("aria-hidden", "true"); // the page under it says it
    el.innerHTML = `<img src="${img.src}" alt=""><svg viewBox="0 0 24 24" class="tick"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>`;
    document.body.append(el);
    const k = el.getBoundingClientRect().width / 100 || 1; // 100 px wide in the style sheet
    Object.assign(el.style, { left: `${r.left / k}px`, top: `${r.top / k}px`, width: `${r.width / k}px`, height: `${r.height / k}px` });
    play(el.firstChild, [{ transform: "none", opacity: 1 }, { transform: "scale(0.2) rotate(45deg)", opacity: 0 }], 260, { fill: "forwards", easing: "ease-in" });
    play(el.lastChild, [{ transform: "scale(0.5)", opacity: 0 }, { transform: "none", opacity: 1 }], 200, { delay: 160, fill: "backwards" });
    trace(el.querySelector("path"), 260, { delay: 240 });
    play(el, [{ opacity: 1 }, { opacity: 0 }], 200, { delay: 800, fill: "forwards" }).finished.catch(() => {}).then(() => el.remove());
  }

  // 42. The app icon turns over like a coin; its new side shows from halfway.
  function coin(img, was) {
    const now = img && img.src; if (!on() || !box(img) || was === now) return;
    const end = () => { if (!img.dataset.drawing) img.src = `logo-${THEME.icon()}.svg`; };
    img.src = was;
    play(img, [{ transform: "perspective(200px) rotateY(0)" }, { transform: "perspective(200px) rotateY(90deg)" }], 180, { easing: "ease-in" }).finished.catch(() => {}).then(() => {
      end(); if (on()) play(img, [{ transform: "perspective(200px) rotateY(-90deg)" }, { transform: "perspective(200px) rotateY(0)" }], 300);
    });
  }

  window.MOTION = { focus, lamps, slide, wake, page, draw, box: (el) => (on() ? box(el) : null), stretch, grow, fold, arrive, press, hint, leave, found, digits, tick, wire, spread, home, awake, snap, reach, act, shut, rest: doze, open, low, roll, show, heights, unfold, back, shape, bend, settle, corners, code, signed, coin, glide, depart, spent, route, opens, write, filed, close };
})();
