# Testing

## Unit tests (automated, run in this repo)

```bash
bash tools/run_tests.sh
```

Pipeline: `kotlinc` compiles the **pure subset** of `vrcore` (no Android
imports) plus `tests/src/Tests.kt` against kotlin-stdlib only, then the JRE
runs `zvakaria.tests.TestsKt`. Any failing check throws and fails the
script (exit ≠0). Last run: **114 passed,0 failed**.

### Coverage

| Area | File | What is asserted |
|---|---|---|
| Vector/quaternion/matrix math | `math/Math3D.kt` | lengths, normalisation, cross/dot, yaw rotations, quaternion composition vs Euler, conjugate round-trip, quat→mat4, mat4 translate/rotate/invert |
| Head fusion | `tracking/HeadFusion.kt` | rotation-vector ingestion, yaw extraction, stationary gyro stability, `recenterYaw`/`recenter` idempotence (regression: recenter must preserve the previous offset), constant-rate prediction ≈ +2.7° at30 ms /90°/s |
| Workspace | `workspace/WorkspaceLayout.kt` | presets, selection, patch, minimize, remove, add-id uniqueness, `WorkspaceLayout` JSON round-trip (name/env/width/source) |
| MiniJson | `workspace/MiniJson.kt` | types, nesting, escapes (`\" \\ \n \t`), unicode + control chars, negative/float/big numbers, malformed input throws |
| Gaze dwell | `input/GazeDwell.kt` | grace-period target acceptance, progress curve, click at dwell time, ring restart, target-switch reset, idle clear, short-dwell preset, manual reset |
| Frame stats | `perf/FrameStats.kt` | fps/avg over a synthetic8.33 ms stream, hitch counting (>33.3 ms), worst-case exposure, reset |
| Video formats | `media/VideoFormats.kt` | `_sbs/_tb/_360/_180` tags, aspect-ratio fallback, stereo360 combo, eye UV crops, spherical flags, describe |
| **ZRLE decoder** | `streaming/vnc/ZRLE.kt` | hand-built spec vectors: raw, solid, packed palette (1-bit MSB-first), plain RLE run, palette RLE run, absolute-offset writes, two-tile chain byte accounting |
| GameStream XML | `streaming/ConnectionManager.kt` | parse happy path, `status_code` attribute **and** element forms, non-200 rejection, junk rejection, host-list JSON round-trip |
| Network diagnostics | `streaming/ConnectionManager.kt` | closed port fails, live loopback `ServerSocket` probe latency, subnet format |

Anything with Android imports (renderer, activities, RfbClient handshake,
MediaPlayer/WebView sessions) **cannot** run on the JRE and is covered by
compile-time checking plus the on-device checklist below.

## Build verification (every phase)

```bash
python3 tools/build_apk.py --skip-sign --no-verify   # compile-only gate
python3 tools/build_apk.py                            # signed + apksigtool
bash tools/run_tests.sh                               # unit gate
```

Manifest sanity: `aapt2 dump badging` / `dump xmltree` on the final APK
(package, sdk versions, activities, debuggable flag only on debug).

## On-device checklist (first run on real hardware)

No device/emulator existed in this build environment — run this list on a
phone before trusting the build:

1. Install release APK, launch: home shows8 nav entries, no crash.
2. Settings → move every slider; values persist across restart.
3. **ENTER VR**: stereo image, lens distortion visible, head tracking
   follows with <100 ms latency, recenter via hold-tap.
4. Gaze at the screen → HUD shows `gaze: …`, dwell fires selection.
5. Virtual Desktop → add second screen → visible in VR, sliders live-update.
6. PC Streaming → Diagnostics against a real VNC server → connect →
   desktop appears on the screen; move mouse on PC → texture updates;
   resize PC desktop → screen reallocates (DesktopSize).
7. GameStream discovery with Sunshine running → host appears with port
   status.
8. Media → pick an MP4 → plays with audio in VR; try `_sbs` and `_360`
   samples.
9. Browser → load a page → send to VR → page renders on the screen and
   scrolls via the phone browser's back/forward.
10. Environments → cycle all five → geometry appears (no black frames).
11. Gamepad: pair BT pad → A/B/START/DPAD behave per README table.
12. Enable pinch tracking → grant camera → ✋ appears in HUD → pinch
    outside the viewer clicks the gazed screen (best-effort; see
    LIMITATIONS).
13. `adb shell dumpsys meminfo com.zakariavr.app` over10 minutes of VR →
    no unbounded growth; background/resume works (textures survive via
    `preserveEGLContextOnPause`).

## Known-untestable-here items

- Gradle/Android Studio sync (no Maven access) — README path B.
- Moonlight transport (not implemented — see STREAMING.md).
- Tight/JPEG VNC servers (not advertised by design; verify server falls
  back to ZRLE/Hextile on your host).
