// On-screen keyboard, so text entry never needs a mouse or physical keyboard.
// With the mouse it is a plain text field instead (.m-field): the same value,
// so picking the controller up half way loses nothing.
// Square = backspace, Triangle = space, Options = done, Circle = cancel.
(function () {
  const LAYOUTS = {
    ip: [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], [".", "0", ":"]],
    pin: [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"], ["0"]],
    text: [
      ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
      ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
      ["a", "s", "d", "f", "g", "h", "j", "k", "l", "-"],
      ["z", "x", "c", "v", "b", "n", "m", ".", "_", "\\"],
    ],
  };
  const el = document.getElementById("osk");
  const scrim = document.getElementById("osk-scrim");
  let state = null;
  // Drawn, so an icon sits on the line of its word.
  const icon = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
  const DEL = icon("M9 5.5h10a1.5 1.5 0 0 1 1.5 1.5v10a1.5 1.5 0 0 1-1.5 1.5H9L3 12zM11.5 9.5l5 5M16.5 9.5l-5 5"), SHIFT = icon("M12 4l8 8.5h-4V19H8v-6.5H4z"), CAPS = icon("M12 3l8 8.5h-4V16H8v-4.5H4zM8 20h8");

  function render() {
    const rows = LAYOUTS[state.layout].map((r) => `<div class="krow">${r.map((k) => `<span class="key" data-focus data-k="${k}">${k}</span>`).join("")}</div>`).join("");
    const extra = state.layout === "text"
      ? `<span class="key wide" data-focus data-k="SHIFT">${SHIFT}<span>Shift</span></span><span class="key wide space" data-focus data-k=" ">Space</span>`
      : "";
    el.innerHTML = `<label class="m-only m-field"><span>${escapeHtml(state.label)}</span><input class="m-text" type="${state.mask ? "password" : "text"}" spellcheck="false" autocomplete="off" maxlength="${state.max}" placeholder="${escapeHtml(state.placeholder || "")}"${state.layout === "text" ? "" : ' dir="ltr"'}></label>
      <div class="m-only m-field-btns"><span class="btn small" role="button" data-ok="0">Cancel</span><span class="btn small main" role="button" data-ok="1">Save</span></div>${state.ask ? `<p class="osk-ask">${escapeHtml(state.label)}</p>` : ""}<div class="preview" id="osk-preview"></div>${rows}<div class="krow">${extra}<span class="key wide" data-focus data-k="BS">${DEL}<span>Delete</span></span><span class="key wide done" data-focus data-k="DONE">Done</span></div>`;
    paint();
  }
  function paint() {
    const field = el.querySelector(".m-text"); if (field.value !== state.value) field.value = state.value;
    const p = el.querySelector("#osk-preview");
    const shown = state.mask ? state.value.replace(/./g, "•") : state.value;
    // A code of a known length has a box for each digit; an address lights each part that is right.
    const parts = state.layout === "ip" && /^[\d.]+$/.test(shown) ? shown.split(".") : null;
    if (state.boxes) { p.innerHTML = Array.from({ length: state.boxes }, (_, i) => `<b class="cell${i === shown.length ? " now" : ""}">${escapeHtml(shown[i] || "")}</b>`).join(""); const now = p.querySelector(".now"); if (now) MOTION.next(now); }
    else if (parts) p.innerHTML = `${parts.map((x, i) => `<b class="part${x !== "" && +x <= 255 && i < 4 ? " good" : ""}">${escapeHtml(x)}</b>`).join(".")}<span class="caret"></span>`;
    else p.innerHTML = `${escapeHtml(shown) || `<span style="color:rgba(255,255,255,.4)">${escapeHtml(state.placeholder || "")}</span>`}<span class="caret"></span>`;
    if (state.onInput) state.onInput(state.value);
  }
  function escapeHtml(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]); }

  // 0 off, 1 for the next letter, 2 (Shift again) until it's pressed once more.
  function setShift(n) {
    state.shift = n;
    el.querySelectorAll(".key[data-k]").forEach((x) => { if (/\S/.test(x.dataset.k) && x.dataset.k.length === 1) x.textContent = n ? x.dataset.k.toUpperCase() : x.dataset.k; });
    const s = el.querySelector('[data-k="SHIFT"]');
    if (s) { s.innerHTML = n === 2 ? `${CAPS}<span>Capitals</span>` : `${SHIFT}<span>Shift</span>`; s.classList.toggle("on", n > 0); }
  }
  function press(k) {
    if (k === "BS") state.value = state.value.slice(0, -1);
    else if (k === "DONE") return finish(true);
    else if (k === "SHIFT") { setShift((state.shift + 1) % 3); return; }
    else if (state.value.length < (state.max || 64)) { state.value += state.shift ? k.toUpperCase() : k; if (state.shift === 1 && /[a-z]/.test(k)) setShift(0); }
    paint();
  }
  function finish(ok) {
    const s = state; state = null;
    el.classList.remove("show"); scrim.classList.remove("show");
    NAV.keyHook = null;
    NAV.pop();
    s.resolve(ok ? s.value : null);
  }

  el.addEventListener("confirm", (ev) => { const k = ev.target.closest(".key"); if (k) press(k.dataset.k); });

  // The mouse's field: what can't be in a PIN or an address is dropped as it's typed.
  const NOT = { pin: /\D/g, ip: /[^\da-z.:-]/gi };
  el.addEventListener("input", (ev) => {
    const f = ev.target, clean = (s) => s.replace(NOT[state.layout] || "", ""), at = clean(f.value.slice(0, f.selectionStart)).length;
    state.value = clean(f.value).slice(0, state.max); paint(); f.setSelectionRange(at, at); // the cursor stays where it was
  });
  el.addEventListener("keydown", (ev) => { if (ev.target.tagName === "INPUT" && (ev.key === "Enter" || ev.key === "Escape")) { ev.preventDefault(); ev.stopPropagation(); finish(ev.key === "Enter"); } });
  el.addEventListener("click", (ev) => { const b = ev.target.closest("[data-ok]"); if (b) { ev.stopPropagation(); finish(b.dataset.ok === "1"); } });
  scrim.addEventListener("click", () => { if (state) finish(false); });

  window.OSK = {
    close: () => { if (state) finish(false); },
    open({ label = "", layout = "text", value = "", placeholder = "", max = 64, mask = false, boxes = 0, ask = false, onInput } = {}) {
      return new Promise((resolve) => {
        state = { label, layout, value: String(value || ""), placeholder, max, mask, boxes, ask, onInput, resolve, shift: 0 };
        render();
        el.classList.add("show"); scrim.classList.add("show");
        // Physical keyboard typing goes straight into the field, and Enter after
        // it is Done; after an arrow key Enter presses the key the ring is on.
        let typed = false;
        NAV.keyHook = (ev) => {
          if (ev.key.length === 1 && !ev.ctrlKey && !ev.metaKey) { typed = true; if (state.value.length < max && !(boxes && /\D/.test(ev.key))) { state.value += ev.key; paint(); } return true; }
          if (ev.key === "Backspace") { typed = true; press("BS"); return true; }
          if (ev.key.startsWith("Arrow")) typed = false;
          if (ev.key === "Enter" && (ev.ctrlKey || typed)) { finish(true); return true; }
          return false;
        };
        NAV.push({
          root: el,
          initial: `.key[data-k="${layout === "text" ? "q" : "1"}"]`,
          prompts: [["cross", "Enter"], ["square", "Delete"], ...(layout === "text" ? [["triangle", "Space"]] : []), ["options", "Done"], ["circle", "Cancel"]],
          onBack: () => finish(false),
          onAction: (a) => {
            if (a === "square") { press("BS"); return true; }
            if (a === "triangle" && layout === "text") { press(" "); return true; }
            if (a === "options") { finish(true); return true; }
            return false;
          },
        });
        if (MOUSE.on) { const f = el.querySelector(".m-text"); f.focus(); f.select(); }
      });
    },
  };
})();
