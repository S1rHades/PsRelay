// v2.18: the controller drawing on the Button mapping page. Our own line
// drawing of a DualSense-style pad (no Sony artwork, no logo), a still inline
// SVG: nothing animates. PADFIG.draw(st) returns the drawing with
//   st.on      the button in focus (solid white),
//   st.mate    the button that would swap with it (grey outline),
//   st.changed buttons that no longer send their own job (blue dot),
//   st.off     buttons that can't be changed (dim),
//   st.calls   [[key, cls, html]]: callouts with a leader line, at fixed
//              spots per area so a line never crosses another button.
(function () {
  // Control centres in drawing units (viewBox 0 0 600 400).
  const PT = { cross: [472, 218], circle: [508, 182], square: [436, 182], triangle: [472, 146], up: [128, 160], down: [128, 204], left: [106, 182], right: [150, 182], l1: [146, 86], r1: [454, 86], l2: [152, 56], r2: [448, 56], l3: [222, 244], r3: [378, 244], share: [175, 107], options: [425, 107], touchpad: [300, 86], ps: [300, 233] };
  // Leader path points after the centre, then the side the callout sits on.
  const CALL = {
    triangle: [[600, 146], "r"], circle: [[600, 182], "r"], cross: [[600, 218], "r"], square: [[436, 118], [600, 118], "r"],
    up: [[128, 130], [0, 130], "l"], left: [[0, 182], "l"], down: [[128, 236], [0, 236], "l"], right: [[150, 270], [0, 270], "l"],
    l1: [[0, 86], "l"], l2: [[0, 52], "l"], r1: [[600, 86], "r"], r2: [[600, 52], "r"],
    l3: [[222, 340], "b"], r3: [[378, 340], "b"], ps: [[300, 330], "b"],
    share: [[150, 120], [0, 120], "l"], options: [[450, 120], [600, 120], "r"], touchpad: [[300, 14], "t"],
  };
  // A swap partner on the face buttons gets a spot below, clear of the first callout.
  const MATE = { cross: [[472, 340], "b"], square: [[436, 340], "b"], triangle: [[472, 14], "t"], circle: [[508, 340], "b"] };

  function call(k, cls, html) {
    const spec = (cls === "mate" && MATE[k]) || CALL[k];
    if (!spec || !PT[k]) return ["", ""];
    const side = spec[spec.length - 1];
    const pts = [PT[k], ...spec.slice(0, -1)];
    const end = pts[pts.length - 1];
    return [`<path class="pf-leader ${cls}" d="M${pts.map((p) => p.join(" ")).join(" L")}"/>`,
      `<div class="pf-call ${side} ${cls}" style="left:${end[0] / 6}%;top:${end[1] / 4}%">${html}</div>`];
  }

  function draw(st = {}) {
    const c = (k) => (st.on === k ? "on" : st.mate === k ? "mate" : (st.off || []).includes(k) ? "off" : "");
    const g = (k, inner) => `<g class="${c(k)}" data-k="${k}">${inner}</g>`;
    const face = (k, cx, cy, sym) => g(k, `<circle class="b" cx="${cx}" cy="${cy}" r="17"/>${sym}`);
    const marks = (st.changed || []).filter((k) => PT[k]).map((k) => `<circle class="mark" cx="${PT[k][0] + 19}" cy="${PT[k][1] - 17}" r="4.5"/>`).join("");
    const calls = (st.calls || []).map(([k, cls, html]) => call(k, cls, html));
    const dots = [0, 1].map((r) => [0, 1, 2, 3, 4, 5, 6].map((i) => `<circle class="deco" cx="${276 + i * 8}" cy="${196 + r * 7}" r="1.4"/>`).join("")).join("");
    return `<div class="pf"><svg class="pf-svg" viewBox="0 0 600 400" aria-hidden="true">
${g("l2", '<path class="b" d="M104 72 C114 48 152 38 190 44 C200 46 204 54 202 64 L198 76 C170 66 132 68 110 82 Z"/>')}
${g("r2", '<path class="b" d="M496 72 C486 48 448 38 410 44 C400 46 396 54 398 64 L402 76 C430 66 468 68 490 82 Z"/>')}
<path class="body" d="M300 84 L196 84 C160 76 122 76 98 88 C74 100 62 130 56 170 C48 222 32 292 32 342 C32 386 72 406 104 386 C126 372 144 332 172 312 C202 294 248 290 300 290 C352 290 398 294 428 312 C456 332 474 372 496 386 C528 406 568 386 568 342 C568 292 552 222 544 170 C538 130 526 100 502 88 C478 76 440 76 404 84 Z"/>
${g("l1", '<path class="b" d="M100 92 C118 80 152 76 186 80 L192 88 C158 84 124 88 104 102 Z"/>')}
${g("r1", '<path class="b" d="M500 92 C482 80 448 76 414 80 L408 88 C442 84 476 88 496 102 Z"/>')}
<path class="core" d="M196 170 C184 198 176 244 182 304 C206 294 250 290 300 290 C350 290 394 294 418 304 C424 244 416 198 404 170 Z"/>
${g("touchpad", '<path class="b" d="M200 86 L400 86 C406 86 410 90 409 96 L398 166 C396 176 390 180 380 180 L220 180 C210 180 204 176 202 166 L191 96 C190 90 194 86 200 86 Z"/>')}
<path class="bar" d="M190 104 L199 166 C200 172 204 176 210 178 M410 104 L401 166 C400 172 396 176 390 178"/>
${g("share", '<rect class="b" x="171" y="96" width="9" height="22" rx="4.5" transform="rotate(-18 175 107)"/>')}
${g("options", '<rect class="b" x="420" y="96" width="9" height="22" rx="4.5" transform="rotate(18 425 107)"/>')}
<g transform="translate(128 182)">
${g("up", '<path class="b" d="M-10 -40 h20 a3 3 0 0 1 3 3 v18 l-13 13 l-13 -13 v-18 a3 3 0 0 1 3 -3 Z"/>')}
${g("down", '<path class="b" d="M-10 40 h20 a3 3 0 0 0 3 -3 v-18 l-13 -13 l-13 13 v18 a3 3 0 0 0 3 3 Z"/>')}
${g("left", '<path class="b" d="M-40 -10 v20 a3 3 0 0 0 3 3 h18 l13 -13 l-13 -13 h-18 a3 3 0 0 0 -3 3 Z"/>')}
${g("right", '<path class="b" d="M40 -10 v20 a3 3 0 0 1 -3 3 h-18 l-13 -13 l13 -13 h18 a3 3 0 0 1 3 3 Z"/>')}
</g>
${face("triangle", 472, 146, '<path class="sym" d="M472 137l8 14h-16z"/>')}${face("circle", 508, 182, '<circle class="sym" cx="508" cy="182" r="7.5"/>')}${face("cross", 472, 218, '<path class="sym" d="M465.5 211.5l13 13M478.5 211.5l-13 13"/>')}${face("square", 436, 182, '<rect class="sym" x="429" y="175" width="14" height="14" rx="1"/>')}
${g("l3", '<circle class="b" cx="222" cy="244" r="31"/><circle class="sym" cx="222" cy="244" r="21"/>')}
${g("r3", '<circle class="b" cx="378" cy="244" r="31"/><circle class="sym" cx="378" cy="244" r="21"/>')}
${g("ps", '<rect class="b" x="287" y="226" width="26" height="15" rx="7.5"/>')}
<rect class="deco" x="290" y="256" width="20" height="6" rx="3"/>${dots}
${marks}${calls.map((x) => x[0]).join("")}
</svg>${calls.map((x) => x[1]).join("")}</div>`;
  }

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

  window.PADFIG = { draw, glyph, GROUPS, has: (k) => k in PT };
})();
