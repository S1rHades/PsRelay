// Controller glyphs and small icons, drawn as inline SVG (original artwork,
// shape-and-colour only, so no Sony assets ship with PSRelay).
(function () {
  const s = (inner, vb = "0 0 24 24") =>
    `<svg class="glyph" viewBox="${vb}" aria-hidden="true">${inner}</svg>`;
  const ring = '<circle cx="12" cy="12" r="11" fill="rgba(255,255,255,0.08)" stroke="rgba(255,255,255,0.25)" stroke-width="1"/>';
  const G = {
    cross: s(ring + '<path d="M7.6 7.6l8.8 8.8M16.4 7.6l-8.8 8.8" stroke="#8ab4ff" stroke-width="2.2" stroke-linecap="round"/>'),
    circle: s(ring + '<circle cx="12" cy="12" r="5.2" fill="none" stroke="#ff7a7a" stroke-width="2.2"/>'),
    square: s(ring + '<rect x="7.3" y="7.3" width="9.4" height="9.4" rx="0.8" fill="none" stroke="#f09ad8" stroke-width="2.2"/>'),
    triangle: s(ring + '<path d="M12 6.8l5.6 9.6H6.4z" fill="none" stroke="#5fe0b2" stroke-width="2.1" stroke-linejoin="round"/>'),
    dpad: s('<path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z" fill="none" stroke="rgba(255,255,255,0.75)" stroke-width="1.6" stroke-linejoin="round"/>'),
    l1: '<span class="glyph-pill">L1</span>',
    r1: '<span class="glyph-pill">R1</span>',
    options: '<span class="glyph-pill">≡</span>',
    ps: '<span class="glyph-pill">PS</span>',
    gear: '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.7"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
    console: '<svg viewBox="0 0 96 96" fill="none"><path d="M30 10c-6 0-9 4-9 9v58c0 5 3 9 9 9h6V10z" fill="rgba(255,255,255,0.9)"/><path d="M40 12h18v72H40z" fill="rgba(20,30,60,0.95)" stroke="rgba(255,255,255,0.35)"/><path d="M62 10h4c6 0 9 4 9 9v58c0 5-3 9-9 9h-4z" fill="rgba(255,255,255,0.9)"/><path d="M44 20h10" stroke="#5b8cff" stroke-width="2" stroke-linecap="round"/></svg>',
  };
  G.battery = (pct, wired) => {
    const w = pct == null ? 0 : Math.max(2, Math.round((pct / 100) * 18));
    const col = pct != null && pct <= 20 ? "#ff6b6b" : "#fff";
    return `<svg viewBox="0 0 26 14"><rect x="0.75" y="0.75" width="21.5" height="12.5" rx="3" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="1.5"/><rect x="23" y="4.5" width="2.2" height="5" rx="1" fill="rgba(255,255,255,0.8)"/><rect x="2.5" y="2.5" width="${w}" height="9" rx="1.5" fill="${col}"/>${wired ? '<path d="M12 2.5l-3 5h3l-1 4 3.5-5.5h-3l1-3.5z" fill="#0b1020"/>' : ""}</svg>`;
  };
  // Button artwork per controller family. Actions are positional (SDL maps
  // the bottom face button to "cross" on every pad), so only the art changes.
  const ps = { cross: G.cross, circle: G.circle, square: G.square, triangle: G.triangle, l1: G.l1, r1: G.r1, options: G.options, ps: G.ps };
  const letter = (ch, col) => s(ring + `<text x="12" y="16.2" text-anchor="middle" font-size="11" font-weight="700" font-family="Segoe UI, sans-serif" fill="${col}">${ch}</text>`);
  const pill = (t) => `<span class="glyph-pill">${t}</span>`;
  const FAMILIES = {
    ps5: ps,
    ps4: { ...ps, options: pill("OPT") },
    xbox: { cross: letter("A", "#6fd36f"), circle: letter("B", "#ff6b6b"), square: letter("X", "#6aa8ff"), triangle: letter("Y", "#ffd34d"), l1: pill("LB"), r1: pill("RB"), options: pill("≡"), ps: pill("XBOX") },
    switch: { cross: letter("B", "#fff"), circle: letter("A", "#fff"), square: letter("Y", "#fff"), triangle: letter("X", "#fff"), l1: pill("L"), r1: pill("R"), options: pill("+"), ps: pill("HOME") },
    generic: { cross: letter("1", "#fff"), circle: letter("2", "#fff"), square: letter("3", "#fff"), triangle: letter("4", "#fff"), l1: pill("L1"), r1: pill("R1"), options: pill("START"), ps: pill("HOME") },
  };
  const NAMES = {
    ps5: { cross: "Cross", triangle: "Triangle", options: "Options", ps: "PS" },
    ps4: { cross: "Cross", triangle: "Triangle", options: "Options", ps: "PS" },
    xbox: { cross: "A", triangle: "Y", options: "Menu", ps: "Xbox" },
    switch: { cross: "B", triangle: "X", options: "+", ps: "Home" },
    generic: { cross: "bottom button", triangle: "top button", options: "Start", ps: "Home" },
  };
  G.family = "ps5";
  G.setFamily = (f) => { G.family = FAMILIES[f] ? f : "generic"; Object.assign(G, FAMILIES[G.family]); };
  G.buttonName = (action) => (NAMES[G.family] || NAMES.generic)[action] || action;
  window.GLYPH = G;
})();
