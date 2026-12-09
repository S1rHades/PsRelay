// Ambient background: slow light waves and drifting particles.
// Deliberately cheap: ~36 particles, three gradient strokes, capped at 30 fps,
// rendered at half resolution, and fully stopped while streaming or hidden.
(function () {
  const canvas = document.getElementById("ambient");
  if (!canvas) return;
  const ctx = canvas.getContext("2d", { alpha: true });
  const SCALE = 0.5;
  let w = 0, h = 0, running = false, last = 0, t = 0, raf = 0;
  const parts = [];

  function resize() {
    w = canvas.width = Math.round(innerWidth * SCALE);
    h = canvas.height = Math.round(innerHeight * SCALE);
  }
  function seed() {
    parts.length = 0;
    for (let i = 0; i < 36; i++) {
      parts.push({ x: Math.random(), y: Math.random(), r: 0.4 + Math.random() * 1.4, v: 0.00002 + Math.random() * 0.00006, a: 0.15 + Math.random() * 0.45 });
    }
  }
  // "Reduce motion" (Windows: Settings → Accessibility → Visual effects →
  // Animation effects off): one still frame, no loop.
  const reduced = window.matchMedia ? matchMedia("(prefers-reduced-motion: reduce)") : { matches: false };
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (now - last < 33) return; // 30 fps is plenty for ambience
    const dt = Math.min(64, now - last); last = now; t += dt;
    draw(dt);
  }
  function draw(dt) {
    ctx.clearRect(0, 0, w, h);
    for (let k = 0; k < 3; k++) {
      ctx.beginPath();
      const amp = h * (0.05 + k * 0.025), base = h * (0.58 + k * 0.09), ph = t * (0.00011 + k * 0.00004) + k * 1.7;
      for (let x = 0; x <= w; x += 12) {
        const y = base + Math.sin(x / w * 5.2 + ph) * amp + Math.sin(x / w * 2.1 - ph * 0.7) * amp * 0.6;
        x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      const [cr, cg, cb] = window.THEME ? THEME.rgb() : [80, 140, 255];
      const mix = (c) => Math.min(255, Math.round(c + (255 - c) * (0.25 + k * 0.12)));
      const g = ctx.createLinearGradient(0, 0, w, 0);
      g.addColorStop(0, `rgba(${cr},${cg},${cb},0)`);
      g.addColorStop(0.5, `rgba(${mix(cr)},${mix(cg)},${mix(cb)},${0.22 - k * 0.05})`);
      g.addColorStop(1, `rgba(${cr},${cg},${cb},0)`);
      ctx.strokeStyle = g; ctx.lineWidth = 1.2 + k * 0.6; ctx.stroke();
    }
    for (const p of parts) {
      p.y -= p.v * dt; if (p.y < -0.02) { p.y = 1.02; p.x = Math.random(); }
      ctx.globalAlpha = p.a * (0.6 + 0.4 * Math.sin(t * 0.001 + p.x * 9));
      ctx.fillStyle = "#cfe0ff";
      ctx.beginPath(); ctx.arc(p.x * w, p.y * h, p.r, 0, 6.283); ctx.fill();
    }
    ctx.globalAlpha = 1;
  }
  function start() {
    if (running || document.hidden || document.body.classList.contains("streaming") || document.body.classList.contains("bg-still")) return;
    if (reduced.matches || document.body.classList.contains("reduce-motion")) { t = 4000; draw(0); return; } // a still frame
    running = true; last = performance.now(); raf = requestAnimationFrame(frame);
  }
  function stop() { running = false; cancelAnimationFrame(raf); }

  addEventListener("resize", () => { resize(); if (reduced.matches || document.body.classList.contains("reduce-motion")) start(); });
  if (reduced.addEventListener) reduced.addEventListener("change", () => { stop(); start(); });
  document.addEventListener("visibilitychange", () => (document.hidden ? stop() : start()));
  resize(); seed();
  window.AMBIENT = { start, stop };
  // Start after first paint so it never delays the launch screen.
  requestAnimationFrame(() => setTimeout(start, 120));
})();
