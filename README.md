<p align="center"><img src="docs/logo.png" width="112" alt="PSRelay's icon: a glowing blue S that runs from one white ring to another, on a dark rounded square"></p>

<h1 align="center">PSRelay</h1>

<p align="center">
  <b>Play your PS5 on a Windows PC or an Android TV box, at home or away, driven entirely with a controller.</b><br>
  Its own streaming engine, behind an interface modelled on the PS5 system menu.
</p>

<p align="center"><img src="docs/screenshots/home.jpg" width="80%" alt="PSRelay's home screen: the PS5's name in large type, that it's on, and Connect, with a glowing outline of the console and its controller beside it and the last stream in one line under it"></p>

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

<p align="center"><img src="docs/screenshots/android-tv.jpg" width="70%" alt="The Android TV layout of the home screen at 1920 by 1080, with larger type"></p>

## Features

### Home: your PS5 and your streams

- **Your PS5, ready to play.** Home opens on the PS5 you used last: its name, whether it's on or in rest mode, how long it usually takes, and Connect already picked, so Cross plays it.
- **Your PS5s, in one panel.** Up from Connect opens it: switch PS5, rename or remove one, or add another. L1 and R1 switch straight from the home screen.
- **Your last stream** sits under it, in one line. Cross opens Your streams.
- **Your streams** shows every stream from the last 30 days, with time played, grades and delay. L1 and R1 switch between the list, the month, and your totals and records; L2 and R2 sift the list by home or PSN.

<p align="center"><img src="docs/screenshots/stream-history.jpg" width="80%" alt="Your streams: the streams of the last 30 days as a list beside one of them, with tabs for list, month and totals"></p>

### Connecting

- **One screen from start to finish.** Connecting, reconnecting and a failed connection share one layout: a large message, the steps, and the buttons in the same place. When it fails, the step that stopped turns red and the message says what to do.
- **Waking from rest mode**, at home and through PSN.
- **When PSRelay starts: Connect** (off by default) connects to the console you played last after a 5-second countdown you can cancel.

<p align="center"><img src="docs/screenshots/connecting.jpg" width="80%" alt="The connecting screen: the console, a large message, the steps with the current one in progress, and the elapsed time"></p>

### Streaming

- 720p or 1080p, at 30 or 60 fps, with H.264, HEVC or HEVC HDR. A PS5 streams at most 1080p; 2K is built on your PC by FSR (Upscale to).
- **FSR 1.0** upscales and sharpens to your screen or to 2K, and steps down by itself if the graphics chip can't keep up.
- **Feel:** Shooters (least lag), Most games (the default) or Slower games (smoothest). Lowest lag, on its own switch, shows each frame as soon as it's ready and may tear.
- **HDR10 output (Windows)** when Windows has HDR on for that screen, tone mapped to SDR otherwise.
- **Frame generation (Windows, off by default):** 30 fps that moves like 60 on a 60 Hz screen, at about 17 ms more lag.

### Staying connected on a bad network

- **Smart frame recovery.** After a lost frame, the last good picture stays up for a moment instead of a smear, and a fresh keyframe is asked for if the damage lasts.
- **Auto bitrate.** PSRelay learns the highest bitrate your connection holds, per console, at home and through PSN, and keeps the stream from being dragged down by short Wi-Fi blips.
- **Automatic refresh.** If the bitrate stays low on a clean network, PSRelay starts a fresh session at a quiet moment.
- **Holding your game.** Short blackouts are ridden out. If the stream does drop, a "Holding your game" screen counts down to the next try while your game keeps running on the PS5.
- **Wi-Fi mode (Windows)** pauses Windows' background Wi-Fi scans while you play.

### Control Center and stream summary (Windows)

- **Control Center** (hold Options during a stream): one line says whether the stream is smooth, with frame rate, delay, bitrate and lost frames under it; then Volume, Sharpness, Bitrate and Picture; then Resume, Reconnect, five buttons you choose (Quality, Overlay, Mark this, Sleep timer and Microphone to begin with) and End stream, which asks first and can put the PS5 in rest mode. The game is blurred behind it, except while you change Sharpness. If the stream is breaking up, it opens with a lower bitrate ready: Cross applies it.

<p align="center"><img src="docs/screenshots/control-center.jpg" width="80%" alt="The in-stream Control Center: the game above; below it a line saying Smooth, four live numbers with their last minute, sliders for Volume, Sharpness, Bitrate and Picture, and eight round buttons from Resume to End stream"></p>

<p align="center"><sub>Rendered from the engine's own layout code and symbols.</sub></p>

- **Stream summary** when a stream ends: one verdict, a minute-by-minute bitrate chart with rough patches, reconnects and the moments you marked, where a problem most likely was, and tiles for frame rate, delay, bitrate and reconnects. Square shows every number and saves a report.

<p align="center"><img src="docs/screenshots/stream-summary.jpg" width="80%" alt="The stream summary: one large verdict, a minute-by-minute chart, where the problem most likely was and four numbers"></p>

### Controller-first

- A PS5-style home screen and a full-page Settings, with D-pad and stick navigation and an on-screen keyboard.
- With a mouse (Windows) the menus turn into ordinary PC menus: one click chooses, with a Back arrow, lists and sliders. Right-click in a stream opens the Control Center.
- Button prompts follow the controller in your hand: DualSense, DualShock 4, Xbox, Switch Pro or a generic pad.
- Button remapping, rumble, and the touchpad.
- **DualSense features (Windows):** haptics, adaptive triggers and the light bar (haptics play best over USB).
- **Motion controls (Windows)** from a DualSense, DualShock 4 or Switch Pro Controller.
- **Microphone (Windows)** from a DualSense, Windows' default microphone or the one you choose. Every stream starts muted, like a PS5.

### In your language

- The menus, the Control Center and the TV's stream menu are in **English, French, German and Arabic** (Arabic runs from right to left). Settings → Look → Language. No native speaker has checked the translations yet, so corrections are welcome.

<p align="center"><img src="docs/screenshots/language.jpg" width="80%" alt="The Look page of Settings in French, with Français chosen as the language"></p>

### Tools

- **Recommended settings for this PC** checks your graphics chip and your link to the console, and suggests settings without changing anything until you choose to.
- **Performance overlay**, a **latency test** ([docs/latency-test.md](docs/latency-test.md)) and a **diagnostics report** with keys, tokens and account IDs removed.
- **Built-in updates**, checked against a checksum and swapped in place, with automatic rollback if anything fails. A download that stops carries on where it left off.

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
3. Later versions are offered inside the app, under **Settings → PSRelay → Software update**. Android asks once to let PSRelay install them.

### Updating

PSRelay checks for a new release a few seconds after it starts. To install it, go to **Settings → PSRelay → Software update**. Updating is disabled while you're streaming.

## Adding a console (pairing)

On the home screen, choose **Add a PS5** (Up from Connect opens Your PS5s) and follow the three steps:

<p align="center"><img src="docs/screenshots/pairing.jpg" width="70%" alt="Add a PS5, step 1 of 3: Sign in to PlayStation Network, with Sign in and Use a link code instead"></p>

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
| □ Square | Rename or remove the PS5 focused in Your PS5s; every number in a stream summary | Goes to the PS5 |
| L1 / R1 | Switch PS5 on the home screen; switch tabs in Your streams | Goes to the PS5 |
| Options (Start) | Switch full screen (Windows); so does the button beside the gear | Short press goes to the PS5. **Hold about half a second** for the Control Center (Windows) or the stream menu (Android TV) |
| Create, touchpad | – | Go to the PS5. On a SHIELD, which reports a DualSense's Create as Back, PSRelay sends each as itself. Swipes on the touchpad go too (Android 8 or newer; not tried on a TV yet) |
| PS | – | PS5 home, as usual. A SHIELD takes PS as its own Home button: the stream waits 60 seconds, so open PSRelay again to go straight back |

On a keyboard, the arrow keys move, Enter confirms, and Esc or Backspace goes back. F11 switches full screen. Ending a stream from the Control Center takes a second press, so it can't happen by accident.

## Settings

Settings opens on the setting you left, or on the list of categories the first time. The categories are on the left and their contents on the right:

<p align="center"><img src="docs/screenshots/settings.jpg" width="80%" alt="Settings: Picture, Smoothness, Controller and sound, Look and PSRelay on the left, the Picture settings on the right"></p>

| Category | What's there |
|---|---|
| **Picture** | Quality, sharpness, HDR, colour, picture shape, and a test of this PC and connection. *More picture settings* holds the video format, resolution, bitrate, scaling and the decoder |
| **Smoothness** | Feel (shooters, most games or slower games), frame rate, lowering the bitrate by itself and the bitrate it learned, pausing Wi-Fi scans, reconnecting. *While you play* holds the overlay and the Control Center's buttons. *More connection settings* holds lowest lag, recovery, frame generation, timeouts and packet size |
| **Controller and sound** | Button mapping, controller test, vibration, triggers and light bar, motion controls, volume, which microphone and a mic check |
| **Look** | Colour, background, app icon, glow, dim at night, language, text size, high contrast, reduce motion, menu sounds |
| **PSRelay** | When PSRelay starts, full screen, help, software update, sharing stream logs, diagnostics report, restore defaults |

The defaults are 1080p, 60 fps, HEVC, 40 Mbps with auto bitrate, Most games and FSR 1.0 on Windows. The Android TV app shows only the settings that apply there.

## Troubleshooting

Start with **Settings → Picture → Test this PC and connection**, and change one thing at a time.

| Symptom | Try |
|---|---|
| Blocky or smeared picture in fast motion | Raise the bitrate in 5 Mbps steps, or try 30 fps (each frame gets twice the data) |
| The picture breaks up or freezes on Wi-Fi | Lower the bitrate, use 5 GHz, turn on **Pause Wi-Fi scans**, and put the PS5 on a cable if you can |
| The picture looks soft | Set **Shape** to Fit, and keep **FSR 1.0** on |
| Input feels late | Set **Feel** to Shooters, or turn on **Lowest lag** (it may tear), and check the round trip in the overlay |
| Black screen or decoder errors | Update your graphics driver. As a last resort, set **Video decoder** to Software |
| The stream never starts and this PC is on a VPN | Turn the VPN off, then connect again. Many VPNs block the direct connection to the PS5 |
| The stream never starts behind some routers | Set **Packet size** to 1450 (Smoothness → More connection settings). Needs admin, and resets when you restart |
| Connecting through PSN from rest mode takes a while | That's normal. A waking PS5 can take a minute or two to join |
| PSRelay won't start after extracting | Make sure the whole `PSRelay` folder was extracted, not just the `.exe` |

If something still goes wrong, create a **Diagnostics report** (Settings → PSRelay). It's saved to your Desktop and copied, and **Open its folder** shows it, ready to attach to an [issue](../../issues). Logs are in `%APPDATA%\PSRelay\logs\` and are kept for 14 days, up to 200 MB in total.

## Privacy: stream logs

After your first stream PSRelay asks whether to share anonymous stream logs. It's your choice, both answers look the same, and PSRelay works either way. You can change it later in **Settings → PSRelay → Share stream logs**; turning it off also deletes logs still waiting to be sent.

If you share, each stream's logs are sent after the stream ends (never during one) to a GitHub repository kept by PSRelay's developer, to find and fix problems. The key that uploads them is inside the app, so someone who takes the app apart could read (or delete) the logs there too: that's why only anonymised logs are sent. Console keys, PSN tokens and account details, emails, console and PC names, your Windows user name, and IP and MAC addresses are removed on your device first. What's kept is how the stream went, your settings and your hardware. Each PC or TV is known only by a random ID.

## About the icon

<p align="center"><img src="docs/icon.png" width="90%" alt="The three icon finishes side by side, Night (dark with a glowing blue S, the default), Black (black with a white S) and Paper (white with a blue S), and below them six frames of the Draw-on animation: the first ring appears, the light runs along the S and the second ring lands"></p>

PSRelay's icon is an **S that runs from one point to another**: from your PS5 to the screen you play on. The line between the two ends is lit, like the lights in the menus.

It comes in eight finishes. **Night** is the default; **Black**, **Paper** and five colours are in Settings → Look → App icon. The choice changes the mark in the top bar, in Settings and on the launch screen, and on Windows the window and taskbar icon too. The PSRelay.exe file icon and the Android TV launcher icon stay Night, because Windows and Android read those from the app itself.

At 16 to 48 px the same mark is drawn with a heavier line and solid ends, so it stays readable on a taskbar.

**Draw-on** is its animation: the first end appears, the light runs along the S and the far end lands, in 1.4 s. It plays once on the top-bar mark when PSRelay starts and on the launch screen when a connection starts, never while you stream. With Reduce motion on (in PSRelay or in your system), the finished mark shows instead.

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

The engine, the Windows release and the Android TV APK are built by the scripts in `scripts/` (`build_engine.sh`, `build.ps1`, `build_android.sh`), the same ones the release workflow runs. The engine builds in an MSYS2 **UCRT64** shell. Tests: `pip install -r requirements-dev.txt`, then `pytest`.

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
- PSRelay includes no Sony software, firmware, keys or artwork. The icon, the button glyphs and the console drawings are original.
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
