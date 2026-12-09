// Colour themes and backgrounds. Blue + Animated is the default (PSRelay's
// original look). Still backgrounds are pure CSS gradients (original art, no
// image files) and switch the animated background off entirely, so they cost
// nothing at all.
(function () {
  const ACCENTS = {
    blue:   { name: "Blue",   accent: "#2f6bff", light: "#8fb4ff", rgb: [80, 140, 255] },
    purple: { name: "Purple", accent: "#7c5cff", light: "#b9a8ff", rgb: [140, 110, 255] },
    teal:   { name: "Teal",   accent: "#0fb5a8", light: "#7fe3d9", rgb: [40, 200, 190] },
    green:  { name: "Green",  accent: "#22b35e", light: "#86e3a9", rgb: [60, 200, 120] },
    orange: { name: "Orange", accent: "#f2711c", light: "#ffb27a", rgb: [255, 140, 60] },
    red:    { name: "Red",    accent: "#e5484d", light: "#ff9a9d", rgb: [240, 90, 95] },
    pink:   { name: "Pink",   accent: "#e0479e", light: "#f7a1d0", rgb: [240, 100, 180] },
    silver: { name: "Silver", accent: "#8b95a7", light: "#d3d9e3", rgb: [190, 200, 215] },
  };
  const BACKGROUNDS = {
    animated: { name: "Animated", still: false },
    midnight: { name: "Midnight", still: true },
    aurora:   { name: "Aurora",   still: true },
    nebula:   { name: "Nebula",   still: true },
    dusk:     { name: "Dusk",     still: true },
    ocean:    { name: "Ocean",    still: true },
    carbon:   { name: "Carbon",   still: true },
    black:    { name: "Black",    still: true },
  };
  let rgb = ACCENTS.blue.rgb;

  function apply(cfg) {
    const a = ACCENTS[(cfg && cfg.accent) || "blue"] || ACCENTS.blue;
    const bgKey = BACKGROUNDS[(cfg && cfg.background) || "animated"] ? cfg.background || "animated" : "animated";
    const r = document.documentElement.style;
    r.setProperty("--accent", a.accent);
    r.setProperty("--accent-2", a.light);
    r.setProperty("--accent-glow", `rgba(${a.rgb.join(",")},0.55)`);
    r.setProperty("--accent-rgb", a.rgb.join(","));
    rgb = a.rgb;
    const b = document.body;
    Object.keys(BACKGROUNDS).forEach((k) => b.classList.remove(`bgart-${k}`));
    b.classList.add(`bgart-${bgKey}`);
    b.classList.toggle("bg-still", BACKGROUNDS[bgKey].still);
    // v1.92 (field guide: WCAG 2.3.3, motion): Settings > Appearance > Reduce
    // motion, for TVs and PCs whose system setting isn't reachable or isn't set.
    b.classList.toggle("reduce-motion", !!(cfg && cfg.reduce_motion));
    if (window.AMBIENT) { AMBIENT.stop(); if (!BACKGROUNDS[bgKey].still) AMBIENT.start(); }
  }
  window.THEME = { ACCENTS, BACKGROUNDS, apply, rgb: () => rgb };
})();
