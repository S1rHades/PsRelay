// Writes engine/cc_symbols.h: the menus' symbols (psrelay/ui/web/symbols.js) as
// short lines, so the Control Center draws the same ones. Run it after changing
// one of them: node scripts/cc_symbols.mjs
// (tests/test_control_center.py checks the file is up to date.)
import { readFileSync, writeFileSync } from "node:fs";
const root = new URL("..", import.meta.url), window = {};
new Function("window", readFileSync(new URL("psrelay/ui/web/symbols.js", root), "utf8"))(window);
const speaker = '<path d="M3.5 9.5v5h3.6l4.9 4v-13l-4.9 4z"/>';
// The Control Center's names for them; a string of its own where the menus have none.
const NAMES = {
  play: "resume", refresh: "refresh", stats: "overlay", wifi: "wifi_mode", shield: "recovery", fullscreen: "fullscreen",
  power: "power", mic: "mic", timer: "timer", flag: "mark", sound: "sound", quality: "preset", volume: "volume",
  frames: "fps", clock: "latency_test", rate: "bitrate_mbps",
  mute: [speaker, '<path d="M15.5 9.5l5 5M20.5 9.5l-5 5"/>'],
  lost: ['<path d="M12 3.5l9 16.5H3z"/>', '<path d="M12 10v4.500M12 17.300h.01"/>'],
  battery: ['<rect x="2.500" y="7.500" width="16.500" height="9" rx="2"/><path d="M21.500 10.500v3"/>', '<path d="M6 10.500v3M9.500 10.500v3"/>'],
  cross: ["", '<path d="M5 5l14 14M19 5L5 19"/>'], circle: ["", '<circle cx="12" cy="12" r="8"/>'],
  lr: ["", '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6"/>'],
};

const num = (s, k, d = 0) => { const m = s.match(new RegExp(`\\b${k}="([^"]*)"`)); return m ? +m[1] : d; };
const TAU = Math.PI * 2;
// A curve as straight pieces of about `seg` units.
const bend = (out, f, len, seg = 1.3) => { const n = Math.max(2, Math.ceil(len / seg)); for (let i = 1; i <= n; i++) out.push(f(i / n)); };
const dist = (...p) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q[0] - p[i][0], q[1] - p[i][1]), 0);

function arc(out, [x0, y0], rx, ry, large, sweep, [x1, y1]) { // the symbols never turn an ellipse
  const dx = (x0 - x1) / 2, dy = (y0 - y1) / 2, k = (dx / rx) ** 2 + (dy / ry) ** 2;
  if (k > 1) { rx *= Math.sqrt(k); ry *= Math.sqrt(k); }
  const q = Math.sqrt(Math.max(0, (rx * ry) ** 2 / ((rx * dy) ** 2 + (ry * dx) ** 2) - 1)) * (large === sweep ? -1 : 1);
  const cx = q * rx * dy / ry + (x0 + x1) / 2, cy = -q * ry * dx / rx + (y0 + y1) / 2;
  const a = Math.atan2((y0 - cy) / ry, (x0 - cx) / rx);
  let d = Math.atan2((y1 - cy) / ry, (x1 - cx) / rx) - a;
  if (sweep && d < 0) d += TAU; else if (!sweep && d > 0) d -= TAU;
  bend(out, (t) => [cx + rx * Math.cos(a + d * t), cy + ry * Math.sin(a + d * t)], Math.abs(d) * Math.max(rx, ry));
}

function path(d) {
  const lines = []; let line, at = [0, 0], start = at, last = null, cmd = "";
  const t = d.match(/[a-zA-Z]|-?(?:\d+\.?\d*|\.\d+)/g); let i = 0;
  const flag = () => { // "1 0" and "10" are both two flags
    const v = t[i]; if (v.length > 1) { t[i] = v.slice(1); return +v[0]; } i++; return +v; };
  while (i < t.length) {
    if (/[a-zA-Z]/.test(t[i])) cmd = t[i++];
    const c = cmd.toUpperCase(), rel = cmd !== c, n = () => +t[i++];
    const pt = () => { const x = n(), y = n(); return rel ? [at[0] + x, at[1] + y] : [x, y]; };
    if (c === "Z") { line.push(start); at = start; last = null; continue; }
    if (c === "M") { at = start = pt(); line = [at]; lines.push(line); cmd = rel ? "l" : "L"; last = null; continue; }
    if (line.length && line[line.length - 1] === start && line.length > 1) { line = [at]; lines.push(line); }
    if (c === "L") { at = pt(); line.push(at); last = null; }
    else if (c === "H") { const x = n(); at = [rel ? at[0] + x : x, at[1]]; line.push(at); last = null; }
    else if (c === "V") { const y = n(); at = [at[0], rel ? at[1] + y : y]; line.push(at); last = null; }
    else if (c === "C" || c === "S") {
      const p0 = at, p1 = c === "C" ? pt() : last ? [2 * at[0] - last[0], 2 * at[1] - last[1]] : at, p2 = pt(), p3 = pt();
      bend(line, (u) => [0, 1].map((k) => (1 - u) ** 3 * p0[k] + 3 * u * (1 - u) ** 2 * p1[k] + 3 * u * u * (1 - u) * p2[k] + u ** 3 * p3[k]), dist(p0, p1, p2, p3));
      last = p2; at = p3;
    } else if (c === "Q") {
      const p0 = at, p1 = pt(), p2 = pt();
      bend(line, (u) => [0, 1].map((k) => (1 - u) ** 2 * p0[k] + 2 * u * (1 - u) * p1[k] + u * u * p2[k]), dist(p0, p1, p2));
      at = p2; last = null;
    } else if (c === "A") {
      const rx = n(), ry = n(); n(); const large = flag(), sweep = flag(), p = pt();
      arc(line, at, rx, ry, large, sweep, p); at = p; last = null;
    } else throw new Error(`path command ${cmd}`);
  }
  return lines;
}

function lines(svg) {
  const out = [];
  for (const [, tag, attrs] of svg.matchAll(/<(path|rect|circle)\b([^>]*)>/g)) {
    const half = /opacity=/.test(attrs) ? 2 : 0;
    let got;
    if (tag === "path") got = path(attrs.match(/\bd="([^"]*)"/)[1]);
    else if (tag === "circle") {
      const cx = num(attrs, "cx"), cy = num(attrs, "cy"), r = num(attrs, "r");
      got = path(`M${cx - r} ${cy}A${r} ${r} 0 1 1 ${cx + r} ${cy}A${r} ${r} 0 1 1 ${cx - r} ${cy}`);
    } else {
      const x = num(attrs, "x"), y = num(attrs, "y"), w = num(attrs, "width"), h = num(attrs, "height"), r = Math.min(num(attrs, "rx"), w / 2, h / 2);
      got = path(`M${x + r} ${y}H${x + w - r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h - r}A${r} ${r} 0 0 1 ${x + w - r} ${y + h}H${x + r}A${r} ${r} 0 0 1 ${x} ${y + h - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}`);
    }
    for (const l of got) out.push([half, l]);
  }
  return out;
}

const pts = [], index = [];
for (const [name, from] of Object.entries(NAMES)) {
  let parts = from;
  if (typeof from === "string") {
    const svg = window.SYM(from), cut = svg.indexOf('<g class="lit-part">');
    if (cut < 0) throw new Error(`no symbol ${from}`);
    parts = [svg.slice(svg.indexOf(">") + 1, cut), svg.slice(cut)];
  }
  const first = pts.length;
  parts.forEach((p, lit) => { for (const [half, l] of lines(p)) l.forEach(([x, y], i) => pts.push([Math.round(x * 100), Math.round(y * 100), i ? lit | half : -1])); });
  index.push(`\t{L"${name}", ${first}, ${pts.length - first}},`);
}
let body = "";
for (let i = 0; i < pts.length; i += 10) body += "\t" + pts.slice(i, i + 10).map((p) => `{${p.join(", ")}}`).join(", ") + ",\n";
writeFileSync(new URL(process.argv[2] || "engine/cc_symbols.h", process.argv[2] ? `file://${process.cwd()}/` : root), `// Made by scripts/cc_symbols.mjs from the menus' symbols: change them there.
// Each point is x and y in hundredths of a 24 x 24 box, and how the line from
// the point before is drawn: -1 not at all (a new line starts), else bit 0 the
// part in the light's colour, bit 1 half as strong.
static const short cc_symbol_points[][3] = {
${body}};
static const struct { const wchar_t *name; int first, n; } cc_symbols[] = {
${index.join("\n")}
};
`);
