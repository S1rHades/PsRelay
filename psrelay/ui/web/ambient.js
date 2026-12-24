// Animated backgrounds: Waves (the original) and, since v2.34, Glow, Tide,
// Shapes, Signal and Chip. Deliberately cheap: a few strokes or small shapes,
// capped at 30 fps, drawn at half resolution, and fully stopped while
// streaming or hidden. Each scene makes its own state and returns
// draw(ctx, w, h, t, dt), so Settings' previews run the same code. The new
// ones stay dim on the left, where the words are.
(function () {
  const canvas = document.getElementById("ambient");
  if (!canvas) return;
  const main = canvas.getContext("2d", { alpha: true });
  const behind = document.getElementById("ambient-still"); // for a scene that paints its still parts once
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

  // A processor on its board, seen from low in front: its core flickers, and
  // beads of light run out along the tracks. Everything that stands still is
  // painted once, at full resolution, on its own canvas behind (`still`), so
  // its depth, bloom and detail cost nothing per frame; the moving canvas
  // holds only the beads and the core's light.
  function chip() {
    const TILT = 3, FAR = 6.2, ZOOM = 1.5, YAW = -0.17, cos = Math.cos(YAW), sin = Math.sin(YAW), CX = 0.715, CY = 0.45;
    const MAGENTA = [232, 70, 170], AMBER = [255, 160, 84], WHITE = [238, 244, 255]; // a few warm sparks among your colour
    let seed = 11;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const tones = () => [THEME.rgb(), THEME.light(), THEME.rgb(), MAGENTA, THEME.light(), AMBER, THEME.deep(), THEME.rgb()];
    // A point on the board (right, towards you, up) to the screen, in units of h.
    const near = (u, v) => ZOOM / (FAR - (v * cos + u * sin));
    const put = (u, v, up = 0) => { const k = near(u, v); return [(u * cos - v * sin) * k, (TILT - up) * k - TILT * ZOOM / FAR]; };
    const turn = (side, a, b) => [[a, b], [-b, a], [-a, -b], [b, -a]][side]; // 0 right, 1 front, 2 left, 3 back
    const tracks = [];
    for (let side = 0; side < 4; side++) {
      const pins = [22, 24, 22, 24][side], fan = [3.4, 2.5, 3.4, 3.6][side];
      let lane = 0, step = 0;
      for (let i = 0; i < pins; i++) {
        if (!lane--) { lane = 2 + Math.floor(rnd() * 3); step = rnd(); } // tracks travel in small groups
        const o = (i / (pins - 1)) * 2 - 1, lat = o * 0.86, end = o * fan, bend = (side === 3 ? 1.5 : 1.14) + (1 - Math.abs(o)) * 0.8;
        const far = bend + Math.abs(end - lat), next = far + 0.4 + step * 1.6, jog = (o < 0 ? -1 : 1) * 0.35 * Math.round(step * 2), out = next + Math.abs(jog) + 0.3 + rnd() * [3, 0.9, 3.5, 5][side];
        const start = [1.1, 1.04, 1.06, 1.46][side]; // the package hides the first bit, most at the back
        const flat = [[start, lat], [bend, lat], [far, end], [next, end], [next + Math.abs(jog), end + jog], [out, end + jog]].map(([p, q]) => turn(side, p, q)).filter((p) => p[1] < 4.7);
        const pts = flat.map(([u, v]) => put(u, v)), wide = flat.map(([u, v]) => near(u, v));
        const ends = [0];
        for (let k = 1; k < pts.length; k++) ends.push(ends[k - 1] + Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]));
        tracks.push({ pts, ends, len: ends[ends.length - 1], wide, tone: Math.floor(rnd() * 8), dots: rnd() < 0.55, bright: rnd(), live: rnd() < 0.5, every: 3800 + rnd() * 5200, wait: rnd() * 9000 });
      }
    }
    const trace = (ctx, pts) => { ctx.beginPath(); pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))); };
    const slab = (ctx, half, r, up) => { // a rounded square lying at a height
      const pts = [];
      for (let c = 0; c < 4; c++) for (let q = 0; q <= 10; q++) {
        const a = (c + q / 10) * Math.PI / 2, sx = c === 0 || c === 3 ? 1 : -1, sy = c < 2 ? 1 : -1;
        pts.push(put(sx * (half - r) + r * Math.cos(a), sy * (half - r) + r * Math.sin(a), up));
      }
      trace(ctx, pts); ctx.closePath();
    };
    const box = (ctx, u, v, hu, hv, up, top, side) => { // a small part soldered to the board
      const q = (z) => [[u - hu, v - hv], [u + hu, v - hv], [u + hu, v + hv], [u - hu, v + hv]].map(([x, y]) => put(x, y, z));
      const lo = q(0), hi = q(up);
      ctx.fillStyle = side; trace(ctx, [hi[3], hi[2], lo[2], lo[3]]); ctx.closePath(); ctx.fill();
      ctx.fillStyle = top; trace(ctx, hi); ctx.closePath(); ctx.fill();
    };
    const sheet = (w, h) => { const cv = document.createElement("canvas"); cv.width = w; cv.height = h; return cv; };
    const pen = (ctx, w, h) => { ctx.setTransform(h, 0, 0, h, w * CX, h * CY); ctx.lineJoin = ctx.lineCap = "round"; return ctx; };
    const flat = (ctx) => { ctx.setTransform(1, 0, 0, 1, 0, 0); return ctx; };

    function still(ctx, w, h) {
      seed = 5;
      const rgb = THEME.rgb(), light = THEME.light(), ink = THEME.ink(), all = tones();
      const solid = (c, k) => `rgb(${c.map((v) => Math.round(v * k)).join(",")})`;
      const pale = light.map((v, i) => Math.round((v + WHITE[i] * 2) / 3));
      const lit = sheet(w, h), p = pen(lit.getContext("2d"), w, h); // the board's lights, on clear
      for (const tr of tracks) {
        const c = all[tr.tone], glow = 0.24 + 0.4 * tr.bright;
        for (let k = 1; k < tr.pts.length; k++) { // each stretch as wide as its distance makes it
          const m = (tr.wide[k] + tr.wide[k - 1]) / 2;
          trace(p, [tr.pts[k - 1], tr.pts[k]]);
          p.strokeStyle = rgba(c, glow * 0.8); p.lineWidth = 0.009 * m; p.stroke();
          if (tr.dots && k > 1) { p.setLineDash([0, 0.042 * m]); p.strokeStyle = rgba(c, glow + 0.25); p.lineWidth = 0.019 * m; p.stroke(); p.setLineDash([]); }
        }
        tr.pts.forEach(([x, y], i) => {
          if (!i || (i < tr.pts.length - 1 && rnd() < 0.5)) return;
          const r = 0.016 * tr.wide[i];
          p.fillStyle = rgba(i === tr.pts.length - 1 ? pale : light, 0.35 + 0.5 * tr.bright); p.beginPath(); p.arc(x, y, r, 0, TAU); p.fill();
          p.strokeStyle = rgba(c, 0.6); p.lineWidth = r * 0.35; p.beginPath(); p.arc(x, y, r * 1.9, 0, TAU); p.stroke();
        });
      }
      const banks = [[-1.7, -2.7, MAGENTA], [0.2, -3, AMBER], [2.6, -1.7, AMBER], [2.5, 0.9, light]];
      for (const [u, v, c] of banks) for (let i = 0; i < 6; i++) for (let j = 0; j < 3; j++) { // rows of small lit parts
        box(p, u + i * 0.17, v + j * 0.24, 0.045, 0.075, 0.1, rgba(c, 0.45 + 0.4 * rnd()), rgba(c, 0.2));
      }
      for (let i = 0; i < 30; i++) { // far lights, out of focus below
        const [x, y] = put(-6 + rnd() * 12, -3 - rnd() * 5), c = all[Math.floor(rnd() * 8)];
        p.fillStyle = rgba(c, 0.75); p.beginPath(); p.arc(x, y, 0.004 + rnd() * 0.009, 0, TAU); p.fill();
      }

      // The board itself: lit around the package, falling off into the dark.
      flat(ctx); ctx.fillStyle = ink; ctx.fillRect(0, 0, w, h);
      pen(ctx, w, h);
      const pool = ctx.createRadialGradient(0, 0.02, 0.05, 0, 0.02, 0.85);
      pool.addColorStop(0, rgba(rgb, 0.34)); pool.addColorStop(0.45, rgba(all[6], 0.13)); pool.addColorStop(1, rgba(rgb, 0));
      ctx.fillStyle = pool; ctx.fillRect(-2, -1, 4, 2);
      // Lights in focus around the package, soft far behind it and close to you.
      flat(ctx);
      const layer = sheet(w, h), q = layer.getContext("2d");
      const mask = (stops) => { const g = q.createLinearGradient(0, 0, 0, h); stops.forEach(([at, a]) => g.addColorStop(at, `rgba(0,0,0,${a})`)); q.globalCompositeOperation = "destination-in"; q.fillStyle = g; q.fillRect(0, 0, w, h); q.globalCompositeOperation = "source-over"; };
      for (const [blur, stops, a] of [[0, [[0.14, 0], [0.32, 1], [0.72, 1], [0.95, 0]], 1], [0.008, [[0.1, 1], [0.32, 0], [0.72, 0], [0.95, 1]], 1.0], [0.004, [[0.05, 0], [0.18, 1], [0.34, 0], [0.7, 0], [0.84, 1], [1, 0]], 0.8]]) {
        q.clearRect(0, 0, w, h); q.filter = blur ? `blur(${blur * h}px)` : "none"; q.drawImage(lit, 0, 0); q.filter = "none"; mask(stops);
        ctx.globalAlpha = a; ctx.drawImage(layer, 0, 0);
      }
      ctx.globalCompositeOperation = "lighter"; // bloom
      ctx.filter = `blur(${0.012 * h}px)`; ctx.globalAlpha = 0.75; ctx.drawImage(lit, 0, 0);
      ctx.filter = "none"; ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
      // Dim towards the words on the left, and the ones along the top and bottom.
      const shade = ink.startsWith("#") ? "11,13,19" : null;
      const dark = (x, y, stops) => {
        const cover = sheet(w, h), k = cover.getContext("2d"), g = k.createLinearGradient(0, 0, x, y);
        stops.forEach(([at, a]) => g.addColorStop(at, `rgba(${shade || "0,0,0"},${a})`));
        k.fillStyle = g; k.fillRect(0, 0, w, h);
        if (!shade) { k.globalCompositeOperation = "source-in"; k.fillStyle = ink; k.fillRect(0, 0, w, h); }
        ctx.drawImage(cover, 0, 0);
      };
      dark(w, 0, [[0, 0.93], [0.22, 0.88], [0.52, 0]]);
      dark(0, h, [[0, 0.84], [0.08, 0.76], [0.22, 0], [0.7, 0], [0.92, 0.62], [1, 0.7]]);

      // The package: its light on the board, a pale edge, a dark brushed top.
      pen(ctx, w, h);
      ctx.shadowColor = rgba(rgb, 1); ctx.shadowBlur = h * 0.1; slab(ctx, 0.99, 0.2, 0); ctx.fillStyle = solid(rgb, 0.6); ctx.fill();
      ctx.shadowBlur = h * 0.03; ctx.fill(); ctx.shadowBlur = 0;
      const [xl] = put(-1, 1), [xr] = put(1, 1), EDGE = 0.15;
      const rim = (k) => { const g = ctx.createLinearGradient(xl, 0, xr, 0); g.addColorStop(0, solid(light, 0.4 * k)); g.addColorStop(0.3, solid(pale, 0.95 * k)); g.addColorStop(0.62, solid(light, 0.8 * k)); g.addColorStop(1, solid(pale, k)); return g; };
      for (let i = 0, n = 60; i <= n; i++) { slab(ctx, 1 - 0.012 * Math.abs(i / n - 0.5) * 2, 0.2, EDGE * i / n); ctx.fillStyle = rim(0.5 + 0.42 * i / n); ctx.fill(); }
      slab(ctx, 0.985, 0.195, EDGE + 0.005); ctx.fillStyle = ink; ctx.fill();
      const [, y0] = put(0, -1, EDGE), [, y1] = put(0, 1, EDGE), top = ctx.createLinearGradient(xl, y0, xr * 0.7, y1);
      top.addColorStop(0, rgba(rgb, 0.24)); top.addColorStop(0.35, rgba(rgb, 0.42)); top.addColorStop(0.6, rgba(rgb, 0.16)); top.addColorStop(1, rgba(rgb, 0.3));
      ctx.fillStyle = top; ctx.fill();
      ctx.strokeStyle = rgba(pale, 0.75); ctx.lineWidth = 0.0016; ctx.stroke();
      ctx.save(); slab(ctx, 0.985, 0.195, EDGE + 0.005); ctx.clip();
      for (let i = 0; i < 90; i++) { const v = -1 + i / 45; trace(ctx, [put(-1, v, EDGE), put(1, v, EDGE)]); ctx.strokeStyle = rgba(pale, 0.012 + 0.02 * rnd()); ctx.lineWidth = 0.0012; ctx.stroke(); }
      ctx.restore();
      // Our own name, etched in the corner.
      const [tx, ty] = put(0.4, 0.82, EDGE), [ux, uy] = put(1.4, 0.82, EDGE), [vx, vy] = put(0.4, 1.82, EDGE);
      ctx.save(); ctx.transform(ux - tx, uy - ty, (vx - tx) * 0.72, (vy - ty) * 0.72, tx, ty);
      ctx.font = "600 0.13px Inter, sans-serif"; ctx.fillStyle = rgba(pale, 0.8); ctx.fillText("PSRelay", 0, 0); ctx.restore();
      // The step under the core, the lit frame and the well inside it.
      for (let i = 0; i <= 8; i++) { slab(ctx, 0.6, 0.13, EDGE + 0.03 * i / 8); ctx.fillStyle = solid(rgb, 0.35 + 0.04 * i); ctx.fill(); }
      ctx.strokeStyle = rgba(pale, 0.6); ctx.lineWidth = 0.0014; ctx.stroke();
      ctx.shadowColor = rgba(rgb, 1); ctx.shadowBlur = h * 0.07; slab(ctx, 0.45, 0.12, EDGE + 0.04); ctx.fillStyle = solid(light, 1); ctx.fill(); ctx.fill(); ctx.shadowBlur = 0;
      const CORE = EDGE + 0.13;
      for (let i = 0; i <= 40; i++) { slab(ctx, 0.45, 0.12, EDGE + 0.04 + 0.09 * i / 40); ctx.fillStyle = solid(light, 0.55 + 0.45 * i / 40); ctx.fill(); }
      const [, f0] = put(0, -0.45, CORE), [, f1] = put(0, 0.45, CORE), frame = ctx.createLinearGradient(0, f0, 0, f1);
      frame.addColorStop(0, solid(light, 0.85)); frame.addColorStop(1, solid(WHITE, 1));
      slab(ctx, 0.45, 0.12, CORE); ctx.fillStyle = frame; ctx.fill();
      for (let i = 0; i <= 12; i++) { slab(ctx, 0.345, 0.06, CORE - 0.05 * i / 12); ctx.fillStyle = i < 12 ? solid(light, 0.7 - 0.045 * i) : ink; if (i === 0 || i === 12) { ctx.fill(); } }
      ctx.fillStyle = rgba(rgb, 0.28); ctx.fill();
      for (const [u, v] of leds) { const [x, y] = put(u, v, CORE - 0.05), r = 0.021 * near(u, v); ctx.fillStyle = "#07080c"; ctx.beginPath(); ctx.arc(x, y, r * 1.35, 0, TAU); ctx.fill(); ctx.fillStyle = rgba(ledTone(v), 0.4); ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); }
      flat(ctx);
    }
    const leds = [];
    for (let j = 0; j < 8; j++) for (let i = 0; i < 10; i++) leds.push([(i - 4.5) * 0.064, (j - 3.5) * 0.077, i, j]);
    const ledTone = (v) => { const k = (v + 0.27) / 0.54; return MAGENTA.map((c, n) => Math.round(c + (AMBER[n] - c) * k)); };

    // Where a track is, `d` along it.
    const along = (tr, d) => {
      let k = 1; while (k < tr.ends.length - 1 && tr.ends[k] < d) k++;
      const f = Math.max(0, Math.min(1, (d - tr.ends[k - 1]) / (tr.ends[k] - tr.ends[k - 1])));
      return [0, 1].map((n) => tr.pts[k - 1][n] + (tr.pts[k][n] - tr.pts[k - 1][n]) * f).concat(tr.wide[k - 1] + (tr.wide[k] - tr.wide[k - 1]) * f);
    };
    const spots = {}; // one soft round light per colour, stamped for every bead
    const spot = (c) => {
      const name = c.join();
      if (spots[name]) return spots[name];
      const cv = spots[name] = sheet(48, 48), k = cv.getContext("2d"), g = k.createRadialGradient(24, 24, 0, 24, 24, 24), hot = c.map((v) => Math.round(v + (255 - v) * 0.75));
      g.addColorStop(0, rgba(hot, 1)); g.addColorStop(0.16, rgba(hot, 0.95)); g.addColorStop(0.3, rgba(c, 0.55)); g.addColorStop(0.6, rgba(c, 0.14)); g.addColorStop(1, rgba(c, 0));
      k.fillStyle = g; k.fillRect(0, 0, 48, 48);
      return cv;
    };
    const draw = (ctx, w, h, t) => {
      const all = tones();
      ctx.clearRect(0, 0, w, h);
      ctx.save(); ctx.translate(w * CX, h * CY); ctx.scale(h, h);
      ctx.globalCompositeOperation = "lighter";
      const stamp = (c, x, y, r, a) => { ctx.globalAlpha = a; ctx.drawImage(spot(c), x - r, y - r, r * 2, r * 2); };
      for (const tr of tracks) {
        if (!tr.live) continue; // half of them carry light
        const head = ((t + tr.wait) % tr.every) / 1000 * 0.2;
        for (let i = 0; i < 6; i++) {
          const d = head - i * 0.0115;
          if (d < 0 || d > tr.len) continue;
          const [x, y, k] = along(tr, d);
          const dim = (0.04 + 0.96 * right((x * h / w + CX) * 1.5 - 0.4)) * (y > 0.33 || y < -0.33 ? 0.4 : 1) * (1 - i / 7) * Math.min(1, (tr.len - d) / 0.05 + 0.2);
          stamp(all[tr.tone], x, y, 0.045 * k * (i ? 1 : 1.5), dim);
        }
      }
      const beat = 0.5 + 0.5 * Math.sin(t * 0.0012), [hx, hy] = put(0, 0, 0.28);
      const halo = ctx.createRadialGradient(hx, hy, 0.02, hx, hy, 0.34);
      halo.addColorStop(0, rgba(all[0], 0.1 + 0.26 * beat)); halo.addColorStop(1, rgba(all[0], 0));
      ctx.globalAlpha = 1; ctx.fillStyle = halo; ctx.fillRect(hx - 0.34, hy - 0.34, 0.68, 0.68);
      const rows = Array.from({ length: 8 }, (_, j) => ledTone((j - 3.5) * 0.077));
      for (const [u, v, i, j] of leds) { // the core: a wave of light, magenta to amber
        const [x, y] = put(u, v, 0.23), on = 0.5 + 0.5 * Math.sin(t * 0.0021 + i * 0.8 - j * 1.1 + Math.sin(i * 7.3 + j * 3.1));
        stamp(rows[j], x, y, 0.05 * near(u, v), 0.25 + 0.75 * on * on);
      }
      ctx.restore();
    };
    draw.still = still;
    return draw;
  }

  const SCENES = { animated: waves, glow, tide, shapes, signal, chip };
  const STILL_T = 4000; // the moment a still frame shows

  function resize() {
    w = canvas.width = Math.round(innerWidth * SCALE);
    h = canvas.height = Math.round(innerHeight * SCALE);
  }
  // Paints the canvas behind again when its size, colour or scene changed.
  // Painting takes a moment, so while someone steps through colours it waits.
  let painted = "", soon = 0;
  function paintStill() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2560 / innerWidth), W = Math.round(innerWidth * dpr), H = Math.round(innerHeight * dpr);
    const want = scene.still ? `${key} ${W} ${H} ${THEME.ink()} ${THEME.light()}` : "";
    if (want === painted) return clearTimeout(soon);
    clearTimeout(soon);
    const paint = () => {
      if (document.body.classList.contains("streaming")) return; // start() asks again afterwards
      painted = want; behind.width = want ? W : 1; behind.height = want ? H : 1;
      if (want) scene.still(behind.getContext("2d"), W, H);
    };
    if (want && painted) soon = setTimeout(paint, 250); else paint();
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
    paintStill();
    if (isStill()) { t = STILL_T; draw(0); return; }
    running = true; last = performance.now(); raf = requestAnimationFrame(frame);
  }
  function stop() { running = false; cancelAnimationFrame(raf); }
  // One still frame of a background in a picker tile, in the current colour:
  // the busy right side of a 960 x 540 screen, so thin lines stay visible.
  function preview(cv, k) {
    if (!SCENES[k]) return;
    const ctx = cv.getContext("2d"), sc = SCENES[k]();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.scale(0.62, 0.62); ctx.translate((cv.width / 0.62 - 960) * 0.85, (cv.height / 0.62 - 540) * 0.6);
    if (!sc.still) return sc(ctx, 960, 540, STILL_T, 0);
    for (const part of [sc.still, (c, w, h) => sc(c, w, h, STILL_T, 0)]) {
      const full = document.createElement("canvas"); full.width = 960; full.height = 540;
      part(full.getContext("2d"), 960, 540); ctx.drawImage(full, 0, 0);
    }
  }

  addEventListener("resize", () => { resize(); if (isStill()) start(); else if (running) paintStill(); });
  if (reduced.addEventListener) reduced.addEventListener("change", () => { stop(); start(); });
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : start()));
  resize();
  window.AMBIENT = { start, stop, preview };
  // Start after first paint so it never delays the launch screen.
  requestAnimationFrame(() => setTimeout(start, 120));
})();
