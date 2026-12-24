// What your streams add up to (v2.40): the month, home against PSN, records,
// last week, two streams on top of each other, one minute of a graph, and
// where a rough stream likely went wrong. Windows only: a TV keeps no history.
window.STREAMS = function (U) {
  const { esc, startedAt, whenText, fmtMin, gradeCls, gradeBars, minuteCells, nTile, dial } = U;
  const sum = (a, f) => a.reduce((t, x) => t + (f(x) || 0), 0);
  const avg = (a, f) => { const v = a.map(f).filter((x) => x != null); return v.length ? v.reduce((t, x) => t + x, 0) / v.length : null; };
  const good = (x) => x.grade === "Excellent" || x.grade === "Good";
  const dayKey = (d) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;

  // ---- a month of days; back: how many months ago
  function month(list, back) {
    const now = new Date(), first = new Date(now.getFullYear(), now.getMonth() - back, 1), days = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
    const by = {};
    list.forEach((x) => { const d = startedAt(x); if (d) (by[dayKey(d)] = by[dayKey(d)] || []).push(x); });
    const lead = (first.getDay() + 6) % 7, cells = [];
    for (let i = 1; i <= days; i++) {
      const d = new Date(first.getFullYear(), first.getMonth(), i), s = by[dayKey(d)] || [], ahead = d > now;
      const cls = !s.length ? "" : s.filter(good).length * 2 >= s.length ? "ok" : "rough"; // most of the day's streams
      cells.push(`<div class="day ${cls}${dayKey(d) === dayKey(now) ? " today" : ""}${ahead ? " ahead" : ""}" ${ahead ? "" : "data-focus role=\"button\""} data-day="${dayKey(d)}" ${i === 1 ? `style="grid-column:${lead + 1}"` : ""} aria-label="${esc(d.toLocaleDateString(LANG.loc(), { day: "numeric", month: "long" }))}, ${s.length} stream${s.length === 1 ? "" : "s"}">${i}</div>`);
    }
    const names = Array.from({ length: 7 }, (_, i) => new Date(2024, 0, 1 + i).toLocaleDateString(LANG.loc(), { weekday: "short" }));
    return { title: first.toLocaleDateString(LANG.loc(), { month: "long", year: "numeric" }), by,
      html: `<div class="month">${names.map((n) => `<b>${n}</b>`).join("")}${cells.join("")}</div>` };
  }
  function dayPage(key, by) {
    const s = by[key] || [], [y, m, d] = key.split("-").map(Number);
    return `<h2>${new Date(y, m, d).toLocaleDateString(LANG.loc(), { weekday: "long", day: "numeric", month: "long" })}</h2>${!s.length ? '<p class="say">No streams this day.</p>'
      : `<p class="say">${fmtMin(sum(s, (x) => x.played_s))} in ${s.length} stream${s.length === 1 ? "" : "s"}</p><div class="day-list">${s.slice(0, 5).map((x) => `<div><span>${esc(startedAt(x).toLocaleTimeString(LANG.loc(), { hour: "2-digit", minute: "2-digit" }))}</span><span>${fmtMin(x.played_s)}</span><b class="${gradeCls(x.grade)}">${esc(x.grade || "")}</b>${gradeBars(x.grade)}</div>`).join("")}</div>`}`;
  }

  // ---- home against PSN, and the records
  function records(list) {
    const timed = list.filter((x) => x.rtt_ms != null && x.played_s >= 300);
    const long = list.reduce((a, x) => (!a || x.played_s > a.played_s ? x : a), null), quick = timed.reduce((a, x) => (!a || x.rtt_ms < a.rtt_ms ? x : a), null);
    let run = [], best = []; // newest first: streams in a row without a reconnect
    list.forEach((x) => { if (x.reconnects) run = []; else { run.push(x); if (run.length > best.length) best = run.slice(); } });
    return [["Longest stream", long, long && fmtMin(long.played_s).replace(/ min$/, long.played_s >= 3600 ? "" : " min"), 1], ["Quickest response", quick, quick && `${Math.round(quick.rtt_ms)} ms`, quick ? 1 - quick.rtt_ms / 150 : 0],
      ["In a row without a drop", best[0], best.length ? String(best.length) : null, best.length / Math.max(1, list.length)]].filter(([, x]) => x);
  }
  function totals(list) {
    const side = ([route, name]) => {
      const s = list.filter((x) => (x.route === "away") === (route === "away")), ms = avg(s, (x) => x.rtt_ms), h = sum(s, (x) => x.played_s) / 3600, part = s.length ? s.filter(good).length / s.length : 0;
      return `<div class="vs" data-focus role="button" data-route="${route}"><h3>${name}</h3>${!s.length ? "<p>No streams yet</p>" : `<div class="big">${ms == null ? "" : `${Math.round(ms)} <small>ms delay</small>`}</div>
        <p>${(sum(s, (x) => x.reconnects) / Math.max(h, 0.1)).toFixed(1)} drops an hour</p><i class="lane ${part >= 0.5 ? "ok" : "rough"}"><b style="width:${Math.round(part * 100)}%"></b></i><p>Good or better in ${s.filter(good).length} of ${s.length}</p>`}</div>`;
    };
    return `<div class="vs-row">${[["home", "Home network"], ["away", "PSN"]].map(side).join("")}</div><h3>Your records</h3><div class="rec-row">${records(list).map(([n, x, v, p]) =>
      `<div class="rec" data-focus role="button" data-open="${list.indexOf(x)}">${dial(p, "", `<b>${v}</b>`)}<div>${n}<small>${esc(whenText(x, false))}</small></div></div>`).join("")}</div>`;
  }

  // ---- last week, Monday to Sunday
  function week(list) {
    const now = new Date(), mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7)), from = new Date(mon.getFullYear(), mon.getMonth(), mon.getDate() - 7);
    const s = list.filter((x) => { const d = startedAt(x); return d && d >= from && d < mon; });
    if (!s.length) return null;
    const days = Array(7).fill(0); s.forEach((x) => { days[(startedAt(x).getDay() + 6) % 7] += x.played_s; });
    const rank = { Excellent: 4, Good: 3, Fair: 2, Poor: 1 };
    const best = s.reduce((a, x) => (!a || (rank[x.grade] || 0) > (rank[a.grade] || 0) || (x.grade === a.grade && x.played_s > a.played_s) ? x : a), null);
    // One tip: for the part most of the week's rough streams point at.
    const n = {}; s.forEach((x) => { if (x.cause) (n[x.cause.part] = n[x.cause.part] || []).push(x.cause); });
    const top = Object.values(n).sort((a, b) => b.length - a.length)[0];
    return { id: dayKey(mon), monday: now.getDay() === 1, count: s.length, total: sum(s, (x) => x.played_s), days, best, tip: top ? top[0] : null };
  }
  const weekBars = (w) => { const top = Math.max(...w.days); return `<div class="weeks" aria-hidden="true">${w.days.map((d, i) => `<span><i${d ? ` style="height:${Math.max(12, Math.round((d / top) * 100))}%"` : ' class="none"'}></i>${new Date(2024, 0, 1 + i).toLocaleDateString(LANG.loc(), { weekday: "narrow" })}</span>`).join("")}</div>`; };

  // ---- the likely cause, as the way to the PS5 with one part lit orange
  const PART = { device: "This PC", wifi: "Your Wi-Fi", internet: "The internet", home: "PS5's Wi-Fi" };
  function why(sm) {
    const c = sm.cause; if (!c) return "";
    const on = (k) => (c.part === k ? " hot" : ""), away = sm.route === "away";
    const line = (x1, x2, k) => `<path class="${on(k)}" d="M${x1} 40H${x2}"/>`;
    return `<div class="cause"><svg viewBox="0 0 ${away ? 330 : 250} 80" aria-hidden="true"><path class="${on("device")}" d="M14 52V22q0-4 4-4H58q4 0 4 4V52M6 58H70"/>${line(76, 110, "wifi")}
      <path d="M118 52h40v-14h-40ZM126 38V24M150 38V24"/>${away ? `${line(166, 188, "internet")}<path class="${on("internet")}" d="M202 54a12 12 0 0 1 0-24 17 17 0 0 1 32-3 13 13 0 0 1 4 27Z"/>${line(252, 276, "internet")}` : line(166, 196, "home")}
      <g transform="translate(${away ? 284 : 204} 0)"><path d="M4 70L8 12 18 10 16 70ZM30 70L28 10 38 12 40 70ZM18 14L28 14M16 68H30"/></g></svg>
      <div><b>${PART[c.part]}, most likely</b><span>${esc(c.why)}. ${esc(c.tip)}</span></div></div>`;
  }

  // ---- did the setting you changed help? (label: a setting's name and value in words)
  const VERDICT = { better: ["g-good", "Better than the time before"], worse: ["g-fair", "Worse than the time before"], same: ["", "About the same as before"] };
  function helped(sm, label) {
    const c = sm.compared; if (!c) return "";
    const v = VERDICT[c.verdict];
    return `<div class="cause helped"><div><b class="${v[0]}">${v[1]}</b><span>${c.changed.map((x) => esc(label(...x))).join(", ")}. Frames lost a minute: ${c.lost[0]} before, ${c.lost[1]} now.</span></div></div>`;
  }

  // ---- two streams, one over the other, from their first minute
  function over(a, b, h) {
    const v = [a, b].map((x) => ((x.timeline || {}).mbps || []).map((y) => y || 0)), st = [a, b].map((x) => (x.timeline || {}).step_min || 1);
    if (v.some((x) => x.length < 2)) return '<p class="say">One of these has no minute by minute record.</p>';
    const end = Math.max(...v.map((x, i) => (x.length - 1) * st[i])), top = Math.max(5, ...v[0], ...v[1]) * 1.2;
    const pts = (i) => v[i].map((y, k) => `${((k * st[i] / end) * 1000).toFixed(1)},${(h - (y / top) * h).toFixed(1)}`).join(" ");
    return `<div class="s-chart" dir="ltr"><svg class="chart" viewBox="0 0 1000 ${h}" preserveAspectRatio="none" style="height:${h}px" aria-hidden="true"><polyline points="${pts(1)}" class="aim other" vector-effect="non-scaling-stroke"/><polyline points="${pts(0)}" class="line" vector-effect="non-scaling-stroke"/></svg><div class="axis"><span>Start</span><span>${fmtMin(end * 60)}</span></div></div>`;
  }
  function pair(a, b) {
    const val = (f, d = 0) => [a, b].map((x) => { const y = f(x); return y == null ? null : +(+y).toFixed(d); });
    // up: a bigger number is better. The better one is lit.
    const t = (label, [x, y], unit, up) => nTile(label, x == null ? null : `${x}<small> ${unit}</small> <em>${y == null ? "" : `was ${y}`}</em>`, "", x == null || y == null || x === y || up == null ? null : (x > y) === up ? ["good", "Better"] : ["warn", "Worse"]);
    return `<h2 class="two"><span>${esc(whenText(a))}</span> <small>over ${esc(whenText(b))}, dashed</small></h2><p class="say">${esc(a.grade || "")} for ${fmtMin(a.played_s)}, against ${esc(b.grade || "")} for ${fmtMin(b.played_s)}. Bitrate, minute by minute:</p>${over(a, b, 120)}
      <div class="n-tiles">${t("Frame rate", val((x) => x.fps_avg, 1), "fps", true)}${t("Delay", val((x) => x.rtt_ms), "ms", false)}${t("Bitrate", val((x) => x.mbps_avg, 1), "Mbps")}${t("Reconnects", val((x) => x.reconnects || 0), "", false)}</div>`;
  }

  // ---- one minute of a graph. at: which point; null hides it.
  function minutes(sm) {
    const tl = sm.timeline || {}, n = (tl.mbps || []).length, cells = minuteCells(sm);
    if (n < 2) return null;
    const cost = (i) => (cells[i] === "bad" ? 1e6 : 0) + (tl.lost[i] || 0) * 10 + (tl.fps[i] == null ? 0 : ((sm.fps_target || 60) - tl.fps[i]) * 5) - (tl.mbps[i] || 0) / 10;
    let worst = 0, best = 0;
    for (let i = 1; i < n; i++) if (cells[i] !== "none") { if (cost(i) > cost(worst)) worst = i; if (cost(i) < cost(best)) best = i; }
    return { n, worst, best };
  }
  function showMinute(chart, sm, at) {
    let m = chart.querySelector(".minute");
    if (at == null) { if (m) m.remove(); return; }
    if (!m) { chart.insertAdjacentHTML("beforeend", '<div class="minute" role="status"><i></i><div></div></div>'); m = chart.querySelector(".minute"); }
    const tl = sm.timeline, k = tl.step_min || 1, { n, worst, best } = minutes(sm), x = (at / (n - 1)) * 100, a = at * k + 1, num = (v, u) => (v == null ? "" : `<span>${v} ${u}</span>`);
    m.firstChild.style.left = `${x}%`; m.lastChild.style.left = `${Math.min(82, Math.max(18, x))}%`;
    m.lastChild.innerHTML = `<b>${k > 1 ? `Minute ${a} to ${a + k - 1}` : `Minute ${a}`}${at === worst ? ", the worst" : at === best ? ", the best" : ""}</b>${num(tl.fps[at], "fps")}${num(tl.mbps[at], "Mbps")}${num(tl.rtt[at], "ms")}${num(tl.lost[at], "lost")}`;
  }
  return { month, dayPage, totals, week, weekBars, why, helped, pair, minutes, showMinute };
};
