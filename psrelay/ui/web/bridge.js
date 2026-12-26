// Waits for pywebview's JS bridge. When the page is opened in a plain browser
// (UI development, screenshots, tests) it falls back to an in-page mock so the
// whole interface can be driven without Windows, chiaki-ng or a console.
(function () {

  // v2.2: sample played sessions for the Recent streams row and history page.
  window.__mockSessions = () => mockSessions();
  function mockSessions() {
    const now = Date.now() / 1000, out = [];
    const mk = (agoH, min, route, grade, dip, drops) => {
      const mb = [], fp = [], lo = [];
      for (let i = 0; i < min; i++) {
        const rough = dip && i >= dip[0] && i < dip[1];
        mb.push(+(rough ? 9 + (i % 3) : 24 + 4 * Math.sin(i / 3)).toFixed(1));
        fp.push(rough ? 52 : 60); lo.push(rough ? 6 : (i % 17 === 0 ? 1 : 0));
      }
      const t0 = new Date((now - agoH * 3600) * 1000), z = (n) => String(n).padStart(2, "0");
      return { started: `${t0.getFullYear()}-${z(t0.getMonth() + 1)}-${z(t0.getDate())} ${z(t0.getHours())}:${z(t0.getMinutes())}:00`, played_s: min * 60, console: "Living Room PS5", route, grade,
        fps_avg: grade === "Excellent" ? 59.8 : 57.1, fps_min: 48, rtt_ms: route === "away" ? 62 : 14, mbps_avg: 23.4,
        ps_target_mbps: 30, unrepaired_per_min: grade === "Excellent" ? 0.1 : 0.9, frames_lost: 41, reconnects: drops.length,
        settings: { codec: "h265", bitrate_mbps: 30, resolution: 1080, fps: 60 },
        timeline: { step_min: 1, mbps: mb, aim: mb.map(() => 30), fps: fp, rtt: mb.map(() => (route === "away" ? 62 : 14)), lost: lo, drops, marks: [660] } };
    };
    out.push(mk(2, 48, "away", "Good", [21, 25], [{ at_s: 1380, len_s: 9 }]));
    // v2.40: one with its likely cause, one after a changed setting (?helped shows that one first).
    out[0].cause = { part: "internet", why: "Packets went missing between here and your PS5's home", tip: "Try a lower bitrate, or play at a quieter hour." };
    if (/[?&]helped\b/.test(location.search)) out[0].compared = { changed: [["bitrate_mbps", 40, 20]], lost: [5.2, 0.8], verdict: "better" };
    out.push(mk(26, 95, "home", "Excellent", null, []));
    out.push(mk(50, 33, "away", "Fair", [8, 16], [{ at_s: 600, len_s: 14 }, { at_s: 900, len_s: 7 }]));
    for (let k = 0; k < 6; k++) out.push(mk(80 + k * 30, 20 + k * 9, k % 2 ? "home" : "away", ["Excellent", "Good", "Fair"][k % 3], k % 3 === 2 ? [4, 7] : null, []));
    return out;
  }
  window.PSR = window.PSR || { onEvent() {} };

  function mock() {
    // Mirrors AppConfig defaults (tests/test_v28_mock.py checks every key is here).
    const cfg = {
      chiaki_path: "", ps_long_press_ms: 450, raise_stream_priority: true, fullscreen: false, accent: "blue", background: "animated", app_icon: "blueprint", menu_sounds: false, dim_from: 0, text_size: "normal", language: (/[?&]lang=(\w+)/.exec(location.search) || [])[1] || "en", glow: "soft", density: "normal", settings_view: "full", hints: "outlined", high_contrast: false, on_start: "home", config_version: 6, cc_hints_shown: 0, quick_fails: 0, lan_search: "ask", logs_consent: false, logs_answered: false, reduce_motion: false, custom_mix: {}, custom_lag: {}, load_problem: "",
      stream: { overlay_show: 0, overlay_place: "usual", overlay_size: "normal", cc_buttons: "", bitrate_mbps: 40, bitrate_auto: true, resolution: 1080, fps: 60, codec: "h265", hw_decoder: "auto", mtu: null, window: "app", engine: "psrelay", pacing: "adaptive", upscale: "fsr", fsr_sharpness: 0.2, fsr_denoise: true, clarity: false, upscale_to: "screen", fit: "fit", color: "accurate", hdr: "auto", hdr_sdr: "sdr", hide_broken: true, overlay: "off", recovery: "smart", present: "smooth", boost: true, frame_gen: "off", wifi_mode: true, latency_test: false, dualsense: true, motion: true, mic: true, mic_start: false, mic_device: "", vibration: "strong", triggers: "strong", light_bar: "", stick_rest: 0, sound: "normal", volume: 100, exp_launch_rtt_ms: 0, exp_start_bitrate: false, exp_bitrate_nudge: false },
      watchdog: { handshake_timeout_s: 25.0, stall_timeout_s: 4.0, stall_min_kbps: 300, hang_timeout_s: 5.0, max_recoveries: 3, recovery_window_s: 120.0 },
      controls: { touchpad_enabled: true, touchpad_combo: "l1_r1_up", touchpad_speed: 30, chiaki_menu_enabled: false, chiaki_menu_combo: "l1_r1_l3_r3", control_center: "ps_hold" },
      consoles: [{ name: "Living Room PS5", host: "192.168.1.20", nickname: "PS5-123" }, { name: "Bedroom PS5", host: "192.168.1.31", nickname: "PS5-456" }],
      last_console: 0, seen_version: "", window_place: [],
    };
    const defaults = JSON.parse(JSON.stringify(cfg));
    const emit = (e) => setTimeout(() => PSR.onEvent(e), 0);
    const ipOk = (s) => /^\s*(\d{1,3}\.){3}\d{1,3}\s*$/.test(s) && s.trim().split(".").every((n) => +n <= 255);
    let timers = [];
    let mockRegistered = ["PS5-123", "PS5-456"];
    let psnState = /[?&]psn\b/.test(location.search) ? { signed_in: true, online_id: "Player_One", account_id: "KgAAAAAAAAA=", remote_ready: true } : { signed_in: false };
    if (/[?&]noconsoles\b/.test(location.search)) cfg.consoles = []; // a new install: the welcome
    if (/[?&]learned\b/.test(location.search)) Object.assign(cfg.consoles[0], { auto_home_mbps: 40, auto_away_mbps: 25 });
    if (/[?&]autostart\b/.test(location.search)) cfg.on_start = "connect";
    // v2.18: one row per physical button, with what it sends now. ?mapfind=ps makes the first press PS.
    const MAP_KEYS = ["cross", "circle", "square", "triangle", "up", "down", "left", "right", "l1", "r1", "l2", "r2", "l3", "r3", "share", "options", "touchpad"];
    const MAP_LABEL = { share: "Create", touchpad: "Touchpad", options: "Options", up: "Up", down: "Down", left: "Left", right: "Right" };
    const mapSends = Object.fromEntries(MAP_KEYS.map((k) => [k, k]));
    const lab = (k) => MAP_LABEL[k] || (k.length === 2 ? k.toUpperCase() : k[0].toUpperCase() + k.slice(1));
    // ?mappad=ps4|xbox picks the pad; with ?tv the rows are the TV's (v2.24): PS and the touchpad are kept by the TV.
    const mapTv = /[?&]tv\b/.test(location.search);
    const mapInfoNow = () => ({ connected: true, name: "DualSense Wireless Controller", vidpid: "0x054c:0x0ce6", family: (location.search.match(/mappad=(\w+)/) || [])[1] || "ps5",
      customised: MAP_KEYS.some((k) => mapSends[k] !== k),
      rows: [...MAP_KEYS.filter((k) => !(mapTv && k === "touchpad")).map((k) => ({ key: k, label: lab(k), sends: mapSends[k], sends_label: lab(mapSends[k]), custom: mapSends[k] !== k })),
        ...(mapTv ? [{ key: "touchpad", label: "Touchpad", locked: "Not a button on TV" }, { key: "ps", label: "PS", locked: "Kept by the TV" }] : [])],
      ...(mapTv ? { targets: [...MAP_KEYS, "ps"] } : {}) });
    let mapFinds = 0, padTimer = 0;
    let upd = { current: "1.0", from_source: false, has_token: false, status: "idle", release: null, error: "" };
    return {
      get_state: async () => ({ version: "dev", config: cfg, defaults, recent_sessions: location.search.includes("nohist") ? [] : mockSessions(), connect_times: { "Living Room PS5": { home: 6, away: 14 } }, chiaki_found: location.search.includes("nochiaki") ? "" : "C:\\PSRelay\\chiaki-ng\\chiaki.exe", chiaki_bundled: !location.search.includes("nochiaki"), registered: location.search.includes("nochiaki") ? [] : ["PS5-123", "PS5-456"], streaming: false, platform: /[?&]tv\b/.test(location.search) ? "androidtv" : "windows", controller: { connected: !location.search.includes("nopad"), name: (location.search.match(/pad=([^&]+)/) || [])[1] || "DualSense Wireless Controller", family: (location.search.match(/fam=(\w+)/) || [])[1] || "ps5", pct: 55 } }),
      get_telemetry: async () => ({ battery: { connected: true, pct: 55 } }),
      validate_host: async (s) => (ipOk(s) ? { value: s.trim(), error: null } : { value: null, error: "An IP address has four numbers, like 192.168.1.20." }),
      validate_pin: async (s) => { const d = s.replace(/\D/g, ""); return d.length === 8 ? { value: d, error: null } : { value: null, error: `The PIN has 8 digits; you entered ${d.length}.` }; },
      add_console: async (name, host, nick) => { cfg.consoles.push({ name: name || nick, host, nickname: nick }); return { ok: true, config: cfg }; },
      remove_console: async (i) => { cfg.consoles.splice(i, 1); return cfg; },
      rename_console: async (i, name) => { cfg.consoles[i].name = name.trim(); return { ok: true, config: cfg }; },
      set_logs_consent: async (ok) => { cfg.logs_consent = ok === true; cfg.logs_answered = true; return cfg; },
      set_lan_search: async (ok) => { cfg.lan_search = ok ? "yes" : "no"; return cfg; },
      set_console_model: async (i, m) => { if (cfg.consoles[i]) cfg.consoles[i].model = m; return cfg; },
      set_console_route: async (i, r) => { if (cfg.consoles[i] && (r !== "home" || cfg.consoles[i].host)) cfg.consoles[i].route = r; return cfg; },
      discover: async () => { await new Promise((r) => setTimeout(r, 500)); if (cfg.lan_search !== "yes") return []; return [{ host: "192.168.1.20", name: "PS5-123", awake: true, type: "PS5" }, { host: "192.168.1.31", name: "PS5-456", awake: false, type: "PS5" }]; },
      refresh_registered: async () => ({ registered: mockRegistered, chiaki_found: "C:\\chiaki-ng\\chiaki.exe" }),
      open_chiaki_for_registration: async () => ({ ok: true }),
      open_project: async () => ({ ok: true }),
      psn_state: async () => psnState,
      psn_sign_in: async () => { setTimeout(() => { psnState = { signed_in: true, online_id: "Player_One", account_id: "KgAAAAAAAAA=", remote_ready: true }; emit({ type: "psn", status: "signed_in", ...psnState }); }, 900); return { ok: true }; },
      psn_sign_out: async () => (psnState = { signed_in: false }),
      ...(/[?&]tv\b/.test(location.search) ? (() => { let ph = "stopped", t0 = 0; return {
        psn_phone_start: async () => { ph = "waiting"; t0 = Date.now(); return { ok: true, url: "http://192.168.1.40:41871/3f9a0c11d2b7e48a5c", qr: "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 29 29" shape-rendering="crispEdges"><rect width="29" height="29" fill="#fff"/>' + Array.from({ length: 29 * 29 }, (_, i) => ((i * 7919) % 13 < 6 ? `<rect x="${i % 29}" y="${Math.floor(i / 29)}" width="1" height="1"/>` : "")).join("") + "</svg>") }; },
        psn_phone_state: async () => { if (ph !== "stopped") { const s = (Date.now() - t0) / 1000; ph = /phonestay/.test(location.search) ? (s > 2 ? "opened" : "waiting") : s > 9 ? "done" : s > 7 ? "exchanging" : s > 3 ? "opened" : "waiting"; if (ph === "done") { psnState = { signed_in: true, online_id: "Player_One", account_id: "KgAAAAAAAAA=", remote_ready: true }; emit({ type: "psn", status: "signed_in", ...psnState }); ph = "stopped"; return { state: "done" }; } } return { state: ph }; },
        psn_phone_stop: async () => { ph = "stopped"; return true; },
      }; })() : {}),
      retry_now: async () => true,
      controller_info: async () => mapInfoNow(),
      find_button: async () => { const first = mapFinds++ === 0; setTimeout(() => emit(first && /mapfind=ps/.test(location.search) ? { type: "remap_found", button: null, reason: "ps" } : { type: "remap_found", button: "circle", reason: null }), 1200); return { ok: true }; },
      assign_button: async (button, sends) => { const owner = MAP_KEYS.find((k) => mapSends[k] === sends && !(mapTv && k === "touchpad")); if (owner && owner !== button) mapSends[owner] = mapSends[button]; mapSends[button] = sends; return { ok: true, info: mapInfoNow() }; },
      cancel_remap: async () => true,
      controllers: async () => /[?&]nopads/.test(location.search) ? [] : [{ name: "DualSense Wireless Controller", family: "ps5", pct: 55, bluetooth: true, used: true }, { name: "Xbox Wireless Controller", family: "xbox", pct: null, bluetooth: false, used: false }],
      watch_controller: async (on) => { clearInterval(padTimer); let n = 0; if (on) padTimer = setInterval(() => { n++; emit({ type: "pad", state: n < 50 ? { on: [], l: [6, 2], r: [0, 1], t: [0, 0] } : { on: ["triangle", "l3", "r2"], l: [62, -40], r: [0, 1], t: [0, 72] } }); }, 33); return true; },
      mic_check: async (on) => { clearInterval(padTimer); let n = 0; if (on) padTimer = setInterval(() => { n++; emit({ type: "mic_level", v: Math.round(45 + 40 * Math.sin(n / 3) * Math.sin(n / 11)) }); }, 45); return { ok: true, name: "Headset Microphone (DualSense Wireless Controller)" }; },
      try_controller: async () => true,
      restore_defaults: async () => { Object.assign(cfg.stream, defaults.stream); Object.assign(cfg.watchdog, defaults.watchdog); return { ok: true, config: JSON.parse(JSON.stringify(cfg)) }; },
      // ?hdr=off|on|none and ?learned: what Windows and earlier streams would say.
      screen_and_mics: async () => ({ hdr: (location.search.match(/hdr=(\w+)/) || [])[1] || "on", mics: ["Headset Microphone (USB Audio)", "Microphone Array (Realtek(R) Audio)"] }),
      forget_bitrate: async () => { cfg.consoles.forEach((c) => { c.auto_home_mbps = c.auto_away_mbps = 0; }); return { ok: true, config: cfg }; },
      show_report: async () => true,
      reset_mapping: async () => { MAP_KEYS.forEach((k) => { mapSends[k] = k; }); return { ok: true, info: mapInfoNow() }; },
      add_psn_console: async (name, duid) => { await new Promise((r) => setTimeout(r, 500)); if (!cfg.consoles.some((c) => c.duid === duid)) cfg.consoles.push({ name, host: "", nickname: name, duid }); return { ok: true, nickname: name, config: cfg }; },
      set_fullscreen: async (on) => { cfg.fullscreen = on; return { ok: true, fullscreen: on, config: cfg }; },
      psn_consoles: async () => ({ ok: true, consoles: [{ duid: "aa", name: "PS5-123", remote_play: true }, { duid: "bb", name: "Holiday Home PS5", remote_play: true }] }),
      pair_console: async (host, pin, useWindow) => {
        await new Promise((r) => setTimeout(r, 700));
        if (psnState.signed_in && !useWindow) return pin === "11111111" ? { ok: false, error: "Pairing failed, most likely a wrong or expired code. Get a new code on the PS5 (Link Device) and try again.", can_use_window: true } : { ok: true, nickname: "PS5-NEW" };
        setTimeout(() => (mockRegistered = [...mockRegistered, "PS5-NEW"]), 1500); return { ok: false, handoff: true };
      },
      save_settings: async ({ stream, watchdog, controls, ...root }) => { Object.assign(cfg.stream, stream); Object.assign(cfg.watchdog, watchdog); Object.assign(cfg.controls, controls); Object.assign(cfg, root); return { ok: true, config: cfg }; },
      connect: async () => {
        timers.forEach(clearTimeout); timers = [];
        const steps = ["Starting the streaming engine", "Loading your settings", "Checking your network", "Waking your PS5", "Connecting to PS5", "Streaming"];
        steps.forEach((_, i) => timers.push(setTimeout(() => { if (i < 5 || !/[?&]pin\b/.test(location.search)) emit({ type: "progress", step: i, steps }); else emit({ type: "login_pin", wrong: false }); }, 250 + i * 450)));
        return { ok: true };
      },
      login_pin: async (pin) => { emit(pin === "1234" ? { type: "progress", step: 5, steps: Array(6).fill("") } : { type: "login_pin", wrong: true }); return true; },
      disconnect: async () => { timers.forEach(clearTimeout); emit({ type: "stream_mode", on: false }); emit({ type: "watchdog", state: "stopped", reason: "Stream ended" }); return true; },
      reconnect: async () => true, set_overlay: async (m) => { cfg.stream.overlay = m; return { ok: true, mode: m }; }, quit: async () => {},
      get_update_state: async () => upd,
      get_link: async () => ({ kind: "wifi", signal_pct: +(location.search.match(/wifi=(\d+)/) || [0, 82])[1], rx_mbps: 433, band: "5 GHz" }),
      run_hw_check: async () => { await new Promise((r) => setTimeout(r, 600)); return {
        report: { gpus: [{ name: "NVIDIA GeForce RTX 3060", hevc: true }], cpu_cores: 12, cpu_ghz: 3.7, link: { kind: "wifi", name: "Wi-Fi", band: "5 GHz", signal_pct: 62, rx_mbps: 300 }, latency: { ping_ms: 4.2, jitter_ms: 3.1, loss_pct: 0 }, console: "192.168.1.20" },
        current: { ...cfg.stream }, recommended: { ...cfg.stream, bitrate_mbps: 20 },
        reasons: { bitrate: "Wi-Fi with a modest link (300 Mbps, 62% signal): 20 Mbps keeps it steady.", resolution: "1080p is the best a PS5 Remote Play stream offers.", fps: "60 fps for smooth motion.", codec: "Your GPU decodes HEVC in hardware: sharper picture at the same bitrate.", mtu: "Your network's default is fine." },
        warnings: [] }; },
      apply_settings: async (st) => { Object.assign(cfg.stream, st); return { ok: true, config: cfg }; },
      check_update: async () => { upd = { ...upd, status: "available", release: { version: "1.1", tag: "v1.1", notes: "### Streaming core\n- Example change one\n- Example change two", size: 31000000 } }; emit({ type: "update", ...upd }); return upd; },
      install_update: async () => { let f = 0; const t = setInterval(() => { f += 0.2; upd = { ...upd, status: f >= 1 ? "installing" : "downloading", progress: Math.min(1, f) }; emit({ type: "update", ...upd }); if (f >= 1) clearInterval(t); }, 300); return { ok: true }; },
      diagnostics_save: async () => ({ ok: true, path: "C:\\Users\\you\\Desktop\\PSRelay-report-20261128-1900.txt", text: "PSRelay diagnostics report" }),
      set_token_from_clipboard: async () => ({ ok: false, error: "The clipboard is empty. Copy your GitHub token first." }),
      clear_token: async () => ({ ...upd, has_token: false }),
    };
  }

  // PSRelay for Android TV (v1.65): the same page in a WebView, with the API
  // implemented in Kotlin (android/.../home/PsrApi.kt). Each call goes to
  // PSRelayNative.call(name, argsJson, id) and comes back through
  // __psrReply(id, resultJson), as a Promise like pywebview's.
  function android() {
    const pending = new Map();
    let next = 1;
    window.__psrReply = (id, json) => {
      const p = pending.get(id);
      if (!p) return;
      pending.delete(id);
      const r = JSON.parse(json);
      if (r.error_js) p.reject(new Error(r.error_js)); else p.resolve(r.value);
    };
    return new Proxy({}, {
      get: (_, name) => (typeof name !== "string" || name === "then") ? undefined : (...args) => new Promise((resolve, reject) => {
        const id = next++;
        pending.set(id, { resolve, reject });
        window.PSRelayNative.call(name, JSON.stringify(args), id);
      }),
    });
  }

  // Every answer is a copy, as from Python or the TV: a page that keeps editing
  // an old one loses its changes here too.
  const copies = (api) => Object.fromEntries(Object.entries(api).map(([k, f]) => [k, async (...a) => structuredClone(await f(...structuredClone(a)))]));

  // The mock is opt-in (index.html#mock) so the real app can never show fake consoles.
  window.API = new Promise((resolve) => {
    if (location.hash === "#mock") return resolve(copies(mock()));
    if (window.PSRelayNative) return resolve(android());
    if (window.pywebview && window.pywebview.api && window.pywebview.api.get_state) return resolve(window.pywebview.api);
    window.addEventListener("pywebviewready", () => resolve(window.pywebview.api));
  });
})();
