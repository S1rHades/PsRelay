// v2.18: the controller drawing on the Button mapping page. Our own line
// drawing of a DualSense-style pad (no Sony artwork, no logo), a still inline
// SVG: nothing animates. PADFIG.draw(st) returns the drawing with
//   st.on      the button in focus (solid white),
//   st.mate    the button that would swap with it (grey outline),
//   st.changed buttons that no longer send their own job (blue dot),
//   st.off     buttons that can't be changed (dim),
//   st.calls   [[key, cls, html]]: callouts with a leader line, at fixed
//              spots per area so a line never crosses another button,
//   st.family  "ps5" (default), "ps4" or "xbox" (v2.24): which pad to draw.
//              Each is our own drawing of that kind of pad, no maker's art or logo.
(function () {
  // Control centres in drawing units (viewBox 0 0 600 400), per pad.
  const PT5 = { cross: [472, 218], circle: [508, 182], square: [436, 182], triangle: [472, 146], up: [128, 160], down: [128, 204], left: [106, 182], right: [150, 182], l1: [146, 86], r1: [454, 86], l2: [152, 56], r2: [448, 56], l3: [222, 244], r3: [378, 244], share: [175, 107], options: [425, 107], touchpad: [300, 86], ps: [300, 233] };
  // Leader path points after the centre, then the side the callout sits on.
  const CALL5 = {
    triangle: [[600, 146], "r"], circle: [[600, 182], "r"], cross: [[600, 218], "r"], square: [[436, 118], [600, 118], "r"],
    up: [[128, 130], [0, 130], "l"], left: [[0, 182], "l"], down: [[128, 236], [0, 236], "l"], right: [[150, 270], [0, 270], "l"],
    l1: [[0, 86], "l"], l2: [[0, 52], "l"], r1: [[600, 86], "r"], r2: [[600, 52], "r"],
    l3: [[222, 340], "b"], r3: [[378, 340], "b"], ps: [[300, 330], "b"],
    share: [[150, 120], [0, 120], "l"], options: [[450, 120], [600, 120], "r"], touchpad: [[300, 14], "t"],
  };
  // A swap partner on the face buttons gets a spot below, clear of the first callout.
  const MATE5 = { cross: [[472, 340], "b"], square: [[436, 340], "b"], triangle: [[472, 14], "t"], circle: [[508, 340], "b"] };

  // The DualSense: the same drawing as console.svg, plus L2 and R2.
  const PT_DS = { triangle: [462, 106], square: [428, 141], circle: [497, 141], cross: [462, 175], up: [139, 105], down: [139, 175], left: [103, 141], right: [174, 141], l1: [138, 60], r1: [462, 60], l2: [142, 36], r2: [458, 36], l3: [234, 212], r3: [366, 212], share: [176, 92], options: [424, 92], touchpad: [300, 110], ps: [300, 215] };
  const CALL_DS = { triangle: [[600, 106], "r"], circle: [[600, 141], "r"], cross: [[600, 175], "r"], square: [[428, 206], [600, 206], "r"],
    up: [[0, 105], "l"], left: [[0, 141], "l"], down: [[0, 175], "l"], right: [[174, 206], [0, 206], "l"],
    l1: [[0, 60], "l"], l2: [[0, 36], "l"], r1: [[600, 60], "r"], r2: [[600, 36], "r"], l3: [[234, 340], "b"], r3: [[366, 340], "b"], ps: [[300, 340], "b"],
    share: [[168, 74], [0, 74], "l"], options: [[432, 74], [600, 74], "r"], touchpad: [[300, 14], "t"] };
  const MATE_DS = { cross: [[462, 392], "b"], square: [[428, 392], "b"], triangle: [[462, 14], "t"], circle: [[497, 392], "b"] };
  const SHOULDERS = (g) => `${g("l2", '<path class="b" d="M104 72 C114 48 152 38 190 44 C200 46 204 54 202 64 L198 76 C170 66 132 68 110 82 Z"/>')}
${g("r2", '<path class="b" d="M496 72 C486 48 448 38 410 44 C400 46 396 54 398 64 L402 76 C430 66 468 68 490 82 Z"/>')}`;
  const BUMPERS = (g) => `${g("l1", '<path class="b" d="M100 92 C118 80 152 76 186 80 L192 88 C158 84 124 88 104 102 Z"/>')}
${g("r1", '<path class="b" d="M500 92 C482 80 448 76 414 80 L408 88 C442 84 476 88 496 102 Z"/>')}`;
  // A D-pad centred on (x, y): four arrow keys.
  const DPAD = (g, x, y) => `<g transform="translate(${x} ${y})">
${g("up", '<path class="b" d="M-10 -40 h20 a3 3 0 0 1 3 3 v18 l-13 13 l-13 -13 v-18 a3 3 0 0 1 3 -3 Z"/>')}
${g("down", '<path class="b" d="M-10 40 h20 a3 3 0 0 0 3 -3 v-18 l-13 -13 l-13 13 v18 a3 3 0 0 0 3 3 Z"/>')}
${g("left", '<path class="b" d="M-40 -10 v20 a3 3 0 0 0 3 3 h18 l13 -13 l-13 -13 h-18 a3 3 0 0 0 -3 3 Z"/>')}
${g("right", '<path class="b" d="M40 -10 v20 a3 3 0 0 1 -3 3 h-18 l-13 -13 l13 -13 h18 a3 3 0 0 1 3 3 Z"/>')}
</g>`;
  const STICK = (g, k, x, y) => g(k, `<circle class="b" cx="${x}" cy="${y}" r="31"/><circle class="sym" cx="${x}" cy="${y}" r="21"/>`);
  const SHAPES = (face, P) => {
    const [tx, ty] = P.triangle, [cx, cy] = P.circle, [xx, xy] = P.cross, [sx, sy] = P.square;
    return face("triangle", tx, ty, `<path class="sym" d="M${tx} ${ty - 9}l8 14h-16z"/>`) + face("circle", cx, cy, `<circle class="sym" cx="${cx}" cy="${cy}" r="7.5"/>`)
      + face("cross", xx, xy, `<path class="sym" d="M${xx - 6.5} ${xy - 6.5}l13 13M${xx + 6.5} ${xy - 6.5}l-13 13"/>`) + face("square", sx, sy, `<rect class="sym" x="${sx - 7}" y="${sy - 7}" width="14" height="14" rx="1"/>`);
  };

  const PADS = {
    // DualSense-style: in its own units (960 x 657), scaled to fit.
    ps5: { PT: PT_DS, CALL: CALL_DS, MATE: MATE_DS, svg: (g, face) => `<g transform="translate(41 44) scale(.54)" class="ds">
${g("l2", '<path class="b" d="M138 14C144 -16 172 -34 206 -36Q228 -36 230 -18L233 -2C198 -2 168 3 138 14Z"/>')}${g("r2", '<path class="b" d="M822 14C816 -16 788 -34 754 -36Q732 -36 730 -18L727 -2C762 -2 792 3 822 14Z"/>')}
<path class="body" d="M480 14C400 14 310 19 240 28L237 12C200 11 160 18 120 38L122 56C104 66 95 82 86 104C38 218 8 350 8 480C8 560 24 657 92 657C128 657 146 628 158 598C184 534 206 480 240 430Q250 414 270 414Q400 420 480 420Q560 420 690 414Q710 414 720 430C754 480 776 534 802 598C814 628 832 657 868 657C936 657 952 560 952 480C952 350 922 218 874 104C865 82 856 66 838 56L840 38C800 18 760 11 723 12L720 28C650 19 560 14 480 14Z"/><path class="deco" d="M295 212C292 236 285 246 274 258C190 360 132 470 106 622Q103 640 96 654M665 212C668 236 675 246 686 258C770 360 828 470 854 622Q857 640 864 654"/>
${g("l1", '<path class="b" d="M122 56L120 38C160 18 200 11 237 12L240 28Q180 36 122 56Z"/>')}${g("r1", '<path class="b" d="M838 56L840 38C800 18 760 11 723 12L720 28Q780 36 838 56Z"/>')}
<path class="glow" stroke="var(--lit-glow)" d="M284 44L307 150Q319 212 385 212H575Q641 212 653 150L676 44"/>${g("touchpad", '<path class="b" d="M284 44L307 150Q319 212 385 212H575Q641 212 653 150L676 44Q480 22 284 44Z"/>')}<path class="bar" stroke="var(--lit)" d="M284 44L307 150Q319 212 385 212H575Q641 212 653 150L676 44"/>
${g("share", '<rect class="b" x="243" y="70" width="14" height="38" rx="7" transform="rotate(-14 250 89)"/>')}${g("options", '<rect class="b" x="703" y="70" width="14" height="38" rx="7" transform="rotate(14 710 89)"/>')}
${g("up", '<path class="b" d="M163 90h36q5 0 5 5v44l-23 24l-23 -24v-44q0 -5 5 -5Z"/>')}${g("down", '<path class="b" d="M163 267h36q5 0 5 -5v-44l-23 -24l-23 24v44q0 5 5 5Z"/>')}${g("left", '<path class="b" d="M93 161v36q0 5 5 5h44l24 -23l-24 -23h-44q-5 0 -5 5Z"/>')}${g("right", '<path class="b" d="M269 161v36q0 5 -5 5h-44l-24 -23l24 -23h44q5 0 5 5Z"/>')}
${g("l3", '<circle class="b" cx="358" cy="311" r="57"/><circle class="sym" cx="358" cy="311" r="36"/>')}${g("r3", '<circle class="b" cx="602" cy="311" r="57"/><circle class="sym" cx="602" cy="311" r="36"/>')}
${g("ps", '<circle class="b" cx="480" cy="316" r="21"/>')}<rect class="deco" x="437" y="367" width="86" height="26" rx="6"/></g>
${SHAPES(face, PT_DS)}` },
    // DualShock 4-style: smaller touchpad with a light bar on its top edge, round PS button, narrower top.
    ps4: { PT: { ...PT5, touchpad: [300, 124], share: [192, 100], options: [408, 100], ps: [300, 240] },
      CALL: { ...CALL5, share: [[192, 122], [0, 122], "l"], options: [[408, 122], [600, 122], "r"] }, MATE: MATE5, svg: (g, face) => `${SHOULDERS(g)}
<path class="body" d="M300 92 L204 92 C166 80 122 80 100 94 C78 106 66 136 60 172 C52 222 36 290 38 336 C40 378 76 396 106 378 C128 364 146 330 174 314 C204 298 250 296 300 296 C350 296 396 298 426 314 C454 330 472 364 494 378 C524 396 560 378 562 336 C564 290 548 222 540 172 C534 136 522 106 500 94 C478 80 434 80 396 92 Z"/>
${BUMPERS(g)}
${g("touchpad", '<rect class="b" x="216" y="94" width="168" height="66" rx="8"/>')}
<path class="bar" stroke="var(--lit)" d="M226 90 L374 90"/>
${g("share", '<rect class="b" x="188" y="91" width="8" height="18" rx="4"/>')}
${g("options", '<rect class="b" x="404" y="91" width="8" height="18" rx="4"/>')}
<rect class="deco" x="282" y="172" width="36" height="5" rx="2.5"/>
${DPAD(g, 128, 182)}
${SHAPES(face, PT5)}
${STICK(g, "l3", 222, 244)}${STICK(g, "r3", 378, 244)}
${g("ps", '<circle class="b" cx="300" cy="240" r="11"/>')}` },
    // Xbox-style: offset sticks (left stick high, D-pad low), A B X Y, View and Menu, a round guide button.
    xbox: { PT: { cross: [462, 214], circle: [500, 178], square: [424, 178], triangle: [462, 142], up: [228, 228], down: [228, 272], left: [206, 250], right: [250, 250], l1: [146, 86], r1: [454, 86], l2: [152, 56], r2: [448, 56], l3: [158, 176], r3: [372, 250], share: [258, 170], options: [342, 170], ps: [300, 126] },
      CALL: { ...CALL5, triangle: [[600, 142], "r"], circle: [[600, 178], "r"], cross: [[600, 214], "r"], square: [[424, 112], [600, 112], "r"],
        up: [[0, 228], "l"], left: [[0, 250], "l"], down: [[0, 272], "l"], right: [[250, 300], [0, 300], "l"],
        l3: [[0, 176], "l"], r3: [[372, 340], "b"], share: [[258, 130], [0, 130], "l"], options: [[342, 14], "t"], ps: [[300, 14], "t"] },
      MATE: { cross: [[462, 340], "b"], square: [[424, 340], "b"], triangle: [[462, 14], "t"], circle: [[500, 340], "b"] },
      svg: (g, face) => {
        const L = { triangle: (x, y) => `M${x - 5.5} ${y - 7}L${x} ${y}M${x + 5.5} ${y - 7}L${x} ${y}V${y + 7}`, circle: (x, y) => `M${x - 4.5} ${y + 7}V${y - 7}h4.5a3.5 3.5 0 0 1 0 7h-4.5M${x - 4.5} ${y}h5a3.5 3.5 0 0 1 0 7h-5`,
          cross: (x, y) => `M${x - 6} ${y + 7}L${x} ${y - 7}L${x + 6} ${y + 7}M${x - 3.4} ${y + 1}h6.8`, square: (x, y) => `M${x - 5.5} ${y - 7}l11 14M${x + 5.5} ${y - 7}l-11 14` };
        const P = PADS.xbox.PT;
        return `${SHOULDERS(g)}
<path class="body" d="M300 96 C252 96 222 84 182 80 C140 76 104 84 86 104 C66 126 56 170 48 220 C40 272 34 316 42 350 C50 386 90 396 116 376 C138 358 158 326 188 312 C222 298 260 300 300 300 C340 300 378 298 412 312 C442 326 462 358 484 376 C510 396 550 386 558 350 C566 316 560 272 552 220 C544 170 534 126 514 104 C496 84 460 76 418 80 C378 84 348 96 300 96 Z"/>
${BUMPERS(g)}
${g("ps", '<circle class="b" cx="300" cy="126" r="16"/>')}
${g("share", '<rect class="b" x="250" y="164" width="16" height="12" rx="6"/>')}
${g("options", '<rect class="b" x="334" y="164" width="16" height="12" rx="6"/>')}
${STICK(g, "l3", 158, 176)}
${DPAD(g, 228, 250)}
${["triangle", "circle", "cross", "square"].map((k) => face(k, P[k][0], P[k][1], `<path class="sym" d="${L[k](P[k][0], P[k][1])}"/>`)).join("")}
${STICK(g, "r3", 372, 250)}`; } },
  };
  const pad = (f) => PADS[f] || PADS.ps5;

  function call(P, k, cls, html) {
    const spec = (cls === "mate" && P.MATE[k]) || P.CALL[k];
    if (!spec || !P.PT[k]) return ["", ""];
    const side = spec[spec.length - 1];
    const pts = [P.PT[k], ...spec.slice(0, -1)];
    const end = pts[pts.length - 1];
    return [`<path class="pf-leader ${cls}" d="M${pts.map((p) => p.join(" ")).join(" L")}"/>`,
      `<div class="pf-call ${side} ${cls}" style="left:${end[0] / 6}%;top:${end[1] / 4}%">${html}</div>`];
  }

  // Many callouts at once (v2.38): down each side in the buttons' own order, never on top of each other.
  function spread(P, list) {
    const out = [];
    for (const side of ["l", "r"]) {
      const mine = list.filter(([k]) => P.PT[k] && (P.PT[k][0] < 300 ? "l" : "r") === side).sort((a, b) => P.PT[a[0]][1] - P.PT[b[0]][1]);
      const top = Math.max(0, Math.min(150 - (mine.length - 1) * 24, 400 - mine.length * 48)), x = side === "l" ? 0 : 600;
      mine.forEach(([k, cls, html], i) => { const y = top + i * 48; out.push([`<path class="pf-leader ${cls}" d="M${P.PT[k].join(" ")} L${x} ${y}"/>`, `<div class="pf-call ${side} ${cls}" style="left:${x / 6}%;top:${y / 4}%">${html}</div>`]); });
    }
    return out;
  }

  function draw(st = {}) {
    const P = pad(st.family);
    const c = (k) => (st.on === k ? "on" : st.mate === k ? "mate" : (st.off || []).includes(k) ? "off" : "");
    const g = (k, inner) => `<g class="${c(k)}" data-k="${k}">${inner}</g>`;
    const face = (k, cx, cy, sym) => g(k, `<circle class="b" cx="${cx}" cy="${cy}" r="17"/>${sym}`);
    const marks = (st.changed || []).filter((k) => P.PT[k]).map((k) => `<circle class="mark" cx="${P.PT[k][0] + 19}" cy="${P.PT[k][1] - 17}" r="4.5"/>`).join("");
    const calls = st.spread ? spread(P, st.calls) : (st.calls || []).map(([k, cls, html]) => call(P, k, cls, html));
    return `<div class="pf"><svg class="pf-svg" viewBox="0 0 600 400" aria-hidden="true">
${P.svg(g, face)}
${marks}${calls.map((x) => x[0]).join("")}
</svg>${calls.map((x) => x[1]).join("")}</div>`;
  }

  // Settings: the DualSense with the part a setting changes lit up.
  const PARTS = {
    mic: "M443 367h74q6 0 6 6v14q0 6 -6 6h-74q-6 0 -6 -6v-14q0 -6 6 -6ZM410 452q-18 -20 0 -46M550 452q18 -20 0 -46M380 470q-34 -36 0 -82M580 470q34 -36 0 -82",
    // Both triggers, the light round the touchpad, and the grips shaking.
    dualsense: "M138 14C144 -16 172 -34 206 -36Q228 -36 230 -18L233 -2C198 -2 168 3 138 14ZM822 14C816 -16 788 -34 754 -36Q732 -36 730 -18L727 -2C762 -2 792 3 822 14ZM284 44L307 150Q319 212 385 212H575Q641 212 653 150L676 44M-22 470q-16 60 6 120M-58 450q-24 84 8 160M982 470q16 60 -6 120M1018 450q24 84 -8 160",
    motion: "M-40 250Q-70 130 10 40M10 40l-46 12M10 40l4 48M1000 250Q1030 130 950 40M1000 250l44 -26M1000 250l-24 -42",
  };
  const part = (k) => draw().replace('class="pf"', `class="pf part ${k}"`)
    .replace("</svg>", `<g transform="translate(41 44) scale(.54)"><path class="lit-glow" d="${PARTS[k]}"/><path class="lit" d="${PARTS[k]}"/></g></svg>`);

  /** Which pads have a drawing; the others get the full-width list. */
  const has = (f) => f in PADS;

  // Small list glyphs: D-pad arrows drawn, everything else a labelled key.
  const dir = (rot) => `<svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z" fill="none" stroke="rgba(238,240,245,.4)" stroke-width="1.3" stroke-linejoin="round"/><path d="M9.6 3.6h4.8v4.8L12 10.8 9.6 8.4z" fill="#eef0f5" transform="rotate(${rot} 12 12)"/></svg>`;
  const DIR = { up: 0, right: 90, down: 180, left: 270 };
  const FACE = ["cross", "circle", "square", "triangle"];
  function glyph(k, label) {
    if (k in DIR) return dir(DIR[k]);
    if (FACE.includes(k) && window.GLYPH && /^ps[45]$/.test(GLYPH.family)) return GLYPH[k];
    return `<span class="pf-key">${label}</span>`;
  }
  const GROUPS = [["Face buttons", ["cross", "circle", "square", "triangle"]], ["D-pad", ["up", "down", "left", "right"]], ["Shoulders", ["l1", "r1", "l2", "r2"]], ["Sticks", ["l3", "r3"]], ["System", ["share", "options", "touchpad", "ps"]]];

  window.PADFIG = { names: { cross: "Cross", circle: "Circle", square: "Square", triangle: "Triangle", up: "Up", down: "Down", left: "Left", right: "Right", share: "Create", options: "Options", touchpad: "Touchpad" }, draw, part, glyph, GROUPS, has };
})();
