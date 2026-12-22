# Development phases — status log

The project was built in eleven phases. Each phase ends with the same
gates: **compile** (`python3 tools/build_apk.py --skip-sign --no-verify`),
**tests** (`bash tools/run_tests.sh`), fixes, and a limitations note. The
final gates ran green: **100 classes compiled**, **114/114 unit tests**,
both APKs signed and `apksigtool`-verified.

---

### Phase1 — Reference inspection (CardboardXR)
Inspected `github.com/brenpoly/CardboardXR` (Unity6000.6.8f1, Apache-2.0):
Cardboard-SDK-ported lens distortion, gaze+pinch input, ARCore/ARKit6DoF,
BlazeHand. Conclusion: reference material only — Unity cannot enter a
native Kotlin build; the interaction model and distortion math were
re-implemented natively. **Deliverable:** `docs/PHASE1_CARDBOARDXR.md`.

### Phase2 — Project scaffold + offline build pipeline
Two-module Gradle project (`:vrcore`, `:app`), manifests, resources, and
the self-contained toolchain (`tools/fetch_toolchain.sh`: aapt2, dx,
kotlinc, android.jar, apksigtool, jdk4py) plus `tools/build_apk.py` and the
custom APK v2 signer. **Gate:** first debug APK built, signed, and
`apksigtool verify` OK. *Limitations recorded:* no AndroidX/Compose (no
Maven access), zipalign skipped (missing libc++), Gradle path untested.

### Phase3 — Math & tracking core
`math/Math3D.kt` (Vec3/Quat/Mat4), `tracking/HeadFusion.kt` (rotation
vector snap + gyro dead-reckoning + prediction), `tracking/HeadTracker.kt`
(rotation-vector with game-rotation fallback), `perf/FrameStats.kt`.
**Gate:** compiles; later covered by unit tests (incl. a real recenter
bug the tests caught — offset must be preserved). *Limitations:*3DoF only;
sensor timestamps assumed monotonic.

### Phase4 — Render core
`render/ScreenGeometry.kt` (bent-screen geometry, `place()`), `GlToolkit`,
`DistortionMesh` (k1/k2 warp), `EnvironmentGeometry` (five procedural
rooms), `ScreenTexture`/`BitmapTexture`/`OesVideoTexture`,
`StereoRenderer` (per-eye passes, reticle, picking, live knobs).
**Gate:** compiles after three error-fix rounds (nullable hit math,
stale symbol rename, `Triple` field). *Limitations:* generic Cardboard
lens model (no per-viewer QR calibration), GLES2 only.

### Phase5 — Workspace & persistence
`workspace/WorkspaceLayout.kt` (screens, presets Single/Dual/Triple/
Cinema, sources), `workspace/MiniJson.kt` (zero-dep JSON),
`app/Prefs.kt`. **Gate:** compiles (after a phantom-file rewrite of
MiniJson — post-write existence checks became mandatory). *Limitations:*
single saved layout slot ("default"); no cloud sync.

### Phase6 — Home UI (eight sections)
`ui/Ui.kt` styling toolkit, `MainActivity` nav rail + section dispatch,
`ui/Sections.kt` with Home / Virtual Desktop / Gaming / PC Streaming /
Media / Browser / Environments / Settings — all wired to `AppRuntime`.
**Gate:** compiles. *Limitations:* framework Views (no Compose), plain
`Toast`/`SeekBar` widgets styled dark.

### Phase7 — Streaming (real desktop, honest scope)
`streaming/vnc/RfbClient.kt` (RFB3.3/3.7/3.8, VNC-AUTH, raw/CopyRect/
Hextile/**ZRLE**/DesktopSize/LastRect, ping-pong bitmap frames),
`streaming/vnc/ZRLE.kt` (decoder extracted to pure code for tests),
`ConnectionManager` (GameStream UDP discovery + XML, LAN RFB scan, TCP
diagnostics), `streaming/moonlight/GameStreamDiscovery` (unicast probe +
port status). **Gate:** compiles; ZRLE covered by hand-built spec vectors.
*Limitations:* no Tight/JPEG/TLS; **Moonlight transport not implemented**
(analysis + roadmap in `docs/STREAMING.md`); no PS5 claim anywhere.

### Phase8 — VR activity & input
`VrActivity` (GLSurfaceView + stereo renderer + head tracker), touch
tap/hold-recenter ray picking, `input/GazeDwell`, gamepad/BT key mapping,
in-VR menu overlay, HUD with real frame stats, `vr/ScreenContentManager`
(texture + session reconciliation), `vr/PromptBitmap`. **Gate:** compiles.
*Limitations:* menus are flat2D overlays (visible in both eyes), context
loss after long backgrounding may require a session restart.

### Phase9 — Media & browser
`media/VideoFormats.kt` (flat/SBS/TB/360/180 detection), SAF video
picker → MediaPlayer on `OesVideoTexture`, WebView→texture pump (20 fps)
for the VR web screen, `BrowserActivity` (URL bar, back/forward, send-to-
VR). **Gate:** compiles; format detection unit-tested. *Limitations:* DRM
sites can't play in WebView; codec set = device MediaCodec; WebGL pages
CPU-rendered.

### Phase10 — Hand tracking (experimental, honest)
`hand/PinchDetector.kt` (pure-Kotlin NV21 skin-blob pinch heuristic),
`vr/HandTrackingSession.kt` (legacy Camera API on a background thread,
runtime permission flow), wired into VrActivity + Settings toggle with
HUD status. **Gate:** compiles (100 classes). *Limitations:* camera must
see the hand (most Cardboard housings block it) — gaze/tap/BT remain
primary; no ML landmarks; pinch = single click action.

### Phase11 — Tests, docs, signed release
`tests/src/Tests.kt` + `tools/run_tests.sh` (**114 checks, all green** —
two real bugs found and fixed: `HeadFusion.recenter` offset loss,
`status_code` attribute parsing), `README.md`,
`docs/{ARCHITECTURE,STREAMING,LIMITATIONS,TESTING,PHASES}.md`,
`.gitignore`, release keystore, `python3 tools/build_apk.py --release`.
**Final gates:** debug + release APKs built, `apksigtool verify` OK for
both, `aapt2 dump` confirms package `com.zakariavr.app` / sdk26–34 /
three activities / debuggable only on debug.
