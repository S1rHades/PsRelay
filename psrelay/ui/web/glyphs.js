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
    l2r2: '<span class="glyph-pill">L2</span><span class="glyph-pill">R2</span>',
    options: '<span class="glyph-pill">≡</span>',
    ps: '<span class="glyph-pill">PS</span>',
    gear: '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.7"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>',
    // Original stylised console tower (not Sony artwork): dark core, light side plates, status light.
    console: '<svg viewBox="0 0 120 120" fill="none"><defs><linearGradient id="cp" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#c9d3e8"/></linearGradient><linearGradient id="cc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b2540"/><stop offset="1" stop-color="#0b1020"/></linearGradient></defs><path d="M38 14c-9 0-14 6-14 14v64c0 8 5 14 14 14h8V14z" fill="url(#cp)"/><rect x="48" y="16" width="24" height="88" rx="5" fill="url(#cc)" stroke="rgba(255,255,255,0.18)"/><path d="M82 14h0c9 0 14 6 14 14v64c0 8-5 14-14 14h-8V14z" fill="url(#cp)"/><rect x="54" y="24" width="12" height="2.5" rx="1.25" fill="#5b8cff"/><rect x="54" y="24" width="12" height="2.5" rx="1.25" fill="#5b8cff" opacity=".6" filter="blur(2px)"/></svg>',
  };
  G.expand = '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>';
  G.collapse = '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/></svg>';
  G.play = '<svg viewBox="0 0 24 24"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.4-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z" fill="currentColor"/></svg>';
  G.signal = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M2.5 9a14 14 0 0 1 19 0"/><path d="M5.5 12.5a9.5 9.5 0 0 1 13 0"/><path d="M8.7 16a5 5 0 0 1 6.6 0"/><circle cx="12" cy="19.3" r="1.2" fill="currentColor" stroke="none"/></svg>';
  // Original controller silhouette for notifications (not Sony artwork).
  G.pad = '<svg viewBox="0 0 48 32" fill="none"><path d="M14 4h20c6 0 9.5 4 11 10l2 9c1 4.5-1.5 7.5-5 7.5-2.5 0-4-1.5-5.5-4L34 23H14l-2.5 3.5c-1.5 2.5-3 4-5.5 4-3.5 0-6-3-5-7.5l2-9C4.5 8 8 4 14 4z" fill="url(#padg)" stroke="rgba(255,255,255,.35)"/><defs><linearGradient id="padg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f4f7ff"/><stop offset="1" stop-color="#c3cde3"/></linearGradient></defs><path d="M11 13.5h6M14 10.5v6" stroke="#1b2540" stroke-width="2" stroke-linecap="round"/><circle cx="34" cy="10.8" r="1.6" fill="#1b2540"/><circle cx="37.6" cy="14" r="1.6" fill="#1b2540"/><circle cx="30.4" cy="14" r="1.6" fill="#1b2540"/><circle cx="34" cy="17.2" r="1.6" fill="#1b2540"/><rect x="19" y="6.5" width="10" height="5" rx="1.5" fill="#1b2540" opacity=".25"/></svg>';
  G.battery = (pct, wired) => {
    const w = pct == null ? 0 : Math.max(2, Math.round((pct / 100) * 18));
    const col = pct != null && pct <= 20 ? "#ff6b6b" : "#fff";
    return `<svg viewBox="0 0 26 14"><rect x="0.75" y="0.75" width="21.5" height="12.5" rx="3" fill="none" stroke="rgba(255,255,255,0.8)" stroke-width="1.5"/><rect x="23" y="4.5" width="2.2" height="5" rx="1" fill="rgba(255,255,255,0.8)"/><rect x="2.5" y="2.5" width="${w}" height="9" rx="1.5" fill="${col}"/>${wired ? '<path d="M12 2.5l-3 5h3l-1 4 3.5-5.5h-3l1-3.5z" fill="#0b1020"/>' : ""}</svg>`;
  };
  // Button artwork per controller family. Actions are positional (SDL maps
  // the bottom face button to "cross" on every pad), so only the art changes.
  const ps = { cross: G.cross, circle: G.circle, square: G.square, triangle: G.triangle, l1: G.l1, r1: G.r1, l2r2: G.l2r2, options: G.options, ps: G.ps };
  const letter = (ch, col) => s(ring + `<text x="12" y="16.2" text-anchor="middle" font-size="11" font-weight="700" font-family="Segoe UI, sans-serif" fill="${col}">${ch}</text>`);
  const pill = (t) => `<span class="glyph-pill">${t}</span>`;
  const key = (t) => `<span class="glyph-pill key">${t}</span>`;
  const FAMILIES = {
    ps5: ps,
    ps4: { ...ps, options: pill("OPT") },
    xbox: { cross: letter("A", "#6fd36f"), circle: letter("B", "#ff6b6b"), square: letter("X", "#6aa8ff"), triangle: letter("Y", "#ffd34d"), l1: pill("LB"), r1: pill("RB"), l2r2: pill("LT") + pill("RT"), options: pill("≡"), ps: pill("XBOX") },
    switch: { cross: letter("B", "#fff"), circle: letter("A", "#fff"), square: letter("Y", "#fff"), triangle: letter("X", "#fff"), l1: pill("L"), r1: pill("R"), l2r2: pill("ZL") + pill("ZR"), options: pill("+"), ps: pill("HOME") },
    keyboard: { cross: key("Enter"), circle: key("Esc"), square: key("S"), triangle: key("T"), l1: key("Q"), r1: key("E"), l2r2: key("PgUp") + key("PgDn"), options: key("Tab"), ps: key("Home") },
    generic: { cross: letter("1", "#fff"), circle: letter("2", "#fff"), square: letter("3", "#fff"), triangle: letter("4", "#fff"), l1: pill("L1"), r1: pill("R1"), l2r2: pill("L2") + pill("R2"), options: pill("START"), ps: pill("HOME") },
  };
  const NAMES = {
    ps5: { cross: "Cross", triangle: "Triangle", options: "Options", ps: "PS" },
    ps4: { cross: "Cross", triangle: "Triangle", options: "Options", ps: "PS" },
    xbox: { cross: "A", triangle: "Y", options: "Menu", ps: "Xbox" },
    switch: { cross: "B", triangle: "X", options: "+", ps: "Home" },
    keyboard: { cross: "Enter", triangle: "T", options: "Tab", ps: "Home" },
    generic: { cross: "bottom button", triangle: "top button", options: "Start", ps: "Home" },
  };
  G.family = "ps5";
  G.setFamily = (f) => { G.family = FAMILIES[f] ? f : "generic"; Object.assign(G, FAMILIES[G.family]); };
  G.buttonName = (action) => (NAMES[G.family] || NAMES.generic)[action] || action;
  window.GLYPH = G;
})();
