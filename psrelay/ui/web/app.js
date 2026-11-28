// PSRelay main window.
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  let api = null;
  const S = { cfg: null, registered: [], chiakiFound: "", tab: "consoles", found: {}, focusIndex: 0, connecting: false, update: { status: "idle" }, updateToasted: false };

  // ------------------------------------------------------------------ chrome
  $("#gear-icon").innerHTML = GLYPH.gear;
  $("#gear-icon").setAttribute("data-focus", "");
  NAV.promptsEl = $("#prompts");

  function tickClock() {
    const d = new Date();
    $("#clock").textContent = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    setTimeout(tickClock, (60 - d.getSeconds()) * 1000 + 50);
  }
  tickClock();

  let toastTimer = 0;
  function toast(text, level = "info", ms = 2200) {
    const t = $("#toast");
    t.textContent = text; t.className = `toast show ${level}`;
    clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.className = "toast"), ms);
  }

  // ------------------------------------------------------- controller type
  const FAMILY_LABEL = { ps5: "DualSense", ps4: "DualShock 4", xbox: "Xbox controller", switch: "Switch controller", generic: "Controller" };
  let lastPad = null;
  function setController(info) {
    if (!info) return;
    const fam = info.family || "generic";
    if (info.connected) GLYPH.setFamily(fam);
    $("#battery").title = info.connected ? `${info.name || FAMILY_LABEL[fam]} connected` : "No controller";
    const key = info.connected ? info.name : null;
    if (lastPad !== null && key !== lastPad) toast(info.connected ? `${FAMILY_LABEL[fam]} connected. Button prompts updated.` : "Controller disconnected");
    lastPad = key;
    NAV.renderPrompts();
    const m = $("#modal-check"); if (m.classList.contains("show")) NAV.renderPrompts();
  }

  // There is one screen (Consoles); everything else lives under the gear.
  function showTab() {
    const first = $(`#card-${S.focusIndex}`) || $(".card");
    if (first && !NAV.top().focused) NAV.setFocus(first, { instant: true });
  }

  // ------------------------------------------------------------ consoles
  function renderConsoles() {
    const cons = S.cfg.consoles;
    $("#carousel").innerHTML =
      cons.map((c, i) => {
        const f = S.found[c.host];
        const status = f ? (f.awake ? ["good", "On"] : ["warn", "Rest mode"]) : ["", "Not found yet"];
        return `<div class="card" id="card-${i}" data-focus data-index="${i}" data-down="#btn-connect">
          <div class="console-art">${GLYPH.console}</div>
          <div><div class="name">${esc(c.name)}</div><div class="sub"><span class="dot ${status[0]}"></span>${status[1]}</div></div>
        </div>`;
      }).join("") +
      `<div class="card add" id="card-add" data-focus data-index="add" data-down="#btn-connect"><div class="plus">+</div><div class="name">Add Console</div></div>`;
    $("#carousel").querySelectorAll(".card").forEach((card) => card.addEventListener("confirm", () => {
      card.dataset.index === "add" ? openAdd() : connect(+card.dataset.index);
    }));
    const target = $(`#card-${Math.min(S.focusIndex, cons.length - 1)}`) || $("#card-add");
    if (S.tab === "consoles" && NAV.top() === base) NAV.setFocus(target, { instant: true });
    updateHero(target);
  }

  function updateHero(card) {
    if (!card || !card.classList.contains("card")) return;
    const isAdd = card.dataset.index === "add";
    const c = isAdd ? null : S.cfg.consoles[+card.dataset.index];
    if (!isAdd) S.focusIndex = +card.dataset.index;
    if (isAdd) {
      $("#hero-name").textContent = S.cfg.consoles.length ? "Add a console" : "Welcome to PSRelay";
      $("#hero-meta").innerHTML = S.cfg.consoles.length
        ? "<span>Stream from another PS5 on your network.</span>"
        : "<span>Add your PS5 to start streaming. You'll need it on and on the same network.</span>";
      $("#hero-actions").innerHTML = `<span class="btn primary" id="btn-connect" data-focus data-up="#card-add">Add Console</span>`;
      $("#btn-connect").addEventListener("confirm", openAdd);
    } else {
      const f = S.found[c.host];
      const s = S.cfg.stream;
      $("#hero-name").textContent = c.name;
      $("#hero-meta").innerHTML = `<span>${esc(c.host)}</span><span>·</span><span>${s.resolution}p ${s.fps}fps · ${s.bitrate_mbps} Mbps · ${codecLabel(s.codec)}</span>${f && !f.awake ? "<span>· In rest mode</span>" : ""}`;
      $("#hero-actions").innerHTML = `<span class="btn primary" id="btn-connect" data-focus data-up="#card-${card.dataset.index}">${S.connecting ? "Resume Stream" : "Connect"}</span>`;
      $("#btn-connect").addEventListener("confirm", () => connect(+card.dataset.index));
    }
  }

  const base = {
    root: $(".app"),
    // PS5 conventions: Triangle opens Settings from anywhere on the home
    // screen; Options opens the focused item's own menu.
    prompts: (el) => {
      const onConsole = el && el.classList.contains("card") && el.dataset.index !== "add";
      if (el && el.id === "gear-icon") return [["cross", "Open Settings"], ["circle", "Back"]];
      return [["cross", el && el.dataset.index === "add" ? "Add" : "Connect"], ...(onConsole ? [["options", "Options"]] : []), ["triangle", "Settings"]];
    },
    onFocus: (el) => { if (el.classList.contains("card")) updateHero(el); },
    // Circle on the gear returns to the console you were on.
    onBack: () => { const f = NAV.top().focused; if (f && f.id === "gear-icon") NAV.setFocus($(`#card-${S.focusIndex}`) || $("#card-add")); },
    onAction: (a, el) => {
      // PS5: Triangle jumps focus to the Settings gear; Cross then opens it.
      if (a === "triangle") { NAV.setFocus($("#gear-icon")); return true; }
      if (a === "options" && el && el.classList.contains("card") && el.dataset.index !== "add") { openOptions(+el.dataset.index); return true; }
      return false;
    },
  };
  $("#gear-icon").addEventListener("confirm", () => openSettings());

  // ------------------------------------------------------- stream settings
  const codecLabel = (c) => ({ h264: "H.264", h265: "HEVC", h265_hdr: "HEVC HDR" })[c] || c;
  const STREAM_ROWS = [
    { key: "bitrate_mbps", label: "Bitrate", help: "Locked rate. Lower it if you see blocky frames or drop-outs on Wi-Fi.", kind: "range", min: 15, max: 50, step: 5, fmt: (v) => `${v} Mbps` },
    { key: "resolution", label: "Resolution", help: "1080p needs a PS5. 720p is steadier on weak Wi-Fi.", kind: "seg", options: [[720, "720p"], [1080, "1080p"]] },
    { key: "fps", label: "Frame rate", help: "60 fps for smooth motion; 30 fps halves the bandwidth.", kind: "seg", options: [[30, "30"], [60, "60"]] },
    { key: "codec", label: "Video codec", help: "HEVC gives a sharper picture at the same bitrate. HDR needs an HDR display.", kind: "seg", options: [["h264", "H.264"], ["h265", "HEVC"], ["h265_hdr", "HEVC HDR"]] },
  ];
  const ADV_ROWS = [
    { group: "stream", key: "hw_decoder", label: "Video decoder", help: "D3D11VA decodes on your GPU (fastest). Software is a fallback for driver problems.", kind: "seg", options: [["d3d11va", "D3D11VA"], ["auto", "Auto"], ["none", "Software"]] },
    { group: "stream", key: "mtu", label: "Network MTU", help: "Lower (e.g. 1450) stops packet fragmentation on some routers or VPNs. Needs admin; resets on reboot.", kind: "range", values: [null, 1400, 1410, 1420, 1430, 1440, 1450, 1460, 1470, 1480, 1490, 1500], fmt: (v) => (v == null ? "Auto" : String(v)) },
    { group: "watchdog", key: "stall_timeout_s", label: "Stall detection", help: "Reconnect when no video arrives for this long.", kind: "range", min: 2, max: 10, step: 1, fmt: (v) => `${v} s` },
    { group: "watchdog", key: "handshake_timeout_s", label: "Connection timeout", help: "How long to wait for the console to start streaming (waking from rest takes longer).", kind: "range", min: 10, max: 60, step: 5, fmt: (v) => `${v} s` },
    { group: "watchdog", key: "max_recoveries", label: "Auto-reconnect attempts", help: "Within two minutes, before PSRelay stops trying.", kind: "range", min: 0, max: 5, step: 1, fmt: (v) => (v ? String(v) : "Off") },
    { group: "root", key: "chiaki_path", label: "chiaki-ng", help: "", kind: "text" },
    { group: "update", key: "software_update", label: "Software update", help: "", kind: "update" },
    { group: "update", key: "update_access", label: "Update access", help: "", kind: "token" },
    { group: "action", key: "reset", label: "Restore defaults", help: "Stream quality and recovery settings go back to PSRelay's defaults.", kind: "action" },
  ];

  function getVal(row) {
    if (row.group === "watchdog") return S.cfg.watchdog[row.key];
    if (row.group === "root") return S.cfg[row.key];
    return S.cfg.stream[row.key];
  }
  function setVal(row, v) {
    if (row.group === "watchdog") S.cfg.watchdog[row.key] = v;
    else if (row.group === "root") S.cfg[row.key] = v;
    else S.cfg.stream[row.key] = v;
    save(row.group === "root" ? { chiaki_path: v } : null);
  }

  function rowHtml(row, i, prefix) {
    const v = getVal(row);
    let value = "";
    if (row.kind === "range") {
      const txt = row.fmt(v);
      const pct = row.values ? row.values.indexOf(v) / (row.values.length - 1) : (v - row.min) / (row.max - row.min);
      value = `<span class="chev">‹</span>${row.key === "bitrate_mbps" ? `<span class="meter"><i style="transform:scaleX(${Math.max(0.02, pct)})"></i></span>` : ""}<span style="min-width:74px;text-align:right">${esc(txt)}</span><span class="chev">›</span>`;
    } else if (row.kind === "seg") {
      value = `<span class="chev">‹</span><span class="seg">${row.options.map(([ov, ol]) => `<span class="${ov === v ? "on" : ""}">${ol}</span>`).join("")}</span><span class="chev">›</span>`;
    } else if (row.kind === "text") {
      value = `<span style="max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(v || (S.chiakiBundled ? "Built in · ready" : S.chiakiFound ? "Installed copy" : "Not found. Select to set"))}</span>`;
    } else if (row.kind === "update") {
      value = `<span>${esc(updateLabel())}</span><span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "token") {
      value = `<span>${S.update.has_token ? "Token saved" : "Not set"}</span><span class="chev" style="opacity:.8">›</span>`;
    } else if (row.kind === "link") {
      value = `<span class="chev" style="opacity:.8">›</span>`;
    }
    let help = row.help;
    if (row.key === "chiaki_path") help = S.chiakiBundled ? "PSRelay's built-in copy is ready. Nothing to install." : S.chiakiFound ? "Using a separately installed chiaki-ng. PSRelay's built-in copy is used when there is one." : "PSRelay couldn't find its built-in chiaki-ng. Re-extract the PSRelay zip, or choose a chiaki.exe folder here.";
    if (row.key === "software_update") help = `You have v${S.update.current || "?"}. PSRelay checks for new versions each time it starts.`;
    if (row.key === "update_access") help = "Only needed while PSRelay's GitHub repository is private: a read-only token lets the updater see new releases.";
    return `<div class="row" data-focus ${row.kind === "range" || row.kind === "seg" ? "data-stepper" : ""} id="${prefix}-${i}">
      <div><div class="label">${row.label}</div>${help ? `<div class="help">${esc(help)}</div>` : ""}</div>
      <div class="value">${value}</div></div>`;
  }

  function step(row, dir) {
    const v = getVal(row);
    let nv = v;
    if (row.kind === "range" && row.values) {
      const i = Math.max(0, row.values.indexOf(v));
      nv = row.values[Math.min(row.values.length - 1, Math.max(0, i + dir))];
    } else if (row.kind === "range") {
      nv = Math.min(row.max, Math.max(row.min, (Number(v) || row.min) + dir * row.step));
    } else if (row.kind === "seg") {
      const i = row.options.findIndex(([ov]) => ov === v);
      nv = row.options[(i + dir + row.options.length) % row.options.length][0];
    }
    if (nv !== v) { setVal(row, nv); return true; }
    return false;
  }

  function renderList(container, rows, prefix) {
    const focusedId = NAV.top() && NAV.top().focused && NAV.top().focused.id;
    container.innerHTML = rows.map((r, i) => rowHtml(r, i, prefix)).join("") +
      (prefix === "st" ? `<div class="row" data-focus id="st-check"><div><div class="label">Check hardware & Wi-Fi</div><div class="help">Tests your GPU and your connection to the console, then recommends settings. You choose whether to apply them.</div></div><div class="value"><span class="chev" style="opacity:.8">›</span></div></div>` : "");
    rows.forEach((row, i) => {
      const el = container.querySelector(`#${prefix}-${i}`);
      el.addEventListener("step", (e) => { if (step(row, e.detail)) rerender(prefix); });
      el.addEventListener("confirm", async () => {
        if (row.kind === "text") {
          const v = await OSK.open({ layout: "text", value: getVal(row) || "", placeholder: "C:\\Program Files\\chiaki-ng" });
          if (v !== null) { setVal(row, v.trim()); rerender(prefix); }
        } else if (row.kind === "action") {
          resetDefaults();
        } else if (row.kind === "update") {
          openUpdate();
        } else if (row.kind === "token") {
          openToken();
        } else if (row.key === "mtu") {
          const v = await OSK.open({ layout: "pin", value: getVal(row) || "", placeholder: "Auto (leave empty)", max: 4 });
          if (v !== null) { const n = v === "" ? null : Math.max(576, Math.min(1500, +v)); setVal(row, n); rerender(prefix); }
        } else if (step(row, 1)) rerender(prefix);
      });
    });
    const chk = container.querySelector("#st-check");
    if (chk) chk.addEventListener("confirm", openCheck);
    if (focusedId) { const el = container.querySelector(`#${focusedId}`); if (el) NAV.setFocus(el, { instant: true, silent: true }); }
  }
  const pick = (keys) => keys.map((k) => ADV_ROWS.find((r) => r.key === k));
  const NET_ROWS = pick(["hw_decoder", "mtu", "stall_timeout_s", "handshake_timeout_s", "max_recoveries"]);
  const SYS_ROWS = pick(["software_update", "update_access", "reset"]);
  const ENG_ROWS = pick(["chiaki_path"]);
  const LISTS = { st: ["#stream-list", STREAM_ROWS], net: ["#net-list", NET_ROWS], sys: ["#sys-list", SYS_ROWS], eng: ["#eng-list", ENG_ROWS] };
  function rerender(prefix) {
    if (prefix === "adv") { ["net", "sys"].forEach(rerender); renderConsolesPanel(); return; }
    if (prefix === "cons") return renderConsolesPanel();
    const [sel, rows] = LISTS[prefix];
    if ($(sel)) renderList($(sel), rows, prefix);
  }

  let saveTimer = 0;
  function save(extra) {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      const res = await api.save_settings({ stream: S.cfg.stream, watchdog: S.cfg.watchdog, ...(extra || {}) });
      if (!res.ok) return toast(res.error, "warn");
      S.cfg = res.config;
      toast("Saved. Applies to your next stream.");
      updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
    }, 350);
  }
  function resetDefaults() {
    S.cfg.stream = { bitrate_mbps: 30, resolution: 1080, fps: 60, codec: "h265", hw_decoder: "d3d11va", mtu: null };
    S.cfg.watchdog = { ...S.cfg.watchdog, stall_timeout_s: 4, handshake_timeout_s: 25, max_recoveries: 3 };
    save(); rerender("st"); rerender("adv");
  }

  // ------------------------------------------------------- settings page
  let curCat = "streaming";
  const catEl = (c) => $(`.set-cat[data-cat="${c}"]`);
  function showCat(cat) {
    curCat = cat;
    document.querySelectorAll(".set-panel").forEach((p) => (p.hidden = p.dataset.panel !== cat));
    document.querySelectorAll(".set-cat").forEach((c) => c.classList.toggle("current", c.dataset.cat === cat));
    $(".set-panels").scrollTop = 0;
  }
  function firstInPanel() { return $(`.set-panel[data-panel="${curCat}"] [data-focus]`); }

  function renderConsolesPanel() {
    const box = $("#cons-list");
    if (!box || !S.cfg) return;
    const cons = S.cfg.consoles;
    box.innerHTML = cons.map((c, i) => {
      const f = S.found[c.host];
      const pill = f ? (f.awake ? `<span class="badge-pill">On</span>` : `<span class="badge-pill warn">Rest mode</span>`) : "";
      return `<div class="row" data-focus id="cp-${i}"><div><div class="label">${esc(c.name)}</div><div class="help">${esc(c.host)} · paired as “${esc(c.nickname)}”</div></div><div class="value">${pill}<span class="chev" style="opacity:.8">›</span></div></div>`;
    }).join("") +
      `<div class="row" data-focus id="cp-pair"><div><div class="label">Pair a new console</div><div class="help">Find your PS5, link it with the code it shows, done.</div></div><div class="value"><span class="chev" style="opacity:.8">›</span></div></div>` +
      `<div class="section-title" style="margin-top:26px">Streaming engine</div><div class="list" id="eng-list"></div>`;
    cons.forEach((_, i) => $(`#cp-${i}`, box).addEventListener("confirm", () => openOptions(i)));
    $("#cp-pair", box).addEventListener("confirm", openAdd);
    rerender("eng");
  }

  function openSettings(cat) {
    if (NAV.top().root === $("#settings")) return;
    ["st", "net", "sys"].forEach(rerender); renderConsolesPanel();
    showCat(cat || curCat);
    $("#settings").classList.add("show");
    NAV.push({
      root: $("#settings"),
      initial: `.set-cat[data-cat="${curCat}"]`,
      prompts: (el) => el && el.classList.contains("set-cat")
        ? [["cross", "Open"], ["circle", "Back"]]
        : [["dpad", "Change"], ["cross", "Select"], ["circle", "Back"]],
      onFocus: (el) => { if (el.classList.contains("set-cat") && el.dataset.cat !== curCat) showCat(el.dataset.cat); },
      onBack: () => {
        const f = NAV.top().focused;
        if (f && !f.classList.contains("set-cat")) NAV.setFocus(catEl(curCat));
        else closeSettings();
      },
      onAction: (a, el) => {
        if (!el) return false;
        const inNav = el.classList.contains("set-cat");
        if (inNav && (a === "right" || a === "cross")) { const t = firstInPanel(); if (t) NAV.setFocus(t); return true; }
        // Left from a plain row returns to the category list (steppers use Left to change value).
        if (!inNav && a === "left" && el.dataset.stepper === undefined) { NAV.setFocus(catEl(curCat)); return true; }
        return false;
      },
    });
  }
  function closeSettings() {
    $("#settings").classList.remove("show");
    NAV.pop();
    updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
    renderConsoles();
  }
  // Kept for callers elsewhere in this file.
  const openDrawer = () => openSettings();

  // ------------------------------------------------------------ modals
  function openModal(el, layer) {
    $("#modal-scrim").classList.add("show"); el.classList.add("show");
    NAV.push({ root: el, ...layer });
  }
  function closeModal(el) {
    el.classList.remove("show");
    if (!document.querySelector(".modal.show")) $("#modal-scrim").classList.remove("show");
    if (NAV.top() && NAV.top().root === el) NAV.pop();
  }

  function openOptions(index) {
    const c = S.cfg.consoles[index];
    const m = $("#modal-options");
    m.innerHTML = `<h2>${esc(c.name)}</h2><p>${esc(c.host)} · registered in chiaki-ng as “${esc(c.nickname)}”</p>
      <div class="actions"><span class="btn primary" data-focus id="opt-connect">Connect</span><span class="btn danger" data-focus id="opt-remove">Remove</span><span class="btn" data-focus id="opt-cancel">Cancel</span></div>`;
    $("#opt-connect", m).addEventListener("confirm", () => { closeModal(m); connect(index); });
    $("#opt-remove", m).addEventListener("confirm", async () => {
      S.cfg = await api.remove_console(index); S.focusIndex = 0; closeModal(m); renderConsoles(); toast(`Removed ${c.name}`);
    });
    $("#opt-cancel", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Back"]], onBack: () => closeModal(m) });
  }

  // ---- add console (Postel's Law: messy input in, clean values out) ----
  function openAdd() {
    const m = $("#modal-add");
    const A = { host: "", hostErr: "", nickname: S.registered[0] || "", name: "", pin: "", pinMsg: "", found: [] };
    function render() {
      const focusedId = NAV.top().root === m && NAV.top().focused ? NAV.top().focused.id : null;
      const reg = S.registered;
      if (!S.chiakiFound) {
        m.innerHTML = `<h2>Install chiaki-ng first</h2>
          <p>PSRelay streams through <b>chiaki-ng</b>, a free, open-source Remote Play app. It isn't installed on this PC yet.</p>
          <p style="font-size:15px;color:var(--text-2)">1. Choose <b>Get chiaki-ng</b>. Your browser opens its official download page.<br>
          2. Download the Windows installer (<b>chiaki-ng-Win…setup.exe</b>) and install it. Or unzip the portable version into a <b>chiaki-ng</b> folder next to PSRelay.exe.<br>
          3. Come back and choose <b>Check again</b>.</p>
          <div class="actions"><span class="btn primary" data-focus id="ci-get">Get chiaki-ng</span><span class="btn" data-focus id="ci-again">Check Again</span><span class="btn" data-focus id="f-cancel">Cancel</span></div>`;
        $("#ci-get", m).addEventListener("confirm", async () => { await api.open_chiaki_download(); toast("Download page opened in your browser.", "info", 4000); });
        $("#ci-again", m).addEventListener("confirm", async () => {
          const r = await api.refresh_registered(); S.chiakiFound = r.chiaki_found; S.registered = r.registered;
          if (!S.chiakiFound) return toast("Still can't find chiaki-ng. If you put it somewhere unusual, set its folder in Settings → Advanced.", "warn", 6000);
          toast("chiaki-ng found."); A.nickname = S.registered[0] || ""; render(); NAV.setFocus($("[data-focus]", m));
        });
        $("#f-cancel", m).addEventListener("confirm", () => closeModal(m));
        const back = focusedId && $(`#${focusedId}`, m);
        if (back) NAV.setFocus(back, { instant: true, silent: true });
        return;
      }
      m.innerHTML = `<h2>Add a console</h2>
        <p>Turn your PS5 on, connected to the same network as this PC.</p>
        <div class="field" data-focus id="f-host"><div class="flabel">IP address</div><div class="fvalue ${A.host ? "" : "placeholder"}">${esc(A.host || "e.g. 192.168.1.20")}</div></div>
        <div class="ferror">${esc(A.hostErr)}</div>
        <div class="chips">${A.found.map((f, i) => `<span class="chip ${f.host === A.host ? "on" : ""}" data-focus id="fd-${i}">${esc(f.name)} · ${esc(f.host)}${f.awake ? "" : " (rest)"}</span>`).join("")}
          <span class="chip" data-focus id="f-find">Find on my network</span></div>
        <div class="flabel" style="margin-top:16px;color:var(--text-3);font-size:13px">chiaki-ng registration</div>
        ${reg.length
          ? `<div class="chips">${reg.map((n, i) => `<span class="chip ${n === A.nickname ? "on" : ""}" data-focus id="rg-${i}">${esc(n)}</span>`).join("")}<span class="chip" data-focus id="f-refresh">Refresh</span><span class="chip" data-focus id="f-psn">Register another (PSN)</span></div>`
          : `<p style="margin:8px 0 6px;font-size:15px">This console isn't registered with chiaki-ng yet. The easiest way is <b>Sign in with PSN</b>: chiaki-ng opens, you sign in to your PlayStation account in its <b>Register</b> dialog, and it fills in your account for you. On the PS5, get the 8-digit PIN from <b>Settings → System → Remote Play → Link Device</b>. PSRelay notices the new console when you come back.</p>
             <div class="chips"><span class="chip on" data-focus id="f-psn">Sign in with PSN</span></div>
             <div class="field" data-focus id="f-pin"><div class="flabel">PIN (optional helper)</div><div class="fvalue ${A.pin ? "" : "placeholder"}">${esc(A.pin ? A.pin.replace(/(\d{4})(\d{4})/, "$1 $2") : "8 digits")}</div></div>
             <div class="ferror ${A.pinMsg.startsWith("Copied") ? "fok" : ""}">${esc(A.pinMsg)}</div>
             <div class="chips"><span class="chip" data-focus id="f-register">Register with PIN only</span><span class="chip" data-focus id="f-refresh">I've registered: refresh</span></div>`}
        <div class="field" data-focus id="f-name" style="margin-top:14px"><div class="flabel">Name (optional)</div><div class="fvalue ${A.name ? "" : "placeholder"}">${esc(A.name || A.nickname || "Living Room PS5")}</div></div>
        <div class="actions"><span class="btn primary" data-focus id="f-save">Save Console</span><span class="btn" data-focus id="f-cancel">Cancel</span></div>`;
      wire();
      const back = focusedId && $(`#${focusedId}`, m);
      if (back) NAV.setFocus(back, { instant: true, silent: true });
    }
    // After handing off to chiaki-ng, poll for the new registration so the
    // user doesn't have to press Refresh.
    let watching = 0;
    function watchForRegistration() {
      clearInterval(watching);
      const before = S.registered.length;
      let tries = 0;
      watching = setInterval(async () => {
        if (!m.classList.contains("show") || ++tries > 90) return clearInterval(watching);
        const r = await api.refresh_registered();
        if (r.registered.length > before) {
          clearInterval(watching);
          S.registered = r.registered; A.nickname = r.registered[r.registered.length - 1];
          render(); toast(`Registered ${A.nickname}. Check the IP address, then Save Console.`);
        }
      }, 4000);
    }
    function wire() {
      $("#f-host", m).addEventListener("confirm", async () => {
        const v = await OSK.open({ layout: "ip", value: A.host, placeholder: "192.168.1.20", max: 39 });
        if (v === null) return;
        const r = await api.validate_host(v);
        A.host = r.value || v; A.hostErr = r.error || ""; render();
      });
      $("#f-find", m).addEventListener("confirm", async () => {
        toast("Looking for consoles…");
        A.found = await api.discover();
        if (!A.found.length) toast("No console answered. Check it's on, or type its IP.", "warn");
        else if (!A.host) { A.host = A.found[0].host; A.hostErr = ""; }
        render();
      });
      A.found.forEach((f, i) => $(`#fd-${i}`, m).addEventListener("confirm", () => { A.host = f.host; A.hostErr = ""; render(); }));
      S.registered.forEach((n, i) => { const c = $(`#rg-${i}`, m); if (c) c.addEventListener("confirm", () => { A.nickname = n; render(); }); });
      const refresh = $("#f-refresh", m);
      if (refresh) refresh.addEventListener("confirm", async () => {
        const r = await api.refresh_registered(); S.registered = r.registered; S.chiakiFound = r.chiaki_found;
        if (!A.nickname && S.registered.length) A.nickname = S.registered[0];
        render(); toast(S.registered.length ? "Registration found" : "Nothing registered in chiaki-ng yet", S.registered.length ? "info" : "warn");
      });
      const pin = $("#f-pin", m);
      if (pin) pin.addEventListener("confirm", async () => {
        const v = await OSK.open({ layout: "pin", value: A.pin, placeholder: "12345678", max: 8 });
        if (v === null) return;
        const r = await api.validate_pin(v);
        if (r.error) { A.pin = v; A.pinMsg = r.error; }
        else {
          A.pin = r.value;
          try { await navigator.clipboard.writeText(r.value); A.pinMsg = "Copied. Paste it into chiaki-ng's Register dialog."; }
          catch { A.pinMsg = "PIN looks right. Type it into chiaki-ng's Register dialog."; }
        }
        render();
      });
      const psn = $("#f-psn", m);
      if (psn) psn.addEventListener("confirm", async () => {
        const r = await api.open_chiaki_for_registration();
        if (!r.ok) return toast(r.error, "warn");
        toast("chiaki-ng is open. Choose Register, sign in to PSN, enter the PIN, then come back here.", "info", 7000);
        watchForRegistration();
      });
      const reg = $("#f-register", m);
      if (reg) reg.addEventListener("confirm", async () => { const r = await api.open_chiaki_for_registration(); if (!r.ok) return toast(r.error, "warn"); watchForRegistration(); });
      $("#f-name", m).addEventListener("confirm", async () => {
        const v = await OSK.open({ layout: "text", value: A.name, placeholder: A.nickname || "Living Room PS5", max: 40 });
        if (v !== null) { A.name = v; render(); }
      });
      $("#f-save", m).addEventListener("confirm", async () => {
        const r = await api.validate_host(A.host);
        if (r.error) { A.hostErr = r.error; render(); NAV.setFocus($("#f-host", m)); return; }
        if (!A.nickname) { toast("Register the console in chiaki-ng first, then refresh.", "warn"); return; }
        const res = await api.add_console(A.name, r.value, A.nickname);
        if (!res.ok) return toast(res.error, "warn");
        S.cfg = res.config; S.focusIndex = S.cfg.consoles.length - 1;
        closeModal(m); renderConsoles(); toast("Console added");
      });
      $("#f-cancel", m).addEventListener("confirm", () => closeModal(m));
    }
    render();
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Cancel"]], onBack: () => closeModal(m) });
  }

  // ------------------------------------------------------------ updates
  function updateLabel() {
    const u = S.update;
    switch (u.status) {
      case "checking": return "Checking…";
      case "available": return `v${u.release.version} available`;
      case "current": return "Up to date";
      case "downloading": return `Downloading ${Math.round((u.progress || 0) * 100)}%`;
      case "installing": return "Installing…";
      case "restarting": return "Restarting…";
      case "error": return "Couldn't check";
      default: return "Check now";
    }
  }

  function openUpdate() {
    const m = $("#modal-update");
    const isOpen = m.classList.contains("show");
    const u = S.update;
    const busy = ["checking", "downloading", "installing", "restarting"].includes(u.status);
    const notes = u.release && u.release.notes ? u.release.notes.split("\n").filter((l) => l.trim()).slice(0, 8) : [];
    let body = "", actions = "";
    if (u.status === "available") {
      body = `<p>PSRelay <b>v${esc(u.release.version)}</b> is ready to install. You have v${esc(u.current)}.</p>
        <div style="max-height:190px;overflow:hidden;color:var(--text-2);font-size:14px;line-height:1.6;margin-bottom:8px">${notes.map((l) => esc(l.replace(/^#+\s*/, ""))).join("<br>")}</div>
        ${u.from_source ? `<p class="ferror">You're running from source, so update with <b>git pull</b> instead.</p>` : `<p style="font-size:14px;color:var(--text-3)">PSRelay will close, install the update and reopen. Your consoles and settings are kept.</p>`}`;
      actions = u.from_source ? `<span class="btn primary" data-focus id="up-close">OK</span>` : `<span class="btn primary" data-focus id="up-install">Install and Restart</span><span class="btn" data-focus id="up-close">Later</span>`;
    } else if (u.status === "downloading" || u.status === "installing" || u.status === "restarting") {
      body = `<p>${u.status === "downloading" ? `Downloading v${esc(u.release.version)}…` : u.status === "installing" ? "Checking and unpacking the update…" : "Restarting PSRelay…"}</p>
        <div class="progress"><i style="transform:scaleX(${u.progress || 0})"></i></div>`;
    } else if (u.status === "error") {
      body = `<p class="ferror" style="font-size:16px">${esc(u.error)}</p>`;
      actions = `<span class="btn primary" data-focus id="up-check">Try Again</span><span class="btn" data-focus id="up-close">Close</span>`;
    } else if (u.status === "checking") {
      body = `<p>Checking GitHub for a newer version…</p><div class="progress"><i style="transform:scaleX(.35)"></i></div>`;
    } else {
      body = `<p>${u.status === "current" ? `You're on the latest version, v${esc(u.current)}.` : `You have v${esc(u.current || "")}.`}</p>`;
      actions = `<span class="btn primary" data-focus id="up-check">Check Now</span><span class="btn" data-focus id="up-close">Close</span>`;
    }
    m.innerHTML = `<h2>Software update</h2>${body}<div class="actions">${actions}</div>`;
    const on = (id, f) => { const el = $(id, m); if (el) el.addEventListener("confirm", f); };
    on("#up-close", () => closeModal(m));
    on("#up-check", () => { api.check_update(); });
    on("#up-install", async () => { const r = await api.install_update(); if (!r.ok) toast(r.error, "warn"); });
    if (!isOpen) openModal(m, { prompts: [["cross", "Select"], ["circle", "Close"]], onBack: () => { if (!busy) closeModal(m); } });
    else {
      const first = m.querySelector("[data-focus]");
      if (first && NAV.top().root === m) NAV.setFocus(first, { instant: true, silent: true });
    }
  }

  function openToken() {
    const m = $("#modal-options");
    const has = S.update.has_token;
    m.innerHTML = `<h2>Update access</h2>
      <p>PSRelay's GitHub repository is private, so the updater needs a read-only token to see new releases. Making the repository public removes this step.</p>
      <p style="font-size:14px;color:var(--text-2)">On github.com: <b>Settings → Developer settings → Fine-grained tokens → Generate new token</b>. Pick only the PsRelay repository and give it <b>Contents: Read-only</b>. Copy the token, then choose <b>Paste token</b> here. It's stored encrypted for your Windows account.</p>
      <div class="ferror" id="tok-msg"></div>
      <div class="actions"><span class="btn primary" data-focus id="tok-paste">Paste Token</span>${has ? `<span class="btn danger" data-focus id="tok-clear">Remove Token</span>` : ""}<span class="btn" data-focus id="tok-close">Close</span></div>`;
    $("#tok-paste", m).addEventListener("confirm", async () => {
      const r = await api.set_token_from_clipboard();
      if (!r.ok) { $("#tok-msg", m).textContent = r.error; return; }
      S.update = { ...S.update, ...r }; closeModal(m); toast("Token saved. Checking for updates…"); api.check_update(); rerender("adv");
    });
    const clear = $("#tok-clear", m);
    if (clear) clear.addEventListener("confirm", async () => { S.update = { ...S.update, ...(await api.clear_token()) }; closeModal(m); toast("Token removed"); rerender("adv"); });
    $("#tok-close", m).addEventListener("confirm", () => closeModal(m));
    openModal(m, { prompts: [["cross", "Select"], ["circle", "Close"]], onBack: () => closeModal(m) });
  }

  // ------------------------------------------- check hardware & Wi-Fi
  const FIELD_LABEL = { resolution: "Resolution", fps: "Frame rate", bitrate_mbps: "Bitrate", codec: "Video codec", mtu: "Network MTU" };
  const fmtField = (k, v) => k === "resolution" ? `${v}p` : k === "fps" ? `${v} fps` : k === "bitrate_mbps" ? `${v} Mbps` : k === "codec" ? codecLabel(v) : k === "mtu" ? (v == null ? "Auto" : String(v)) : String(v);
  const REASON_KEY = { bitrate_mbps: "bitrate" };

  async function openCheck() {
    const m = $("#modal-check");
    m.innerHTML = `<h2>Check hardware & Wi-Fi</h2>
      <p>Looking at your graphics card, your connection to ${esc((S.cfg.consoles[S.cfg.last_console] || {}).name || "your console")} and how steady it is. This takes a few seconds.</p>
      <div class="progress"><i style="transform:scaleX(.6);transition:transform 3s linear"></i></div>`;
    openModal(m, { prompts: [["circle", "Cancel"]], onBack: () => closeModal(m) });
    let r;
    try { r = await api.run_hw_check(); } catch (e) { r = null; }
    if (!m.classList.contains("show")) return;  // cancelled while running
    if (!r) { m.innerHTML = `<h2>Check hardware & Wi-Fi</h2><p class="ferror">The check couldn't run.</p><div class="actions"><span class="btn" data-focus id="ck-close">Close</span></div>`; $("#ck-close", m).addEventListener("confirm", () => closeModal(m)); NAV.setFocus($("#ck-close", m)); return; }
    const rep = r.report, L = rep.link, lat = rep.latency;
    const gpu = rep.gpus.length ? rep.gpus.map((g) => `${esc(g.name)}${g.hevc === true ? " · HEVC ✓" : g.hevc === false ? " · no HEVC" : ""}`).join("<br>") : "Couldn't read";
    const link = L.kind === "wifi" ? `Wi-Fi${L.band ? " " + esc(L.band) : ""}${L.signal_pct != null ? ` · ${L.signal_pct}% signal` : ""}${L.rx_mbps ? ` · ${L.rx_mbps} Mbps` : ""}`
      : L.kind === "ethernet" ? `Ethernet${L.speed_mbps ? ` · ${L.speed_mbps >= 1000 ? L.speed_mbps / 1000 + " Gbps" : L.speed_mbps + " Mbps"}` : ""}`
      : L.kind === "vpn" ? `VPN (${esc(L.name)})` : "Unknown";
    const latTxt = lat.ping_ms != null ? `${lat.ping_ms} ms · ±${lat.jitter_ms} ms · ${lat.loss_pct}% loss` : lat.loss_pct === 100 ? "No reply from the console" : "Not measured (no console added)";
    const rows = Object.keys(FIELD_LABEL).map((k) => {
      const cur = r.current[k], rec = r.recommended[k], same = cur === rec;
      return `<tr><td>${FIELD_LABEL[k]}</td><td style="color:var(--text-2)">${fmtField(k, cur)}</td><td style="font-weight:600;${same ? "" : "color:#9ccaff"}">${fmtField(k, rec)}${same ? " ✓" : ""}</td></tr>
        <tr><td></td><td colspan="2" style="font-size:12.5px;color:var(--text-3);padding-bottom:8px">${esc(r.reasons[REASON_KEY[k] || k] || "")}</td></tr>`;
    }).join("");
    const changes = Object.keys(FIELD_LABEL).filter((k) => r.current[k] !== r.recommended[k]).length;
    m.innerHTML = `<h2>Recommended settings</h2>
      <div style="display:grid;grid-template-columns:110px 1fr;gap:6px 14px;font-size:14px;margin:6px 0 14px">
        <span style="color:var(--text-3)">Graphics</span><span>${gpu}</span>
        <span style="color:var(--text-3)">Processor</span><span>${rep.cpu_cores || "?"} cores${rep.cpu_ghz ? ` · ${rep.cpu_ghz} GHz` : ""}</span>
        <span style="color:var(--text-3)">Connection</span><span>${link}</span>
        <span style="color:var(--text-3)">Latency</span><span>${latTxt}</span>
      </div>
      ${r.warnings.map((w) => `<p class="ferror" style="color:var(--warn);margin:0 0 8px">${esc(w)}</p>`).join("")}
      <div style="max-height:250px;overflow:auto"><table style="width:100%;border-collapse:collapse;font-size:15px">
        <tr style="color:var(--text-3);font-size:12px;text-transform:uppercase;letter-spacing:1px"><td></td><td>Current</td><td>Recommended</td></tr>${rows}
      </table></div>
      <div class="actions">${changes ? `<span class="btn primary" data-focus id="ck-apply">Apply Recommended</span><span class="btn" data-focus id="ck-keep">Keep Current</span>` : `<span class="btn primary" data-focus id="ck-keep">Done: already optimal</span>`}</div>`;
    const apply = $("#ck-apply", m);
    if (apply) apply.addEventListener("confirm", async () => {
      const res = await api.apply_settings(r.recommended);
      if (!res.ok) return toast(res.error, "warn");
      S.cfg = res.config; closeModal(m); rerender("st"); rerender("adv");
      updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
      toast("Recommended settings applied. They take effect on your next stream.");
    });
    $("#ck-keep", m).addEventListener("confirm", () => { closeModal(m); if (apply) toast("Kept your current settings."); });
    NAV.setFocus(apply || $("#ck-keep", m), { instant: true });
    NAV.top().prompts = [["cross", "Select"], ["circle", "Keep current"]];
    NAV.renderPrompts();
  }

  // ------------------------------------------------- connect + progress
  const conn = { el: $("#modal-connect"), steps: [], step: -1 };
  function connect(index) {
    if (S.connecting) return;
    S.connecting = true;
    conn.step = -1;
    $("#conn-title").textContent = `Connecting to ${S.cfg.consoles[index].name}`;
    $("#conn-detail").textContent = ""; $("#conn-detail").className = "conn-detail";
    $("#conn-actions").innerHTML = `<span class="btn" data-focus id="conn-cancel">Cancel</span>`;
    $("#conn-cancel").addEventListener("confirm", cancelConnect);
    renderSteps(["Locating chiaki-ng", "Applying stream settings", "Tuning network", "Connecting to console", "Streaming"], 0);
    openModal(conn.el, { prompts: [["circle", "Cancel"]], onBack: cancelConnect });
    api.connect(index).then((r) => { if (!r.ok) failConnect(r.error); });
  }
  function renderSteps(steps, current) {
    conn.steps = steps; conn.step = current;
    $("#conn-steps").innerHTML = steps.map((s, i) => `<li class="${i < current ? "done" : i === current ? "now" : ""}"><span class="n">${i < current ? "✓" : i + 1}</span>${s}</li>`).join("");
    $("#conn-bar").style.transform = `scaleX(${Math.min(1, (current + (current < steps.length - 1 ? 0.5 : 1)) / steps.length)})`;
  }
  function cancelConnect() { api.disconnect(); S.connecting = false; closeModal(conn.el); }
  function failConnect(text) {
    S.connecting = false;
    $("#conn-title").textContent = "Couldn't connect";
    $("#conn-detail").textContent = text; $("#conn-detail").className = "conn-detail bad";
    $("#conn-actions").innerHTML = `<span class="btn primary" data-focus id="conn-retry">Try Again</span><span class="btn" data-focus id="conn-close">Close</span>`;
    $("#conn-retry").addEventListener("confirm", () => { closeModal(conn.el); connect(S.focusIndex); });
    $("#conn-close").addEventListener("confirm", () => closeModal(conn.el));
    if (NAV.top().root === conn.el) NAV.setFocus($("#conn-retry"));
    NAV.top().prompts = [["cross", "Select"], ["circle", "Close"]];
    NAV.top().onBack = () => closeModal(conn.el);
    NAV.renderPrompts();
  }

  function setStreaming(on) {
    document.body.classList.toggle("streaming", on);
    on ? AMBIENT.stop() : AMBIENT.start();
  }

  // ------------------------------------------------- events from Python
  PSR.onEvent = (e) => {
    switch (e.type) {
      case "nav": NAV.action(e.action); break;
      case "chiaki":
        S.chiakiFound = e.found; S.chiakiBundled = !!e.bundled; S.registered = e.registered;
        if (!e.found) toast("chiaki-ng not found. Set its location in Advanced.", "warn");
        break;
      case "progress":
        if (!conn.el.classList.contains("show")) break;
        renderSteps(e.steps, e.step);
        if (e.step === e.steps.length - 1) {
          $("#conn-title").textContent = "Streaming";
          setTimeout(() => closeModal(conn.el), 500);
        }
        break;
      case "watchdog":
        if (e.state === "recovering" || (e.state === "starting" && e.recoveries)) {
          $("#conn-detail").textContent = e.reason;
        }
        if (e.state === "failed") {
          if (!conn.el.classList.contains("show")) openModal(conn.el, { prompts: [], onBack: () => closeModal(conn.el) });
          failConnect(e.reason);
          setStreaming(false);
        }
        if (e.state === "stopped") { S.connecting = false; setStreaming(false); if (conn.el.classList.contains("show")) closeModal(conn.el); }
        updateHero($(`#card-${S.focusIndex}`) || $("#card-add"));
        break;
      case "stream_mode": setStreaming(e.on); if (!e.on) S.connecting = false; break;
      case "notice": toast(e.text, e.level, e.long ? 7000 : 2200); break;
      case "controller": setController(e); break;
      case "update": {
        const { type, ...u } = e;
        S.update = u;
        if (u.status === "available" && !S.updateToasted) {
          S.updateToasted = true;
          toast(`PSRelay v${u.release.version} is available. Open Advanced → Software update.`);
        }
        if ($("#modal-update").classList.contains("show")) openUpdate();
        if ($("#settings").classList.contains("show")) rerender("sys");
        break;
      }
    }
  };

  // ------------------------------------------------- status bar polling
  async function pollTelemetry() {
    if (document.body.classList.contains("streaming")) return setTimeout(pollTelemetry, 3000);
    try {
      const t = await api.get_telemetry();
      const b = t.battery || {};
      $("#battery").innerHTML = b.connected ? `${GLYPH.battery(b.pct, b.wired)}<span>${b.wired ? "" : b.pct != null ? b.pct + "%" : ""}</span>` : `<span style="color:var(--text-3)">No controller</span>`;
      const c = S.cfg && S.cfg.consoles[S.focusIndex];
      const f = c && S.found[c.host];
      const dot = $("#net-badge .dot");
      if (t.ping_ms != null) {
        dot.className = `dot ${t.loss_pct > 2 || t.ping_ms > 20 ? "warn" : "good"}`;
        $("#net-text").textContent = `${t.ping_ms} ms`;
      } else if (f) {
        dot.className = `dot ${f.awake ? "good" : "warn"}`;
        $("#net-text").textContent = f.awake ? "Console on" : "Rest mode";
      } else {
        dot.className = "dot"; $("#net-text").textContent = c ? "Searching" : "No console";
      }
    } catch {}
    setTimeout(pollTelemetry, 2000);
  }
  async function pollDiscovery() {
    if (!document.body.classList.contains("streaming") && S.cfg && S.cfg.consoles.length) {
      try {
        const list = await api.discover();
        const before = JSON.stringify(S.found);
        S.found = {}; list.forEach((d) => (S.found[d.host] = d));
        if (JSON.stringify(S.found) !== before && NAV.top() === base && S.tab === "consoles") renderConsoles();
      } catch {}
    }
    setTimeout(pollDiscovery, 15000);
  }

  // ------------------------------------------------------------ boot
  NAV.push(base);
  showTab();
  API.then(async (a) => {
    api = a;
    const st = await api.get_state();
    S.cfg = st.config; S.registered = st.registered; S.chiakiFound = st.chiaki_found; S.chiakiBundled = !!st.chiaki_bundled;
    $("#app-version").textContent = `v${st.version}`;
    if (api.get_update_state) { try { S.update = await api.get_update_state(); } catch {} }
    S.focusIndex = Math.min(S.cfg.last_console || 0, Math.max(0, S.cfg.consoles.length - 1));
    renderConsoles();
    if (st.controller) setController(st.controller);
    NAV.renderPrompts();
    pollTelemetry();
    setTimeout(pollDiscovery, 300);
  });
})();
