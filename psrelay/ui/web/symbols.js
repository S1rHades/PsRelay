// Menu symbols (v2.36): white outlines with one part lit, like the console
// drawing. Original artwork, 24 x 24. Each entry is [outline, lit part].
(function () {
  const mic = '<rect x="9" y="2.8" width="6" height="11" rx="3"/>', stand = '<path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3M8.8 21h6.4"/>';
  const screen = '<rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M8.5 20.5h7M12 17v3.5"/>';
  const frame = '<rect x="2.5" y="5" width="19" height="14" rx="2"/>', clock = '<circle cx="12" cy="12" r="9"/>';
  const power = '<path d="M7.2 6a8 8 0 1 0 9.6 0"/>', page = '<path d="M6 3h8l4.5 4.5V21H6z"/>';
  const pad = '<path d="M7.6 5.4C5.4 5.2 4.3 6 3.7 7.6 2.4 11.2 1.7 14 1.9 16.8c.2 2.6 2.4 2.9 3.5.9l1.5-2.7h10.2l1.5 2.7c1.1 2 3.3 1.7 3.5-.9.2-2.8-.5-5.6-1.8-9.2-.6-1.6-1.7-2.4-3.9-2.2"/>';
  const SYMS = {
    // Settings pages
    picture: [screen, '<path d="M6 13.2l3.6-4 3 2.8 2.2-2 3.2 3.2"/>'],
    smooth: ['<path d="M2.5 18h19M2.5 6h19" opacity=".5"/>', '<path d="M2.5 12c2.4-5 4.7-5 7.1 0s4.7 5 7.1 0c1.2-2.5 2.6-3.8 4.8-3.6"/>'],
    controls: [pad, '<path d="M7.6 5.4l.7 3.2c.2.9.7 1.3 1.6 1.3h4.2c.9 0 1.4-.4 1.6-1.3l.7-3.2"/>'],
    system: ['<path d="M3.5 7.5h2.9M11.6 7.5h8.9M3.5 16.5h9.4M18.1 16.5h2.4"/>', '<circle cx="9" cy="7.5" r="2.6"/><circle cx="15.5" cy="16.5" r="2.6"/>'],
    look: ['<path d="M12 3a9 9 0 1 0 0 18c1.700 0 2.200-1.200 1.500-2.300-.8-1.300 0-2.700 1.500-2.700h2.500a3.500 3.500 0 0 0 3.500-3.500C21 7 17 3 12 3z"/>', '<path d="M7.500 12.500h.01M9.500 8h.01M14.500 8h.01M17 11.500h.01" stroke-width="2.6"/>'],
    // Picture
    preset: ['<path d="M4 15.5V20M9 12v8"/>', '<path d="M14 8.5V20M19 5v15"/>'],
    fsr_sharpness: ['<path d="M12 3l8.5 17h-17z"/>', '<path d="M12 8v12"/>'],
    hdr_mode: ['<circle cx="12" cy="12" r="4.2"/>', '<path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"/>'],
    color: ['<circle cx="9" cy="9.3" r="5.6"/><circle cx="15" cy="9.3" r="5.6"/>', '<circle cx="12" cy="14.7" r="5.6"/>'],
    fit: [frame, '<path d="M6 11V8.5h3M18 13v2.5h-3"/>'],
    hwcheck: ['<path d="M3.7 18a9.5 9.5 0 1 1 16.6 0"/><circle cx="12" cy="15" r="1.4"/>', '<path d="M13 14l3.5-4.5"/>'],
    tune: ['<path d="M4 6.5h16M4 12h16M4 17.5h16" opacity=".5"/>', '<path d="M8 4.5v4M15.5 10v4M10 15.5v4"/>'],
    bitrate_mbps: ['<path d="M3 20h18" opacity=".5"/>', '<path d="M4 16c4 0 4-9 8-9s4 5 8-3"/>'],
    codec: [frame, '<path d="M10 9l5 3-5 3z"/>'],
    resolution: [frame, '<path d="M8.5 5v14M15.5 5v14M2.5 12h19" opacity=".8"/>'],
    upscale: ['<rect x="3" y="11" width="10" height="10" rx="1.5"/>', '<path d="M14 3h7v7M21 3l-7.5 7.5"/>'],
    upscale_to: ['<rect x="3" y="13" width="8" height="8" rx="1.5"/>', '<path d="M3 9V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/>'],
    clarity: ['<path d="M2.5 20h19" opacity=".5"/>', '<path d="M7 17l3.5-8L14 17zM13 17l2.5-5 3 5z"/><path d="M18.5 3v4M16.5 5h4"/>'],
    fsr_denoise: ['<circle cx="12" cy="12" r="9"/>', '<path d="M8 9h.01M12.5 7.5h.01M16 11h.01M9.5 13.5h.01M13.5 14.5h.01M11 17h.01" stroke-width="2.4"/>'],
    hw_decoder: ['<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9.5 3v3M14.5 3v3M9.5 18v3M14.5 18v3M3 9.5h3M3 14.5h3M18 9.5h3M18 14.5h3"/>', '<rect x="10" y="10" width="4" height="4" rx=".6"/>'],
    // Smoothness
    lag_mode: ['<path d="M3 12h3l2.5-6 4 13 3-9 1.5 2"/>', '<path d="M17 12h4"/>'],
    fps: ['<rect x="7.5" y="7.5" width="13.5" height="11" rx="1.8"/>', '<path d="M3 15V6a2 2 0 0 1 2-2h12"/>'],
    bitrate_auto: ['<path d="M3 5l6 6 4-3 5 6"/>', '<path d="M18.5 9.5V15H13M3 20h18"/>'],
    learned: ['<path d="M3 20h18" opacity=".5"/>', '<path d="M4 15l4-4 3 2 5-6M12.500 7H16v3.500M19.500 4v12"/>'],
    wifi_mode: ['<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 8-2.5"/>', '<path d="M15 14v6M19 14v6M10.5 18.5v.01"/>'],
    max_recoveries: ['<path d="M20 11a8 8 0 0 0-14.5-3.5M4 13a8 8 0 0 0 14.5 3.5"/>', '<path d="M5.5 3.5v4h4M18.5 20.5v-4h-4"/>'],
    recovery: ['<path d="M12 3l7.5 3v5.5c0 4.5-3 7.7-7.5 9.5-4.5-1.8-7.5-5-7.5-9.5V6z"/>', '<path d="M8.7 12l2.4 2.4 4.3-4.6"/>'],
    netadv: ['<path d="M4 6.5h16M4 12h16M4 17.5h16" opacity=".5"/>', '<path d="M8 4.5v4M15.5 10v4M10 15.5v4"/>'],
    present: [clock, '<path d="M13 6.5L9.5 12.5h5L11 18"/>'],
    pacing: ['<path d="M3 19h18" opacity=".5"/>', '<path d="M5 8v8M9.7 8v8M14.3 8v8M19 8v8"/>'],
    frame_gen: ['<path d="M4 6v12M20 6v12"/>', '<path d="M9.3 6v12M14.7 6v12" stroke-dasharray="2 2.5"/>'],
    stall_timeout_s: [clock, '<path d="M10 9v6M14 9v6"/>'],
    handshake_timeout_s: [clock, '<path d="M12 7v5l3.5 2"/>'],
    mtu: ['<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/>', '<path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>'],
    boost: ['<path d="M5 12l7-7 7 7"/>', '<path d="M5 19l7-7 7 7"/>'],
    // Controller and sound
    mapping: ['<path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z"/>', '<circle cx="12" cy="12" r="1.8"/>'],
    volume: ['<path d="M3.5 9.5v5h3.6l4.9 4v-13l-4.9 4z"/>', '<path d="M15.5 9a4.4 4.4 0 0 1 0 6M18.2 6.3a8.2 8.2 0 0 1 0 11.4"/>'],
    mic: [stand, mic],
    mic_device: [mic + stand, '<path d="M19.500 5.500l2 2-2 2M4.500 5.500l-2 2 2 2"/>'],
    mic_start: [mic + stand, '<path d="M4 3.5l16 17"/>'],
    dualsense: ['<path d="M8 6h8c3 0 4 8 4 11s-3 2.5-4 .5L15 15H9l-1 2.5c-1 2-4 2.5-4-.5S5 6 8 6z"/>', '<path d="M1.8 9.5q-1 3 0 6M22.2 9.5q1 3 0 6"/>'],
    motion: ['<path d="M7.5 9.5l8-2c2 0 3.7 5.5 3.2 7.7s-2.7 1.4-3.2 0l-1-1.3-4.6 1.2-.5 1.7c-.6 1.8-2.8 1.8-3.3-.4s0-6.3 1.4-6.9z"/>', '<path d="M3 8a9 9 0 0 1 6.5-5M9.5 3L7 2.6M9.5 3L8.3 5.2M21 18a9 9 0 0 1-5 3.2"/>'],
    pad_test: ['<path d="M8 6h8c3 0 4 8 4 11s-3 2.5-4 .5L15 15H9l-1 2.5c-1 2-4 2.5-4-.5S5 6 8 6z"/>', '<path d="M9.3 10.500l1.7 1.7 3.5-3.5"/>'],
    pads: ['<rect x="2.5" y="4" width="13" height="8" rx="4"/>', '<rect x="8.5" y="13" width="13" height="8" rx="4"/>'],
    stick_rest: ['<circle cx="12" cy="12" r="9"/>', '<circle cx="12" cy="12" r="3.5"/>'],
    hints: ['<circle cx="8" cy="12" r="5.5"/>', '<path d="M16.5 9.500l5 5M21.5 9.500l-5 5"/>'],
    vibration: ['<rect x="7.5" y="4" width="9" height="16" rx="3"/>', '<path d="M4 8v8M20 8v8M1.5 10.500v3M22.5 10.500v3"/>'],
    triggers: ['<path d="M5 20C5 10 9 4 19 4v16z"/>', '<path d="M8.5 16h7M10 12h5.5"/>'],
    light_bar: ['<path d="M4 7h16v7a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3z"/>', '<path d="M4 7l1.5 8.500A2 2 0 0 0 7.5 17h9a2 2 0 0 0 2-1.500L20 7"/>'],
    sound: ['<path d="M5 4v16M12 4v16M19 4v16" opacity=".5"/>', '<path d="M2.5 14h5M9.5 8h5M16.5 12h5"/>'],
    mic_check: [stand, mic],
    // PSRelay
    on_start: [power, '<path d="M12 2.5V11"/>'],
    fullscreen: ['<path d="M4 9V5.5A1.5 1.5 0 0 1 5.5 4H9M20 15v3.5a1.5 1.5 0 0 1-1.5 1.5H15"/>', '<path d="M14.5 4H20v5.5M20 4l-6 6M9.5 20H4v-5.5M4 20l6-6"/>'],
    accent: ['<path d="M12 3s6.5 6.7 6.5 11.3A6.5 6.5 0 0 1 12 21a6.5 6.5 0 0 1-6.5-6.7C5.5 9.7 12 3 12 3z"/>', '<path d="M9 14.5a3 3 0 0 0 3 3"/>'],
    background: [frame, '<path d="M2.8 16l5.2-5 4 4 3-2.5 6.2 4.5"/>'],
    app_icon: ['<rect x="3" y="3" width="18" height="18" rx="5"/>', '<path d="M8.5 8h4.7c4 0 4 4 0 4h-2.4c-4 0-4 4 0 4h4.7"/>'],
    text_size: ['<path d="M2.5 19L8 5.5 13.5 19M4.5 14.5h7"/>', '<path d="M15 19l3.2-8 3.3 8M16.2 16.3h4.2"/>'],
    glow: ['<rect x="7" y="9" width="10" height="6" rx="3"/>', '<path d="M8 5.5h8a6.5 6.5 0 0 1 0 13H8a6.5 6.5 0 0 1 0-13z"/>'],
    density: ['<path d="M9 5h12M9 12h12M9 19h12"/>', '<path d="M4 9V4.500M2.5 6L4 4.5 5.5 6M4 15v4.500M2.5 18L4 19.5 5.5 18"/>'],
    high_contrast: ['<circle cx="12" cy="12" r="9"/>', '<path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/>'],
    settings_view: ['<path d="M4 6h16M4 18h16" opacity=".5"/>', '<path d="M4 12h9"/><circle cx="16" cy="12" r="2.5"/>'],
    dim_from: ['<path d="M20 14.2A8.3 8.3 0 0 1 9.8 4a8.3 8.3 0 1 0 10.2 10.2z"/>', '<path d="M16.5 4v4M14.5 6h4"/>'],
    language: ['<circle cx="12" cy="12" r="9"/>', '<path d="M3 12h18M12 3c3 2.6 4 5.6 4 9s-1 6.400-4 9c-3-2.600-4-5.600-4-9s1-6.400 4-9Z"/>'],
    reduce_motion: ['<path d="M3 8h9M3 12h6M3 16h9" opacity=".5"/>', '<circle cx="17" cy="12" r="4"/>'],
    menu_sounds: ['<path d="M9 17.5V5.5l10-2v12"/>', '<circle cx="6.5" cy="17.5" r="2.5"/><circle cx="16.5" cy="15.5" r="2.5"/>'],
    software_update: ['<path d="M4 15v3.5A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5V15"/>', '<path d="M12 3.5V15M7.5 10.5L12 15l4.5-4.5"/>'],
    update_access: ['<circle cx="8" cy="15.5" r="4.5"/>', '<path d="M11.3 12.2L20 3.5M16.5 7l3 3"/>'],
    logs_consent: [page, '<path d="M12 17v-6M9.5 13.3L12 10.8l2.5 2.5"/>'],
    diagnostics: [page, '<path d="M9 12h1.5l1.3-2.5 1.7 5L14.7 12H16"/>'],
    latency_test: ['<circle cx="12" cy="13.5" r="7.5"/><path d="M9.5 2.8h5M12 2.8V6"/>', '<path d="M12 13.5l3-3.5"/>'],
    reset: ['<path d="M5 8.5A8.5 8.5 0 1 1 3.5 13"/>', '<path d="M4.5 3.8v5h5"/>'],
    // Your PS5s and setting up
    lan_search: ['<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0"/>', '<path d="M8.8 16a4.8 4.8 0 0 1 6.4 0M12 19.3v.01"/>'],
    chiaki_path: ['<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/>', '<path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>'],
    user: ['<path d="M4 21c1-5 4-7 8-7s7 2 8 7"/>', '<circle cx="12" cy="8" r="4"/>'],
    address: ['<rect x="3" y="6" width="18" height="12" rx="2"/>', '<path d="M7 10v4M11 10v4M15 10v4M18 10v4"/>'],
    plus: ['<circle cx="12" cy="12" r="9"/>', '<path d="M12 8v8M8 12h8"/>'],
    // Control Center buttons
    overlay: [frame, '<path d="M6 9h5M6 12h8"/>'],
    cc_buttons: [frame, '<circle cx="7.5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="16.5" cy="12" r="1.7"/>'],
    mark: ['<path d="M6 21V4"/>', '<path d="M6 4.5h11l-2.6 4 2.6 4H6"/>'],
    timer: ['<path d="M19.5 14.5A8.2 8.2 0 0 1 9.5 4.5a8.2 8.2 0 1 0 10 10z"/>', '<path d="M14.5 5h4l-4 4.5h4"/>'],
    resume: ["", '<path d="M8 5l11 7-11 7z"/>'], refresh: ['<path d="M20 12a8 8 0 1 1-2.6-5.9"/>', '<path d="M20.5 3.5v4.6h-4.6"/>'], power: [power, '<path d="M12 3v8"/>'],
    help: ['<circle cx="12" cy="12" r="9"/>', '<path d="M9.4 9.6a2.6 2.6 0 1 1 3.8 2.3c-.8.5-1.2.9-1.2 1.8M12 16.6h.1"/>'],
    about: ['<circle cx="12" cy="12" r="9"/>', '<path d="M12 11v5.5M12 7.6h.1"/>'],
    // Top bar
    gear: ['<path d="M10.3 3h3.4l.6 2.5 1.9 1.1 2.5-.7 1.7 2.9-1.8 1.9v2.3l1.8 1.9-1.7 2.9-2.5-.7-1.9 1.1-.6 2.5h-3.4l-.6-2.5-1.9-1.1-2.5.7-1.7-2.9 1.8-1.9v-2.3L3.6 8.8l1.7-2.9 2.5.7 1.9-1.1z"/>', '<circle cx="12" cy="11.9" r="2.9"/>'],
    collapse: ['<path d="M4 9V5.5A1.5 1.5 0 0 1 5.5 4H9M20 15v3.5a1.5 1.5 0 0 1-1.5 1.5H15"/>', '<path d="M14 4.5V10h5.5M14 10l6-6M10 19.5V14H4.5M10 14l-6 6"/>'],
  };
  window.SYM = (k) => (SYMS[k] ? `<svg class="ico sym" data-sym="${k}" viewBox="0 0 24 24" aria-hidden="true">${SYMS[k][0]}<g class="lit-part">${SYMS[k][1]}</g></svg>` : "");
  // The PS5 outline with its lights in one colour, for the Colour setting.
  window.SYM.console = (light) => `<span class="mini-ps5"><img src="console-off.svg" alt=""><svg viewBox="672 8 486 650" fill="none" stroke="${light}" stroke-width="22" stroke-linecap="round" aria-hidden="true"><path d="M819 74C819 77 821 82 823 90C824 98 828 108 830 122C832 136 833 156 834 176C836 196 837 218 838 240C840 262 841 285 842 310C843 335 845 365 846 390C847 415 849 437 850 460C852 483 853 507 854 530C855 553 856 586 856 597M871 75C873 75 880 75 884 78C888 80 892 84 895 89C898 94 900 100 901 108C903 116 904 124 904 140C904 156 905 183 904 205C904 227 903 249 902 270C901 291 900 310 899 330C898 350 897 368 896 390C895 412 894 437 893 460C892 483 891 507 890 530C890 553 889 586 888 597"/><path d="M985 491l5 26q3 16 20 16h47q16 0 20-16l5-26"/></svg></span>`;
})();
