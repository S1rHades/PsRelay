<p align="center"><img src="docs/logo.png" width="112" alt="PSRelay logo"></p>

<h1 align="center">PSRelay</h1>

<p align="center">
  <b>A low-latency PS5 Remote Play client for Windows, controlled entirely with a DualSense.</b><br>
  PSRelay is a stability-first shell around <a href="https://github.com/streetpea/chiaki-ng">chiaki-ng</a>, with an interface modelled on the PS5 system menu.
</p>

<p align="center">
  <img src="docs/screenshots/consoles.png" width="80%" alt="PSRelay's Consoles screen: a row of console cards, the focused one with a glowing white ring, its name in large type, and a white Connect button">
</p>

> [!IMPORTANT]
> **Status: pre-release (v1.0 candidate).** The watchdog, settings writer and UI are built and covered by automated tests, but PSRelay has **not yet been tested against a real PS5**. See [Verification status](#verification-status) for what still needs checking on real hardware.

---

## Why PSRelay?

Remote Play clients usually stutter for one of three reasons:

1. **Frame-pacing stalls from the app shell itself.** PSRelay uses the system WebView2 through pywebview, not a bundled Chromium. Its menu window is hidden and every animation is paused while a stream runs, so the video pipeline has the GPU to itself.
2. **Software decoding.** PSRelay defaults to D3D11VA hardware decoding with HEVC.
3. **Silent drop-outs that never recover.** A background watchdog notices when video stops arriving, the process crashes, or the stream window freezes, and restarts the stream cleanly without blocking the UI.

The streaming itself (the Sony Remote Play protocol, decoding and rendering) is done by **chiaki-ng**, which is mature and well tuned. PSRelay does not reimplement it. It configures chiaki-ng, launches it, watches it, and gives you a controller-first front end.

## Architecture

```mermaid
flowchart LR
  subgraph PSRelay["PSRelay (Python)"]
    UI["PS5-style UI<br/>pywebview + WebView2"]
    GP["Gamepad thread<br/>SDL2 via pygame-ce"]
    SS["StreamSession"]
    WD["Watchdog<br/>2 Hz probes"]
    NET["Latency monitor<br/>ICMP 1 Hz"]
  end
  CH["chiaki-ng<br/>stream + D3D11VA decode"]
  PS5[("PS5")]
  REG[("chiaki-ng settings<br/>registry / ini")]

  UI <--> SS
  GP -- "nav, long-press PS" --> UI
  SS -- "writes bitrate, res, fps, codec" --> REG
  SS -- "launch: chiaki stream nickname host" --> CH
  WD -- "adapter rx bytes, IsHungAppWindow, exit code" --> CH
  WD -- "kill + relaunch" --> CH
  CH <== "UDP video / input" ==> PS5
  NET -. "ping / loss" .-> PS5
```

| Concern | How PSRelay handles it |
|---|---|
| Hardware decoding | Writes `hw_decoder=d3d11va` and the HEVC codec into chiaki-ng's settings before every launch |
| Buffering | No extra queueing anywhere in PSRelay's path: chiaki-ng renders frames as they decode, and PSRelay never touches the video |
| CPU contention | chiaki-ng runs at *Above normal* priority; PSRelay drops itself to *Below normal* while streaming |
| UDP stall | Receive rate on the adapter that reaches the console below 300 kbps for 4 s means a stall: kill, back off (1 s, 2 s, 4 s…), relaunch |
| Decoder hang | Stream window "Not responding" for 5 s: kill and relaunch |
| Crash | Non-zero exit: relaunch. A clean exit (you quit) is never restarted |
| Endless loops | Gives up after 3 recoveries in 2 minutes and tells you why |
| Packet fragmentation | Optional per-adapter MTU (e.g. 1450), applied with `netsh … store=active` (reverts on reboot) |

## Features

- **Hardware decoding by default:** D3D11VA, HEVC, optional HEVC HDR
- **Watchdog and auto-recovery** for stalls, hangs and crashes, with exponential backoff
- **Stream tuning panel:** locked bitrate from 15 to 50 Mbps, 720p/1080p, 30/60 fps, codec, plus an *Advanced* drawer for decoder, MTU, timeouts and the chiaki-ng location
- **Live telemetry** in the Control Center: received bitrate, ping, jitter, packet loss, link state, recoveries, controller battery
- **PS5-style UI:** glass cards, focus glow, L1/R1 tabs, a status bar (ping, battery, clock, settings), and button prompts on every screen
- **Never needs a mouse:** D-pad and left-stick spatial navigation, an on-screen keyboard, and Circle = Back / Cross = Confirm everywhere. A keyboard works too.
- **Console discovery** on your LAN, with on/rest-mode status
- **Forgiving input:** `192.168.001.020`, `http://ps5.local:9295/` and `1234 5678` are all accepted and cleaned up

<p align="center">
  <img src="docs/screenshots/stream.png" width="48%" alt="Stream tab: bitrate slider at 30 Mbps, resolution 720p/1080p, frame rate 30/60 and codec H.264/HEVC/HEVC HDR as segmented options">
  <img src="docs/screenshots/advanced.png" width="48%" alt="Advanced drawer: video decoder D3D11VA, network MTU Auto, stall detection 4 s, connection timeout 25 s, auto-reconnect attempts 3 and chiaki-ng location">
</p>
<p align="center">
  <img src="docs/screenshots/control-center.png" width="80%" alt="Control Center overlay: telemetry badges for bitrate, ping, jitter, loss, link state and battery above five tiles: Resume, Reconnect, Bitrate, Quality and Disconnect">
</p>

## Prerequisites

| | |
|---|---|
| OS | Windows 10 (21H2+) or Windows 11, 64-bit |
| WebView2 runtime | Pre-installed on Windows 11; [Evergreen installer](https://developer.microsoft.com/microsoft-edge/webview2/) for Windows 10 |
| chiaki-ng | Install from its [releases page](https://github.com/streetpea/chiaki-ng/releases), or drop a portable copy into `vendor/chiaki-ng/` |
| GPU | Any DirectX 11 GPU with HEVC decode (NVIDIA GTX 950+, AMD RX 400+, Intel 6th gen+) |
| Network | PS5 on wired Ethernet strongly recommended; PC on Ethernet or 5 GHz Wi-Fi |
| Controller | DualSense (USB or Bluetooth). Other SDL-supported pads work too |

## Installation

### Option A: download a release

1. Download `PSRelay-v1.X-win64.zip` from [Releases](../../releases).
2. Right-click it and choose **Extract All…**. Extract to a folder you own, e.g. `Documents\PSRelay-app` (not `Program Files`, which the updater can't write to).
3. Open the extracted `PSRelay` folder and run `PSRelay.exe`.

> [!WARNING]
> Don't run `PSRelay.exe` straight from inside the zip. Windows copies out only the `.exe`, not the `_internal` folder beside it, and you get **"Failed to load Python DLL … python312.dll"**. Extract first.

### Option B: run from source

```powershell
git clone https://github.com/S1rHades/psrelay
cd psrelay
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m psrelay
```

### Updating

PSRelay checks GitHub for a newer release each time it starts. When there is one, you'll see a notice. Open **Advanced → Software update → Install and Restart** and PSRelay will:

1. download the new zip and check it against its SHA-256 checksum,
2. close, swap in the new version (keeping the old one as `PSRelay.old` until the next update),
3. reopen. If anything fails, it rolls back to the old version automatically.

Your consoles and settings live in `%APPDATA%\PSRelay`, outside the app folder, so updates never touch them. Updating is disabled during a stream. Keep the PSRelay folder somewhere your account can write to (e.g. `Documents\PSRelay`, not `Program Files`).

> [!NOTE]
> **While this repository is private**, GitHub only shows its releases to signed-in requests, so the updater needs a token once. On github.com go to *Settings → Developer settings → Fine-grained tokens → Generate new token*, select only the **PsRelay** repository, and grant **Contents: Read-only**. Copy it, then in PSRelay choose **Advanced → Update access → Paste Token**. It's stored encrypted with Windows DPAPI for your user account only. If the repository is made public, no token is needed.

### Build the .exe yourself

```powershell
.\scripts\build.ps1      # runs the tests, then builds dist\PSRelay\PSRelay.exe
```

It's a one-folder build on purpose: `--onefile` unpacks itself to a temp folder on every launch, which would cost the sub-400 ms startup.

## First run

1. **Install chiaki-ng** if you haven't. PSRelay's **Add Console** screen detects that it's missing and opens its official download page for you.
2. **Register your PS5 once, with PSN.** Choose **Add Console → Sign in with PSN**. chiaki-ng opens: choose *Register*, sign in to your PlayStation account there (that fills in your account ID), and enter the 8-digit PIN from the PS5 (*Settings → System → Remote Play → Link Device*). PSRelay notices the new registration by itself. **Register with PIN only** is still there if you'd rather enter the account ID yourself.
3. Back in PSRelay, check the IP address (or use **Find on my network**) and select **Save Console**.
4. Select the console card and press **✕** to connect.

> **Why sign in through chiaki-ng?** Signing in to PSN needs Sony's private login credentials for its own Remote Play app. PSRelay doesn't copy those, so it hands off to chiaki-ng, which does the sign-in itself.

> chiaki-ng handles the PIN registration itself; PSRelay doesn't reimplement Sony's pairing handshake.

## Controller mapping

PSRelay detects your controller (DualSense, DualShock 4, Xbox, Switch Pro or a generic pad) and shows matching button prompts. Buttons work by position, so "Cross" below means the bottom face button on any pad (A on Xbox, B on Switch).

| Button | Menus | During a stream |
|---|---|---|
| D-pad / left stick | Move focus (hold to repeat) | Goes to the PS5 |
| ✕ Cross | Confirm / select | Goes to the PS5 |
| ○ Circle | Back / cancel / close | Goes to the PS5 |
| △ Triangle | **Open / close Settings** (like the PS5 home screen) | Goes to the PS5 |
| □ Square | Delete (on-screen keyboard) | Goes to the PS5 |
| Options (≡) | Options for the focused console (connect, remove) | Goes to the PS5 |
| **PS (tap)** | – | **PS5 home / menu**, as normal |
| **PS (hold 0.6 s)** | – | **Open / close the PSRelay Control Center** |

Keyboard equivalents: arrows move, Enter confirms, Esc/Backspace goes back, T is Triangle (Settings), S is Square, Tab is Options.

> [!NOTE]
> chiaki-ng forwards every controller input to the console, and PSRelay has no way to block one. When you hold PS to open the Control Center, the PS5 also sees that press. Hiding inputs from chiaki-ng would need a driver-level tool such as HidHide, or a change to chiaki-ng itself. That's on the [roadmap](#roadmap).

## Stream tuning guide

Everything lives under the **gear** (top right, or press △): **Streaming** first, then **Advanced** below it.

The quickest start is **Settings → Check hardware & Wi-Fi**. It looks at your graphics card (can it decode HEVC in hardware?), your processor, and your link to the console (Ethernet or Wi-Fi, which band, signal, link speed, plus ping, jitter and loss over 10 test pings). It then shows **Current vs Recommended** for each setting with the reason, and you choose **Apply Recommended** or **Keep Current**. Nothing changes unless you apply it.

To tune by hand, start from the defaults (1080p · 60 fps · HEVC · 30 Mbps · D3D11VA) and change one thing at a time.

| Symptom | Try |
|---|---|
| Blocky or smeared picture during fast motion | Raise bitrate in steps of 5 Mbps (wired networks handle 40–50) |
| Periodic freezes or drops on Wi-Fi | Lower bitrate to 15–20 Mbps; prefer 5 GHz; put the PS5 on Ethernet |
| Stream never starts through a VPN or some routers | Set **MTU** to 1450 (Advanced). Needs admin; reverts on reboot |
| Picture fine but input feels late | Check ping in the Control Center (aim for under 5 ms on a LAN); try 720p 60 |
| Black screen / decoder errors | Set **Video decoder** to Auto, then Software, and update your GPU driver |
| Reconnect loops | Increase **Connection timeout** (a console waking from rest can take 20–30 s) |

**What the telemetry means**

- **Bitrate:** receive rate on the network adapter that reaches the console. During a stream that is almost all video, but a big download on the same PC adds to it.
- **Ping / Jitter / Loss:** ICMP echo to the console every second; median, spread and loss over the last 30 samples.
- **Link:** watchdog state: Starting → Streaming, or Recovering → Failed.

## Verification status

| Area | Checked here | Needs your hardware |
|---|---|---|
| Watchdog: stall, crash, hang, backoff, give-up, user quit | ✅ unit tests (fake clock) and real-process tests (`tests/fake_chiaki.py`) | Thresholds on a real stream |
| Stall signal | ✅ Detection and recovery logic, with real processes on Windows and Linux CI. The first CI run showed per-process I/O counters miss Winsock traffic, so PSRelay reads the adapter receive counter instead | That a real stream shows up on the adapter counter as expected |
| Settings writer (registry / ini, backup) | ✅ tests | **Key names for your chiaki-ng version** (see below) |
| `chiaki stream <nickname> <host> --fullscreen --exit-app-on-stream-exit` | – | Confirm the flags on your build |
| UI, navigation, on-screen keyboard, overlay | ✅ headless browser with a mock backend | DualSense through SDL, WebView2 rendering |
| MTU change, ICMP ping | – | Windows + admin |
| Updater | ✅ version check against the real GitHub API (private-repo path), checksum, safe unzip, rollback script, UI flow | First real v1.0 → v1.1 update on your PC |

To confirm the settings keys on your PC:

```powershell
PSRelay.exe --dump-chiaki-settings     # also saved to %APPDATA%\PSRelay\diagnostics.txt
```

If the key names differ from `SETTING_KEYS` in `psrelay/core/chiaki.py`, that table is the only place to change. Your original chiaki-ng values are backed up to `%APPDATA%\PSRelay\chiaki-settings-backup.json` the first time PSRelay writes them.

## Project layout

```
psrelay/
├── core/                 # no UI imports: testable headless
│   ├── chiaki.py         # locate chiaki-ng, build command, write its settings
│   ├── runner.py         # StreamSession: connect steps, process launch, priorities
│   ├── watchdog.py       # crash / stall / hang detection and recovery
│   ├── probes.py         # Windows I/O counters + IsHungAppWindow
│   ├── network.py        # PS5 discovery (UDP 9302), ICMP latency, MTU
│   ├── config.py         # PSRelay settings (%APPDATA%\PSRelay\config.json)
│   └── validation.py     # forgiving IP / PIN / MTU parsing
├── input/gamepad.py      # SDL2 reader: nav actions, long-press PS, battery
└── ui/
    ├── app.py            # pywebview shell, overlay window, stream mode
    └── web/              # HTML/CSS/JS: spatial nav, OSK, ambient canvas
tests/                    # pytest, incl. fake_chiaki.py stand-in
scripts/                  # build.ps1, PyInstaller entry, changelog extractor
.github/workflows/        # CI (Windows + Linux) and tag-driven releases
```

UI development without Windows: open `psrelay/ui/web/index.html#mock` in a browser. The `#mock` suffix swaps in a fake backend.

## Releases and versioning

Versions go `v1.0`, `v1.1`, `v1.2`, … and are never reused.

1. Add a `## v1.X` section to `CHANGELOG.md`.
2. Bump `__version__` in `psrelay/__init__.py` to `"1.X"`.
3. Push to `main`.

Changing the version triggers the **Release** workflow. It builds on Windows (tests first), zips the app with a SHA-256 checksum, creates the `v1.X` tag, and publishes the GitHub Release with that CHANGELOG section as the notes. Installed copies pick it up through the built-in updater. Pushing a `v1.X` tag, or running the workflow by hand from the Actions tab, works too. A version that's already released is skipped.

## Roadmap

- Input isolation, so a held PS button reaches PSRelay without also reaching the PS5 (HidHide integration or an upstream chiaki-ng hook)
- Read chiaki-ng's own stream statistics (decode time, dropped frames) instead of only process-level signals
- Optional UI sounds
- Update chiaki-ng from inside PSRelay too

## Design references

The interface applies the 20 principles collected by Yablonski (2020). The main ones:

- **Large, well-spaced focus targets.** Fitts (1954) shows that targeting time grows with distance and shrinks with target size.
- **Few choices on the launch screen.** Hick (1952) shows that decision time rises with the number of options.
- **Five tiles in the Control Center, not seven.** Miller's (1956) "seven, plus or minus two" is the classic figure, but Cowan (2001) argues working memory holds closer to four chunks, so the smaller end is the safer target.
- **A fast launch screen.** Doherty and Thadani (1982) found productivity rises sharply when system response time drops below about 400 ms.

### References

Cowan, N. (2001) 'The magical number 4 in short-term memory: a reconsideration of mental storage capacity', *Behavioral and Brain Sciences*, 24(1), pp. 87–114.

Doherty, W.J. and Thadani, A.J. (1982) *The economic value of rapid response time*. IBM Report GE20-0752-0. White Plains, NY: IBM.

Fitts, P.M. (1954) 'The information capacity of the human motor system in controlling the amplitude of movement', *Journal of Experimental Psychology*, 47(6), pp. 381–391.

Hick, W.E. (1952) 'On the rate of gain of information', *Quarterly Journal of Experimental Psychology*, 4(1), pp. 11–26.

Miller, G.A. (1956) 'The magical number seven, plus or minus two: some limits on our capacity for processing information', *Psychological Review*, 63(2), pp. 81–97.

Yablonski, J. (2020) *Laws of UX: using psychology to design better products & services*. Sebastopol, CA: O'Reilly Media.

## License and credits

PSRelay is licensed under the **GNU AGPL-3.0**, matching chiaki-ng. All Remote Play protocol work belongs to the [chiaki-ng](https://github.com/streetpea/chiaki-ng) project and the original [Chiaki](https://git.sr.ht/~thestr4ng3r/chiaki) by Florian Märkl.

PSRelay is a personal project and is not affiliated with or endorsed by Sony Interactive Entertainment. "PlayStation", "PS5" and "DualSense" are trademarks of Sony Interactive Entertainment Inc. The button glyphs are original drawings; no Sony artwork is included.
