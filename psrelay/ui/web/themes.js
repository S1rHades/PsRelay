// Colours and backgrounds. A colour is a whole set, not only a button colour
// (v2.34): `accent` fills (white text on it is 4.5:1 or better), `light` is
// for lines, `rgb` and `deep` light the animated backgrounds (`glow`: how strongly), and `hue`
// tints the dark page itself. None of them looks like a status: green, amber,
// orange and red stay Good, live, Warning and Error.
(function () {
  const ACCENTS = {
    blue:   { name: "Blue",   accent: "#1670d6", light: "#6ea8f2", rgb: [22, 112, 214], deep: [66, 60, 200], glow: 0.68, dust: "#cfe0ff" }, // the page's own inks
    teal:   { name: "Teal",   accent: "#0b7d84", light: "#6fd0d2", rgb: [16, 150, 158], deep: [20, 90, 170], glow: 0.64, hue: 190 },
    violet: { name: "Violet", accent: "#6a55e0", light: "#b0a4f6", rgb: [116, 92, 236], deep: [176, 60, 190], glow: 0.66, hue: 255 },
    rose:   { name: "Rose",   accent: "#bd3a86", light: "#f09bcb", rgb: [206, 62, 144], deep: [120, 60, 200], glow: 0.62, hue: 318 },
    bronze: { name: "Bronze", accent: "#96601f", light: "#e3c08a", rgb: [196, 136, 62], deep: [150, 78, 60], glow: 0.56, hue: 32 },
    silver: { name: "Silver", accent: "#66707f", light: "#c9d1dd", rgb: [140, 152, 172], deep: [84, 98, 124], glow: 0.5, hue: 215, sat: 0.35 },
  };
  // "animated" is Waves, the original; its key stays so saved choices do too.
  const BACKGROUNDS = {
    animated: { name: "Waves" },
    glow:     { name: "Glow" },
    tide:     { name: "Tide" },
    shapes:   { name: "Big shapes" },
    ripples:  { name: "Ripples" },
    signal:   { name: "Signal" },
    chip:     { name: "Chip", scene: true },
    joystick: { name: "Joystick", scene: true },
    coil:     { name: "Coil", scene: true },
    black:    { name: "Black", still: true },
  };
  // Retired choices (v2.13, v2.34) fall back to the nearest one left; a still
  // background stays still.
  const RETIRED_ACCENTS = { green: "teal", orange: "bronze", red: "rose", purple: "violet", pink: "rose" };
  const accentOf = (cfg) => { const k = (cfg && cfg.accent) || "blue"; return ACCENTS[k] ? k : RETIRED_ACCENTS[k] || "blue"; };
  const backgroundOf = (cfg) => { const k = (cfg && cfg.background) || "animated"; return BACKGROUNDS[k] ? k : "black"; };
  // style.css's --ink-0 to --ink-4 as saturation and lightness, for the other hues.
  const INKS = [[26, 3.7], [27, 5.9], [23, 9.2], [21, 12.9], [22, 17.5]];
  const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  let cur = ACCENTS.blue, bg = "animated";
  const ink = (i) => (cur.hue == null ? "#0b0d13" : `hsl(${cur.hue}, ${INKS[i][0] * (cur.sat || 1)}%, ${INKS[i][1]}%)`);

  function apply(cfg) {
    const a = cur = ACCENTS[accentOf(cfg)];
    bg = backgroundOf(cfg);
    const r = document.documentElement.style;
    r.setProperty("--accent", a.accent);
    r.setProperty("--accent-2", a.light);
    r.setProperty("--accent-glow", `rgba(${a.rgb.join(",")},0.55)`);
    r.setProperty("--accent-rgb", a.rgb.join(","));
    INKS.forEach((_, i) => (a.hue == null ? r.removeProperty(`--ink-${i}`) : r.setProperty(`--ink-${i}`, ink(i))));
    const b = document.body;
    Object.keys(BACKGROUNDS).forEach((k) => b.classList.remove(`bgart-${k}`));
    b.classList.add(`bgart-${bg}`);
    b.classList.toggle("bg-still", !!BACKGROUNDS[bg].still);
    b.classList.toggle("bg-3d", !!BACKGROUNDS[bg].scene);
    // v1.92 (field guide: WCAG 2.3.3, motion): Settings > PSRelay > Reduce
    // motion, for TVs and PCs whose system setting isn't reachable or isn't set.
    b.classList.toggle("reduce-motion", !!(cfg && cfg.reduce_motion));
    if (window.AMBIENT) { AMBIENT.stop(); AMBIENT.start(); }
    icon = APP_ICONS.includes(cfg && cfg.app_icon) ? cfg.app_icon : "blueprint";
    document.querySelectorAll("img.mark").forEach((img) => { if (!img.dataset.drawing) img.src = `logo-${icon}.svg`; });
  }

  // v2.36: the S mark, from one point to another. Settings > Appearance >
  // App icon picks the finish; Draw-on (1.4 s: the light runs along the S to
  // the far end) plays on the top-bar mark once at start and on the launch
  // screen when connecting starts. It's a few SVG strokes in an <img>, done
  // before any stream; Reduce motion shows the finished mark instead.
  const APP_ICONS = ["blueprint", "midnight", "paper"];
  let icon = "blueprint";
  function drawOn(img) {
    if (!img) return;
    const still = document.body.classList.contains("reduce-motion") || (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
    if (still) { img.src = `logo-${icon}.svg`; return; }
    img.dataset.drawing = "1";
    img.src = `logo-${icon}-draw.svg?t=${Date.now()}`; // a new URL restarts it
    clearTimeout(img._drawT); // a second Draw-on within 1.6 s restarts the clock instead of being cut short
    img._drawT = setTimeout(() => { delete img.dataset.drawing; img.src = `logo-${icon}.svg`; }, 1600);
  }
  window.THEME = { ACCENTS, BACKGROUNDS, APP_ICONS, apply, drawOn, icon: () => icon, accentOf, backgroundOf,
    key: () => Object.keys(ACCENTS).find((k) => ACCENTS[k] === cur), background: () => bg, rgb: () => cur.rgb, deep: () => cur.deep, light: () => hex(cur.light), glow: () => cur.glow, ink: () => ink(1), dust: () => cur.dust || cur.light };
})();
