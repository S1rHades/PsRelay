// Animated backgrounds: Waves (the original) and, since v2.34, Glow, Tide,
// Big shapes, Ripples, Signal, Chip, Joystick, Coil and (v2.38) Night city. Deliberately cheap: a
// few strokes or small shapes, capped at 30 fps, drawn below full resolution
// (over parts painted once, where a scene has them), and fully stopped while
// streaming or hidden. Each
// scene makes its own state and returns draw(ctx, w, h, t, dt), so Settings'
// previews run the same code. The new ones stay dim on the left, where the
// words are.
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
        const amp = h * (0.05 + k * 0.025) * (1 + 1.6 * lift), base = h * (0.58 + k * 0.09), ph = t * (0.00011 + k * 0.00004) + k * 1.7;
        for (let x = 0; x <= w; x += 12) {
          const y = base + Math.sin(x / w * 5.2 + ph) * amp + Math.sin(x / w * 2.1 - ph * 0.7) * amp * 0.6;
          x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        const mix = (c) => Math.min(255, Math.round(c + (255 - c) * (0.25 + k * 0.12)));
        const g = ctx.createLinearGradient(0, 0, w, 0);
        g.addColorStop(0, `rgba(${cr},${cg},${cb},0)`);
        g.addColorStop(0.5, `rgba(${mix(cr)},${mix(cg)},${mix(cb)},${(0.22 - k * 0.05) * (1 + 1.5 * lift)})`);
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

  // A field of small neon crosses, circles, triangles and squares, for Big
  // shapes and Ripples. Sizes are for a screen 900 high. The unlit symbols are
  // painted once, behind; begin(t, W, H) gives the light at a place, 0 to 1, and
  // tint(t) the button colour all lit symbols share (without it, each has its own).
  const scatter = []; let scattered = false;
  function symbols(begin, tint) {
    const TURNS = 30, S = 64, GAP = 36, FW = 1720, FH = 1020; // sprite angles and size; the field
    const BUTTON = [[92, 150, 255], [255, 92, 96], [52, 214, 176], [240, 120, 214]]; // cross, circle, triangle, square
    let seed = 13;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    // An even scatter: try places at random, keep those with room around them.
    // Always the same, so it is worked out once for every field.
    const items = scatter;
    for (let n = 0; n < 9000 && !scattered; n++) {
      const p = { x: rnd() * FW - 60, y: rnd() * FH - 60, kind: Math.floor(rnd() * 4), a: Math.floor(rnd() * TURNS), own: rnd() };
      if (!items.some((q) => Math.abs(p.x - q.x) < GAP && Math.hypot(p.x - q.x, p.y - q.y) < GAP)) items.push(p);
    }
    scattered = true;
    // Every symbol at every angle, dim or glowing.
    const sheet = (colour, lit) => {
      const cv = document.createElement("canvas"); cv.width = S * TURNS; cv.height = S * 4;
      const c = cv.getContext("2d"), r = 17;
      c.lineCap = c.lineJoin = "round";
      for (let kind = 0; kind < 4; kind++) for (let q = 0; q < TURNS; q++) {
        c.setTransform(1, 0, 0, 1, (q + 0.5) * S, (kind + 0.5) * S); c.rotate(q / TURNS * TAU / [4, 1, 3, 4][kind]); // a square looks the same each quarter turn
        c.beginPath();
        if (kind === 0) { const k = r * 0.78; c.moveTo(-k, -k); c.lineTo(k, k); c.moveTo(k, -k); c.lineTo(-k, k); }
        else if (kind === 1) c.arc(0, 0, r * 0.86, 0, TAU);
        else if (kind === 2) { c.moveTo(0, -r); c.lineTo(r * 0.98, r * 0.72); c.lineTo(-r * 0.98, r * 0.72); c.closePath(); }
        else c.rect(-r * 0.76, -r * 0.76, r * 1.52, r * 1.52);
        const own = colour(kind);
        // the glow is wider, fainter strokes: canvas blur is missing or slow in some TV web views
        if (lit) for (const [wide, a] of [[17, 0.05], [13, 0.09], [9.5, 0.15], [6.5, 0.28], [4.4, 0.6]]) { c.strokeStyle = rgba(own, a); c.lineWidth = wide; c.stroke(); }
        c.strokeStyle = rgba(lit ? own.map((v) => Math.round(v * 0.35 + 166)) : own, 1); c.lineWidth = lit ? 2.4 : 2; c.stroke();
      }
      return cv;
    };
    const glow = {};
    // Fills any screen shape, then paint(W, H, stamp) in sizes for a screen 900 high.
    const field = (ctx, w, h, paint) => {
      const u = Math.max(h / 900, w / 1600), W = w / u, H = h / u;
      // dimmer where the words are
      const seen = (x, y) => (0.06 + 0.94 * right(x / W - 0.07)) * (0.14 + 0.86 * Math.max(0, Math.min(1, (y / H - 0.08) / 0.06, (0.89 - y / H) / 0.06)));
      const stamp = (img, p, a, r) => { ctx.globalAlpha = a * seen(p.x, p.y); ctx.drawImage(img, p.a * S, p.kind * S, S, S, p.x - r, p.y - r, r * 2, r * 2); };
      ctx.save(); ctx.scale(u, u); paint(W, H, stamp); ctx.restore();
    };
    const draw = (ctx, w, h, t) => {
      const c = tint ? tint(t) : -1, lit = glow[c] = glow[c] || sheet((kind) => BUTTON[c < 0 ? kind : c], true);
      ctx.clearRect(0, 0, w, h);
      field(ctx, w, h, (W, H, stamp) => {
        const light = begin(t, W, H);
        for (const p of items) { const a = Math.min(1, light(p)); if (a > 0.08) stamp(lit, p, a, 23 * (1 + 0.2 * a)); }
      });
    };
    draw.still = (ctx, w, h) => field(ctx, w, h, (W, H, stamp) => {
      const rgb = THEME.rgb(), own = rgb.map((v) => Math.round(v * 0.7 + 40)), dim = sheet(() => own, false);
      const pool = ctx.createLinearGradient(W * 0.2, 0, W, 0);
      pool.addColorStop(0, rgba(rgb, 0)); pool.addColorStop(1, rgba(rgb, 0.07));
      ctx.fillStyle = pool; ctx.fillRect(0, 0, W, H);
      for (const p of items) stamp(dim, p, 0.3, 23);
    });
    draw.ready = (then) => then();
    draw.scale = 0.75; // small and fine, so drawn sharper than the others
    return draw;
  }
  // 0 to 1 between a and b, eased at both ends.
  const ease = (a, b, x) => { const k = Math.max(0, Math.min(1, (x - a) / (b - a))); return k * k * (3 - 2 * k); };

  // Big shapes: the small symbols light up together as one giant cross, then a circle, a triangle and a square.
  function shapes() {
    const EACH = 5000; // ms a shape
    const line = (x, y, [a, b], [c, d]) => { const u = c - a, v = d - b, k = Math.max(0, Math.min(1, ((x - a) * u + (y - b) * v) / (u * u + v * v))); return Math.hypot(x - a - u * k, y - b - v * k); };
    const loop = (x, y, pts) => Math.min(...pts.map((p, i) => line(x, y, p, pts[(i + 1) % pts.length])));
    // How far a place is from each shape's outline, on a shape about 1 in radius.
    const away = [
      (x, y) => Math.min(line(x, y, [-0.8, -0.8], [0.8, 0.8]), line(x, y, [0.8, -0.8], [-0.8, 0.8])),
      (x, y) => Math.abs(Math.hypot(x, y) - 0.95),
      (x, y) => loop(x, y, [[0, -1], [1.05, 0.8], [-1.05, 0.8]]),
      (x, y) => loop(x, y, [[-0.85, -0.85], [0.85, -0.85], [0.85, 0.85], [-0.85, 0.85]]),
    ];
    return symbols((t, W, H) => {
      const kind = Math.floor(t / EACH) % 4, now = (t / EACH) % 1, R = 290;
      return (p) => {
        const x = (p.x - W * 0.67) / R, y = (p.y - H * 0.47) / R, d = away[kind](x, y);
        if (d > 0.9) return 0;
        const here = ease(0, 0.12, now - 0.1 * p.own - 0.05 * Math.hypot(x, y)) * (1 - ease(0, 0.12, now - 0.76 - 0.1 * p.own));
        const run = 0.78 + 0.22 * Math.sin(t * 0.0022 - Math.atan2(y, x) * 2); // a glint going round
        return here * (1.1 * run * Math.exp(-((d * 9.7) ** 2)) + 0.16 * Math.exp(-d * 4));
      };
    }, (t) => Math.floor(t / EACH) % 4);
  }

  let taps = []; // where you pressed, as fractions of the screen
  addEventListener("confirm", (e) => {
    if (!running || key !== "ripples" || !e.target.getBoundingClientRect) return;
    const r = e.target.getBoundingClientRect();
    taps.push({ x: (r.left + r.width / 2) / innerWidth, y: (r.top + r.height / 2) / innerHeight, at: performance.now() });
  }, true);
  // Ripples: rings of light spread out from one spot after another, like drops on water.
  function ripples() {
    const LAST = 6.4, any = (n) => { const v = Math.sin(n * 127.1 + 3.7) * 43758.5453; return v - Math.floor(v); }; // seconds a ring lasts; the same "random" spot each time for n
    return symbols((t, W, H) => {
      const drops = [0, 1, 2].map((k) => {
        const u = t / 1000 / LAST + k / 3, n = Math.floor(u) * 3 + k, age = (u % 1) * LAST;
        return { x: W * (0.46 + 0.5 * any(n)), y: H * (0.14 + 0.64 * any(n + 77)), R: age * 125, wide: 20 + age, fade: 1 - ease(2.5, 6.2, age) };
      });
      // and one from where you press (v2.38)
      const now = performance.now();
      taps = taps.filter((p) => now - p.at < 2600);
      for (const p of taps) { const age = (now - p.at) / 1000; drops.push({ x: p.x * W, y: p.y * H, R: age * 320, wide: 22 + age * 12, fade: 1.3 * (1 - ease(0.6, 2.6, age)) }); }
      return (p) => {
        let light = 0;
        for (const { x, y, R, wide, fade } of drops) {
          const d = Math.hypot(p.x - x, p.y - y) - R;
          light += fade * Math.exp(-((d / wide) ** 2)); // the ring, and a fainter one behind it
          if (R > 85) light += fade * 0.4 * Math.exp(-(((d + 85) / wide) ** 2));
        }
        return light;
      };
    });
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

  // The rendered backgrounds (v2.34): Chip, Joystick and Coil are 3D scenes,
  // one picture per colour (<scene>-<colour>.webp, made by scripts/backgrounds).
  // The picture is painted once behind; the moving canvas adds only the light.
  // <scene>.js says where the lights are, as fractions of the picture.
  const MAGENTA = [240, 70, 165], ORANGE = [255, 130, 60], AMBER = [255, 195, 125]; // a few warm sparks among your colour
  const tones = () => [THEME.rgb(), THEME.light(), THEME.deep(), MAGENTA, ORANGE, AMBER];
  const pics = {}; // kept, so going back to a colour paints at once
  const spots = {}; // one soft round light per colour, stamped for every bead
  const spot = (c) => {
    const name = c.join();
    if (spots[name]) return spots[name];
    const cv = spots[name] = document.createElement("canvas"); cv.width = cv.height = 48;
    const k = cv.getContext("2d"), g = k.createRadialGradient(24, 24, 0, 24, 24, 24), hot = c.map((v) => Math.round(v + (255 - v) * 0.8));
    g.addColorStop(0, rgba(hot, 1)); g.addColorStop(0.15, rgba(hot, 0.95)); g.addColorStop(0.3, rgba(c, 0.5)); g.addColorStop(0.6, rgba(c, 0.13)); g.addColorStop(1, rgba(c, 0));
    k.fillStyle = g; k.fillRect(0, 0, 48, 48);
    return cv;
  };
  const inside = (shape, x, y) => {
    let hit = false;
    shape.forEach((a, i) => { const b = shape[(i || shape.length) - 1]; if ((a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) hit = !hit; });
    return hit;
  };
  // Dimmer where the words are: on the left, along the top and the bottom.
  const quiet = (x, y) => (0.04 + 0.96 * right((x - 0.3) * 1.67 + 0.05)) * (y > 0.88 ? 0.08 : y > 0.82 || y < 0.12 ? 0.3 : 1);
  // A scene from its picture and lights(ctx, t, stamp, W, H), which draws on the
  // picture's own area; stamp(colour, [x, y, size], radius, strength) is one light.
  // The picture itself waits at half its light, and show([x, y, size],
  // radius, strength) brings a round part of it up to full: a light that
  // passes lights the tracks, not only itself (24 Dec: it looked still).
  const DIM = 0.5, WHITE = [255, 255, 255];
  function rendered(name, lights) {
    // The picture fills the screen and is cropped evenly, like CSS's "cover".
    const fit = (w, h) => { const H = Math.max(h, w * 9 / 16), W = H * 16 / 9; return [(w - W) / 2, (h - H) / 2, W, H]; };
    const lit = document.createElement("canvas"), on = lit.getContext("2d");
    const draw = (ctx, w, h, t) => {
      const [ox, oy, W, H] = fit(w, h), put = (to) => (c, [x, y, k], r, a) => { r *= k * H; to.globalAlpha = Math.min(1, a); to.drawImage(spot(c), x * W - r, y * H - r, r * 2, r * 2); };
      if (lit.width !== w || lit.height !== h) { lit.width = w; lit.height = h; }
      on.globalCompositeOperation = "source-over"; on.globalAlpha = 1; on.clearRect(0, 0, w, h);
      ctx.clearRect(0, 0, w, h);
      ctx.save(); ctx.translate(ox, oy); ctx.globalCompositeOperation = "lighter";
      on.save(); on.translate(ox, oy);
      const show = put(on);
      lights(ctx, t, put(ctx), W, H, (p, r, a) => show(WHITE, p, r, a));
      on.restore(); ctx.restore();
      const p = pic(); if (!p.complete || !p.naturalWidth) return;
      on.globalCompositeOperation = "source-in"; on.globalAlpha = 1; on.drawImage(p, ox, oy, W, H);
      ctx.save(); ctx.globalCompositeOperation = "destination-over"; ctx.drawImage(lit, 0, 0); ctx.restore();
    };
    const pic = () => { const k = `${name}-${THEME.key()}`; if (!pics[k]) { pics[k] = new Image(); pics[k].src = `${k}.webp`; } return pics[k]; };
    draw.still = (ctx, w, h) => { ctx.globalAlpha = DIM; ctx.drawImage(pic(), ...fit(w, h)); ctx.globalAlpha = 1; };
    // Runs `then` once this colour's picture is here; without it, the lights run on plain black.
    draw.ready = (then) => { const p = pic(); if (p.complete && p.naturalWidth) then(); else p.addEventListener("load", then, { once: true }); };
    return draw;
  }
  // A soft glow that swells and fades.
  const breathe = (ctx, c, x, y, r, a) => {
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, rgba(c, a)); g.addColorStop(1, rgba(c, 0));
    ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(x - r, y - r, r * 2, r * 2);
  };

  // A processor on its board: beads of light run out along the tracks and its core shimmers.
  function chip() {
    let seed = 9;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    // The way along each track in steps of 1/150 of the height, worked out once.
    const STEP = 1 / 150;
    const tracks = CHIP.tracks.filter(() => rnd() < 0.6).map(([tone, pts]) => {
      const way = [];
      let left = 0;
      for (let k = 1; k < pts.length; k++) {
        const [a, b] = [pts[k - 1], pts[k]], len = Math.hypot((b[0] - a[0]) * 16 / 9, b[1] - a[1]);
        for (; left < len; left += STEP) {
          const p = a.map((v, n) => v + (b[n] - v) * left / len);
          way.push(inside(CHIP.lid, p[0], p[1]) || inside(CHIP.lid, p[0], p[1] - 0.03) ? null : p); // the lid and its front edge hide the tracks
        }
        left -= len;
      }
      return { tone, way, every: 3500 + rnd() * 5000, wait: rnd() * 9000 };
    });
    const core = Array.from({ length: 11 }, (_, j) => [255, Math.round(180 - 11 * j), 110 + 6 * j]); // amber in front to magenta at the back
    return rendered("chip", (ctx, t, stamp, W, H, show) => {
      const all = tones();
      for (const { tone, way, every, wait } of tracks) {
        const head = Math.floor(((t + wait) % every) / 1000 * 0.18 / STEP);
        for (let i = 0; i < 8; i++) {
          const n = head - i * 2, p = way[n];
          if (p && i % 2 === 0) show(p, 0.075 - i * 0.004, 1 - i / 9);
          if (p) stamp(all[tone], p, i ? 0.0157 : 0.0278, quiet(p[0], p[1]) * (1 - i / 9) * Math.min(1, (way.length - n) / 12 + 0.15));
        }
      }
      CHIP.core.forEach((p, n) => {
        const i = Math.floor(n / 11), j = n % 11, on = 0.5 + 0.5 * Math.sin(t * 0.0021 + i * 0.8 - j * 0.9 + Math.sin(i * 7.3 + j * 3.1));
        stamp(core[j], p, 0.0148, 0.85 * on * on);
      });
      const [x, y] = CHIP.core[43], beat = 0.5 + 0.5 * Math.sin(t * 0.0012);
      show([x, y, 1], 0.62, 0.35 + 0.65 * beat);
      breathe(ctx, all[0], x * W, y * H, H * 0.36, 0.05 + 0.17 * beat);
    });
  }

  // The controller's stick, close up: three lights chase round its ring, and
  // ripples spread over the dots around it.
  function joystick() {
    const under = (p) => inside(JOYSTICK.lid, p[0], p[1]); // hidden by the stick's top
    const ring = JOYSTICK.ring.slice(1).map((p) => (under(p) ? null : p)), dots = JOYSTICK.dots.filter((p) => p[3] < 4.4 && !under(p));
    return rendered("joystick", (ctx, t, stamp, W, H, show) => {
      const all = tones();
      for (const [x, y, k, far, tone] of dots) {
        const wave = Math.max(0, Math.sin(far * 2.6 - t * 0.0021)) ** 4 * (1 - far / 4.4);
        if (wave > 0.03) { stamp(all[tone], [x, y, k], 0.019, wave * quiet(x, y)); if (wave > 0.12) show([x, y, k], 0.05, wave * 1.6); }
      }
      const head = t * 0.022;
      for (const third of [0, 40, 80]) for (let i = 0; i < 26; i++) {
        const p = ring[Math.floor(head + third - i * 0.8 + 1200000) % 120];
        if (p) { stamp(all[1], p, 0.032, 0.7 * (1 - i / 26)); if (i % 3 === 0) show(p, 0.1, 1.3 - i / 24); }
      }
      const [x, y] = JOYSTICK.ring[90], beat = 0.5 + 0.5 * Math.sin(t * 0.0012);
      show(JOYSTICK.lid.reduce((a, p) => [a[0] + p[0] / JOYSTICK.lid.length, a[1] + p[1] / JOYSTICK.lid.length, 1], [0, 0, 1]), 0.6, 0.25 + 0.6 * beat);
      breathe(ctx, all[0], x * W, y * H, H * 0.4, 0.04 + 0.1 * beat);
    });
  }

  // A power supply's coil: current chases round the copper, the core pulses
  // and now and then a small spark jumps across.
  function coil() {
    const mid = COIL.mid, turns = COIL.turns;
    return rendered("coil", (ctx, t, stamp, W, H, show) => {
      const all = tones();
      for (const [x, y, k, at] of turns) {
        const d = (((at * 3 - t * 0.00033) % 1) + 1) % 1, on = Math.max(0, 1 - d * 2.4) ** 2;
        if (on > 0.02) { stamp(all[1], [x, y, k], 0.048, on * 0.9); stamp(AMBER, [x, y, k], 0.021, on); show([x, y, k], 0.13, on); }
      }
      const beat = 0.5 + 0.5 * Math.sin(t * 0.002);
      stamp(all[1], mid, 0.19, 0.12 + 0.4 * beat); show(mid, 0.4, 0.3 + 0.7 * beat);
      const turn = Math.floor(t / 2600), age = (t % 2600) / 900; // one soft spark every 2.6 s, gone in 0.9
      if (age >= 1) return;
      let seed = turn * 977 + Math.floor(t / 90) * 31 + 1; // its shape shivers, its end stays put
      const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5, to = turns[(turn * 17) % turns.length];
      ctx.globalAlpha = Math.sin(age * Math.PI) * 0.85; ctx.beginPath(); ctx.moveTo(mid[0] * W, mid[1] * H);
      for (let i = 1; i <= 9; i++) { const f = i / 9, off = i < 9 ? H * 0.032 : 0; ctx.lineTo((mid[0] + (to[0] - mid[0]) * f) * W + rnd() * off, (mid[1] + (to[1] - mid[1]) * f) * H + rnd() * off); }
      ctx.strokeStyle = rgba(all[1], 0.35); ctx.lineWidth = H / 105; ctx.stroke();
      ctx.strokeStyle = "#e8f2ff"; ctx.lineWidth = H / 400; ctx.stroke();
    });
  }

  // Night city: far lights out of focus, drifting past each other and changing.
  function city() {
    const any = (n) => { const v = Math.sin(n * 91.7 + 5.1) * 43758.5453; return v - Math.floor(v); };
    const LIGHTS = Array.from({ length: 64 }, (_, i) => { const near = any(i + 200); return { x: any(i), y: 0.4 + 0.5 * any(i + 50) * (0.4 + 0.6 * near), r: 0.012 + 0.05 * near * near, v: (0.0000016 + 0.000005 * near) * (i % 2 ? 1 : -1), tone: i % 4, beat: 0.0003 + 0.0006 * any(i + 300) }; });
    const discs = {}; // a flat, soft-edged disc with a brighter rim, like a lens makes
    const disc = (c) => {
      const name = c.join(); if (discs[name]) return discs[name];
      const cv = discs[name] = document.createElement("canvas"); cv.width = cv.height = 96;
      const k = cv.getContext("2d"), g = k.createRadialGradient(48, 48, 0, 48, 48, 46);
      g.addColorStop(0, rgba(c, 0.5)); g.addColorStop(0.8, rgba(c, 0.62)); g.addColorStop(0.9, rgba(c, 0.85)); g.addColorStop(1, rgba(c, 0));
      k.fillStyle = g; k.fillRect(0, 0, 96, 96);
      return cv;
    };
    return (ctx, w, h, t) => {
      ctx.clearRect(0, 0, w, h);
      const tone = [THEME.rgb(), AMBER, THEME.light(), THEME.deep()];
      const sky = ctx.createLinearGradient(0, h * 0.3, 0, h);
      sky.addColorStop(0, rgba(tone[0], 0)); sky.addColorStop(1, rgba(tone[0], 0.16));
      ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h);
      ctx.globalCompositeOperation = "lighter";
      for (const p of LIGHTS) {
        const x = (((p.x + t * p.v) % 1.2) + 1.2) % 1.2 - 0.1, r = p.r * h;
        ctx.globalAlpha = (0.12 + 0.34 * (0.5 + 0.5 * Math.sin(t * p.beat + p.x * 40))) * quiet(x, p.y);
        ctx.drawImage(disc(tone[p.tone]), x * w - r, p.y * h - r, r * 2, r * 2);
      }
      ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
    };
  }

  const SCENES = { animated: waves, glow, tide, shapes, ripples, signal, chip, joystick, coil, city };
  const STILL_T = 4000; // the moment a still frame shows

  function resize() {
    const k = scene && scene.scale ? Math.min(scene.scale, 1600 / innerWidth) : SCALE;
    w = canvas.width = Math.round(innerWidth * k);
    h = canvas.height = Math.round(innerHeight * k);
  }
  // Paints the canvas behind again when its size, colour or scene changed.
  // Painting takes a moment, so while someone steps through colours it waits.
  let painted = "", soon = 0;
  function paintStill() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2560 / innerWidth), W = Math.round(innerWidth * dpr), H = Math.round(innerHeight * dpr);
    const want = scene.still ? `${key} ${W} ${H} ${THEME.key()}` : "";
    if (want === painted) return clearTimeout(soon);
    clearTimeout(soon);
    const paint = () => {
      if (document.body.classList.contains("streaming")) return; // start() asks again afterwards
      painted = want;
      const show = () => { // the old picture stays until the new one is here
        if (painted !== want) return;
        if (want) leave();
        behind.width = want ? W : 1; behind.height = want ? H : 1;
        if (want) scene.still(behind.getContext("2d"), W, H);
      };
      if (want) scene.ready(show); else show();
    };
    if (want && painted.startsWith(`${key} `)) soon = setTimeout(paint, 250); else paint(); // a new scene never waits: its lights are already moving
  }
  // Another background melts in over the old one, and another colour washes
  // over it from the left (v2.38): a copy of the old picture goes away on top.
  let look = ["", ""], old = null;
  function leave() {
    const was = look; look = [key, THEME.key()];
    if (!was[0] || was.join() === look.join() || isStill() || !behind.animate) return;
    if (old) old.remove();
    const cv = old = document.createElement("canvas"); cv.className = "ambient-old"; cv.setAttribute("aria-hidden", "true");
    cv.width = w; cv.height = h; cv.style.transform = canvas.style.transform;
    const c = cv.getContext("2d"); if (behind.width > 1) c.drawImage(behind, 0, 0, w, h); c.drawImage(canvas, 0, 0, w, h);
    canvas.after(cv);
    const washes = was[0] === look[0];
    const a = cv.animate(washes ? [{ clipPath: "inset(0 0 0 0)" }, { clipPath: "inset(0 0 0 100%)" }] : [{ opacity: 0.9 }, { opacity: 0 }], { duration: washes ? 480 : 420, easing: "ease-in-out", fill: "forwards" });
    a.finished.catch(() => {}).then(() => { cv.remove(); if (old === cv) old = null; });
  }
  // Settings > PSRelay > Reduce motion: one still frame, no loop. The switch alone
  // decides (app.js takes the system's choice once, on the very first start).
  const isStill = () => document.body.classList.contains("reduce-motion");
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (now - last < (speed < 0.5 ? 66 : 33)) return; // 30 fps is plenty for ambience, 15 when it moves slowly
    let dt = Math.min(100, now - last); last = now;
    const k = (now - woke) / SURGE; lift = k >= 0 && k < 1 ? Math.sin(Math.PI * Math.sqrt(k)) : 0;
    speed += (pace - speed) * Math.min(1, dt / 350);
    dt *= speed * (1 + 5 * lift); t += dt;
    draw(dt);
  }
  // Connect wakes it (v2.37): it runs faster and Waves rise for a moment, then it calms down.
  // Slower behind a pop-up and while home rests, which also draws half as often (v2.38).
  let pace = 1, speed = 1;
  const SURGE = 3200;
  let woke = -SURGE, lift = 0;
  const surge = () => { woke = performance.now(); };
  // Chip, Joystick and Coil drift like a slow camera, moved along with each frame
  // drawn: a style sheet animation redraws the whole screen twice as often. Not on TVs.
  function draw(dt) {
    scene(main, w, h, t, dt);
    const on = document.body.classList, a = on.contains("bg-3d") && !on.contains("androidtv") ? Math.sin(t * 0.00013) : null;
    canvas.style.transform = behind.style.transform = a === null ? "" : `scale(1.05) translate(${(a * 1.6).toFixed(3)}%, ${(-a * 1.1).toFixed(3)}%)`;
  }
  function start() {
    if (running || document.hidden || document.body.classList.contains("streaming") || document.body.classList.contains("bg-still")) return;
    const next = THEME.background(), fresh = key !== next, make = fresh && SCENES[next]();
    if (fresh ? !make.still : !scene.still) { key = next; leave(); } // one with a still part does it when that is painted
    if (fresh) { key = next; scene = make; resize(); }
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
    sc.ready(() => {
      const full = document.createElement("canvas"); full.width = 960; full.height = 540; // sc clears what it draws on
      sc(full.getContext("2d"), 960, 540, STILL_T, 0);
      sc.still(ctx, 960, 540); ctx.drawImage(full, 0, 0);
    });
  }

  // The background you are on in the picker moves in its tile for four seconds.
  let tile = 0;
  function play(cv, k) {
    cancelAnimationFrame(tile);
    if (!SCENES[k] || isStill()) return;
    const sc = SCENES[k](), ctx = cv.getContext("2d"), W = 960, H = 540;
    const own = document.createElement("canvas"), under = document.createElement("canvas"); own.width = under.width = W; own.height = under.height = H;
    let from = 0, was = 0, at = STILL_T;
    const step = (now) => {
      if (!cv.isConnected || !cv.offsetParent || now - from > 4000 || document.body.classList.contains("streaming")) return;
      tile = requestAnimationFrame(step);
      if (now - was < 33) return;
      const dt = Math.min(64, now - was); was = now; at += dt;
      sc(own.getContext("2d"), W, H, at, dt);
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, cv.width, cv.height);
      ctx.scale(0.62, 0.62); ctx.translate((cv.width / 0.62 - W) * 0.85, (cv.height / 0.62 - H) * 0.6);
      if (sc.still) ctx.drawImage(under, 0, 0);
      ctx.drawImage(own, 0, 0);
    };
    const go = () => { if (sc.still) sc.still(under.getContext("2d"), W, H); from = was = performance.now(); tile = requestAnimationFrame(step); };
    if (sc.ready) sc.ready(go); else go();
  }

  addEventListener("resize", () => { resize(); if (isStill()) start(); else if (running) paintStill(); });
  addEventListener("focus", start); // back in front: never left standing still
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : start()));
  resize();
  window.AMBIENT = { start, stop, preview, play, surge, pace: (v = 1) => { pace = v; } };
  // Start after first paint so it never delays the launch screen.
  requestAnimationFrame(() => setTimeout(start, 120));
})();
