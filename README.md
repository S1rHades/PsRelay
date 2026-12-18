<p align="center"><img src="docs/logo.png" width="112" alt="PSRelay's icon: the relay symbol from circuit diagrams, white lines on a blueprint-blue rounded square, with an amber contact where the switch closes"></p>

<h1 align="center">PSRelay</h1>

<p align="center">
  <b>Play your PS5 on a Windows PC or an Android TV box, at home or away, driven entirely with a controller.</b><br>
  Its own streaming engine, behind an interface modelled on the PS5 system menu.
</p>

<p align="center"><img src="docs/screenshots/home.jpg" width="80%" alt="PSRelay's home screen: two console cards and Add Console along the top, the focused console's name in large type with its status, quality and stream settings, a row of game tiles starting with Console home, and controller prompts along the bottom"></p>

> [!IMPORTANT]
> **Status: an active personal project.** The Windows app streams from a real PS5 at home and through PSN, and every release is built and checked automatically. Many recent changes have only been checked by those tests, and the [changelog](CHANGELOG.md) says so for each release. The Android TV app is still being verified on real hardware.

> [!NOTE]
> PSRelay is an unofficial, independent app. It is not made, endorsed or supported by Sony Interactive Entertainment. See [Disclaimer](#disclaimer).

---

## Contents

- [What it is](#what-it-is)
- [Platforms](#platforms)
- [Features](#features)
- [Installing](#installing)
- [Adding a console (pairing)](#adding-a-console-pairing)
- [Controls](#controls)
- [Settings](#settings)
- [Troubleshooting](#troubleshooting)
- [Privacy: stream logs](#privacy-stream-logs)
- [About the icon](#about-the-icon)
- [How releases are checked](#how-releases-are-checked)
- [Building from source](#building-from-source)
- [Credits and licences](#credits-and-licences)
- [Disclaimer](#disclaimer)

## What it is

PSRelay lets you play your PS5 on a Windows PC or an Android TV box, at home or away through PSN. You pick a console, press Cross, and play. Everything, including pairing, settings and the in-stream menu, works from the controller.

It has two parts: a native **streaming engine** that receives, decodes and draws the stream on your graphics card, and the **app** around it: the menus, PSN sign-in, pairing, settings, updates and a watchdog that reconnects a dropped stream. The app steps aside while you play, so the menus cost the stream nothing.

## Platforms

| | Windows | Android TV |
|---|---|---|
| Download | `PSRelay-v2.X-win64.zip` | `PSRelay-v2.X-androidtv.apk` |
| OS | Windows 10 (21H2 or later) or 11, 64-bit | Android 7.0 or later (developed for the NVIDIA Shield) |
| Video decoding | On the graphics card (Vulkan Video), software as a fallback | Android's hardware decoder |
| Picture | FSR 1.0 upscaling and sharpening, colour options | FSR 1.0 or the TV box's own scaler |
| In-stream menu | Control Center (hold Options) | Stream menu (hold Options, or Back) |
| Status | Streams from a real PS5 at home and through PSN | Builds and starts in CI; real-hardware testing in progress |

<p align="center"><img src="docs/screenshots/android-tv.jpg" width="70%" alt="The Android TV layout of the home screen at 1920 by 1080, with larger type and the same console cards and game row"></p>

## Features

### Home: your consoles, your games, your streams

- **A console row and a game row.** Focus a console and your games sit under it, most recent first, read from your PSN trophy list. **Console home** wakes the console and stops at its home screen. **Play** on a game takes you to it on the console's home screen (Remote Play has no "start this game" command, so PSRelay presses the buttons you would). L1 and R1 switch consoles.
- **Recent streams.** Under the game row, your last three streams each show a grade, how long you played, a small bitrate chart and the key numbers. Cross opens the details.

<p align="center"><img src="docs/screenshots/recent-streams.jpg" width="80%" alt="The home screen scrolled down to Recent streams: three full-width tiles, each with a grade ring, the date, how long the stream lasted, a bitrate chart, frame rate, round trip and reconnects"></p>

- **Stream history.** "See all" opens every stream from the last 30 days, grouped by day, with time played, grades and round trip. L1 and R1 filter between all streams, through PSN and home network.

<p align="center"><img src="docs/screenshots/stream-history.jpg" width="80%" alt="The Stream history page: a 30-day summary on the left with time played, grades and a round-trip chart, and a list of streams by day on the right, with All, Through PSN and Home network filters at the top"></p>

### Connecting

- **A launch screen like a console's.** Six steps fill in as they happen, a large clock shows the time next to how long this console usually takes, and tiles show your network, picture settings, controller battery and how your last stream went.
- **Waking from rest mode**, at home and through PSN.
- **When PSRelay starts: Connect** (off by default) connects to the console you played last after a 5-second countdown you can cancel.

<p align="center"><img src="docs/screenshots/connecting.jpg" width="80%" alt="The launch screen: Connecting to Living Room PS5, six step capsules with the fourth, Waking your PS5, in progress, an elapsed-time ring reading 0:02 usually about 6 s, and tiles for network, picture, controller and the last stream"></p>

### Streaming

- 720p or 1080p, at 30 or 60 fps, with H.264, HEVC or HEVC HDR. A PS5 streams at most 1080p; 2K is built on your PC by FSR (Upscale to).
- **FSR 1.0** upscales and sharpens to your screen or to 2K, and steps down by itself if the graphics chip can't keep up.
- **Latency mode:** Lowest lag (each frame as soon as it's ready, may tear), Balanced (the default) or Smoothest (frame generation and stronger recovery).
- **HDR10 output (Windows)** when Windows has HDR on for that screen, tone mapped to SDR otherwise.
- **Frame generation (Windows, off by default):** 30 fps that moves like 60 on a 60 Hz screen, at about 17 ms more lag.

### Staying connected on a bad network

- **Smart frame recovery.** After a lost frame, the last good picture stays up for a moment instead of a smear, and a fresh keyframe is asked for if the damage lasts.
- **Auto bitrate.** PSRelay learns the highest bitrate your connection holds, per console, at home and through PSN, and keeps the stream from being dragged down by short Wi-Fi blips.
- **Automatic refresh.** If the bitrate stays low on a clean network, PSRelay starts a fresh session at a quiet moment.
- **Holding your game.** Short blackouts are ridden out. If the stream does drop, a "Holding your game" screen counts down to the next try while your game keeps running on the PS5.
- **Wi-Fi mode (Windows)** pauses Windows' background Wi-Fi scans while you play.

### Control Center and stream summary (Windows)

- **Control Center** (hold Options during a stream): live tiles for a one-minute score, frame rate, bitrate, latency and lost frames; Volume, Sharpness, Bitrate and Picture; and Resume, Reconnect, Overlay, Wi-Fi mode, Recovery, Full screen, Mic and End stream. Each toggle says its state in words.

<p align="center"><img src="docs/screenshots/control-center.jpg" width="80%" alt="The in-stream Control Center over a blurred game: a row of five live tiles (score 70 Fair, frame rate 59.8, bitrate 10.8 of 40 Mbps, latency 94 ms, 2 lost frames), an Adjust row with Volume, Sharpness, Bitrate and Picture, and a dock of eight buttons from Resume to End stream"></p>

<p align="center"><sub>Rendered from the engine's own layout code; on Windows the icons are drawn with the system's icon font.</sub></p>

- **Stream summary** when a stream ends: one verdict, a minute-by-minute bitrate chart with rough patches and reconnects marked, and tiles for frame rate, round trip, freezes and bitrate. Square shows every number and Save Report.

<p align="center"><img src="docs/screenshots/stream-summary.jpg" width="80%" alt="The stream summary: a Good grade ring, the title 48 min of smooth play, a minute-by-minute bitrate chart with rough patches shaded and a reconnect marked, a strip of coloured cells for each minute, and four tiles for frame rate, round trip, freezes and bitrate"></p>

### Controller-first

- A PS5-style home screen and a full-page Settings, with D-pad and stick navigation and an on-screen keyboard.
- Button prompts follow the controller in your hand: DualSense, DualShock 4, Xbox, Switch Pro or a generic pad.
- Button remapping, rumble, and the touchpad.
- **DualSense features (Windows):** haptics, adaptive triggers and the light bar (haptics play best over USB).
- **Motion controls (Windows)** from a DualSense, DualShock 4 or Switch Pro Controller.
- **Microphone (Windows)** from a DualSense or Windows' default microphone. Every stream starts muted, like a PS5.

### Tools

- **Recommended settings for this PC** checks your graphics chip and your link to the console, and suggests settings without changing anything until you choose to.
- **Performance overlay**, a **latency test** ([docs/latency-test.md](docs/latency-test.md)) and a **diagnostics report** with keys, tokens and account IDs removed.
- **Built-in updates**, checked against a checksum and swapped in place, with automatic rollback if anything fails.

**Not on Android TV yet:** DualSense haptics and adaptive triggers, motion controls, the microphone, frame generation and the Control Center (the TV has its own stream menu).

## Installing

### Windows

1. Download `PSRelay-v2.X-win64.zip` from [Releases](../../releases).
2. Right-click it and choose **Extract All…**. Pick a folder your account can write to, such as `Documents\PSRelay`. Avoid `Program Files`, because the updater can't write there.
3. Open the extracted `PSRelay` folder and run `PSRelay.exe`.

> [!WARNING]
> Don't run `PSRelay.exe` from inside the zip. Windows copies out only the `.exe`, not the `_internal` folder next to it, and you get **"Failed to load Python DLL … python312.dll"**. Extract first.

**You'll need:**
- WebView2, which comes with Windows 11. On Windows 10, get the [Evergreen installer](https://developer.microsoft.com/microsoft-edge/webview2/) if PSRelay asks for it.
- A graphics card with a current Vulkan driver (recent NVIDIA, AMD and Intel drivers). Software decoding is there as a last resort.
- A controller over USB or Bluetooth. A keyboard works too.
- Ideally, the PS5 on a cable and the PC on a cable or 5 GHz Wi-Fi.

Your consoles and settings live in `%APPDATA%\PSRelay`, outside the app folder, so updates never touch them.

### Android TV

1. Download `PSRelay-v2.X-androidtv.apk` from [Releases](../../releases).
2. Install it with the Downloader app, or with `adb install`.
3. Later versions are offered inside the app, under **Settings → System → Software update**. Android asks once to let PSRelay install them.

### Updating

PSRelay checks for a new release a few seconds after it starts. To install it, go to **Settings → System → Software update**. Updating is disabled while you're streaming.

## Adding a console (pairing)

On the home screen, choose **Add Console** and follow the three steps:

<p align="center"><img src="docs/screenshots/pairing.jpg" width="70%" alt="Pair a Console, step 1 of 3: Sign in to PlayStation Network, with Sign In and Use a Link Code Instead buttons"></p>

1. **Sign in to PSN** on Sony's own sign-in page. PSRelay never sees your password. On Android TV you can sign in with your phone by scanning a QR code.
2. **Choose your PS5.** PSRelay lists the consoles it finds on your network, plus the ones on your PSN account. You can also type an IP address (on the PS5: *Settings → Network → Connection Status*).
3. **Enter the code.** On the PS5, go to *Settings → System → Remote Play → Link Device* and type the 8-digit code into PSRelay. The PS5 has to be on, not in rest mode.

**Consoles on your PSN account** can be added from anywhere, without a code, and connect through PSN. A console paired at home also connects through PSN when it doesn't answer on the local network. Your sign-in is stored encrypted (Windows DPAPI on the PC, the Android Keystore on the TV).

## Controls

Buttons work by position, so "Cross" means the bottom face button on any pad (A on Xbox, B on Switch).

| Button | Home screen and menus | During a stream |
|---|---|---|
| D-pad / left stick | Move focus (hold to repeat) | Goes to the PS5 |
| ✕ Cross | Confirm | Goes to the PS5 |
| ○ Circle | Back | Goes to the PS5 |
| △ Triangle | Move focus to the Settings gear (then Cross opens it) | Goes to the PS5 |
| □ Square | The focused console's or game's menu | Goes to the PS5 |
| L1 / R1 | Switch consoles on the game row; filter Stream history | Goes to the PS5 |
| Options (Start) | Switch full screen (Windows) | Short press goes to the PS5. **Hold about 0.6 s** for the Control Center (Windows) or the stream menu (Android TV) |
| PS | – | PS5 home, as usual |

On a keyboard, the arrow keys move, Enter confirms, and Esc or Backspace goes back. F11 switches full screen. Ending a stream from the Control Center takes a second press, so it can't happen by accident.

## Settings

Settings is a full page, with categories on the left and their contents on the right:

<p align="center"><img src="docs/screenshots/settings.jpg" width="80%" alt="The Settings page with Streaming selected: Quality, Frame rate, Video codec, Picture fit, Latency mode, Recommended settings for this PC and Picture tuning"></p>

| Category | What's there |
|---|---|
| **Streaming** | Quality, frame rate, codec, HDR output, picture fit, latency mode, recommended settings for this PC. *Picture tuning* holds resolution, bitrate and auto bitrate, upscaling and FSR, colour, recovery, overlay, lowest lag, frame generation and the latency test |
| **Network** | Wi-Fi mode, video decoder, and *Timeouts and MTU* (MTU, stall detection, connection timeout, auto-reconnect attempts) |
| **Controller & Sound** | Button mapping, volume, microphone, DualSense features, motion controls |
| **Consoles & Pairing** | Your consoles, your PlayStation account, looking for consoles on the network, when PSRelay starts |
| **Appearance** | Colour, background, app icon (Blueprint, Midnight or Paper), Reduce motion, menu sounds |
| **System** | Diagnostics report, share stream logs, software update, restore defaults |

The defaults are 1080p, 60 fps, HEVC, 30 Mbps with auto bitrate, Balanced latency and FSR 1.0 on Windows. The Android TV app shows only the settings that apply there.

## Troubleshooting

Start with **Settings → Streaming → Recommended settings for this PC**, and change one thing at a time.

| Symptom | Try |
|---|---|
| Blocky or smeared picture in fast motion | Raise the bitrate in 5 Mbps steps, or try 30 fps (each frame gets twice the data) |
| The picture breaks up or freezes on Wi-Fi | Lower the bitrate, use 5 GHz, turn on **Wi-Fi mode**, and put the PS5 on a cable if you can |
| The picture looks soft | Use **Picture fit: Fit**, and keep **FSR 1.0** on |
| Input feels late | Set **Latency mode** to Lowest lag (it may tear) and check the round trip in the overlay |
| Black screen or decoder errors | Update your graphics driver. As a last resort, set **Video decoder** to Software |
| The stream never starts through a VPN or some routers | Set **Network MTU** to 1450. Needs admin, and resets when you restart |
| Connecting through PSN from rest mode takes a while | That's normal. A waking PS5 can take a minute or two to join |
| PSRelay won't start after extracting | Make sure the whole `PSRelay` folder was extracted, not just the `.exe` |

If something still goes wrong, create a **Diagnostics report** (Settings → System). It's saved to your Desktop and copied, ready to attach to an [issue](../../issues). Logs are in `%APPDATA%\PSRelay\logs\` and are kept for 14 days, up to 200 MB in total.

## Privacy: stream logs

On first launch PSRelay asks whether to share anonymous stream logs. It's your choice: **Share Stream Logs** and **Don't Share** look the same, and PSRelay works either way. You can change it later in **Settings → System → Share stream logs**; turning it off also deletes logs still waiting to be sent.

If you share, each stream's logs are sent after the stream ends (never during one) to a GitHub repository kept by PSRelay's developer, to find and fix problems. The key that uploads them is inside the app, so someone who takes the app apart could read (or delete) the logs there too: that's why only anonymised logs are sent. Console keys, PSN tokens and account details, emails, console and PC names, your Windows user name, and IP and MAC addresses are removed on your device first. What's kept is how the stream went, your settings and your hardware. Each PC or TV is known only by a random ID.

## About the icon

<p align="center"><img src="docs/icon.png" width="90%" alt="The three icon finishes side by side, Blueprint (blue, the default), Midnight (near black with cyan lines) and Paper (white with blue lines), and below them six frames of the Draw-on animation: the circuit drawing itself, the switch arm swinging shut and the contact lighting amber"></p>

PSRelay's icon is the **relay**: the symbol electricians draw for a switch that one circuit closes for another. It reads as the name:

- **The coil** (the box with the diagonal, on the left) is the PS side: your console.
- **The switch arm** (on the right) is the R side: PSRelay. The dashed line between them is the link that throws it.
- **The contact** lights amber when the arm closes, which is the moment you're connected.

It comes in three finishes. **Blueprint** is the default; **Midnight** and **Paper** are in Settings › Appearance › App icon. The choice changes the mark in the top bar, in Settings and on the launch screen, and on Windows the window and taskbar icon too. The PSRelay.exe file icon and the Android TV launcher icon stay Blueprint, because Windows and Android read those from the app itself.

At 16 to 48 px the whole symbol is still drawn, with thicker lines and solid terminals instead of the grid, so it stays readable on a taskbar.

**Draw-on** is its animation: the circuit draws itself, the arm snaps shut and the contact lights, in 1.4 s. It plays once on the top-bar mark when PSRelay starts and on the launch screen when a connection starts, never while you stream. With Reduce motion on (in PSRelay or in your system), the finished mark shows instead.

## How releases are checked

Every release is built by GitHub Actions and isn't published unless these pass:

- the full test suite on Windows and Linux, including a replay of a stream under bursty Wi-Fi loss through the real recovery code;
- an engine picture test that plays known video clips through the real engine and checks the rendered frame pixel by pixel;
- a self-test of the downloaded zip, and an in-place update test;
- the Android TV build, its tests, and a start-up test on an emulator.

None of these replace a real PS5, and the [changelog](CHANGELOG.md) says when a change hasn't been tried on one yet.

## Building from source

PSRelay's source is published under the AGPL (see [Credits and licences](#credits-and-licences)). To run the app from source on Windows:

```powershell
git clone https://github.com/S1rHades/PsRelay
cd PsRelay
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m psrelay
```

The engine, the Windows release and the Android TV APK are built by the scripts in `scripts/` (`build_engine.sh`, `build.ps1`, `build_android.sh`), the same ones the release workflow runs. Tests: `pip install -r requirements-dev.txt`, then `pytest`.

## Credits and licences

PSRelay is licensed under the **GNU Affero General Public License v3.0** (see [LICENSE](LICENSE)), the licence of chiaki-ng and libchiaki, which it builds on. If you distribute a modified version, or run one for others over a network, the AGPL requires you to offer its source code.

PSRelay builds on the work of others:

- **[chiaki-ng](https://github.com/streetpea/chiaki-ng)** by Street Pea and contributors, and the original **[Chiaki](https://git.sr.ht/~thestr4ng3r/chiaki)** by Florian Märkl and contributors (AGPL-3.0). The Remote Play protocol work in libchiaki is theirs. PSRelay's engine links a patched libchiaki, its pairing code is a port of chiaki-ng's, the Android TV app started from chiaki-ng's Android app, and the Windows release bundles an unmodified chiaki-ng build (with its licence) as a fallback pairing tool.
- **[FFmpeg](https://ffmpeg.org/)** (LGPL/GPL) for video decoding.
- **[libplacebo](https://code.videolan.org/videolan/libplacebo)** (LGPL-2.1) for rendering.
- **[SDL](https://www.libsdl.org/)** (zlib licence) for audio and controllers.
- **[AMD FidelityFX Super Resolution 1.0](https://github.com/GPUOpen-Effects/FidelityFX-FSR)** (MIT). PSRelay's upscaling and sharpening passes are ports of it. See [engine/LICENSE-FidelityFX-FSR.txt](engine/LICENSE-FidelityFX-FSR.txt).
- **[pywebview](https://pywebview.flowrl.com/)** (BSD-3-Clause) for the Windows interface.
- **[ZXing](https://github.com/zxing/zxing)** (Apache-2.0) for the QR code of the Android TV phone sign-in.
- **[Inter](https://rsms.me/inter/)** (SIL Open Font License 1.1) for the interface type.

The release builds use FFmpeg, libplacebo and SDL as shared libraries; their sources are available from those projects. Each bundled component keeps its own licence.

## Disclaimer

- PSRelay is an unofficial, independent personal project. It is **not affiliated with, endorsed, sponsored or supported by Sony Interactive Entertainment** or any of its affiliates.
- "PlayStation", "PS5", "PSN", "DualSense" and "DualShock" are trademarks or registered trademarks of Sony Interactive Entertainment Inc. Other names are trademarks of their owners. They are used here only to describe what PSRelay works with.
- PSRelay includes no Sony software, firmware, keys or artwork. The icon, the button glyphs and the console drawings are original. Game art shown on the home screen comes from your own PSN account at runtime; the screenshots in this README use placeholder art.
- You need your own PS5 and PSN account, and you're responsible for using them within Sony's terms of service.
- PSRelay is provided **"as is", without warranty of any kind**, as set out in sections 15 and 16 of the [AGPL](LICENSE). Use it at your own risk; the author isn't liable for any damage, data loss, account action or other harm arising from its use.
- Screenshots were taken from the app's built-in demo mode, so the consoles, streams and numbers in them are examples.

### Design references

The interface follows principles collected by Yablonski (2020). Focus targets are large and well spaced, since targeting time grows with distance and shrinks with target size (Fitts, 1954). The home screen offers few choices, since decision time rises with the number of options (Hick, 1952). The Control Center keeps its tiles to a handful: Miller (1956) gave "seven, plus or minus two", but Cowan (2001) argues working memory holds closer to four chunks. And the launch screen aims to respond in under about 400 ms, where Doherty and Thadani (1982) found productivity rises sharply.

Cowan, N. (2001) 'The magical number 4 in short-term memory: a reconsideration of mental storage capacity', *Behavioral and Brain Sciences*, 24(1), pp. 87–114.

Doherty, W.J. and Thadani, A.J. (1982) *The economic value of rapid response time*. IBM Report GE20-0752-0. White Plains, NY: IBM.

Fitts, P.M. (1954) 'The information capacity of the human motor system in controlling the amplitude of movement', *Journal of Experimental Psychology*, 47(6), pp. 381–391.

Hick, W.E. (1952) 'On the rate of gain of information', *Quarterly Journal of Experimental Psychology*, 4(1), pp. 11–26.

Miller, G.A. (1956) 'The magical number seven, plus or minus two: some limits on our capacity for processing information', *Psychological Review*, 63(2), pp. 81–97.

Yablonski, J. (2020) *Laws of UX: using psychology to design better products & services*. Sebastopol, CA: O'Reilly Media.
