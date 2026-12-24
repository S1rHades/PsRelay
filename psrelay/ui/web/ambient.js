// Animated backgrounds: Waves (the original) and, since v2.34, Glow, Tide,
// Shapes, Signal and Chip. Deliberately cheap: a few strokes or small rectangles,
// capped at 30 fps, drawn at half resolution, and fully stopped while
// streaming or hidden. Each scene makes its own state and returns
// draw(ctx, w, h, t, dt), so Settings' previews run the same code. The new
// ones stay dim on the left, where the words are.
(function () {
  const canvas = document.getElementById("ambient");
  if (!canvas) return;
  const main = canvas.getContext("2d", { alpha: true });
  const SCALE = 0.5, TAU = Math.PI * 2;
  let w = 0, h = 0, running = false, last = 0, t = 0, raf = 0, key = "", scene = null;

  const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
  // 0 at the left edge, 1 from the middle of the screen on.
  const right = (x) => { const k = Math.max(0, Math.min(1, (x - 0.05) / 0.5)); return k * k * (3 - 2 * k); };

  // Slow light waves and drifting particles.
  function waves() {
    const parts = [];
    for (let i = 0; i < 36; i++) {
      parts.push({ x: Math.random(), y: Math.random(), r: 0.4 + Math.random() * 1.4, v: 0.00002 + Math.random() * 0.00006, a: 0.15 + Math.random() * 0.45 });
    }
    return (ctx, w, h, t, dt) => {
      ctx.clearRect(0, 0, w, h);
      const [cr, cg, cb] = THEME.rgb();
      for (let k = 0; k < 3; k++) {
        ctx.beginPath();
        const amp = h * (0.05 + k * 0.025), base = h * (0.58 + k * 0.09), ph = t * (0.00011 + k * 0.00004) + k * 1.7;
        for (let x = 0; x <= w; x += 12) {
          const y = base + Math.sin(x / w * 5.2 + ph) * amp + Math.sin(x / w * 2.1 - ph * 0.7) * amp * 0.6;
          x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        const mix = (c) => Math.min(255, Math.round(c + (255 - c) * (0.25 + k * 0.12)));
        const g = ctx.createLinearGradient(0, 0, w, 0);
        g.addColorStop(0, `rgba(${cr},${cg},${cb},0)`);
        g.addColorStop(0.5, `rgba(${mix(cr)},${mix(cg)},${mix(cb)},${0.22 - k * 0.05})`);
        g.addColorStop(1, `rgba(${cr},${cg},${cb},0)`);
        ctx.strokeStyle = g; ctx.lineWidth = 1.2 + k * 0.6; ctx.stroke();
      }
      ctx.fillStyle = THEME.dust();
      for (const p of parts) {
        p.y -= p.v * dt; if (p.y < -0.02) { p.y = 1.02; p.x = Math.random(); }
        ctx.globalAlpha = p.a * (0.6 + 0.4 * Math.sin(t * 0.001 + p.x * 9));
        ctx.beginPath(); ctx.arc(p.x * w, p.y * h, p.r, 0, 6.283); ctx.fill();
      }
      ctx.globalAlpha = 1;
    };
  }

  // Soft light that folds slowly over itself. Painted at 64 x 36 and
  // stretched; a fixed grain over it hides the steps of a dark gradient. It
  // moves so slowly that 10 fps looks the same, so two frames in three skip.
  // THEME.glow() keeps the brightest spot dark enough for the dimmest text.
  function glow() {
    const small = document.createElement("canvas"); small.width = 64; small.height = 36;
    const pen = small.getContext("2d", { alpha: false }); // opaque: faint see-through colours would round off to steps
    const grain = document.createElement("canvas"); grain.width = grain.height = 128;
    const gp = grain.getContext("2d"), px = gp.createImageData(128, 128);
    for (let i = 0; i < px.data.length; i += 4) { px.data[i] = px.data[i + 1] = px.data[i + 2] = Math.random() < 0.5 ? 0 : 255; px.data[i + 3] = Math.random() * 5; }
    gp.putImageData(px, 0, 0);
    const BLOBS = [[0.88, 0.08, 0.6, 0.26, 0], [0.62, 0.5, 0.44, 0.16, 1], [1.0, 0.8, 0.5, 0.2, 1], [0.42, 0.0, 0.42, 0.13, 0]];
    let pattern = null, drawn = -1e9, size = 0;
    return (ctx, w, h, t) => {
      if (t > drawn && t - drawn < 95 && size === w * h) return;
      drawn = t; size = w * h;
      pen.globalCompositeOperation = "source-over"; pen.fillStyle = THEME.ink(); pen.fillRect(0, 0, 64, 36);
      pen.globalCompositeOperation = "lighter";
      BLOBS.forEach(([bx, by, br, a, deep], i) => {
        const x = (bx + 0.11 * Math.sin(t * 0.00013 + i * 2.1)) * 64, y = (by + 0.16 * Math.cos(t * 0.00017 + i * 1.3)) * 36;
        const r = br * 64 * (1 + 0.12 * Math.sin(t * 0.0002 + i)), c = deep ? THEME.deep() : THEME.rgb(), k = a * THEME.glow();
        const g = pen.createRadialGradient(x, y, 0, x, y, r);
        g.addColorStop(0, rgba(c, k)); g.addColorStop(0.5, rgba(c, k * 0.36)); g.addColorStop(1, rgba(c, 0));
        pen.fillStyle = g; pen.fillRect(0, 0, 64, 36);
      });
            ctx.drawImage(small, 0, 0, w, h);
      ctx.fillStyle = pattern || (pattern = ctx.createPattern(grain, "repeat"));
      ctx.fillRect(0, 0, w, h);
    };
  }

  // A sea of small lights, rolling towards you.
  function tide() {
    const ROWS = 26, COLS = 64;
    return (ctx, w, h, t) => {
      ctx.clearRect(0, 0, w, h);
      const unit = h / 540;
      for (const crest of [0, 1]) { // two colours, set once each
        ctx.fillStyle = crest ? THEME.dust() : rgba(THEME.rgb(), 1);
        for (let j = 0; j < ROWS; j++) {
          const p = (j + 1) / ROWS, near = Math.pow(p, 1.7);
          const y0 = h * (0.34 + 0.72 * near), spread = w * (0.75 + 1.1 * near), size = (1.1 + 1.9 * near) * unit;
          for (let i = 0; i < COLS; i++) {
            const x = w * 0.62 + (i / (COLS - 1) - 0.5) * spread;
            if (x < 0 || x > w) continue;
            const s = Math.sin(i * 0.21 + t * 0.00042) * 0.6 + Math.sin(j * 0.42 - t * 0.00061 + i * 0.09) * 0.6;
            if ((s > 0.55) !== !!crest) continue;
            const a = (crest ? 0.12 + 0.4 * s : 0.4 + 0.45 * Math.max(0, s + 0.3)) * Math.min(1, p * 2.2) * (0.12 + 0.88 * right(x / w));
            ctx.globalAlpha = a;
            const d = size * (crest ? 1.25 : 1);
            ctx.fillRect(x, y0 - s * h * 0.06 * (0.35 + near), d, d);
          }
        }
      }
      ctx.globalAlpha = 1;
    };
  }

  // The controller's four shapes, drifting up at different depths.
  function shapes() {
    const items = [];
    for (let i = 0; i < 20; i++) {
      const z = (i + 0.5) / 20; // 0 far and small, 1 near and large
      items.push({ kind: (i * 3 + (i >> 2)) % 4, z, x: 0.1 + 0.88 * ((i * 0.7549 + 0.4) % 1), y: (i * 0.5698 + 0.2) % 1, a: i * 1.9, spin: (i % 2 ? 1 : -1) * (0.00004 + 0.00005 * (1 - z)), v: 0.000008 + 0.000014 * z });
    }
    return (ctx, w, h, t) => {
      ctx.clearRect(0, 0, w, h);
      ctx.lineJoin = ctx.lineCap = "round";
      for (const s of items) {
        const r = h * (0.014 + 0.085 * s.z * s.z), span = 1.3;
        const y = (((s.y * span - s.v * t) % span) + span) % span - 0.15, x = s.x + 0.012 * Math.sin(t * 0.0002 + s.a);
        ctx.save();
        ctx.translate(x * w, y * h); ctx.rotate(s.a + s.spin * t);
        ctx.strokeStyle = s.z < 0.55 ? THEME.dust() : rgba(THEME.rgb(), 1);
        ctx.globalAlpha = (s.z < 0.55 ? 0.3 - 0.2 * s.z : 0.5 - 0.22 * s.z) * (0.06 + 0.94 * right(x)) * (y > 0.86 ? 0.35 : 1 - 0.65 * Math.max(0, (y - 0.7) / 0.16));
        ctx.lineWidth = h / 540 * (1.3 + 3.2 * s.z);
        ctx.beginPath();
        if (s.kind === 0) { ctx.moveTo(0, -r); ctx.lineTo(r * 0.87, r * 0.5); ctx.lineTo(-r * 0.87, r * 0.5); ctx.closePath(); }
        else if (s.kind === 1) ctx.arc(0, 0, r * 0.85, 0, TAU);
        else if (s.kind === 2) { const q = r * 0.66; ctx.moveTo(-q, -q); ctx.lineTo(q, q); ctx.moveTo(q, -q); ctx.lineTo(-q, q); }
        else { const q = r * 0.74; ctx.rect(-q, -q, q * 2, q * 2); }
        ctx.stroke();
        ctx.restore();
      }
    };
  }

  // Broken rings turning slowly; a pulse travels out and lights each in turn.
  function signal() {
    const RINGS = 11, EVERY = 5200;
    return (ctx, w, h, t) => {
      ctx.clearRect(0, 0, w, h);
      const cx = w * 0.8, cy = h * 0.4, step = h * 0.088;
      ctx.lineCap = "round";
      const front = (t % EVERY) / EVERY * (RINGS + 5) - 2;
      for (let i = 0; i < RINGS; i++) {
        const d = i - front, lit = Math.exp(-(d > 0 ? d * d * 1.6 : d * d * 0.22)); // sharp front, long tail
        const r = step * (0.7 + i), turn = t * 0.00005 * (i % 2 ? 1 : -1) * (1 + 3 / (i + 1)) + i * 2.4;
        const segs = 2 + (i % 3), fade = 1 - i / (RINGS + 3);
        // Rings that reach the words on the left fade out on the way there.
        const g = ctx.createLinearGradient(w * 0.1, 0, w * 0.62, 0);
        const c = i % 3 === 1 ? THEME.light() : THEME.rgb();
        g.addColorStop(0, rgba(c, 0.02)); g.addColorStop(1, rgba(c, 1));
        ctx.strokeStyle = g;
        ctx.globalAlpha = (0.3 + 0.6 * lit) * fade;
        ctx.lineWidth = h / 540 * (1.6 + (i % 3) * 1.1);
        for (let s = 0; s < segs; s++) {
          const from = turn + s * TAU / segs;
          ctx.beginPath(); ctx.arc(cx, cy, r, from, from + TAU / segs * (0.52 + 0.1 * ((i + s) % 3))); ctx.stroke();
        }
      }
      ctx.globalAlpha = 1;
    };
  }

  // A processor seen at an angle: its core beats, and light runs out along the
  // tracks on every side. The board is drawn once per size and colour; each
  // frame adds only the core and the lights.
  function chip() {
    const PINS = 9, tracks = [];
    let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const iso = ([u, v]) => [(u - v) * 0.866, (u + v) * 0.5]; // the board lies flat, turned 45 degrees
    for (let side = 0; side < 4; side++) {
      for (let i = 0; i < PINS; i++) {
        const o = (i / (PINS - 1)) * 2 - 1, lat = o * 0.82, end = o * 2.7, bend = 1.35 + (1 - Math.abs(o)) * 0.9;
        const far = bend + Math.abs(end - lat), out = far + 0.6 + rnd() * 5.5;
        const pts = [[1, lat], [bend, lat], [far, end], [out, end]].map(([a, b]) => iso([[a, b], [-b, a], [-a, -b], [b, -a]][side]));
        let len = 0;
        for (let k = 1; k < pts.length; k++) len += Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]);
        tracks.push({ pts, len, every: 5200 + rnd() * 5200, wait: rnd() * 9000, tone: Math.floor(rnd() * 3) });
      }
    }
    const board = document.createElement("canvas");
    let made = "";
    const face = (ctx, half, lift) => { // a square on the board, raised by `lift`
      ctx.beginPath();
      [[-half, -half], [half, -half], [half, half], [-half, half]].forEach((p, i) => { const [x, y] = iso(p); i ? ctx.lineTo(x, y - lift) : ctx.moveTo(x, y - lift); });
      ctx.closePath();
    };
    function make(w, h, cx, cy, s) {
      board.width = w; board.height = h;
      const pen = board.getContext("2d"), rgb = THEME.rgb(), light = THEME.light();
      pen.translate(cx, cy); pen.scale(s, s);
      pen.lineJoin = pen.lineCap = "round";
      for (const tr of tracks) {
        const [x, y] = tr.pts[3];
        pen.strokeStyle = rgba(rgb, 0.34); pen.lineWidth = 0.028;
        pen.beginPath(); tr.pts.forEach((p, i) => (i ? pen.lineTo(p[0], p[1]) : pen.moveTo(p[0], p[1]))); pen.stroke();
        pen.fillStyle = rgba(light, 0.4);
        pen.beginPath(); pen.ellipse(x, y, 0.07, 0.04, 0, 0, TAU); pen.fill();
      }
      // The package: two sides, the top, and the frame around the core.
      const down = ([x, y]) => [x, y + 0.2], L = iso([-1, 1]), B = iso([1, 1]), R = iso([1, -1]);
      for (const [a, b, tone] of [[L, B, 0.3], [B, R, 0.18]]) {
        pen.fillStyle = THEME.ink(); pen.beginPath();
        [a, b, down(b), down(a)].forEach((p, i) => (i ? pen.lineTo(p[0], p[1] - 0.2) : pen.moveTo(p[0], p[1] - 0.2)));
        pen.closePath(); pen.fill(); pen.fillStyle = rgba(rgb, tone); pen.fill();
      }
      face(pen, 1, 0.2); pen.fillStyle = THEME.ink(); pen.fill(); pen.fillStyle = rgba(rgb, 0.12); pen.fill();
      pen.strokeStyle = rgba(light, 0.55); pen.lineWidth = 0.022; pen.stroke();
      face(pen, 0.78, 0.2); pen.strokeStyle = rgba(light, 0.2); pen.stroke();
      // Dim towards the words on the left.
      pen.setTransform(1, 0, 0, 1, 0, 0);
      const g = pen.createLinearGradient(w * 0.05, 0, w * 0.55, 0);
      g.addColorStop(0, "rgba(0,0,0,0.1)"); g.addColorStop(1, "rgba(0,0,0,1)");
      pen.globalCompositeOperation = "destination-in"; pen.fillStyle = g; pen.fillRect(0, 0, w, h);
    }
    return (ctx, w, h, t) => {
      const cx = w * 0.74, cy = h * 0.42, s = h * 0.115;
      if (made !== `${w} ${h} ${THEME.ink()}`) { made = `${w} ${h} ${THEME.ink()}`; make(w, h, cx, cy, s); }
      ctx.clearRect(0, 0, w, h);
      const beat = 0.5 + 0.5 * Math.sin(t * 0.0012), tones = [THEME.rgb(), THEME.deep(), THEME.light()];
      ctx.save();
      ctx.translate(cx, cy); ctx.scale(s, s);
      const halo = ctx.createRadialGradient(0, 0, 0, 0, 0, 3.4);
      halo.addColorStop(0, rgba(tones[0], 0.2 + 0.1 * beat)); halo.addColorStop(1, rgba(tones[0], 0));
      ctx.fillStyle = halo; ctx.fillRect(-3.4, -3.4, 6.8, 6.8);
      ctx.restore();
      ctx.drawImage(board, 0, 0);
      ctx.save();
      ctx.translate(cx, cy); ctx.scale(s, s);
      ctx.lineJoin = ctx.lineCap = "round";
      for (const tr of tracks) {
        const at = ((t + tr.wait) % tr.every) / 1000 * 1.9, tail = 0.9; // where its light is, in board units
        if (at > tr.len + tail) continue;
        ctx.beginPath(); tr.pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
        ctx.setLineDash([tail, tr.len + tail * 2]); ctx.lineDashOffset = tail - at;
        const k = Math.min(1, at / tr.len), here = right((cx + (tr.pts[1][0] + (tr.pts[3][0] - tr.pts[1][0]) * k) * s) / w);
        const dim = (0.08 + 0.92 * here) * (1 - 0.6 * k);
        ctx.strokeStyle = rgba(tones[tr.tone], 1);
        ctx.globalAlpha = 0.24 * dim; ctx.lineWidth = 0.15; ctx.stroke();
        ctx.globalAlpha = 0.95 * dim; ctx.lineWidth = 0.045; ctx.stroke();
      }
      ctx.setLineDash([]); ctx.globalAlpha = 1;
      // The core, lit from within.
      face(ctx, 0.46, 0.2);
      const core = ctx.createRadialGradient(0, -0.2, 0, 0, -0.2, 0.8);
      core.addColorStop(0, rgba(tones[2], 0.55 + 0.35 * beat)); core.addColorStop(0.5, rgba(tones[0], 0.6 + 0.2 * beat)); core.addColorStop(1, rgba(tones[1], 0.5));
      ctx.fillStyle = core; ctx.fill();
      ctx.strokeStyle = rgba(tones[2], 0.8); ctx.lineWidth = 0.02; ctx.stroke();
      ctx.restore();
    };
  }

  const SCENES = { animated: waves, glow, tide, shapes, signal, chip };
  const STILL_T = 4000; // the moment a still frame shows

  function resize() {
    w = canvas.width = Math.round(innerWidth * SCALE);
    h = canvas.height = Math.round(innerHeight * SCALE);
  }
  // "Reduce motion" (Windows: Settings → Accessibility → Visual effects →
  // Animation effects off): one still frame, no loop.
  const reduced = window.matchMedia ? matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };
  const isStill = () => reduced.matches || document.body.classList.contains("reduce-motion");
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (now - last < 33) return; // 30 fps is plenty for ambience
    const dt = Math.min(64, now - last); last = now; t += dt;
    draw(dt);
  }
  function draw(dt) {
    scene(main, w, h, t, dt);
  }
  function start() {
    if (running || document.hidden || document.body.classList.contains("streaming") || document.body.classList.contains("bg-still")) return;
    if (key !== THEME.background()) { key = THEME.background(); scene = SCENES[key](); }
    if (isStill()) { t = STILL_T; draw(0); return; }
    running = true; last = performance.now(); raf = requestAnimationFrame(frame);
  }
  function stop() { running = false; cancelAnimationFrame(raf); }
  // One still frame of a background in a picker tile, in the current colour:
  // the busy right side of a 960 x 540 screen, so thin lines stay visible.
  function preview(cv, k) {
    if (!SCENES[k]) return;
    const ctx = cv.getContext("2d");
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.scale(0.62, 0.62); ctx.translate((cv.width / 0.62 - 960) * 0.85, (cv.height / 0.62 - 540) * 0.6);
    SCENES[k]()(ctx, 960, 540, STILL_T, 0);
  }

  addEventListener("resize", () => { resize(); if (isStill()) start(); });
  if (reduced.addEventListener) reduced.addEventListener("change", () => { stop(); start(); });
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : start()));
  resize();
  window.AMBIENT = { start, stop, preview };
  // Start after first paint so it never delays the launch screen.
  requestAnimationFrame(() => setTimeout(start, 120));
})();
