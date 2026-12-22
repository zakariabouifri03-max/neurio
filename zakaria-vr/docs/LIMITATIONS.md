# ZAKARIA VR — Limitations (read this)

This file is the honest inventory of what the app does **not** do, or does
only partially. Nothing here is hidden behind a “coming soon” badge in the
UI; the UI itself labels experimental paths.

## Testing environment

- **No device or emulator was available in this build environment.**
  Everything shipped was verified by: full compilation (100 classes),
 114 unit tests over the pure logic, `aapt2 dump` inspection of the final
  manifests, `apksigtool verify` of both APKs, and protocol-spec review.
  First-run issues on exotic devices are possible — use the debug APK when
  reporting problems.
- The **Gradle/Android Studio build path is untested here** (no access to
  `services.gradle.org` / Google Maven). The verified path is
  `tools/build_apk.py`. The code has no androidx/Compose dependencies, so
  the Gradle path has a small surface, but it is *unverified*.
- APKs are **not zipaligned** (toolchain binary needs a library we could
  not fetch). No native libraries are present, so this is cosmetic.

## PC streaming

- **VNC/RFB is the real streaming path.** Supported: protocol3.3/3.7/3.8
  handshakes, `None` + `VNC-AUTH` security, desktop size changes, raw /
  CopyRect / Hextile / ZRLE encodings. **Not supported:** Tight/JPEG (not
  advertised, so servers fall back), TLS/`VeNCrypt`/`AnonTLS`,
  `MSLogon`/extended auth, reverse (server-side) connections, file
  transfer, clipboard sync. Expect raw/Hextile/ZRLE bandwidth use on large
  desktops — tune the server's encoding for best latency.
- **Moonlight/Sunshine streaming is NOT implemented — only discovery and
  service-port status.** The transport needs the full GameStream pairing
  PKI, RTSP negotiation and a UDP H.264 receive/jitter pipeline; none of
  that can be verified in this environment (no Sunshine host to test
  against), and shipping an unverifiable protocol stack would be exactly
  the kind of fake feature this project forbids. See `docs/STREAMING.md`
  for the full analysis and roadmap.
- **No PS5 support** — claimed or implied. There is no legitimate,
  technically supported way to stream a PS5 to this app today; the project
  will not bypass platform security or DRM to create one. PC games are
  playable by streaming the PC desktop (VNC) with a Bluetooth controller.
- Streaming quality settings (bitrate/fps) currently configure the future
  Moonlight transport; VNC follows the server's desktop size and encoding.

## Hand tracking

- The camera pinch detector is a **lightweight skin-blob heuristic**, not a
 21-landmark ML hand tracker. It needs the rear camera to *see* the hand:
  that means the phone held outside a viewer, or a housing whose camera
  faces out. **Ordinary Cardboard housings block the camera** — this path
  is expected to be unavailable for most users, which is why gaze, tap and
  Bluetooth controllers are the primary, supported inputs.
- No two-hand gestures, no pinch-to-scroll/drag, no skeletal pose.
- Permission is requested at runtime; denial simply disables the feature.

## Media / browser

- DRM-protected streams (Netflix, Disney+, etc.) **cannot** play in the
  WebView — platform policy. Use the vendor's own app on the phone.
- The VR web screen renders the WebView through a bitmap bridge at ~20 fps;
  WebGL/heavy pages are CPU-rendered and will be slow. The full-screen
  phone browser runs normal hardware-accelerated WebView rendering.
- Video codec support = whatever the device's MediaCodec/MediaPlayer
  supports (HEVC/AV1/VP9 are device-dependent). HDR/Dolby Vision tone
  mapping is not implemented; Dolby Vision files may play in SDR.
-360°/180° playback assumes equirectangular projection; SBS/TB tagging is
  filename-based (`_sbs`, `_tb`, `_360`, `_180`) with an aspect-ratio
  fallback.

## VR experience

- **3DoF only** (rotation). Cardboard-class hardware has no positional
  tracking; screens do not shift when you lean (this is physics, not a
  shortcut — see CardboardXR analysis in `PHASE1_CARDBOARDXR.md`).
- Lens distortion uses a single k1/k2 radial model fitted to a generic
  Cardboard lens; per-lens factory calibration is not read (no
  `distortion_coefficients` from a QR viewer profile yet).
- The gyroscope is a hard requirement (manifest `android:hardware.sensor.gyroscope`).
- In-VR menus are flat Android overlays visible to both eyes (usable
  without head-tracked UI); they are not diegetic3D panels.
- Frame pacing depends on the phone; the HUD shows real fps/hitch numbers
  rather than promising any particular rate.

## Networking

- LAN subnet scan probes `x.x.x.1-254:5900-5910` with short timeouts —
  it will miss VNC servers on non-standard ports or other subnets (manual
  IP entry always available).
- GameStream discovery uses the classic UDP `DISCOVER` broadcast; hosts
  behind AP isolation / guest Wi-Fi won't answer.
- All connections are plain TCP (VNC has no encryption in this client).

## Platform / build

- No AndroidX, no Compose, no Material Components — framework widgets with
  custom dark styling (see `ARCHITECTURE.md` for why).
- minSdk26 (Android8.0). targetSdk34.
- The release keystore in `tools/` is a **demo keystore with a documented
  password** — replace it before distributing anywhere real.
