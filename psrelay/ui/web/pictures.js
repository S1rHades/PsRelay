// The picture beside a setting (v2.38): what the setting does, drawn in the
// chosen colour. It plays once for three seconds when you land on the row or
// change it (WCAG 2.2.2: nothing keeps moving), then rests on its last frame.
// With Reduce motion only that frame shows. The words beside it say the same,
// so a screen reader skips it. PICTURES.show(canvas, key, value, was): `was` is
// the value before a change, so the picture moves from the one to the other.
(function () {
  const W = "#dfe6f2", DIM = "#39435a", MUTE = "#8b95aa", WARN = "#f0954b", GOOD = "#4fc98a", FILL = "#12151e", TAU = Math.PI * 2;
  let c, t = 0, B = "", L = "", FOCUS = ""; // the canvas being drawn, how far it is (0 to 1), and the chosen colour
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v)), mix = (a, b, k) => a + (b - a) * k;
  const lin = (a, b) => clamp((t - a) / (b - a)), out = (a, b) => 1 - (1 - lin(a, b)) ** 3, ease = (a, b) => { const k = lin(a, b); return k * k * (3 - 2 * k); };
  const hash = (i) => { const v = Math.sin(i * 127.1 + 3.7) * 43758.5; return v - Math.floor(v); };
  const fade = (a, f) => { if (a <= 0) return; const o = c.globalAlpha; c.globalAlpha = o * clamp(a); f(); c.globalAlpha = o; };
  const at = (x, y, s, f, r = 0) => { c.save(); c.translate(x, y); c.rotate(r); c.scale(s, s); f(); c.restore(); };
  const clip = (x, y, w, h, f, r = 0) => { c.save(); c.beginPath(); c.roundRect(x, y, w, h, r); c.clip(); f(); c.restore(); };
  const glow = (g, colour) => { c.shadowBlur = g * (c.canvas.width / 320); c.shadowColor = colour; };
  const line = (d, colour = W, w = 1.8, g = 0, dash) => { c.save(); c.strokeStyle = colour; c.lineWidth = w; c.lineCap = c.lineJoin = "round"; if (g) glow(g, colour); if (dash) c.setLineDash(dash); c.stroke(new Path2D(d)); c.restore(); };
  const dot = (x, y, r, colour = B, g = 8) => { c.save(); glow(g, colour); c.fillStyle = colour; c.beginPath(); c.arc(x, y, Math.max(0, r), 0, TAU); c.fill(); c.restore(); };
  const ring = (x, y, r, colour = B, w = 2.5, k = 1, g = 6, from = -Math.PI / 2) => { if (r <= 0 || k <= 0) return; c.save(); glow(g, colour); c.strokeStyle = colour; c.lineWidth = w; c.lineCap = "round"; c.beginPath(); c.arc(x, y, r, from, from + TAU * k); c.stroke(); c.restore(); };
  const box = (x, y, w, h, r = 8, fill = FILL, edge, lw = 1.5, g = 0) => {
    if (w <= 0 || h <= 0) return;
    c.save(); c.beginPath(); c.roundRect(x, y, w, h, Math.min(r, w / 2, h / 2));
    if (fill) { if (g && !edge) glow(g, fill); c.fillStyle = fill; c.fill(); }
    if (edge) { if (g) glow(g, edge); c.strokeStyle = edge; c.lineWidth = lw; c.stroke(); }
    c.restore();
  };
  const say = (s, x, y, size = 14, colour = W, align = "center", weight = 600) => { c.fillStyle = colour; c.font = `${weight} ${size}px Inter, system-ui, sans-serif`; c.textAlign = align; c.textBaseline = "middle"; c.fillText(LANG.tr(s), x, y, align === "center" ? 300 : 296 - x); };

  const load = (src) => { const i = new Image(); i.src = src; return i; };
  const lit = load("console.svg"), unlit = load("console-off.svg"), scene = load(FIG.scene);
  const ready = (i) => i.complete && i.naturalWidth;
  const ps5 = (x, y, h, k = 1) => { const w = h * 0.7477; if (ready(unlit)) c.drawImage(unlit, x - w / 2, y - h / 2, w, h); fade(k, () => { if (ready(lit)) c.drawImage(lit, x - w / 2, y - h / 2, w, h); }); };
  // This PC, or the TV.
  const here = (x, y, s = 1) => at(x, y, s, () => {
    if (document.body.classList.contains("androidtv")) { line("M-32 -24H32Q36 -24 36 -20V14Q36 18 32 18H-32Q-36 18 -36 14V-20Q-36 -24 -32 -24ZM-16 18L-20 24M16 18L20 24"); line("M-31 -19H31V13H-31Z", B, 1.4, 5); }
    else { line("M-28 14V-18Q-28 -22 -24 -22H24Q28 -22 28 -18V14M-36 14H36L38 19H-38Z"); line("M-23 -17H23V9H-23Z", B, 1.4, 5); }
  });
  const ends = () => { ps5(38, 84, 100); here(272, 88, 0.95); };
  // The drawn evening, in a frame; `n` pixels across makes it that coarse.
  const small = document.createElement("canvas");
  const view = (x, y, w, h, n, r = 8) => clip(x, y, w, h, () => {
    if (!ready(scene)) return;
    const s = Math.max(w, h); let pic = scene;
    if (n) { small.width = small.height = n; small.getContext("2d").drawImage(scene, 0, 0, n, n); pic = small; c.imageSmoothingEnabled = false; }
    c.drawImage(pic, x + (w - s) / 2, y + (h - s) / 2, s, s);
  }, r);
  // Light from the PS5 to this screen: n dots within `half` of the middle.
  const flow = (n, half, colour = B, speed = 2) => { for (let i = 0; i < n; i++) dot(78 + ((hash(i) + t * speed) % 1) * 152, 88 + (hash(i + 99) - 0.5) * 2 * half, 2.2, i % 4 ? colour : L, 4); };
  // A value that moves from the old one to the new one in the first third of a second.
  const move = (was, v) => mix(was ?? v, v, out(0, 0.12));
  const onOff = (v, a, b) => say(v ? b : a, 160, 160, 14);

  const PICTURES = {
    // How sharp each quality looks.
    preset(v, was) {
      const n = { balanced: 34, high: 74, best: 0, custom: 74 }, from = was && was !== v ? was : null;
      if (from) view(70, 10, 180, 118, n[from]);
      fade(from ? ease(0.05, 0.3) : 1, () => view(70, 10, 180, 118, n[v]));
      ["balanced", "high", "best"].forEach((k, i) => box(124 + i * 26, 146, 20, 6, 3, k === v ? L : DIM, null, 0, k === v ? 8 : 0));
    },
    resolution(v, was) {
      const grid = (n, k) => fade(k, () => { const s = 160 / n; for (let y = 0; y < n * 0.62; y++) for (let x = 0; x < n; x++) { c.globalAlpha = clamp(k) * (0.35 + 0.65 * Math.abs(Math.sin(x / n * 7 + Math.cos(y / n * 9) * 2))); c.fillStyle = B; c.beginPath(); c.arc(80 + s * (x + 0.5), 20 + s * (y + 0.5), s * 0.36, 0, TAU); c.fill(); } });
      const n = (x) => (x >= 1080 ? 28 : 14), k = was == null || was === v ? 1 : ease(0.05, 0.3);
      if (k < 1) grid(n(was), 1 - k);
      grid(n(v), k); say(`${v}p`, 160, 154, 15);
    },
    // The same picture in fewer blocks.
    codec(v, was) {
      const k = v === "h264" ? (was && was !== v ? 1 - ease(0.05, 0.35) : 0) : ease(0.1, 0.4);
      for (let i = 0; i < 40; i++) {
        const j = i >> 1, keep = i % 2 === 0;
        fade(keep ? 1 : 1 - k, () => box(mix(51 + (i % 10) * 22, 106 + (j % 5) * 22, k), mix(28 + Math.floor(i / 10) * 23, 28 + Math.floor(j / 5) * 23, k), 19, 19, 4, FOCUS, B, 1, k > 0.9 ? 4 : 0));
      }
      say(v === "h264" ? "H.264" : "HEVC: less data, same picture", 160, 152);
    },
    bitrate_mbps(v, was) {
      const now = move(was, v), k = clamp((now - 15) / 85);
      ends(); flow(Math.round(mix(12, 80, k)), mix(5, 28, k));
      say(`${Math.round(now)} Mbps`, 160, 156, 17);
    },
    upscale(v) {
      const k = ease(0.1, 0.45), w = mix(96, 236, k), h = w * 0.56, sharp = { off: 0, sharp: 0.5, enhanced: 0.75, fsr: 1 }[v] ?? 0.5;
      view(160 - w / 2, 82 - h / 2, w, h, 44); fade(sharp * ease(0.3, 0.6), () => view(160 - w / 2, 82 - h / 2, w, h));
      box(160 - w / 2, 82 - h / 2, w, h, 8, null, k === 1 ? L : B, 2, 8);
      say(k < 0.6 ? "What the PS5 sends" : "On your screen", 160, 166, 13, MUTE);
    },
    upscale_to(v, was) {
      const size = (x) => (x === "1440" ? 196 : 262), w = mix(was && was !== v ? size(was) : 120, size(v), ease(0.05, 0.4)), h = w * 0.52;
      view(100, 48, 120, 62); box(160 - w / 2, 79 - h / 2, w, h, 8, null, L, 2.5, 10);
      say(v === "1440" ? "1080p to 2K" : "1080p to your screen's size", 160, 166, 13);
    },
    fsr_denoise(v) {
      view(70, 14, 180, 120);
      const k = v ? 1 - ease(0.12, 0.5) : 1;
      if (k) clip(70, 14, 180, 120, () => { for (let i = 0; i < 900; i++) { const f = Math.floor(t * 40); c.fillStyle = hash(i * 3 + f) > 0.5 ? `rgba(255,255,255,${0.4 * k})` : `rgba(0,0,0,${0.4 * k})`; c.fillRect(70 + hash(i + f) * 180, 14 + hash(i * 7 + f) * 120, 2, 2); } }, 8);
      onOff(v, "Grain stays", "Grain clears");
    },
    // Through the graphics chip, or the slower way round it.
    hw_decoder(v) {
      const hw = v !== "none", colour = hw ? L : WARN, bend = hw ? -38 : 40;
      line(hw ? "M20 88C70 88 80 50 128 50M192 50C240 50 250 88 300 88" : "M20 88C70 88 80 128 128 128M192 128C240 128 250 88 300 88", DIM, 2);
      box(120, 28, 80, 44, 8, hw ? FOCUS : FILL, hw ? L : DIM, 1.8, hw ? 8 : 0); say("Graphics", 160, 50.5, 13, hw ? W : MUTE);
      box(120, 106, 80, 44, 8, hw ? FILL : "#3a2413", hw ? DIM : WARN, 1.8, hw ? 0 : 6); say("Processor", 160, 128.5, 13, hw ? MUTE : W);
      for (let i = 0, n = hw ? 6 : 3; i < n; i++) { const u = (t * (hw ? 5 : 2.4) + i / n) % 1, x = 20 + u * 280, y = 88 + bend * Math.sin(clamp(u < 0.38 ? u / 0.38 : u > 0.62 ? (1 - u) / 0.38 : 1) * Math.PI / 2); if (x < 114 || x > 206) box(x - 6, y - 5, 12, 10, 3, colour, null, 0, 6); }
    },
    // The light narrows on a weak line, then widens again. Off: it breaks up.
    bitrate_auto(v) {
      ends();
      const weak = ease(0.25, 0.35) * (1 - ease(0.62, 0.78)), n = 46;
      for (const s of [-1, 1]) line(`M76 ${88 + s * 32}H108L150 ${88 + s * mix(32, 14, weak)}H168L210 ${88 + s * 32}H232`, weak > 0.5 ? WARN : DIM, 2);
      if (v) flow(weak > 0.5 ? n / 3 : n, mix(26, 9, weak), weak > 0.5 ? WARN : B);
      else for (let i = 0; i < n; i++) { const u = (hash(i) + t * 2) % 1, y = (hash(i + 99) - 0.5) * 52, stuck = weak > 0.5 && Math.abs(y) > 13 && u > 0.42; if (!stuck) dot(78 + u * 152, 88 + y, 2.2, B, 4); }
      say(v ? (weak > 0.5 ? "Lower for a while" : "All of it") : weak > 0.5 ? "Some gets lost" : "Always the same", 160, 156, 14);
    },
    // A radar that keeps sweeping makes the line jump; paused, it runs flat.
    wifi_mode(v) {
      const k = v ? 1 - ease(0.2, 0.32) : 1, turn = Math.min(t, v ? 0.32 : 1) * Math.PI * 7;
      ring(66, 84, 38, DIM, 1.6, 1, 0); ring(66, 84, 20, DIM, 1.2, 1, 0);
      fade(k, () => { for (let i = 0; i < 16; i++) fade(1 - i / 16, () => line(`M66 84L${66 + Math.cos(turn - i * 0.05) * 37} ${84 + Math.sin(turn - i * 0.05) * 37}`, B, 3)); });
      let d = ""; for (let x = 0; x <= 168; x += 2) { const s = (x / 168 + t * 2) % 1; d += `${x ? "L" : "M"}${132 + x} ${90 - Math.exp(-((((s * 3) % 1) - 0.5) ** 2) * 160) * 34 * k}`; }
      line(d, B, 2.4, 6); onOff(v, "Windows keeps scanning", "Scans paused");
    },
    max_recoveries(v, was) {
      for (let i = 0; i < 5; i++) { const on = i < v, fresh = was != null && i >= was && on, k = fresh ? out(0, 0.12) : on ? out(i * 0.05, 0.12 + i * 0.05) : 0; box(50 + i * 46, 70, 36, 10, 5, "#232938"); fade(k, () => box(50 + i * 46, 70, 36, 10, 5, L, null, 0, 9)); }
      say(v ? `${v} ${v === 1 ? "try" : "tries"} before PSRelay stops` : "PSRelay won't try again", 160, 122, 14);
    },
    // Broken blocks in the picture heal, or stay.
    recovery(v) {
      const n = v === "strong" ? 0.12 : 0.24;
      view(70, 14, 180, 124);
      clip(70, 14, 180, 124, () => { for (let i = 0; i < 30; i++) { const x = 70 + Math.floor(hash(i) * 12) * 15, y = 14 + Math.floor(hash(i + 50) * 8) * 15.5, from = 0.16 + hash(i + 9) * n, k = v === "off" ? 0 : lin(from, from + n / 2); if (k < 1) fade(1 - k, () => { box(x, y, 15 * (1 + (i % 3 === 0)), 15.5, 1, ["#1c2a4a", "#6d7fa6", "#0d1322", "#38507f"][i % 4]); if (k) box(x, y, 15, 15.5, 1, null, L, 1.5, 6); }); } }, 8);
      say(v === "off" ? "Glitches show" : t < 0.5 ? "Hiding a glitch" : "Clean picture", 160, 160, 14);
    },
    // Sooner, with a small tear across the picture.
    present(v) {
      const low = v === "immediate", u = (t * 3) % 1;
      view(180, 20, 112, 84);
      if (low && t < 0.95) { const y = 20 + ((t * 5) % 1) * 68; clip(180, y, 112, 14, () => view(190, 20, 112, 84)); }
      box(180, 20, 112, 84, 8, null, W, 1.6); ps5(44, 62, 84); line("M80 62H170", DIM, 2, 0, [2, 6]);
      dot(80 + 90 * clamp(u / (low ? 0.55 : 1)), 62, 5, L, 10);
      say(low ? "About 20 ms sooner, can tear" : "No tearing", 160, 146, 14);
    },
    // The new picture goes straight to the screen, or waits behind the one before.
    newest(v) {
      const u = (t * 2) % 1, move = (a, b) => { const k = clamp((u - a) / (b - a)); return k * k * (3 - 2 * k); };
      if (!v) box(112, 40, 60, 42, 6, "#0f1728", MUTE, 1.4);
      const x = v ? mix(20, 236, move(0, 0.7)) : mix(20, 112, move(0, 0.35)) + 124 * move(0.6, 0.95);
      box(224, 30, 84, 62, 8, null, W, 1.6); box(x, 40, 60, 42, 6, "#0f1728", L, 2, 9);
      say(v ? "Straight to the screen" : "Each waits its turn", 160, 136, 14);
    },
    pacing(v) {
      const k = v === "adaptive" ? ease(0.15, 0.45) : 0;
      for (let i = 0; i < 9; i++) { const x = 48 + i * 28; dot(mix(x + (hash(i + 4) - 0.5) * 36, x, k), 76, 7, k === 1 ? L : B, 8); line(`M${x} 98V106`, DIM, 2); }
      say(k > 0.5 ? "Evenly spaced" : "As they arrive", 160, 146, 14);
    },
    frame_gen(v) {
      const on = v !== "off", k = on ? out(0.22, 0.4) : 0;
      const frame = (x, along, a, made) => fade(a, () => { box(x, 40, 76, 58, 7, "#0f1728", made ? L : MUTE, made ? 2 : 1.4, made ? 9 : 0); dot(x + 12 + along * 52, 82 - Math.sin(along * Math.PI) * 26, 6, made ? L : B, 6); });
      frame(20, 0, 1); frame(224, 1, 1); frame(122, 0.5, k, true);
      if (on && t > 0.12 && t < 0.24) for (const s of [-1, 1]) dot(160 + s * (64 - lin(0.12, 0.24) * 24), 70, 4, L, 10);
      say(on ? "One made in between" : "Only the PS5's frames", 160, 136, 14);
    },
    // No picture for as long as you chose, then the line is made again.
    stall_timeout_s(v) {
      const k = lin(0.12, 0.12 + v * 0.06), stop = t > 0.12 && k < 1;
      ends(); line("M76 88H234", stop ? DIM : B, 2.5, stop ? 0 : 7, stop && [2, 8]);
      if (!stop) for (let i = 0; i < 5; i++) dot(76 + 158 * ((t * 2 + i / 5) % 1), 88, 4, L, 8);
      else { dot(155, 88, 25, "#0b0d13", 0); ring(155, 88, 21, DIM, 3, 1, 0); ring(155, 88, 21, WARN, 3, k); say(String(Math.max(1, Math.ceil(v * (1 - k)))), 155, 88.5, 16); }
      say(stop ? "No picture" : t > 0.2 ? "Reconnecting" : "Playing", 160, 156, 14, stop ? WARN : W);
    },
    handshake_timeout_s(v, was) {
      const s = was == null ? v * out(0.02, 0.3) : move(was, v), q = s / 60 * TAU;
      for (let i = 0; i < 12; i++) dot(160 + Math.sin(i / 12 * TAU) * 36, 74 - Math.cos(i / 12 * TAU) * 36, 1.6, MUTE, 0);
      ring(160, 74, 46, DIM, 2, 1, 0); ring(160, 74, 46, B, 4, s / 60); line(`M160 74L${160 + Math.sin(q) * 28} ${74 - Math.cos(q) * 28}`, L, 3, 7);
      say(`Up to ${Math.round(s)} seconds`, 160, 152, 14);
    },
    // A parcel that is too big is cut in two; a smaller one goes straight through.
    mtu(v) {
      const h = v == null ? 48 : mix(40, 60, (v - 1400) / 100), whole = v == null || v <= 1454, x = mix(20, 236, ease(0.12, 0.7));
      line("M130 58H300M130 116H300M130 58V28M130 116V146", W, 2.5);
      const parcel = (x, y, s, colour) => at(x, y, s / 76, () => { box(-38, -38, 76, 76, 7, FOCUS, colour, 2.5, 8); line("M-38 -12H38M0 -38V-12", colour, 2); });
      if (whole || x < 100) parcel(x, 87, h, L); else { parcel(x, 87, h * 0.62, WARN); parcel(x - 46, 87, h * 0.62, WARN); }
      say(v == null ? "Auto" : `${v} bytes${whole ? "" : "; may be split"}`, 60, 154, 13, W, "left");
    },
    boost(v) {
      const k = v ? ease(0.1, 0.35) : 0;
      ["Browser", "PSRelay", "Updates"].forEach((n, i) => { const own = i === 1, y = 22 + i * 44; say(n, 24, y + 15, 12.5, own ? W : MUTE, "left", own ? 600 : 400); box(100, y, 196, 30, 15, "#10131c"); box(104, y + 4, Math.min(188, mix([150, 96, 170][i], own ? 188 : [64, 0, 80][i], k)), 22, 11, own ? FOCUS : "#232938", own ? L : null, 1.6, own ? 8 * k : 0); });
    },
    // What happens when it opens: it stays, or goes on to the game.
    on_start(v) {
      const k = v === "connect" ? ease(0.35, 0.55) : 0;
      box(66, 12, 188, 116, 9, "#0a0c12", W, 2); ps5(208, 70, 78); say("PS5", 84, 56, 13, W, "left"); box(84, 74, 56, 20, 10, FOCUS, L, 1.6, 7); say("Connect", 112, 84.5, 10.5);
      fade(k, () => view(68, 14, 184, 112, 0, 7)); say(v === "connect" ? "Straight to the game" : "Stays on home", 160, 154, 14);
    },
    fullscreen(v, was) {
      const k = v ? (was === v ? 1 : ease(0.05, 0.3)) : was ? 1 - ease(0.05, 0.3) : 0, x = mix(112, 63, k), y = mix(44, 15, k), w = mix(96, 194, k), h = mix(58, 114, k);
      box(60, 12, 200, 120, 9, "#0a0c12", W, 2); box(x, y, w, h, mix(5, 7, k), FOCUS, L, 1.6, 7); box(x + 9, y + h * 0.5, w * 0.34, h * 0.17, 9, B);
      onOff(v, "In a window", "Fills the screen");
    },
    // The ball stops when motion is reduced. (Switching it on makes this page still too.)
    reduce_motion(v) {
      const s = v ? 1 : t, x = 160 + Math.sin(s * 9) * 70, y = v ? 98 : 98 - Math.abs(Math.sin(s * 15)) * 62;
      line("M60 108H260", DIM, 2); dot(x, y, 9, v ? MUTE : L, v ? 0 : 12); onOff(v, "Things move", "Things stay still");
    },
    // The square lights with the press; the gap between them is the delay.
    latency_test(v) {
      const u = t < 0.96 ? (t * 2) % 1 : 0.6, press = v && u > 0.1 && u < 0.75, seen = v && u > 0.4 && u < 0.9;
      ring(76, 66, 24, press ? L : DIM, 3, 1, press ? 10 : 0); line("M68 58L84 74M84 58L68 74", press ? L : MUTE, 3); box(220, 42, 48, 48, 5, seen ? "#fff" : "#1a1f2c", DIM, 1.5, seen ? 14 : 0);
      line("M76 114H244", DIM, 2); if (v && u > 0.1) line(`M76 114H${76 + 168 * clamp((u - 0.1) / 0.3)}`, B, 3, 7);
      say(v ? "Press to picture, timed" : "Off: nothing is drawn", 160, 146, 14);
    },
    lan_search(v) {
      here(160, 76); if (v === "yes") for (let i = 0; i < 3; i++) { const u = (t * 2.4 + i / 3) % 1; fade(1 - u, () => ring(160, 72, 46 + u * 66, B, 2)); }
      say(v === "yes" ? "Looking for PS5s" : "Not looking", 160, 162, 14);
    },
    // Quiet until you turn it on, or live at once.
    mic_start(v, was) {
      const k = v ? (was === v ? 0 : 1 - ease(0.05, 0.25)) : ease(0.05, 0.25);
      at(160, 72, 2.2, () => { line("M-7 -14A7 7 0 0 1 7 -14V0A7 7 0 0 1 -7 0ZM-14 -2A14 14 0 0 0 14 -2M0 12V20", v ? L : W, 2, v ? 6 : 0); if (k) line(`M-17 -20L${mix(-17, 17, k)} ${mix(-20, 18, k)}`, "#f06a5b", 3, 4); });
      say(v ? "Live from the start" : "Muted until you turn it on", 160, 154, 14);
    },
    // A signal reaches a PS5 in rest mode, and it wakes up.
    rest() {
      const k = ease(0.12, 0.4), woke = ease(0.4, 0.55);
      here(58, 90); if (t < 0.42) for (let i = 0; i < 3; i++) fade(1 - i * 0.3, () => dot(106 + 110 * clamp(k - i * 0.05), 90, 4 - i, L, 9));
      line("M106 90H216", DIM, 2, 0, [1, 8]); ps5(262, 88, 128, woke);
    },
    // Part of the chain that pairs consoles is missing.
    chiaki_path() {
      for (let i = 0; i < 5; i++) at(64 + i * 48, 74, 1, () => { const d = "M-14 -10H14A10 10 0 0 1 14 10H-14A10 10 0 0 1 -14 -10Z"; if (i === 2) fade(0.55 + 0.45 * Math.cos(t * TAU * 2), () => line(d, WARN, 2.4, 6, [4, 5])); else line(d, W, 3); });
    },
  };

  const MS = 3000;
  let run = 0;
  const still = () => document.body.classList.contains("reduce-motion");
  function show(canvas, key, value, was) {
    cancelAnimationFrame(run);
    if (!canvas || !PICTURES[key] || document.body.classList.contains("streaming")) return;
    const ctx = canvas.getContext("2d"), rgb = THEME.rgb(), t0 = performance.now();
    const draw = (k) => {
      c = ctx; t = k; L = `rgb(${THEME.light().join(",")})`; B = `rgb(${rgb.map((x, i) => Math.round(mix(x, THEME.light()[i], 0.55))).join(",")})`; FOCUS = `rgb(${rgb.map((x) => Math.round(x * 0.42)).join(",")})`;
      c.setTransform(canvas.width / 320, 0, 0, canvas.height / 180, 0, 0); c.clearRect(0, 0, 320, 180); PICTURES[key](value, was);
    };
    // The drawings of the PS5 and the evening may still be loading the first time.
    if (still()) { draw(1); return void Promise.allSettled([lit, unlit, scene].map((i) => i.decode())).then(() => canvas.isConnected && still() && draw(1)); }
    let last = 0;
    (function step(now) {
      const k = clamp((now - t0) / MS);
      if (!canvas.isConnected || document.body.classList.contains("streaming")) return;
      if (k === 1 || now - last >= 33) { last = now; draw(k); } // 30 fps, as the backgrounds, and always the last frame
      if (k < 1) run = requestAnimationFrame(step);
    })(t0);
  }
  window.PICTURES = { has: (key) => key in PICTURES, show, html: (key) => `<canvas class="sp picture" data-picture="${key}" width="640" height="360" aria-hidden="true"></canvas>` };
})();
