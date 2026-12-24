// Why a connection didn't work, as a picture. Each message gets its own: either
// the way to the PS5, lit up to the part that stopped it, or the PS5 (or this
// device) with a sign on it. When the reason isn't known, the line is simply
// broken in the middle: the picture never blames a part without evidence.
(function () {
  // [what the message says, picture]. First match wins. Both apps' own words.
  const WHY = [
    [/\bVPN\b/, "vpn"],
    [/blocking Remote Play|won.t let Remote Play/i, "blocked"],
    [/busy on your PS5|already using|already in use/i, "busy"],
    [/login PIN/i, "pin"],
    [/don.t agree on|version mismatch/i, "update"],
    [/engine crashed|window froze|stream couldn.t start|graphics driver|vulkan/i, "device"],
    [/refused the connection/i, "refused"],
    [/Remote Play crashed/i, "ps5err"],
    [/PSN servers/i, "psn"],
    [/router or firewall/i, "router"],
    [/didn.t answer|did not answer|couldn.t (reach|find)|isn.t answering|ended the stream|stopped the stream|didn.t start sending/i, "ps5"],
  ];
  const kindOf = (text) => (WHY.find(([re]) => re.test(text || "")) || [0, "line"])[1];

  const SIGN = {
    busy: '<circle cx="0" cy="-12" r="13"/><path d="M-25 27a25 23 0 0 1 50 0"/>',
    blocked: '<rect x="-20" y="-6" width="40" height="30" rx="5"/><path d="M-12 -6V-15a12 12 0 0 1 24 0V-6"/>',
    pin: '<path d="M-22 0h.1M-7.5 0h.1M7.5 0h.1M22 0h.1" stroke-width="11"/>',
    update: '<path d="M0 22V-20M-17 -4L0 -21L17 -4"/>',
    refused: '<path d="M-17 -17L17 17M17 -17L-17 17"/>',
    ps5err: '<path d="M0 -24V6M0 22h.1"/>',
  };
  SIGN.device = SIGN.ps5err;

  // where: "home", "away" or "" (not known): PSN is only drawn when it was used.
  function fail(kind, tv, where, pic = "console-off.svg") {
    if (kind === "psn") where = "away";
    const ps5 = `<image href="${pic}" x="516" y="48" width="276" height="369"/>`;
    const dev = tv ? '<path class="w-body" d="M4 188Q4 178 14 178H146Q156 178 156 188V268Q156 278 146 278H14Q4 278 4 268ZM46 278L40 290M114 278L120 290"/>'
      : '<path class="w-body" d="M22 270V190Q22 180 32 180H128Q138 180 138 190V270M4 270H156L158 277Q158 284 151 284H9Q2 284 2 277Z"/>';
    const text = (x, t, on) => `<text x="${x}" y="336" class="${on ? "on" : ""}">${t}</text>`;
    const nodes = [[80, 80, "", tv ? "This TV" : "This PC"]];
    if (kind === "vpn") nodes.push([270, 50, '<rect class="w-node bad" x="220" y="204" width="100" height="56" rx="16"/><text x="270" y="241" class="on in">VPN</text>', ""]);
    else if (kind !== "line") nodes.push([where === "away" ? 246 : 300, 38, `<g transform="translate(${where === "away" ? 246 : 300} 232)"><path class="w-node${kind === "router" ? " bad" : ""}" d="M-34 -4H34V26H-34ZM-20 -4V-30M20 -4V-30"/><path class="w-node" d="M-18 11h.1M-4 11h.1" stroke-width="6"/></g>`, "Router"]);
    if (where === "away" && kind !== "line" && kind !== "vpn") nodes.push([394, 40, `<g transform="translate(394 232)"><circle class="w-node${kind === "psn" ? " bad" : ""}" r="36"/><text x="0" y="8" class="on in">PSN</text></g>`, ""]);
    nodes.push([590, 46, "", "PS5"]);
    // The part that stopped it: everything before is lit, the way into it is cut.
    const last = nodes.length - 1;
    const cut = { vpn: 2, router: 2, psn: nodes.findIndex((n) => n[2].includes("PSN")) + 1, ps5: last, line: 1 }[kind];
    let ways = "";
    for (let i = 1; i <= last; i++) {
      const a = nodes[i - 1][0] + nodes[i - 1][1] + 12, b = nodes[i][0] - nodes[i][1] - 12, m = (a + b) / 2;
      if (cut === undefined || i < cut) ways += `<path class="w-glow" d="M${a} 232H${b}"/><path class="w-line" d="M${a} 232H${b}"/>`;
      else if (i === cut) ways += `${m - 26 > a ? `<path class="w-line" d="M${a} 232H${m - 26}"/>` : ""}${m + 26 < b ? `<path class="w-dots" d="M${m + 26} 232H${b}"/>` : ""}<path class="w-x" d="M${m - 12} 220l24 24M${m + 12} 220l-24 24"/>`;
      else ways += `<path class="w-dots" d="M${a} 232H${b}"/>`;
    }
    const at = kind === "device" ? [80, 229] : [600, 232];
    const sign = SIGN[kind] ? `<g transform="translate(${at})"><circle class="w-sign" r="${kind === "device" ? 40 : 52}"/><g class="w-mark"${kind === "device" ? ' transform="scale(.75)"' : ""}>${SIGN[kind]}</g></g>` : "";
    return `<svg class="way why" data-why="${kind}" viewBox="0 0 800 440" aria-hidden="true">${ps5}${dev}${ways}${nodes.map((n) => n[2] + (n[3] && n[3] !== "PS5" ? text(n[0], n[3]) : "")).join("")}${sign}</svg>`;
  }

  // The PS5's power button, for "turn it on by hand".
  const power = (pic = "console-off.svg") => `<svg class="way power" viewBox="640 8 520 650" aria-hidden="true"><image href="${pic}" x="672" y="8" width="486" height="650"/><circle class="w-glow2" cx="870" cy="551" r="26"/><circle class="w-ring" cx="870" cy="551" r="26"/><path class="w-ring" d="M842 551H660"/></svg>`;

  window.FAILS = { kindOf, fail, power, KINDS: [...new Set(WHY.map(([, k]) => k)), "line"] };
})();
