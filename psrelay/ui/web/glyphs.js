// Controller glyphs and small icons, drawn as inline SVG (original artwork,
// shape-and-colour only, so no Sony assets ship with PSRelay).
(function () {
  const s = (inner, vb = "0 0 24 24") =>
    `<svg class="glyph" viewBox="${vb}" aria-hidden="true">${inner}</svg>`;
  const ring = '<circle cx="12" cy="12" r="11" fill="none" stroke="rgba(238,240,245,0.75)" stroke-width="1.3"/>';
  // The shoulder buttons in their own shapes: flat bumpers, domed triggers.
  const wide = (shape, t, flip) => `<svg class="glyph wide" viewBox="0 0 36 24" aria-hidden="true"><path d="${shape}"${flip ? ' transform="matrix(-1 0 0 1 36 0)"' : ""} fill="none" stroke="rgba(238,240,245,0.75)" stroke-width="1.5" stroke-linejoin="round"/><text x="18.5" y="18" text-anchor="middle">${t}</text></svg>`;
  const bumper = (t) => wide("M2 19.5V15C2 8 6 4.5 13 4.5H31.5Q34 4.5 34 7V19.5Q34 22 31.5 22H4.5Q2 22 2 19.5Z", t, t[0] === "R");
  const trigger = (t) => wide("M3 22C3 9 9 2 18 2S33 9 33 22Z", t);
  // A face button: its symbol in a ring, and the same cut out of a filled disc (Settings, Button hints).
  const CUT = new Map();
  const face = (col, inner) => { const out = s(ring + inner(col)); CUT.set(out, s(`<circle cx="12" cy="12" r="11.5" fill="${col}"/>${inner("#0b0d13")}`)); return out; };
  const G = {
    cross: face("#8ab4ff", (c) => `<path d="M7.6 7.6l8.8 8.8M16.4 7.6l-8.8 8.8" stroke="${c}" stroke-width="2.2" stroke-linecap="round"/>`),
    circle: face("#ff7a7a", (c) => `<circle cx="12" cy="12" r="5.2" fill="none" stroke="${c}" stroke-width="2.2"/>`),
    square: face("#f09ad8", (c) => `<rect x="7.3" y="7.3" width="9.4" height="9.4" rx="0.8" fill="none" stroke="${c}" stroke-width="2.2"/>`),
    triangle: face("#5fe0b2", (c) => `<path d="M12 6.8l5.6 9.6H6.4z" fill="none" stroke="${c}" stroke-width="2.1" stroke-linejoin="round"/>`),
    dpad: s('<path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z" fill="none" stroke="rgba(255,255,255,0.75)" stroke-width="1.6" stroke-linejoin="round"/>'),
    l1: bumper("L1"), r1: bumper("R1"),
    l1r1: bumper("L1") + bumper("R1"), l2r2: trigger("L2") + trigger("R2"),
    options: '<svg class="glyph wide" viewBox="0 0 20 24" aria-hidden="true"><rect x="5.5" y="1.5" width="9" height="21" rx="4.5" fill="none" stroke="rgba(238,240,245,0.75)" stroke-width="1.5"/><path class="lit" d="M8.3 9h3.4M8.3 12h3.4M8.3 15h3.4"/></svg>',
    ps: '<span class="glyph-pill">PS</span>',
  };
  G.battery = (pct) => `<svg viewBox="0 0 26 14"><rect x="0.9" y="0.9" width="21.2" height="12.2" rx="3.4" fill="none" stroke="rgba(238,240,245,0.85)" stroke-width="1.4"/><path d="M24.4 5v4" stroke="rgba(238,240,245,0.85)" stroke-width="1.6" stroke-linecap="round"/><path class="${pct <= 20 ? "low" : "lit"}" d="M5 7h${Math.max(0.1, (pct / 100) * 13).toFixed(1)}" stroke-width="5" stroke-linecap="round"/></svg>`;
  // Button artwork per controller family. Actions are positional (SDL maps
  // the bottom face button to "cross" on every pad), so only the art changes.
  const ps = { cross: G.cross, circle: G.circle, square: G.square, triangle: G.triangle, l1: G.l1, r1: G.r1, l1r1: G.l1r1, l2r2: G.l2r2, options: G.options, ps: G.ps };
  const letter = (ch, col) => face(col, (c) => `<text x="12" y="16.2" text-anchor="middle" font-size="11" font-weight="700" font-family="Segoe UI, sans-serif" fill="${c}">${ch}</text>`);
  const pill = (t) => `<span class="glyph-pill">${t}</span>`;
  const key = (t) => `<span class="glyph-pill key">${t}</span>`;
  const FAMILIES = {
    ps5: ps,
    ps4: { ...ps, options: pill("OPT") },
    xbox: { cross: letter("A", "#6fd36f"), circle: letter("B", "#ff6b6b"), square: letter("X", "#6aa8ff"), triangle: letter("Y", "#ffd34d"), l1: pill("LB"), r1: pill("RB"), l1r1: pill("LB") + pill("RB"), l2r2: pill("LT") + pill("RT"), options: pill("≡"), ps: pill("XBOX") },
    switch: { cross: letter("B", "#fff"), circle: letter("A", "#fff"), square: letter("Y", "#fff"), triangle: letter("X", "#fff"), l1: pill("L"), r1: pill("R"), l1r1: pill("L") + pill("R"), l2r2: pill("ZL") + pill("ZR"), options: pill("+"), ps: pill("HOME") },
    keyboard: { cross: key("Enter"), circle: key("Esc"), square: key("S"), triangle: key("T"), l1: key("Q"), r1: key("E"), l1r1: key("Q") + key("E"), l2r2: key("PgUp") + key("PgDn"), options: key("Tab"), ps: key("Home") },
    // A TV's remote: OK, Back and the arrows. No prompt for what it hasn't got.
    remote: { cross: key("OK"), circle: key("Back"), square: key("Hold OK"), triangle: "", l1: "", r1: "", l1r1: "", l2r2: "", options: "", ps: "" },
    generic: { cross: letter("1", "#fff"), circle: letter("2", "#fff"), square: letter("3", "#fff"), triangle: letter("4", "#fff"), l1: pill("L1"), r1: pill("R1"), l1r1: pill("L1") + pill("R1"), l2r2: pill("L2") + pill("R2"), options: pill("START"), ps: pill("HOME") },
  };
  const NAMES = {
    ps5: { cross: "Cross", circle: "Circle", square: "Square", triangle: "Triangle", options: "Options", ps: "PS" },
    ps4: { cross: "Cross", circle: "Circle", square: "Square", triangle: "Triangle", options: "Options", ps: "PS" },
    xbox: { cross: "A", circle: "B", square: "X", triangle: "Y", options: "Menu", ps: "Xbox" },
    switch: { cross: "B", circle: "A", square: "Y", triangle: "X", options: "+", ps: "Home" },
    keyboard: { cross: "Enter", triangle: "T", options: "Tab", ps: "Home" },
    remote: { cross: "OK", circle: "Back", square: "Hold OK", triangle: "Up", options: "Back", ps: "Home" },
    generic: { cross: "bottom button", circle: "right button", square: "left button", triangle: "top button", options: "Start", ps: "Home" },
  };
  G.family = "ps5"; G.style = "outlined";
  // v2.40, Settings > Button hints: the symbol cut out of a filled disc, or the button's name.
  const FACE = ["cross", "circle", "square", "triangle"];
  const restyle = (set) => (G.family === "keyboard" || G.family === "remote" || (G.family === "generic" && G.style === "names") ? set : { ...set, ...Object.fromEntries(FACE.map((k) => [k, G.style === "names" ? pill(NAMES[G.family][k]) : G.style === "filled" ? CUT.get(set[k]) : set[k]])) });
  G.setFamily = (f) => { G.family = FAMILIES[f] ? f : "generic"; Object.assign(G, restyle(FAMILIES[G.family])); };
  G.setStyle = (s) => { G.style = s; G.setFamily(G.family); };
  G.buttonName = (action) => (NAMES[G.family] || NAMES.generic)[action] || action;
  window.GLYPH = G;
})();
