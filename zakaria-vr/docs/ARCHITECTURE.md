# ZAKARIA VR — Architecture

## Modules

Two Gradle modules (also buildable without Gradle, see below):

- **`:vrcore`** — the engine. Pure Kotlin + OpenGL ES 2.0 + Android
  framework APIs (SensorManager, MediaPlayer, WebView host, Camera,
  SharedPreferences). Zero androidx/Compose dependencies.
- **`:app`** — the shell: `MainActivity` (8-section home), `VrActivity`
  (stereo GL + input + content sessions), `BrowserActivity`, the section
  builders (`ui/Ui.kt`, `ui/Sections.kt`), `AppRuntime` (shared state) and
  the content managers under `vr/`.

## Rendering pipeline (`vrcore/render`)

```
HeadTracker (Sensor.TYPE_ROTATION_VECTOR, fallback GAME_ROTATION_VECTOR)
   └─> HeadFusion ── rv snap + gyro dead-reckoning + predictionMs extrapolation
         └─> StereoRenderer.onDrawFrame (GLSurfaceView, RENDERMODE_CONTINUOUSLY)
               ├─ view = perspective(fovY/2, per-eye aspect) · viewMatrix(pose, eye±ipd/2)
               ├─ scene pass: environment + screens (bent geometry via uTexMatrix)
               ├─ reticle pass (persistent dynamic VBO)
               └─ distortion pass: DistortionMesh per eye, k1/k2 radial warp
```

- **`ScreenGeometry`** builds bent-screen geometry (cylinder radius from
  curvature, max bend2.1 rad) in a local frame (+X right, +Y up, +Z normal)
  and places it with yaw/pitch/roll/distance.
- **`EnvironmentGeometry`** generates five procedural rooms (coloured
  triangles + star field for space) as static VBOs — no asset pipeline.
- **`StereoRenderer`** exposes live knobs (`ipdMeters`, `fovYDegrees`,
  `distortionStrength`, `showReticle`, `workspace`, `environmentId`),
  `queueGl{}` for cross-thread GL work, `attachTexture(screenId, tex)` and
  `pickScreen(dirWorld, pose)` for gaze picking.
- **Textures** implement `ScreenTexture` (`glCreate/glUpdate/glDelete` on
  the GL thread): `BitmapTexture` (2D, pending-frame + shared ping-pong
  upload), `OesVideoTexture` (SurfaceTexture for MediaPlayer).

## Content sessions (`app/vr/ScreenContentManager`)

Reconciles the workspace with GL content: for each screen id it creates the
texture plus a session — MediaPlayer (video), WebView pumped into a bitmap
at20 fps (web), `RfbClient` (VNC), or a generated prompt bitmap (empty /
GameStream). Sessions are destroyed/recreated when a screen's source or ref
changes; GL work goes through `renderer.queueGl`.

## Input

- **Gaze dwell** (`input/GazeDwell`): hover target id + monotonic time →
  progress ring → click; grace period de-bounces target switches.
- **Touch**: tap = ray from the touch NDC through the current pose →
  `pickScreen`; hold ≥600 ms = recenter.
- **Gamepad/BT keyboard**: `dispatchKeyEvent` (A click, B recenter, START
  menu, DPAD cycle/move). Mouse arrives as touch events.
- **Camera pinch** (`hand/PinchDetector` + `app/vr/HandTrackingSession`,
  experimental): rear camera NV21 frames → skin-blob pinch heuristic on a
  background thread → pinch edge = click on the gazed screen. Requires the
  camera to actually see the hand (rare inside a Cardboard housing).

## Streaming (`vrcore/streaming`)

- **`vnc/RfbClient`** — a complete RFB client (see `docs/STREAMING.md`).
- **`ConnectionManager`** — GameStream UDP discovery + XML parsing, LAN
  RFB subnet scan, TCP latency probes, diagnostics snapshot.
- **`streaming/moonlight/GameStreamDiscovery`** — unicast probe + service
  port status for Sunshine/GameStream hosts.

## State

`AppRuntime` holds the single `Workspace` instance (shared live with the
renderer), `Prefs` (SharedPreferences `zakaria-vr`), pending intents
(video URI, stream target, web URL) and the active `ScreenContentManager`.
Layouts persist through `WorkspaceLayout.toJsonString()` (MiniJson).

## Offline build pipeline (`tools/`)

Because this build environment cannot reach Google's Maven/SDK hosts, the
verified build path is a self-contained pipeline:

1. **`tools/fetch_toolchain.sh`** — pulls aapt2/dx/zipalign/gradle-wrapper
   from GitHub, kotlin-compiler from npm, jdk4py + apksigtool from PyPI,
   and `android.jar` (API34) from a GitHub mirror of the SDK platforms.
2. **`tools/build_apk.py`**:
   `aapt2 link` (temp-manifest `package=` injection, `--debug-mode` only
   for debug builds) → R.java → R.kt → `kotlinc` (1.8 target, android.jar
   + kotlin-stdlib on the classpath) → `dx` (module-info/META-INF stripped
   from the stdlib, `--min-sdk-version26`) → dex injected into the zip →
   **custom APK Signature Scheme v2 signer** (`tools/sign_apk.py`) →
   `apksigtool verify`.
3. **`tools/run_tests.sh`** — compiles the pure subset + `tests/src/Tests.kt`
   with kotlinc and runs it on the JRE (no JUnit needed).

### Signing

- Debug builds: ephemeral debug key.
- Release builds: `tools/release.keystore` (alias `zakaria-vr`, storepass
  `zakaria` — this is a demo keystore whose parameters are documented in
  `build_apk.py`). Regenerate with:

```bash
keytool -genkeypair -keystore tools/release.keystore -alias zakaria-vr \
  -keyalg RSA -keysize 2048 -validity 10000 \
  -storepass zakaria -keypass zakaria \
  -dname 'CN=ZAKARIA VR, O=ZAKARIA VR, C=MA'
```

The v2 signer follows the AOSP apksig layout (signing block id
`0x7109871a`, sig alg `0x0103`, chunked SHA-256 digest over
content + CD + *unpatched* EOCD) and is verified with `apksigtool` after
every build.

## Deliberate deviations

| Standard choice | This project | Why |
|---|---|---|
| Jetpack Compose | framework Views + custom styling | Google Maven unreachable in the build environment; keeps the verified pipeline dependency-free |
| androidx + Material | none | same |
| JUnit | custom `main()` runner | no Maven access; runner still fails the build on any failed check |
| `zipalign` | skipped | the prebuilt binary needs an unfetchable `libc++`; the APKs contain no native libs so alignment is cosmetic |
| Gradle build | provided, unexercised | `services.gradle.org`/`dl.google.com` unreachable here; Android Studio path documented in README |
