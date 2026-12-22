# ZAKARIA VR

**A mobile-powered stereoscopic VR workstation for Cardboard-style phone
viewers.** Put a smartphone into a Cardboard / VR Box headset and get a real
workspace: floating virtual monitors, PC desktop streaming, gaming screen,
media playback (2D / SBS / 360°), a virtual browser, procedural VR
environments, head-tracked lens distortion — with a dark, futuristic
branded UI.

> **Honest scope:** this is a real, self-contained Android app written in
> Kotlin with an OpenGL ES 2.0 stereo renderer. It is **not** a video player
> with a VR skin, it does **not** fake desktop streams, and it does **not**
> claim PS5 compatibility. Everything shipped is listed below with its real
> status; known gaps live in [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

---

## Install (sideload the APK)

1. Copy `build/zakaria-vr-release-1.0.1.apk` (signed release) — or
   `build/zakaria-vr-debug-1.0.1.apk` — to an Android phone/tablet.
2. On the phone: enable **Settings → Install unknown apps** for your file
   manager / browser, then open the APK and install.
3. Requirements: **Android 8.0+ (API 26)**, a gyroscope (virtually every
   phone since ~2015), and a Cardboard-style headset with a phone tray.
4. Launch **ZAKARIA VR** → configure under *Settings* → tap **ENTER VR** →
   slide the phone into the headset.

```bash
adb install -r build/zakaria-vr-release-1.0.1.apk
```

Both APKs are built from the same sources; the release APK is signed with
`tools/release.keystore` (regeneration command is in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)) and passes
`apksigtool verify` (APK Signature Scheme v2).

---

## What's inside — the eight sections

| Section | What it does (real functionality) |
|---|---|
| **Home** | System status, quick navigation, **ENTER VR**. |
| **Virtual Desktop** | Arrange floating monitors: yaw/pitch/distance/size/roll/curvature sliders per screen,4 layout presets (Single / Dual / Triple-cockpit / Cinema), add/remove/minimize, save & restore layouts, per-screen source assignment. |
| **Gaming** | Big curved game screen + triple-cockpit presets, live Bluetooth gamepad detection (Android `InputDevice`), launch VR. Works with any game streamed to the PC's desktop over VNC. |
| **PC Streaming** | **Real remote desktop over VNC/RFB** (works with TigerVNC, RealVNC, x11vnc, UltraVNC…): manual host/port/password, LAN subnet scan for RFB ports, TCP diagnostics with latency, GameStream (Sunshine/GFE) **discovery + service-port status** over UDP broadcast. |
| **Media** | System file picker (SAF) for local videos, flat/SBS/TB/360°/180° format detection (by filename tag and aspect ratio), play on a floating screen or in the cinema environment, hardware decoding. |
| **Browser** | Full-screen WebView browser with URL bar, plus **send any page into a VR screen** (the WebView is rendered into a GL texture). |
| **Environments** | Five procedural rooms (futuristic workstation, gaming room, minimalist office, space station, cinema) generated as real geometry with lighting. |
| **Settings** | IPD, FOV, lens distortion, motion prediction, reticle, gaze dwell time, streaming quality, experimental camera-pinch toggle, workspace reset. |

### Controls

| Input | Action |
|---|---|
| Gaze | Center reticle picks screens; **dwell** (configurable ms) clicks |
| Tap (touchscreen) | Click at the touch ray (selects a screen / opens menu on empty screen) |
| **Hold tap ≥0.6 s** | Recenter view |
| Gamepad **A** / DPAD-center | Click hovered screen |
| Gamepad **B** | Recenter |
| Gamepad **START / phone BACK** | In-VR menu (recenter, environment, layout, add screen, source, minimize, exit) |
| Gamepad **DPAD ←/→** (or X/Y) | Cycle selected screen |
| Gamepad **DPAD ↑/↓** | Move selected screen closer / farther |
| Camera pinch *(experimental)* | Pinch = click on the gazed screen (needs a visible rear camera — see limitations) |

While a stream/web/video source is assigned, the screen shows its live
content. The in-VR HUD shows real frame statistics (fps, hitches, gaze
target).

---

## Building

### A. Verified offline pipeline (no Android SDK / no network needed)

Everything below was produced with this path:

```bash
# toolchain (one time, needs access to github/npm/PyPI):
bash tools/fetch_toolchain.sh

# debug build (signed + verified):
python3 tools/build_apk.py

# release build (signed with tools/release.keystore + verified):
python3 tools/build_apk.py --release

# unit tests (pure-Kotlin, custom runner — no JUnit needed):
bash tools/run_tests.sh
```

Outputs land in `build/zakaria-vr-{debug,release}-1.0.0.apk`.

The pipeline is `aapt2 → R.kt → kotlinc → dx → dex-injected zip →
custom APK v2 signer → apksigtool verify`. Details:
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

### B. Android Studio / Gradle (standard path)

The repository is a normal two-module Gradle project (`:vrcore` + `:app`,
Gradle 8.11.1 wrapper included, `compileSdk 34`, Kotlin/JVM). Open the
`zakaria-vr/` folder in Android Studio and run. **Note:** this environment
could not reach Google's Maven repository, so the Gradle path is provided
but was not exercised here — the verified build is path A. The code
deliberately uses **framework Views only** (no AndroidX/Compose
dependencies), so a standard Android Studio sync has nothing exotic to
fetch beyond `org.jetbrains.kotlin` itself.

---

## Tests

```bash
bash tools/run_tests.sh     # → "== N passed,0 failed =="
```

Current suite: **114 checks** over the pure logic — quaternion/mat4 math,
head-fusion (rotation vector, gyro integration, recentering, prediction),
workspace layout & JSON persistence, MiniJSON, gaze dwell timing, frame
statistics, video format detection, the **ZRLE protocol decoder** (raw /
solid / palette / RLE vectors hand-encoded from the RFB spec), GameStream
XML discovery parsing, and TCP diagnostics against a live loopback
listener. See [`docs/TESTING.md`](docs/TESTING.md).

---

## Project layout

```
zakaria-vr/
├── app/                  # :app — UI layer (MainActivity, VrActivity,
│   │                     #        BrowserActivity, sections, content manager)
│   └── src/main/AndroidManifest.xml
├── vrcore/               # :vrcore — the engine (pure Kotlin + GLES)
│   └── src/main/java/com/zakariavr/vrcore/
│       ├── math/          # Vec3/Quat/Mat4
│       ├── tracking/      # HeadFusion (rv+gyro fusion, prediction, recenter)
│       │                  # HeadTracker (rotation-vector / game-rotation)
│       ├── render/        # StereoRenderer, DistortionMesh, ScreenGeometry,
│       │                  # EnvironmentGeometry, GL helpers, textures
│       ├── workspace/     # screens, presets, MiniJson persistence
│       ├── streaming/     # ConnectionManager (discovery/diagnostics)
│       │   ├── vnc/       # RfbClient (RFB3.3/3.7/3.8 + VNC-AUTH + ZRLE…)
│       │   └── moonlight/ # GameStream discovery + port status
│       ├── media/         # VideoFormats (flat/SBS/TB/360/180)
│       ├── hand/          # PinchDetector (experimental, pure Kotlin)
│       ├── input/         # GazeDwell
│       ├── perf/          # FrameStats
│       └── app/           # Prefs
├── tests/src/Tests.kt     # unit tests (runnable via tools/run_tests.sh)
├── tools/                # offline build pipeline + signer + test runner
├── docs/                 # architecture, limitations, streaming analysis,
│                         # testing, phase log
└── build/                # APKs (generated)
```

---

## Documentation

| Doc | Contents |
|---|---|
| [`docs/PHASES.md`](docs/PHASES.md) | The11 development phases with per-phase compile/test status |
| [`docs/PHASE1_CARDBOARDXR.md`](docs/PHASE1_CARDBOARDXR.md) | CardboardXR reference analysis (Unity reference, Apache-2.0) |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Modules, renderer, offline pipeline, design decisions |
| [`docs/STREAMING.md`](docs/STREAMING.md) | VNC/RFB protocol implementation, GameStream findings, Moonlight roadmap, PS5 statement |
| [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) | Everything this app does **not** do yet, and why |
| [`docs/TESTING.md`](docs/TESTING.md) | Test runner, coverage, on-device checklist |

---

## License / attribution

Reference analysis of [brenpoly/CardboardXR](https://github.com/brenpoly/CardboardXR)
(Apache-2.0, Unity) informed the interaction model; this repository is an
independent native Kotlin/OpenGL implementation and contains no CardboardXR
code. VNC/RFB and GameStream protocol behavior follows their public
specifications (rfbproto.org; Sunshine/GameStream discovery conventions).


## Troubleshooting

### "App not installed" (Xiaomi / Redmi / MIUI)
1. **Uninstall the old ZAKARIA VR first** (Settings → Apps → ZAKARIA VR →
   Uninstall) — MIUI often refuses updates over an older copy from another
   source.
2. Download **`zakaria-vr-release-1.0.1.apk`** again — it is `versionCode 2`,
   ~780 KB. A different file size means a bad/partial download.
3. When MIUI asks, allow **"Install from unknown apps"** for your browser or
   file manager (Settings → Privacy protection → Special access → Install
   unknown apps).
4. Still stuck: Settings → Apps → Special access → **MIUI optimization**,
   retry, or install with `adb install -r zakaria-vr-release-1.0.1.apk`.

### Black screen in VR (headset view)
Update to **1.0.1** first. If it stays black:
- The HUD shows the **GPU name, FBO size, scene stats and GL error code** —
  send a screenshot of the top bar.
- Any failure now appears as a **red "ZAKARIA VR — ERROR" screen** with the
  exact reason — screenshot that too.
- 1.0.1 also fixes an upside-down distortion mesh and turns silent FBO
  failures into visible errors.
