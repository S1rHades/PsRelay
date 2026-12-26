"""The pywebview shell: one menu window (the engine draws the Control Center).

Startup path is kept short so the first frame appears fast: only pywebview
and the config are touched before the window opens. The controller reader
starts with the window (v2.23: it used to wait for the page, which left the
controller dead for seconds after launch); chiaki-ng lookup and discovery
start after the page has loaded.

While a stream is running:
  * the menu window is hidden, so WebView2 throttles it to near-zero cost,
  * the page gets `body.streaming`, which stops every CSS animation and the
    ambient canvas,
  * PSRelay drops itself to below-normal CPU priority (see runner.py).
"""

from __future__ import annotations

import json
import queue
import shutil
import threading
import time
from dataclasses import asdict
from pathlib import Path

try:
    import webview
except Exception as _e:  # pragma: no cover - surfaced to the user in run()
    webview = None
    _WEBVIEW_ERROR = _e

from .. import __version__
from ..core import chiaki, desktop, remembered
from ..core.config import AppConfig, Console, StreamSettings, WatchdogSettings, snap_bitrate
from ..core.network import discover
from ..core.runner import StreamSession
from ..core.validation import parse_host, parse_mtu, parse_pin

WEB = Path(__file__).parent / "web"


class Api:
    """Methods callable from JavaScript as `pywebview.api.<name>(...)`."""

    def __init__(self, shell: "Shell"):
        self._shell = shell

    # ---- state -------------------------------------------------------------
    def get_state(self):
        s = self._shell
        return {
            "version": __version__,
            "config": _config_for_ui(s.cfg),
            "defaults": _config_for_ui(AppConfig()),  # v2.40: which settings you changed
            "chiaki_found": str(s.chiaki_exe) if s.chiaki_exe else "",
            "chiaki_bundled": chiaki.is_bundled(s.chiaki_exe),
            "registered": s.registered,
            "streaming": bool(s.session and s.session.active),
            "controller": s.gamepad.battery if s.gamepad else None,
            # Once: the settings file couldn't be read in full (a copy was kept).
            "notice": self._take_load_problem(),
            "updated": self._new_version(),
            "last_session": self._last_session(),
            "recent_sessions": self._recent_sessions(),
            "connect_times": self._connect_times(),
            "clock24": desktop.clock24(),
            "remembered": remembered.load(),
        }

    def remember(self, key, value):
        remembered.keep(key, value)

    def screen_and_mics(self):
        """For Settings: is Windows' HDR on, and which microphones are there."""
        from ..input.miccheck import names

        s = self._shell.session
        return {"hdr": desktop.hdr_state(), "mics": None if s and s.active else names()}

    def forget_bitrate(self):
        """Auto bitrate starts from the Bitrate setting again, for every PS5."""
        cfg = self._shell.cfg
        for c in cfg.consoles:
            c.auto_home_mbps = c.auto_away_mbps = 0
        cfg.save()
        return {"ok": True, "config": _config_for_ui(cfg)}

    def _new_version(self):
        """True once after an update (v2.38): Settings lights up the version number."""
        cfg, seen = self._shell.cfg, self._shell.cfg.seen_version
        if seen != __version__:
            cfg.seen_version = __version__
            try:
                cfg.save()
            except OSError:
                pass  # a full or read-only disk: home still has to load
        return bool(seen) and seen != __version__

    @staticmethod
    def _connect_times():
        """v1.92 (field guide: perceived waiting time): how long connecting
        usually takes, per console: the median of its last 5 connects, in
        whole seconds, for the connecting screen's "usually about N s"."""
        from ..core import report

        try:
            return report.connect_times(report.recent(40))
        except Exception:
            return {}

    @staticmethod
    def _last_session():
        """v1.88: the home screen's "Last stream" line (UX laws: peak-end)."""
        from ..core import report

        try:
            for sm in reversed(report.recent(1)):
                if sm.get("played_s"):
                    sm = report.as_now(sm)
                    return {k: sm.get(k) for k in ("console", "grade", "played_s", "route", "started")}
        except Exception:
            pass
        return None

    # v2.2: what the home screen's Recent streams row, the stream details and
    # the history page show (newest first; every stream the history keeps).
    SESSION_KEYS = ("console", "grade", "played_s", "route", "started", "connect_s", "fps_avg", "fps_min", "fps_target",
                    "mbps_avg", "ps_target_mbps", "rtt_ms", "loss_avg_pct", "loss_max_pct", "unrepaired_per_min",
                    "frames_lost", "reconnects", "pc_ms", "decode", "decode_ms", "resolution", "timeline", "compared")

    @classmethod
    def _recent_sessions(cls):
        from ..core import report

        try:
            out = []
            for sm in reversed(report.recent(report.KEEP_SESSIONS)):
                if not sm.get("played_s"):
                    continue
                sm = report.as_now(sm)
                d = {k: sm.get(k) for k in cls.SESSION_KEYS}
                d["cause"] = report.cause(sm)  # also for streams from before v2.40
                st = sm.get("settings") or {}
                d["settings"] = {k: st.get(k) for k in ("codec", "bitrate_mbps", "resolution", "fps")}
                out.append(d)
            return out
        except Exception:
            return []

    def _take_load_problem(self) -> str:
        cfg = self._shell.cfg
        msg, cfg.load_problem = cfg.load_problem, ""
        return msg

    def get_telemetry(self):
        s = self._shell
        return {"battery": s.gamepad.battery if s.gamepad else {"connected": False}}

    # ---- consoles ----------------------------------------------------------
    def validate_host(self, raw):
        value, err = parse_host(raw)
        return {"value": value, "error": err}

    def validate_pin(self, raw):
        value, err = parse_pin(raw)
        return {"value": value, "error": err}

    def add_console(self, name, host, nickname):
        host_v, err = parse_host(host)
        if err:
            return {"ok": False, "error": err}
        nickname = (nickname or "").strip()
        if not nickname:
            return {"ok": False, "error": "Pick the PS5's chiaki-ng registration."}
        c = Console(name=(name or nickname).strip()[:40], host=host_v, nickname=nickname)
        self._shell.cfg.consoles.append(c)
        self._shell.cfg.save()
        return {"ok": True, "config": _config_for_ui(self._shell.cfg)}

    def add_psn_console(self, name, duid):
        """Add a console from the PSN account. No local network needed: it
        connects through PSN, which pairs with the console as it connects."""
        shell = self._shell
        if not shell.psn_state().get("signed_in"):
            return {"ok": False, "error": "Sign in to PSN first."}
        name = (name or "").strip()
        duid = (duid or "").strip()
        if not name or not duid:
            return {"ok": False, "error": "That PS5's PSN details are missing. Search again."}
        # PSRelay's engine connects with the PSN device ID alone: nothing to
        # set up in chiaki-ng for a console added through PSN.
        cfg = shell.cfg
        if not any(c.duid == duid or c.nickname == name for c in cfg.consoles):
            cfg.consoles.append(Console(name=name[:40], host="", nickname=name, duid=duid))
            cfg.save()
        shell.refresh_chiaki()
        return {"ok": True, "nickname": name, "config": _config_for_ui(cfg)}

    def diagnostics_save(self):
        """Write the diagnostics report to the Desktop; returns its path and text."""
        from ..core import diagnostics
        from ..core.applog import log

        sh = self._shell
        try:
            text = diagnostics.build(sh.cfg, sh._psn_account or None, sh.chiaki_exe)
            path = diagnostics.save_to_desktop(text)
        except Exception as e:
            log.exception("Diagnostics report failed")
            return {"ok": False, "error": f"Couldn't write the report: {e}"}
        log.info("Diagnostics report saved: %s", path)
        self._report = path
        return {"ok": True, "path": str(path), "text": text}

    def show_report(self):
        """Opens the folder with the report just saved, the file selected."""
        path = getattr(self, "_report", None)
        if path and _is_windows():
            import subprocess

            subprocess.Popen(["explorer", "/select,", str(path)])
        return True

    def set_fullscreen(self, on):
        return self._shell.set_fullscreen(bool(on))

    def remove_console(self, index):
        cfg = self._shell.cfg
        if 0 <= index < len(cfg.consoles):
            cfg.consoles.pop(index)
            cfg.last_console = 0
            cfg.save()
        return _config_for_ui(cfg)

    def rename_console(self, index, name):
        cfg = self._shell.cfg
        name = " ".join(str(name or "").split())[:40]
        if not name:
            return {"ok": False, "error": "Type a name first."}
        if not 0 <= index < len(cfg.consoles):
            return {"ok": False, "error": "That PS5 isn't in the list any more."}
        c = cfg.consoles[index]
        if any(o is not c and o.name == name for o in cfg.consoles):  # streams are kept by name
            return {"ok": False, "error": "Another PS5 already has that name."}
        c.name = name
        cfg.save()
        return {"ok": True, "config": _config_for_ui(cfg)}

    def set_console_route(self, index, route):
        """Connect via: "auto", "home" (home network only) or "psn" (PSN only)."""
        from ..core.config import CONSOLE_ROUTES

        cfg = self._shell.cfg
        if 0 <= index < len(cfg.consoles) and route in CONSOLE_ROUTES:
            c = cfg.consoles[index]
            if route != "home" or c.host:
                c.route = route
                cfg.save()
        return _config_for_ui(cfg)

    def set_console_model(self, index, model):
        """Which PS5 it is ("" = the first PS5, "slim", "pro", ...): only its drawing."""
        from ..core.config import CONSOLE_MODELS

        cfg = self._shell.cfg
        if 0 <= index < len(cfg.consoles) and model in CONSOLE_MODELS:
            cfg.consoles[index].model = model
            cfg.save()
        return _config_for_ui(cfg)

    def discover(self, full: bool = False):
        """Consoles on the local network, only with the user's permission.
        full: also message every address on the network (Add Console's
        search); otherwise only broadcasts and the consoles already added."""
        cfg = self._shell.cfg
        if cfg.lan_search != "yes":
            return []
        hosts = [c.host for c in cfg.consoles if c.host]
        found = discover(hosts, sweep=bool(full))
        return [d.as_dict() for d in found]

    def set_lan_search(self, allowed):
        cfg = self._shell.cfg
        cfg.lan_search = "yes" if allowed else "no"
        cfg.save()
        return _config_for_ui(cfg)

    def set_logs_consent(self, agreed):
        """The first-launch page's answer (v1.87), and Settings > System's
        Share stream logs. v1.92: a real choice; either answer lets PSRelay be
        used. Saying no also drops logs still waiting to be sent."""
        cfg = self._shell.cfg
        cfg.logs_consent = agreed is True
        cfg.logs_answered = True
        cfg.save()
        if not cfg.logs_consent:
            from ..core import logupload

            logupload.clear_queue()
        return _config_for_ui(cfg)

    def refresh_registered(self):
        self._shell.refresh_chiaki()
        return {"registered": self._shell.registered, "chiaki_found": str(self._shell.chiaki_exe or "")}

    PROJECT = "https://github.com/S1rHades/PsRelay"

    def open_project(self):
        """About: PSRelay's page in the default browser (fixed URL only)."""
        import webbrowser

        webbrowser.open(self.PROJECT)
        return {"ok": True}

    def chiaki_folder_hint(self):
        from ..core import chiaki as _c

        return {"folders": [str(d) for d in _c.candidate_dirs()[:3]]}

    def pair_console(self, host, pin, use_window=False):
        """Pair a PS5. Signed in to PSN: PSRelay pairs it itself (a port of
        chiaki-ng's pairing, saved where chiaki-ng reads it), no extra window.
        Otherwise, or if asked, chiaki-ng's pairing window opens instead."""
        from ..core import regist

        host_v, err = parse_host(host)
        if err:
            return {"ok": False, "error": err}
        pin_v, err = parse_pin(pin)
        if err:
            return {"ok": False, "error": err}
        shell = self._shell
        if shell.session and shell.session.active:
            return {"ok": False, "error": "Finish your stream first, then pair."}
        exe = shell.chiaki_exe
        if not exe:
            return {"ok": False, "error": "The streaming engine is missing. Re-extract PSRelay."}
        acc = shell.psn_state()
        if acc.get("signed_in") and not use_window:
            try:
                r = regist.register(host_v, pin_v, acc["account_id"])
                chiaki.save_registered_host(r)
            except regist.RegistError as e:
                return {"ok": False, "error": str(e), "can_use_window": True}
            except OSError as e:
                return {"ok": False, "error": f"Paired, but couldn't save it for the streaming engine: {e}", "can_use_window": True}
            shell.refresh_chiaki()
            return {"ok": True, "nickname": r.nickname or host_v}
        import subprocess

        subprocess.Popen([str(exe)])
        return {"ok": False, "handoff": True}

    def open_chiaki_for_registration(self):
        """chiaki-ng does the PIN registration itself; open its main window."""
        exe = self._shell.chiaki_exe
        if not exe:
            return {"ok": False, "error": "chiaki-ng wasn't found. Press Up on home, then Pairing helper, to set its folder."}
        import subprocess

        subprocess.Popen([str(exe)])
        return {"ok": True}

    # ---- settings ----------------------------------------------------------
    def save_settings(self, data):
        cfg = self._shell.cfg
        st = data.get("stream", {})
        mtu, err = parse_mtu(st.get("mtu"))
        if err:
            return {"ok": False, "error": err}
        # Merge over what's saved, field by field from the dataclass itself: a
        # hand-written list here once dropped every setting added later
        # (Picture fit, Picture colour, FSR sharpness / noise filter, volume).
        known = asdict(cfg.stream)
        merged = {**known, **{k: v for k, v in st.items() if k in known}, "mtu": mtu}
        for k in ("resolution", "fps"):
            try:
                merged[k] = int(merged[k])
            except (TypeError, ValueError):
                merged[k] = known[k]
        cfg.stream = StreamSettings(**merged).normalised()
        wd = data.get("watchdog")
        if isinstance(wd, dict):
            cfg.watchdog = WatchdogSettings(**{**asdict(cfg.watchdog), **wd}).normalised()
        if isinstance(data.get("controls"), dict):
            from ..core.controls import ControlsSettings

            cfg.controls = ControlsSettings(**{**asdict(cfg.controls), **{k: v for k, v in data["controls"].items() if k in asdict(cfg.controls)}}).normalised()
            if self._shell.gamepad:
                self._shell.gamepad.control_center = cfg.controls.control_center
        from ..core.config import ACCENTS, APP_ICONS, BACKGROUNDS, DIM_HOURS, LEVELS, LIGHT_BARS, LOOKS

        if data.get("app_icon") in APP_ICONS and data["app_icon"] != cfg.app_icon:
            cfg.app_icon = data["app_icon"]
            set_window_icon(cfg.app_icon)
        if data.get("accent") in ACCENTS:
            cfg.accent = data["accent"]
        if data.get("background") in BACKGROUNDS:
            cfg.background = data["background"]
        if data.get("lan_search") in ("yes", "no"):
            cfg.lan_search = data["lan_search"]
        if isinstance(data.get("reduce_motion"), bool):
            cfg.reduce_motion = data["reduce_motion"]
        if data.get("dim_from") in DIM_HOURS:
            cfg.dim_from = int(data["dim_from"])
        for k, vals in LOOKS.items():
            if data.get(k) in vals:
                setattr(cfg, k, data[k])
        if isinstance(data.get("high_contrast"), bool):
            cfg.high_contrast = data["high_contrast"]
        if "custom_mix" in data:
            from ..core.config import clean_mix

            cfg.custom_mix = clean_mix(data["custom_mix"])
        if "custom_lag" in data:
            from ..core.config import LAG_KEYS, clean_mix

            cfg.custom_lag = clean_mix(data["custom_lag"], LAG_KEYS)
        if isinstance(data.get("menu_sounds"), bool):
            cfg.menu_sounds = data["menu_sounds"]
        if data.get("on_start") in ("home", "connect"):
            cfg.on_start = data["on_start"]
        if "chiaki_path" in data:
            cfg.chiaki_path = str(data["chiaki_path"]).strip()
            self._shell.refresh_chiaki_async()
        cfg.save()
        return {"ok": True, "config": _config_for_ui(cfg)}

    # ---- Wi-Fi strength by the clock ---------------------------------------
    def get_link(self):
        """How this PC reaches the network right now. Windows' cached state: no scan."""
        from ..core import wifi

        s = self._shell
        if s.session and s.session.active:
            return {"kind": "unknown"}
        return wifi.link_now()

    # ---- hardware & Wi-Fi check --------------------------------------------
    def run_hw_check(self):
        """Blocking (~3 s); pywebview runs JS API calls off the UI thread."""
        from dataclasses import asdict as _asdict

        from ..core import hwcheck

        cfg = self._shell.cfg
        host = cfg.consoles[cfg.last_console].host if cfg.consoles else ""
        report = hwcheck.run_check(host)
        rec = hwcheck.recommend(report)
        return {"report": report.as_dict(), "recommended": _asdict(rec.settings), "current": _asdict(cfg.stream),
                "reasons": rec.reasons, "warnings": rec.warnings}

    def restore_defaults(self):
        """Settings → PSRelay → Restore defaults: stream and reconnect settings
        as on a new install, straight from the dataclasses (nothing forgotten)."""
        cfg = self._shell.cfg
        cfg.stream = StreamSettings().normalised()
        cfg.watchdog = WatchdogSettings().normalised()
        cfg.save()
        return {"ok": True, "config": _config_for_ui(cfg)}

    def apply_settings(self, stream: dict):
        cfg = self._shell.cfg
        mtu, err = parse_mtu(stream.get("mtu"))
        if err:
            return {"ok": False, "error": err}
        cfg.stream = StreamSettings(**{**asdict(cfg.stream), **{k: v for k, v in stream.items() if k in asdict(cfg.stream)}, "mtu": mtu}).normalised()
        cfg.save()
        return {"ok": True, "config": _config_for_ui(cfg)}

    # ---- updates -----------------------------------------------------------
    def check_update(self):
        return self._shell.check_update()

    def install_update(self):
        return self._shell.install_update()

    def set_token_from_clipboard(self):
        from ..core import secrets

        text = secrets.read_clipboard_text().strip()
        if not text:
            return {"ok": False, "error": "The clipboard is empty. Copy your GitHub token first."}
        if not (text.startswith("github_pat_") or text.startswith("ghp_")) or " " in text:
            return {"ok": False, "error": "That doesn't look like a GitHub token (they start with github_pat_ or ghp_)."}
        secrets.save_token(text)
        return {"ok": True, **self._shell.update_state()}

    def clear_token(self):
        from ..core import secrets

        secrets.clear_token()
        return self._shell.update_state()

    def get_update_state(self):
        return self._shell.update_state()

    # ---- streaming ---------------------------------------------------------
    def connect(self, index, attempt=0, via=""):
        """Stream from this PS5.
        attempt: the page's number for this try (v2.9), stamped on every event
        of this stream so the page can drop late events from an earlier try.
        via: "psn" to go through PSN this once, whatever the PS5 is set to."""
        try:
            attempt = int(attempt)
        except (TypeError, ValueError):
            attempt = 0
        return self._shell.connect(index, attempt, via)

    def disconnect(self, why: str = ""):
        # v1.93: the page says which button ("stream menu", "cancel connecting" ...).
        why = " ".join(str(why or "").split())[:60]
        self._shell.disconnect(f"{why or 'Disconnect'} (app)")
        return True

    def set_overlay(self, mode):
        """The performance strip (off / top / side): saved, and applied to a running stream."""
        from ..core.config import OVERLAY_MODES

        sh = self._shell
        if mode not in OVERLAY_MODES:
            return {"ok": False}
        sh.cfg.stream.overlay = mode
        sh.cfg.save()
        if sh.session and sh.session.active:
            sh.session.set_overlay(mode)
        return {"ok": True, "mode": mode}

    def reconnect(self, why: str = ""):
        sh = self._shell
        if sh.session:
            def run():
                sh.session.reconnect(why or "Reconnecting as you asked")
                sh._embed_stream()  # a new engine window: frame it again
            threading.Thread(target=run, daemon=True).start()
        return True

    def psn_state(self):
        return self._shell.psn_state()

    def psn_sign_in(self):
        return self._shell.psn_sign_in()

    def psn_sign_out(self):
        return self._shell.psn_sign_out()

    # ---- controls / button mapping -----------------------------------------
    def _mapping_state(self):
        """(vidpid, name, default pairs, current pairs) for the active pad, or None."""
        from ..core import controls

        gp = self._shell.gamepad
        info = dict(gp.info) if gp else {}
        if not info or not (gp and gp.battery.get("connected")):
            return None
        vidpid = controls.vidpid_from_guid(info.get("guid", ""))
        default = {k: v for k, v in (info.get("mapping") or {}).items() if isinstance(v, str)}
        saved = controls.load_mapping(vidpid) if vidpid else None
        name, current = controls.parse_mapping(saved) if saved else (info.get("name") or "Controller", default)
        return vidpid, name, default, current, bool(saved)

    def controller_info(self):
        from ..core import controls

        st = self._mapping_state()
        if not st:
            return {"connected": False}
        vidpid, name, default, current, saved = st
        gp = self._shell.gamepad
        label = lambda k: controls.BUTTON_LABEL.get(k, k.upper()) if k else "Nothing"
        # One row per physical button: what it sends now (v2.18, read per button).
        rows = [{"key": k, "label": label(k), "sends": v, "sends_label": label(v), "custom": v != k}
                for k, v in controls.sends_by_button(default, current).items()]
        return {"connected": True, "name": gp.info.get("name", "Controller"), "vidpid": vidpid,
                "customised": saved, "rows": rows, "family": gp.battery.get("family")}

    def find_button(self):
        """Listen for one press; push {"type": "remap_found", "button": key or None, "reason": ...}."""
        from ..core import controls

        sh = self._shell
        if sh.session and sh.session.active:
            return {"ok": False, "error": "Finish your stream first."}
        st = self._mapping_state()
        if not st or not st[0]:
            return {"ok": False, "error": "Connect a controller first."}
        default = st[2]

        def got(raw):
            k = controls.physical_for_raw(default, raw)
            reason = "ps" if k == "ps" else None if k else "unknown"
            sh._push(sh.main, {"type": "remap_found", "button": None if reason else k, "reason": reason})

        sh.gamepad.capture = got
        return {"ok": True}

    def assign_button(self, button, sends):
        """Physical `button` (named by its default job) now sends `sends`; whatever sent that swaps."""
        from ..core import controls

        if button not in controls.REMAPPABLE or sends not in controls.REMAPPABLE:
            return {"ok": False, "error": "That button can't be changed."}
        st = self._mapping_state()
        if not st or not st[0]:
            return {"ok": False, "error": "Connect a controller first."}
        vidpid, name, default, current, _ = st
        raw = default.get(controls.SDL_NAME[button])
        if not raw:
            return {"ok": False, "error": "This controller has no such button."}
        try:
            controls.save_mapping(vidpid, controls.build_mapping(name, controls.remap(current, sends, raw)))
        except OSError as e:
            return {"ok": False, "error": f"Couldn't save the mapping: {e}"}
        return {"ok": True, "info": self.controller_info()}

    # ---- v2.40: try the controller and the microphone (Settings, before a stream)
    def controllers(self):
        gp = self._shell.gamepad
        return list(gp.pads) if gp else []

    def watch_controller(self, on):
        """Send every change on the controller to the page ({"type": "pad", "state"}); the menu gets no presses meanwhile."""
        sh = self._shell
        if not sh.gamepad or (sh.session and sh.session.active):
            return False
        sh.gamepad.watch = (lambda st: sh._nav_q.put({"type": "pad", "state": st})) if on else None
        return True

    def try_controller(self, what, value):
        gp = self._shell.gamepad
        if gp and what == "vibration" and value in LEVELS:
            gp.try_vibration(value)
        elif gp and what == "light" and value and value in LIGHT_BARS:
            gp.try_light(value)
        return True

    def mic_check(self, on):
        """Start or stop showing how loud the microphone is ({"type": "mic_level", "v"})."""
        from ..input.miccheck import MicCheck

        sh = self._shell
        with sh.mic_lock:  # one at a time, or a check could be left open
            if sh.mic_check:
                sh.mic_check.stop()
                sh.mic_check = None
            if not on:
                return {"ok": True}
            if sh.session and sh.session.active:
                return {"ok": False, "error": "Finish your stream first."}
            m = MicCheck(lambda v: sh._nav_q.put({"type": "mic_level", "v": v}))
            try:
                name = m.start(sh.cfg.stream.mic_device)
            except Exception:
                m.stop()
                return {"ok": False, "error": "Windows found no microphone PSRelay can use. Check Windows' Settings, Privacy, Microphone."}
            sh.mic_check = m
            return {"ok": True, "name": name}

    def cancel_remap(self):
        if self._shell.gamepad:
            self._shell.gamepad.capture = None
        return True

    def reset_mapping(self):
        from ..core import controls

        info = self.controller_info()
        if info.get("vidpid"):
            try:
                controls.save_mapping(info["vidpid"], None)
            except OSError as e:
                return {"ok": False, "error": str(e)}
        return {"ok": True, "info": self.controller_info()}

    def psn_consoles(self):
        """Consoles on the signed-in PSN account (name, Remote Play on/off)."""
        from ..core import psn

        acc = self._shell._psn_account
        if not acc:
            return {"ok": False, "consoles": []}
        try:
            acc = psn.ensure_fresh(acc)
            return {"ok": True, "consoles": psn.list_consoles(acc.auth_token)}
        except psn.PSNError as e:
            return {"ok": False, "consoles": [], "error": str(e)}

    def retry_now(self):
        s = self._shell.session
        if s and s.watchdog:
            s.watchdog.retry_now()
        return True

    def login_pin(self, pin):
        """v2.51: the PS5's login PIN, typed while connecting."""
        s, pin = self._shell.session, str(pin or "")
        if s and pin.isascii() and pin.isdigit() and len(pin) <= 8:
            s.enter_login_pin(pin)
            return True
        return False

    def quit(self):
        self._shell.quit()


# v1.93: what the user did in PSRelay's menus, one log line per action, so a
# stream's log shows what happened around it (a setting picked, Reconnect,
# Disconnect, a console added). Name -> which arguments may be logged: only
# plain choices (an index, on/off, a mode), never a name, address, PIN or
# token. Polling calls (get_state, psn_state ...) aren't logged.
def _windows_is_closing() -> bool:
    """Windows is shutting down or signing out, so it mustn't be kept waiting."""
    try:
        import ctypes

        return bool(ctypes.windll.user32.GetSystemMetrics(0x2000))  # SM_SHUTTINGDOWN
    except Exception:
        return False


def icon_file(finish: str) -> Path:
    """The window icon for Settings > Appearance > App icon (v2.5). The exe's
    own icon (Explorer, pinned shortcuts) stays Night: Windows reads that
    from the file, so it can't follow the setting."""
    f = WEB / f"psrelay-{finish}.ico"
    return f if f.is_file() else WEB / "psrelay.ico"


def set_window_icon(finish: str) -> bool:
    """Swaps the open window's title-bar and taskbar icon (WM_SETICON) so a
    change in Settings shows at once. Windows only; never while streaming
    matters, as Settings can't be open then."""
    if not _is_windows():
        return False
    try:
        import ctypes
        import os

        from ..core.embed import _find_window

        hwnd = _find_window(os.getpid(), "PSRelay")
        if not hwnd:
            return False
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.LoadImageW.restype = ctypes.c_void_p
        u.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        path = str(icon_file(finish))
        # The sizes Windows wants at the current display scale (SM_CXSMICON,
        # SM_CXICON): 20/24 px small icons at 125/150 %, not a stretched 16.
        small, big = u.GetSystemMetrics(49) or 16, u.GetSystemMetrics(11) or 32
        for which, size in ((0, small), (1, big)):  # ICON_SMALL, ICON_BIG
            h = u.LoadImageW(None, path, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                u.SendMessageW(hwnd, 0x0080, which, h)  # WM_SETICON
        return True
    except Exception:  # cosmetic: never let an icon break saving settings
        return False


UI_ACTIONS = {
    "connect": ("index",), "disconnect": ("why",), "reconnect": ("why",), "retry_now": (), "login_pin": (),
    "set_fullscreen": ("on",), "set_overlay": ("mode",), "set_console_route": ("index", "route"), "set_console_model": ("index", "model"),
    "remove_console": ("index",), "rename_console": ("index",), "add_console": (), "add_psn_console": (), "pair_console": ("use_window",),
    "discover": ("full",), "set_lan_search": ("allowed",), "set_logs_consent": ("agreed",),
    "save_settings": (), "apply_settings": (), "restore_defaults": (), "run_hw_check": (),
    "check_update": (), "install_update": (), "psn_sign_in": (), "psn_sign_out": (),
    "find_button": (), "assign_button": ("button", "sends"), "cancel_remap": (), "reset_mapping": (), "diagnostics_save": (),
    "quit": (), "open_chiaki_for_registration": (), "clear_token": (),
    "games_refresh": (), "game_pin": (), "game_hide": (), "games_unhide": (),
}


def _logged(fn, name: str, safe: tuple):
    import functools
    import inspect

    params = [p for p in inspect.signature(fn).parameters if p != "self"]

    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        try:
            from ..core.applog import log

            shown = []
            for i, v in enumerate(args):
                if i < len(params) and params[i] in safe and isinstance(v, (bool, int, float, str)) and len(str(v)) <= 60:
                    shown.append(f"{params[i]}={v}")
            for k, v in kwargs.items():
                if k in safe and isinstance(v, (bool, int, float, str)) and len(str(v)) <= 60:
                    shown.append(f"{k}={v}")
            log.info("UI: %s%s", name, f" ({', '.join(shown)})" if shown else "")
        except Exception:
            pass
        return fn(self, *args, **kwargs)

    return wrapper


for _name, _safe in UI_ACTIONS.items():
    if hasattr(Api, _name):
        setattr(Api, _name, _logged(getattr(Api, _name), _name, _safe))


def _config_for_ui(cfg: AppConfig) -> dict:
    return asdict(cfg)


class Shell:
    def __init__(self):
        self._t0 = time.monotonic()
        self.cfg = AppConfig.load()
        self.session: StreamSession | None = None
        self.gamepad = None
        self.mic_check = None
        self.mic_lock = threading.Lock()
        self.chiaki_exe = None
        self.registered: list[str] = []
        self.api = Api(self)
        self.cc_open = False  # the in-stream Control Center (drawn by the engine)
        self._psn_account = None  # loaded on first use; False = signed out
        self._psn_busy = False
        self.update: dict = {"status": "idle", "release": None, "error": ""}
        self._update_lock = threading.Lock()
        self.log_uploader = None  # v1.87: stream logs to GitHub, between streams

        self.main = webview.create_window(
            "PSRelay",
            url=str(WEB / "index.html"),
            js_api=self.api,
            width=1280,
            height=720,
            min_size=(960, 600),
            background_color="#05070d",
            fullscreen=self.cfg.fullscreen,
        )
        try:
            self.main.events.before_show += self._place_window
        except AttributeError:  # an older pywebview: Windows picks the place
            pass
        self.main.events.loaded += self._after_load
        self.main.events.closing += self._on_closing
        self.main.events.closed += self.quit
        # v2.23: read the controller from the start, in parallel with WebView2
        # starting up. Importing pygame and opening SDL's controller drivers
        # takes a moment on a cold start, and it used to begin only once the
        # page had loaded, so the controller did nothing for several seconds
        # after the window appeared. Presses before the page is ready are
        # dropped (there is nothing to move yet); the pad's state is pushed
        # the moment the page loads.
        self._closing = False
        self._page_ready = threading.Event()
        self._nav_q: queue.SimpleQueue = queue.SimpleQueue()
        threading.Thread(target=self._nav_sender, name="psrelay-nav", daemon=True).start()
        self._start_gamepad()
        # The stream shows inside this window (core/embed.py); keep it framed
        # when the window moves or resizes. Only these events: no polling.
        from ..core.embed import Embedder

        self.embed = Embedder(owner_title="PSRelay")
        for ev in ("moved", "resized", "maximized", "restored"):
            try:
                getattr(self.main.events, ev).__iadd__(lambda *a: self.embed.place())
            except Exception:
                pass

    # ---- the window's size and place (v2.41) -------------------------------
    def _hwnd(self) -> int:
        try:
            return int(self.main.native.Handle.ToInt64())
        except Exception:
            return 0

    def _place_window(self, *_):
        if not self.cfg.fullscreen:
            desktop.put_window(self._hwnd(), self.cfg.window_place)

    def _keep_place(self):
        """Remembered when PSRelay closes or goes full screen, not at each move."""
        place = [] if self.cfg.fullscreen else desktop.window_place(self._hwnd())
        if place and place != self.cfg.window_place:
            self.cfg.window_place = place
            try:
                self.cfg.save()
            except OSError:
                pass  # a full disk mustn't keep the window open

    # ---- lifecycle ---------------------------------------------------------
    def _start_gamepad(self):
        from ..input.gamepad import Gamepad

        self.gamepad = Gamepad(self._on_action, self.cfg.ps_long_press_ms)
        self.gamepad.control_center = self.cfg.controls.control_center
        self.gamepad.on_controller = self._on_controller
        self.gamepad.start()

    def _on_controller(self, info: dict):
        # Before the page is ready it reads the pad from get_state instead.
        if self._page_ready.is_set():
            self._nav_q.put({"type": "controller", **info})

    def _nav_sender(self):
        # One thread sends controller events to the page, in order, so the
        # reader never waits on the page (evaluate_js blocks until the page
        # answers, and a busy page used to stall the reader's 120 Hz loop).
        while True:
            payload = self._nav_q.get()
            self._push(self.main, payload)

    def _after_load(self):
        from ..core.applog import log

        if not self._page_ready.is_set():
            log.info("Page ready %d ms after start", (time.monotonic() - self._t0) * 1000)
        self._page_ready.set()
        if self.gamepad and self.gamepad.battery.get("connected"):
            self._nav_q.put({"type": "controller", **self.gamepad.battery})
        self.refresh_chiaki_async()
        self._report_last_update()
        from ..core import logupload

        self.log_uploader = logupload.Uploader(busy=lambda: bool(self.session and self.session.active))
        self.log_uploader.start()
        # The game list of v2.3 to v2.33 (names, trophies, cover art) is gone: so is what it saved.
        from ..core.config import app_dir

        shutil.rmtree(app_dir() / "library", ignore_errors=True)
        # Check quietly a few seconds after launch; never during a stream.
        threading.Timer(4.0, lambda: self.check_update(silent=True)).start()

    def _report_last_update(self):
        from ..core import updater

        updater.clear_downloads(updater.updates_dir())
        res = updater.read_result(updater.updates_dir())
        if res is None:
            return
        if res["ok"]:
            text, level = f"Updated to PSRelay v{res['to']}.", "info"
        else:
            text, level = f"The last update didn't install, so PSRelay kept v{__version__}. Details: {res['log']}", "warn"
        # Give the page a moment to finish its first render before the toast.
        threading.Timer(1.0, lambda: self._push(self.main, {"type": "notice", "level": level, "text": text, "long": True})).start()

    def refresh_chiaki(self):
        self.chiaki_exe = chiaki.find_chiaki(self.cfg.chiaki_path)
        self.psn_state()  # loads the saved account, if any
        self._sync_psn_to_chiaki()
        self.registered = chiaki.list_registered(self.chiaki_exe) if self.chiaki_exe else []
        self._push(self.main, {"type": "chiaki", "found": str(self.chiaki_exe or ""), "bundled": chiaki.is_bundled(self.chiaki_exe), "registered": self.registered})

    def refresh_chiaki_async(self):
        threading.Thread(target=self.refresh_chiaki, daemon=True).start()

    # ---- updates -----------------------------------------------------------
    def update_state(self) -> dict:
        from ..core import secrets, updater

        return {
            "current": __version__,
            "from_source": updater.install_dir() is None,
            "has_token": bool(secrets.load_token()),
            **{k: v for k, v in self.update.items() if k != "_rel"},
        }

    def _set_update(self, silent: bool = False, **kw):
        # `silent` (startup check) is accepted for clarity; the UI only shows
        # errors when the user opened the update dialog themselves.
        self.update.update(kw)
        self._push(self.main, {"type": "update", **self.update_state()})

    def check_update(self, silent: bool = False) -> dict:
        from ..core import secrets, updater

        if not self._update_lock.acquire(blocking=False):
            return self.update_state()
        try:
            self._set_update(status="checking", error="", silent=silent)
            try:
                rel, newer = updater.check(secrets.load_token())
            except updater.UpdateError as e:
                from ..core.applog import log

                log.warning("Update check failed: %s", e)
                self._set_update(status="error", error=str(e), silent=silent)
                return self.update_state()
            if rel and newer:
                self.update["_rel"] = rel
                self._set_update(status="available", release=rel.as_dict(), silent=silent)
            else:
                self._set_update(status="current", release=rel.as_dict() if rel else None, silent=silent)
            return self.update_state()
        finally:
            self._update_lock.release()

    def install_update(self) -> dict:
        from ..core import secrets, updater

        if self.session and self.session.active:
            return {"ok": False, "error": "Finish your stream first, then update."}
        rel = self.update.get("_rel")
        if rel is None:
            return {"ok": False, "error": "No update to install. Check for updates first."}
        if updater.install_dir() is None:
            return {"ok": False, "error": "You're running PSRelay from source. Update it with 'git pull' instead."}
        # One install at a time: a second press while it re-checks or downloads
        # would start another download into the same folder.
        with self._update_lock:
            if self.update.get("status") in ("downloading", "installing", "restarting"):
                return {"ok": True}
            self._set_update(status="downloading", progress=0.0, error="")

        def work():
            nonlocal rel
            try:
                # Check again first: the release found earlier (e.g. when
                # PSRelay started) may no longer be the newest. v1.34 was
                # installed this way an hour after v1.35 came out.
                try:
                    fresh, newer = updater.check(secrets.load_token())
                    if fresh and newer and updater.is_newer(fresh.version, rel.version):
                        from ..core.applog import log

                        log.info("A newer release appeared since the last check: installing v%s instead of v%s", fresh.version, rel.version)
                        rel = fresh
                        self.update["_rel"] = rel
                        self._set_update(release=rel.as_dict())
                except updater.UpdateError:
                    pass  # install what was found; the download reports any network problem
                d = updater.updates_dir()
                self._set_update(status="downloading", progress=0.0, error="")
                prog = lambda f: self._set_update(progress=round(f, 3))  # noqa: E731
                # Only the parts that changed (the app, plus chiaki-ng or the
                # engine when they're new); the full zip if the release has no parts.
                parts = updater.download_parts(rel, d, secrets.load_token(), prog)
                if parts:
                    new_build, carry = parts
                else:
                    zip_path = updater.download(rel, d, secrets.load_token(), prog)
                    self._set_update(status="installing", progress=1.0)
                    new_build, carry = updater.stage(zip_path, d / "staging"), []
                self._set_update(status="installing", progress=1.0)
                updater.apply(new_build, d, carry)
                # Only once the swap is under way: if apply() refused, the next
                # start mustn't say "the last update didn't install".
                updater.write_marker(d, rel.version)
            except updater.UpdateError as e:
                from ..core.applog import log

                log.warning("Update failed: %s", e)
                self._set_update(status="error", error=str(e))
                return
            except Exception as e:  # unexpected: still tell the user, never crash
                self._set_update(status="error", error=f"Update failed: {e}")
                return
            self._set_update(status="restarting")
            self.quit()

        threading.Thread(target=work, name="psrelay-update", daemon=True).start()
        return {"ok": True}

    def _on_closing(self):
        """v2.37: the page folds into a line of light first (0.4 s). Returning
        False keeps the window that long; it closes on a timer, whatever the
        page does. A second press on X, a stream, Reduce motion, an update or
        Windows shutting down closes it at once."""
        if self._closing or not self._page_ready.is_set() or self.cfg.reduce_motion or (self.session and self.session.active) or _windows_is_closing():
            return None
        self._closing = True
        threading.Thread(target=self._push, args=(self.main, {"type": "closing"}), daemon=True).start()
        threading.Timer(0.42, self.quit).start()
        return False

    def quit(self):
        self._closing = True
        self._keep_place()
        self.disconnect("PSRelay closed")
        if self.gamepad:
            self.gamepad.stop()
        try:
            self.main.destroy()
        except Exception:
            pass

    # ---- input routing -----------------------------------------------------
    def _on_action(self, action: str):
        streaming = bool(self.session and self.session.active)
        if action == "ps_long" and streaming:
            # Only Options opens the Control Center (v1.43, the engine sees it
            # itself); the PS button belongs to the PS5.
            return
        if streaming:
            return
        ready = getattr(self, "_page_ready", None)
        if ready is None:  # a Shell built without __init__ (tests)
            self._push(self.main, {"type": "nav", "action": action})
        elif ready.is_set():
            self._nav_q.put({"type": "nav", "action": action})

    def _push(self, window, payload: dict):
        try:
            window.evaluate_js(f"window.PSR && PSR.onEvent({json.dumps(payload)})")
        except Exception:
            pass

    # ---- streaming ---------------------------------------------------------
    def connect(self, index: int, attempt: int = 0, via: str = ""):
        if self.session and self.session.active:
            return {"ok": False, "error": "A stream is already running."}
        if not 0 <= index < len(self.cfg.consoles):
            return {"ok": False, "error": "Pick a PS5 first."}
        self.api.mic_check(False)  # Settings' tests end where a stream begins
        self.api.watch_controller(False)
        console = self.cfg.consoles[index]
        self.cfg.last_console = index
        self.cfg.save()
        self.psn_state()  # make sure the saved account is loaded
        def on_event(evt, _attempt=attempt):
            if attempt and isinstance(evt, dict):
                evt = {**evt, "attempt": _attempt}
            self._on_stream_event(evt)

        self.session = StreamSession(self.cfg, console, on_event, psn_account=self._psn_account or None, via_psn=via == "psn")
        from ..core import logupload

        self.session._log_mark = logupload.mark()  # v1.87: this stream's logs go to GitHub afterwards
        self.session.start()
        self._embed_stream()
        return {"ok": True}

    def _on_stream_event(self, evt: dict):
        if evt.get("type") in ("progress", "watchdog"):  # v2.40: the taskbar icon fills while it connects
            from ..core import taskbar

            taskbar.follow(evt)
        if evt.get("type") == "menu":
            self._menu_gesture()
            return
        if evt.get("type") == "cc":
            self._cc_event(evt.get("kind", ""), evt.get("args", []))
            return
        if evt.get("type") == "auto_refresh":  # v1.64: the PS5's bitrate stuck low: a fresh session restores it
            if self.session and not self.cc_open:
                self.api.reconnect("Restoring the picture: your PS5 kept its bitrate low after a network hiccup")
            return
        if evt.get("type") == "navkey":  # the engine's own Control Center handles these
            return
        if evt.get("type") == "console_moved":  # new address from the router: remember it
            for c in self.cfg.consoles:
                if c.name == evt.get("name") and not c.psn_only:
                    c.host = evt["host"]
            self.cfg.save()
        self._push(self.main, evt)
        # A drop mid-stream: bring up the Control Center so the user sees the
        # countdown and can retry or stop, instead of staring at nothing.
        if evt.get("type") == "watchdog" and evt.get("state") == "starting" and evt.get("recoveries"):
            self._embed_stream()  # the watchdog started a fresh engine window
        # A drop mid-stream: PSRelay's own window shows the reconnecting
        # screen (countdown, Retry Now, End Stream) in the stream's place, and
        # takes the controller while there's no engine to send it to.
        if evt.get("type") == "watchdog" and evt.get("state") == "recovering":
            if self.gamepad:
                self.gamepad.streaming = False
            threading.Thread(target=_raise_window, args=("PSRelay", False), daemon=True).start()
        if evt.get("type") == "watchdog" and evt.get("state") == "streaming" and self.gamepad:
            self.gamepad.streaming = True
        if evt.get("type") == "progress" and evt.get("step") == len(evt.get("steps", [])) - 1:
            self._enter_stream_mode()
        elif evt.get("type") == "watchdog" and evt.get("state") in ("stopped", "failed"):
            self._leave_stream_mode()
            self._save_cc_changes()
            self._debrief()

    def _save_cc_changes(self):
        """Control Center changes made during the stream, saved once at its end."""
        if not getattr(self, "_cfg_dirty", False):
            return
        self._cfg_dirty = False
        try:
            self.cfg.save()
        except OSError:
            pass
        self._push(self.main, {"type": "config", "config": _config_for_ui(self.cfg)})

    def _debrief(self):
        """Save this stream's summary; after a stream that played, show it."""
        s = self.session
        if s is None or getattr(s, "_debriefed", False):
            return
        s._debriefed = True
        from ..core import report
        from ..core.applog import log

        try:
            summary = s.report.summary()
            summary["compared"] = report.compared(summary, report.recent(30))
            report.save(summary)
            e = summary["ending"]
            log.info("Stream summary: %s, played %ss, %s fps avg, %s Mbps, %s reconnects, grade %s",
                     e["title"], summary["played_s"], summary["fps_avg"], summary["mbps_avg"], summary["reconnects"], summary["grade"])
        except Exception:
            log.exception("Couldn't build the stream summary")
            return
        if summary["played"]:
            self._push(self.main, {"type": "debrief", "summary": summary, "connect_times": Api._connect_times()})
        self._upload_logs(s, summary)  # after the push: packing a long stream's logs takes seconds

    def _upload_logs(self, s, summary: dict):
        """v1.87: queue this stream's logs for the private logs repository
        (core/logupload.py); they're sent once no stream runs."""
        from ..core import logupload

        acc = self._psn_account or None
        secrets = [acc.account_id, acc.online_id, acc.user_id, acc.duid] if acc else []
        if not self.cfg.logs_consent:
            return
        logupload.queue_stream(summary, getattr(s, "_log_mark", None), secrets, [n for c in self.cfg.consoles for n in (c.name, c.nickname)])
        if self.log_uploader:
            self.log_uploader.kick()

    def _in_app(self) -> bool:
        return _is_windows()  # PSRelay's engine always plays inside this window

    def _embed_stream(self):
        """Keep the engine's stream window framed over this one (it opens owned by it)."""
        if not self._in_app():
            return

        def pid():
            s = self.session
            h = s.watchdog.handle if s and s.watchdog else None
            p = getattr(h, "proc", None)
            return p.pid if p and p.poll() is None else None

        self.embed.watch(pid)

    def _enter_stream_mode(self):
        if self.gamepad:
            self.gamepad.streaming = True
        self._push(self.main, {"type": "stream_mode", "on": True, "in_app": self._in_app()})
        if self._in_app():
            self.embed.place()  # PSRelay stays up as the stream's frame
            return
        try:
            self.main.hide()
        except Exception:
            pass

    def _leave_stream_mode(self):
        self.embed.stop()
        if self.gamepad:
            self.gamepad.streaming = False
        self._push(self.main, {"type": "stream_mode", "on": False})
        try:
            self.main.show()
        except Exception:
            pass

    def disconnect(self, why: str = "Disconnect"):
        if self.session:
            self.session.stop(why)
        self._leave_stream_mode()

    # ---- PSN account -------------------------------------------------------
    def psn_state(self) -> dict:
        from ..core import psn

        if self._psn_account is None:
            self._psn_account = psn.load() or False
        acc = self._psn_account
        return {"signed_in": bool(acc), **(acc.public() if acc else {}), "busy": self._psn_busy}

    def psn_sign_in(self) -> dict:
        """Open Sony's sign-in page in its own window and finish in the background."""
        from ..core import psn

        if self.session and self.session.active:
            return {"ok": False, "error": "Finish your stream first, then sign in."}
        if self._psn_busy:
            return {"ok": True}
        self._psn_busy = True
        try:
            duid = psn.new_duid()  # PSN connections need a sign-in tied to an ID for this PC
            win = webview.create_window("Sign in to PlayStation Network", url=psn.authorize_url(duid), width=520, height=780, resizable=True)
        except Exception as e:
            self._psn_busy = False
            return {"ok": False, "error": f"Couldn't open the sign-in window: {e}"}
        closed = threading.Event()
        win.events.closed += lambda: closed.set()

        def watch():
            import time as _t

            result = {"type": "psn", "status": "cancelled"}
            try:
                deadline = _t.monotonic() + 15 * 60
                while not closed.is_set() and _t.monotonic() < deadline:
                    try:
                        url = win.get_current_url() or ""
                    except Exception:
                        url = ""
                    code = psn.code_from_redirect(url)
                    if code:
                        try:
                            win.destroy()
                        except Exception:
                            pass
                        acc = psn.account_from_code(code, duid)
                        psn.save(acc)
                        self._psn_account = acc
                        self._sync_psn_to_chiaki()
                        result = {"type": "psn", "status": "signed_in", **acc.public()}
                        break
                    _t.sleep(0.3)
            except psn.PSNError as e:
                result = {"type": "psn", "status": "error", "error": str(e)}
                try:
                    win.destroy()
                except Exception:
                    pass
            finally:
                self._psn_busy = False
                self._push(self.main, result)

        threading.Thread(target=watch, name="psn-sign-in", daemon=True).start()
        return {"ok": True}

    def psn_sign_out(self) -> dict:
        from ..core import psn

        psn.sign_out()
        self._psn_account = False
        try:
            if self.chiaki_exe:
                chiaki.clear_psn(chiaki.detect_store(self.chiaki_exe))
        except Exception:
            pass
        return self.psn_state()

    def _sync_psn_to_chiaki(self) -> None:
        """Give chiaki-ng the account: its pairing dialog then pre-fills the
        account ID, and its PSN remote connection can use the tokens."""
        acc = self._psn_account
        if not acc or not self.chiaki_exe:
            return
        try:
            chiaki.write_psn(chiaki.detect_store(self.chiaki_exe), acc.account_id, acc.auth_token, acc.refresh_token, acc.expires_at)
        except Exception:
            pass

    # ---- Control Center ----------------------------------------------------
    def _menu_gesture(self):
        """The Control Center from a held button. Since v1.35 it is part of the
        stream window and the engine sees the hold itself; PSRelay's own
        controller reader only asks it to open (never to toggle, so the same
        hold seen twice can't open and close it again)."""
        from ..core.applog import log

        now = time.monotonic()
        if now - getattr(self, "_last_menu", 0.0) < 1.0:
            return
        self._last_menu = now
        s = self.session
        if s and s.active and now - getattr(self, "_last_cc", 0.0) > 1.5:
            log.info("Control Center: open requested")
            s.send("CC OPEN")

    def _cc_event(self, kind: str, args: list):
        """The in-stream Control Center: opened/closed, an action, or a setting changed."""
        from ..core.applog import log
        from ..core.config import OVERLAY_MODES, QUALITIES, RECOVERY_MODES

        self._last_cc = time.monotonic()
        s, st = self.session, self.cfg.stream
        if kind == "CC":
            self.cc_open = args[:1] == ["1"]
            return
        if kind == "CCACT":
            act = args[0] if args else ""
            log.info("Control Center: %s", act)
            if act == "reconnect" and s:
                self.api.reconnect("Control Center: Reconnect")
            elif act in ("end", "rest", "sleep"):
                why = {"end": "End stream", "rest": "End and rest", "sleep": "Sleep timer"}[act]
                threading.Thread(target=self.disconnect, args=(f"Control Center: {why}",), daemon=True).start()
                said = {"rest": "Your PS5 was asked to go into rest mode.", "sleep": "The sleep timer ended your stream."}.get(act)
                if said:
                    self._push(self.main, {"type": "notice", "level": "info", "text": said})
            return
        if kind != "CCSET" or len(args) < 2:
            return
        key, vals = args[0], args[1:]
        log.info("Control Center: %s = %s", key, " ".join(vals))
        try:
            if key == "volume":
                st.volume = max(0, min(100, int(vals[0])))
            elif key == "fsr_sharpness":
                st.fsr_sharpness = float(vals[0])
            elif key == "bitrate":
                st.bitrate_mbps = snap_bitrate(int(vals[0]))
                if s:
                    s.bitrate_chosen()  # auto bitrate starts again from the rate picked here
            elif key == "quality" and vals[0] in QUALITIES:
                st.bitrate_mbps, st.upscale = QUALITIES[vals[0]]
                st.resolution, st.upscale_to, st.bitrate_auto = 1080, "screen", True
                if s:
                    s.bitrate_chosen()
            elif key == "timer":
                m = int(vals[0])
                if s:
                    s.sleep_timer = (m, time.monotonic() + m * 60) if m > 0 else None
                return
            elif key == "sound_output":
                if s:
                    s.sound_output = " ".join(vals) if vals != ["default"] else ""
                return
            elif key == "picture" and len(vals) >= 2:
                h, st.fps = int(vals[0]), int(vals[1])
                # 2K/4K in the Control Center: 1080p from the PS5, upscaled on
                # this PC (a PS5 streams at most 1080p).
                if h > 1080:
                    st.resolution, st.upscale_to = 1080, "1440"  # 2K (4K was removed in v1.91)
                else:
                    st.resolution, st.upscale_to = h, "screen"
            elif key == "overlay" and vals[0] in OVERLAY_MODES:
                st.overlay = vals[0]
            elif key == "recovery" and vals[0] in RECOVERY_MODES:
                st.recovery = vals[0]
                st.hide_broken = vals[0] != "off"
            elif key == "wifi_mode":
                st.wifi_mode = vals[0] == "1"
                if s:
                    s.set_wifi_mode(st.wifi_mode)
            elif key == "fullscreen":
                self.set_fullscreen(vals[0] == "1")
                return  # saved there
            else:
                return
        except (ValueError, IndexError):
            return
        if s is not None:
            # Streaming: no disk or UI work per change (each volume step sent
            # one). Kept in memory (the next Reconnect uses it) and saved once
            # when the stream ends.
            self._cfg_dirty = True
            return
        self.cfg.save()
        self._push(self.main, {"type": "config", "config": _config_for_ui(self.cfg)})

    def set_fullscreen(self, on: bool) -> dict:
        if on != self.cfg.fullscreen:
            self._keep_place()
            try:
                self.main.toggle_fullscreen()
            except Exception as e:
                return {"ok": False, "error": f"Couldn't switch full screen: {e}"}
            self.cfg.fullscreen = on
            self.cfg.save()
            self._place_window()
            if self.session and self.session.active:
                self.session.send(f"CCSET fullscreen {int(on)}")  # the in-stream Control Center's switch
        return {"ok": True, "fullscreen": self.cfg.fullscreen, "config": _config_for_ui(self.cfg)}


def _raise_window(title: str, topmost: bool = True) -> None:
    """Put one of PSRelay's windows on top of everything (the stream window
    included) and give it the keyboard. The engine, which holds the
    foreground while streaming, allows this when it asks for the menu."""
    if not _is_windows():
        return
    try:
        import ctypes
        import os

        from ..core.embed import _find_window, _user32

        hwnd = None
        for _ in range(20):  # the window may take a moment to appear after show()
            hwnd = _find_window(os.getpid(), title)
            if hwnd:
                break
            time.sleep(0.05)
        from ..core.applog import log

        if not hwnd:
            log.warning("%s isn't on screen after being shown", title)
            return
        log.info("%s is on screen, raised to the front", title)
        u = _user32()
        HWND_TOPMOST, HWND_TOP, SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW = -1, 0, 0x0002, 0x0001, 0x0040
        # The main window is only brought forward (not pinned on top), so the
        # stream window, which it owns, covers it again once it's back.
        u.SetWindowPos(hwnd, ctypes.c_void_p(HWND_TOPMOST if topmost else HWND_TOP), 0, 0, 0, 0,
                       SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
        u.SetForegroundWindow(hwnd)
    except Exception:
        from ..core.applog import log

        log.exception("Couldn't bring %s to the front", title)


def run(debug: bool = False):
    if webview is None:
        _fatal(
            "PSRelay couldn't start its window.\n\n"
            f"{_WEBVIEW_ERROR}\n\n"
            "Things to try:\n"
            "• Right-click the PSRelay zip → Properties → tick Unblock → OK, then extract it again.\n"
            "• Install the Microsoft Edge WebView2 Runtime and .NET Framework 4.8.\n"
            "• Make sure you extracted the zip and kept the _internal folder next to PSRelay.exe."
        )
        return
    _set_app_id()
    if not desktop.claim():
        return  # PSRelay is open already, and now in front
    from ..core import applog

    applog.setup()
    Shell()
    # EdgeChromium = WebView2 on Windows: GPU-composited, no bundled Chromium.
    icon = icon_file(AppConfig.load().app_icon)
    opts = dict(gui="edgechromium" if _is_windows() else None, debug=debug, private_mode=True)
    try:
        # The window and taskbar icon (pywebview 6 sets it on WinForms too;
        # the exe's own icon is the fallback).
        webview.start(**opts, icon=str(icon) if icon.is_file() else None)
    except TypeError:  # an older pywebview without the option
        webview.start(**opts)


def _set_app_id():
    """Give PSRelay its own taskbar identity, so Windows shows PSRelay's icon
    (not the generic Python/PyInstaller one) and groups its windows together."""
    if not _is_windows():
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PSRelay.App")
    except Exception:
        pass


def _fatal(text: str) -> None:
    import sys

    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, "PSRelay", 0x10)
    else:
        print(text, file=sys.stderr)


def _is_windows():
    import sys

    return sys.platform == "win32"
