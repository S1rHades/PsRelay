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
    // DualSense-style: wide touchpad with light strips, dark centre, splayed grips.
    ps5: { PT: PT5, CALL: CALL5, MATE: MATE5, svg: (g, face) => {
      const dots = [0, 1].map((r) => [0, 1, 2, 3, 4, 5, 6].map((i) => `<circle class="deco" cx="${276 + i * 8}" cy="${196 + r * 7}" r="1.4"/>`).join("")).join("");
      return `${SHOULDERS(g)}
<path class="body" d="M300 84 L196 84 C160 76 122 76 98 88 C74 100 62 130 56 170 C48 222 32 292 32 342 C32 386 72 406 104 386 C126 372 144 332 172 312 C202 294 248 290 300 290 C352 290 398 294 428 312 C456 332 474 372 496 386 C528 406 568 386 568 342 C568 292 552 222 544 170 C538 130 526 100 502 88 C478 76 440 76 404 84 Z"/>
${BUMPERS(g)}
<path class="core" d="M196 170 C184 198 176 244 182 304 C206 294 250 290 300 290 C350 290 394 294 418 304 C424 244 416 198 404 170 Z"/>
${g("touchpad", '<path class="b" d="M200 86 L400 86 C406 86 410 90 409 96 L398 166 C396 176 390 180 380 180 L220 180 C210 180 204 176 202 166 L191 96 C190 90 194 86 200 86 Z"/>')}
<path class="bar" d="M190 104 L199 166 C200 172 204 176 210 178 M410 104 L401 166 C400 172 396 176 390 178"/>
${g("share", '<rect class="b" x="171" y="96" width="9" height="22" rx="4.5" transform="rotate(-18 175 107)"/>')}
${g("options", '<rect class="b" x="420" y="96" width="9" height="22" rx="4.5" transform="rotate(18 425 107)"/>')}
${DPAD(g, 128, 182)}
${SHAPES(face, PT5)}
${STICK(g, "l3", 222, 244)}${STICK(g, "r3", 378, 244)}
${g("ps", '<rect class="b" x="287" y="226" width="26" height="15" rx="7.5"/>')}
<rect class="deco" x="290" y="256" width="20" height="6" rx="3"/>${dots}`; } },
    // DualShock 4-style: smaller touchpad with a light bar on its top edge, round PS button, narrower top.
    ps4: { PT: { ...PT5, touchpad: [300, 124], share: [192, 100], options: [408, 100], ps: [300, 240] },
      CALL: { ...CALL5, share: [[192, 122], [0, 122], "l"], options: [[408, 122], [600, 122], "r"] }, MATE: MATE5, svg: (g, face) => `${SHOULDERS(g)}
<path class="body" d="M300 92 L204 92 C166 80 122 80 100 94 C78 106 66 136 60 172 C52 222 36 290 38 336 C40 378 76 396 106 378 C128 364 146 330 174 314 C204 298 250 296 300 296 C350 296 396 298 426 314 C454 330 472 364 494 378 C524 396 560 378 562 336 C564 290 548 222 540 172 C534 136 522 106 500 94 C478 80 434 80 396 92 Z"/>
${BUMPERS(g)}
${g("touchpad", '<rect class="b" x="216" y="94" width="168" height="66" rx="8"/>')}
<path class="bar" d="M226 90 L374 90"/>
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

  function draw(st = {}) {
    const P = pad(st.family);
    const c = (k) => (st.on === k ? "on" : st.mate === k ? "mate" : (st.off || []).includes(k) ? "off" : "");
    const g = (k, inner) => `<g class="${c(k)}" data-k="${k}">${inner}</g>`;
    const face = (k, cx, cy, sym) => g(k, `<circle class="b" cx="${cx}" cy="${cy}" r="17"/>${sym}`);
    const marks = (st.changed || []).filter((k) => P.PT[k]).map((k) => `<circle class="mark" cx="${P.PT[k][0] + 19}" cy="${P.PT[k][1] - 17}" r="4.5"/>`).join("");
    const calls = (st.calls || []).map(([k, cls, html]) => call(P, k, cls, html));
    return `<div class="pf"><svg class="pf-svg" viewBox="0 0 600 400" aria-hidden="true">
${P.svg(g, face)}
${marks}${calls.map((x) => x[0]).join("")}
</svg>${calls.map((x) => x[1]).join("")}</div>`;
  }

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

  window.PADFIG = { draw, glyph, GROUPS, has };
})();
