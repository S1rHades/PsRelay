/**
 * Relay: a console tower, a screen on its stand, and between them the switch
 * arm of a relay lying on the ground. The arm rests open; as the pointer comes
 * near the screen's contact it swings shut on a spring, and when it lands the
 * screen takes the bright stroke: the moment the stream connects. The slider
 * is how far the arm rests open, in degrees.
 */
const { Cam, clamp, facing, fit, prism, proj, rrect, circ, unproj, disposer, mk, solid, put, flatDot, place, pointer, register, spring, stepS, seg } = HL;

const CON = [0, 0, 24, 44, 70];            // console: x0, y0, x1, y1, height
const PIV = [40, 22], TIP = [112, 22];     // the arm's pivot and the contact it closes on
const L = 66, AW = 3.2, AH = 3;            // arm length, half width, thickness

/** A rounded footprint turned by th radians about (px, py): ring and crease ring. */
function turned(px, py, u0, v0, u1, v1, r, b, th) {
  const c = Math.cos(th), s = Math.sin(th);
  const rot = (q) => ({ u: px + q.u * c - q.v * s, v: py + q.u * s + q.v * c, nu: q.nu * c - q.nv * s, nv: q.nu * s + q.nv * c });
  return [rrect(u0, v0, u1, v1, r, 4).map(rot), rrect(u0 + b, v0 + b, u1 - b, v1 - b, Math.max(r - b, 0.5), 4).map(rot)];
}
const moved = (ring, x, y) => ring.map((q) => ({ u: q.u + x, v: q.v + y, nu: q.nu, nv: q.nv }));

function mount({ stage, svg, read }, value) {
  const bag = disposer();
  let open = value;

  const C = Cam(45, 0.5, 1.85);
  fit(C, [[0, -30, 0], [0, 0, CON[4]], [CON[2], CON[3], 0], [134, 62, 0], [122, -8, 66], [80, 72, 0]], 200, 166);
  const P = proj(C), front = facing(C);
  const g = mk("g", {}, svg);
  const block = (x0, y0, x1, y1, z0, z1, r, cls) => {
    const so = solid(g);
    put(so, prism(P, front, rrect(x0, y0, x1, y1, r, 4), rrect(x0 + 1.2, y0 + 1.2, x1 - 1.2, y1 - 1.2, Math.max(r - 1.2, 0.5), 4), z0, z1));
    if (cls) so.sil.classList.add(cls);
    return so;
  };
  const post = (x, y, R, h) => { const so = solid(g); put(so, prism(P, front, moved(circ(R, 16), x, y), moved(circ(R - 0.9, 16), x, y), 0, h)); return so; };

  // back to front, by x + y: the console, its vent seam, the link guide, the pivot post
  block(...CON.slice(0, 4), 0, CON[4], 6);
  mk("path", { d: seg(P(CON[2], 6, 58), P(CON[2], CON[3] - 6, 58)), class: "nf lo" }, g);
  mk("path", { d: seg(P(CON[2], CON[3] / 2, 1), P(PIV[0], PIV[1], 1)), class: "nf dash" }, g);
  post(PIV[0], PIV[1], 4, 7);

  // the arm: redrawn when its angle moves
  const arm = solid(g);
  // the contact post and its lamp
  post(TIP[0], TIP[1], 3.6, 6);
  const lamp = flatDot(g, C, 1.6, "dot off");
  place(lamp, P(TIP[0], TIP[1], 6));
  // the screen: foot, neck, panel (thin plate with a bezel line)
  block(116, 10, 136, 34, 0, 3, 4);
  block(124, 20, 128, 24, 3, 18, 1.5);
  const panel = block(122, -10, 127, 58, 18, 66, 2.5);
  mk("path", { d: [seg(P(127, -6, 22), P(127, 54, 22)), seg(P(127, 54, 22), P(127, 54, 62)), seg(P(127, 54, 62), P(127, -6, 62)), seg(P(127, -6, 62), P(127, -6, 22))].join(""), class: "nf lo" }, g);

  const ang = spring(open);
  let last = null, closed = null;
  function draw() {
    const th = ang.x * Math.PI / 180;
    if (last !== null && Math.abs(th - last) < 1e-4) return;
    last = th;
    const [ring, inner] = turned(PIV[0], PIV[1], -2, -AW, L, AW, AW, 1, th);
    put(arm, prism(P, front, ring, inner, 7, 7 + AH));
  }
  function state(shut) {
    if (shut === closed) return;
    closed = shut;
    arm.sil.classList.toggle("hi", !shut);
    panel.sil.classList.toggle("hi", shut);
    lamp.setAttribute("class", shut ? "dot m" : "dot off");
    read.textContent = shut ? "closed" : "rest";
  }

  const B = register(stage, (dt) => {
    const moving = stepS(ang, dt);
    draw();
    state(ang.t < 4 && ang.x < 4);
    return moving;
  });
  bag.add(B.unregister);
  draw(); state(false);

  // the pointer on the ground plane, which never moves; reach falls to zero 70 units from the contact
  function aim([sx, sy]) {
    const [x, y] = unproj(C, sx, sy, 0);
    const d = Math.hypot(x - TIP[0], y - TIP[1]);
    const t = clamp(1 - (d - 22) / 48, 0, 1);
    ang.t = open * (1 - t);
    read.textContent = ang.t < 4 ? "closing" : "open " + Math.round(ang.t) + "°";
    B.wake();
  }
  bag.add(pointer(stage, { move: aim, leave: () => { ang.t = open; read.textContent = "rest"; B.wake(); } }));
  bag.add(() => svg.replaceChildren());

  return { set: (v) => { open = v; ang.t = open; B.wake(); }, destroy: bag.dispose };
}

hairline({
  name: "relay",
  means: "A console, a screen, and the switch arm between them: bring the pointer to the screen and the link swings shut.",
  rules: [1, 3, 4, 5, 8],
  range: [26, 42, 58],
  tour: [[150, 210], [230, 200], [290, 190], null],
  mount,
});
