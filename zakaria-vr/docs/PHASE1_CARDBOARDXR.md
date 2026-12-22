# Phase 1 — CardboardXR repository inspection

Repository inspected: [github.com/brenpoly/CardboardXR](https://github.com/brenpoly/CardboardXR)
(date of inspection: 2026-12-21, default branch `main`).

## What the repository is

CardboardXR is a **Unity 6000.6.8f1** application (not a native Android/Kotlin project) for
Google-Cardboard-style viewers. It provides:

- Split-screen stereo rendering with lens distortion (ported from the Google Cardboard SDK —
  the project deliberately does **not** use Google's Cardboard plugin, because only one XR
  loader can run at a time and AR Foundation's is the one providing 6DoF).
- 3DoF/6DoF head tracking: gyroscope fusion corrected by ARCore/ARKit poses; camera passthrough.
- Hand tracking from the phone's **rear camera** using MediaPipe BlazeHand models on Unity
  Inference Engine — pinch, grab and a pointing ray. Tested with the phone in a viewer where
  the rear camera faces outward and can see the user's hands.
- A demo lobby, 360/VR180 video playback (2D/3D/SBS), air-painting, a physics sandbox, a
  portal demo, gaze+pinch interaction everywhere, session logging, and EditMode tests.

## Layout

| Area | Location | Notes |
|---|---|---|
| Stereo + tracking + distortion | `Assets/_Project/Scripts` (Stereo assembly) | rig, sensor fusion, passthrough, anchors, frame timing |
| Hand tracking | `Hands` assembly | BlazeHand models, pinch detection, hand placement in 3D |
| Interaction | gaze pointing / highlighting | shared reticle & dwell logic |
| UI | Material Design for XR kit | Material 3 dark scheme, sized in Android XR dp |
| Tracking-only code | `Tracking` assembly | sensor fusion/filters with **no Unity dependencies** |
| Tests | per-area `Tests/` folders | lens math, sensor fusion, hand geometry, pinch, gaze |

One `Core` scene holds the rig, head tracking, AR, hands, gaze and the settings panel; demos load
additively on top and reach Core through `CoreServices`.

## License and dependencies

- **License:** Apache License 2.0 (`LICENSE`), with bundled third-party code/models/fonts listed
  in `THIRD_PARTY_NOTICES.md` (MediaPipe models, fonts, ported Cardboard lens code).
- **Engine:** Unity 6000.6.8f1 with Android/iOS modules (proprietary build dependency).
- **XR:** AR Foundation (ARCore/ARKit) — provides 6DoF, camera and surfaces.
- **Hands:** MediaPipe BlazeHand via Unity Inference Engine; XR Hands + XR Interaction Toolkit.
- **No** Google Cardboard plugin, no external streaming code.

## Implications for ZAKARIA VR

1. CardboardXR is Unity-based; its C# sources cannot be linked into a native Kotlin/OpenGL ES
   application. We therefore **study** it (architecture, lens math, interaction model, the
   honest handling of rear-camera hand tracking) and reimplement the needed pieces natively,
   under the same Apache-2.0 terms for anything that is a direct port. The lens-distortion
   polynomial approach itself derives from Google's Cardboard SDK (Apache-2.0).
2. Key take-aways we adopt:
   - Own stereo renderer with per-eye FBO + distortion pass instead of a platform XR plugin.
   - Sensor-fusion head tracking (rotation vector + gyro dead-reckoning with prediction).
   - Gaze + dwell as the primary input; pinch from the **outward-facing rear camera** as an
     optional enhancement, with the camera-obstruction reality stated honestly.
   - A single persistent "core" (head tracking, input, settings) that all modes share.
3. What CardboardXR does **not** provide and we must build ourselves: floating virtual
   workstation screens, remote PC desktop streaming, gaming mode, virtual environments,
   browser/media panels, connection management.
4. Streaming protocol research (separate from CardboardXR): Moonlight/Sunshine (open-source
   GameStream-compatible stack) and the RFB/VNC protocol — see `docs/STREAMING.md`.

## Toolchain note (this build environment)

Google's and the Maven repositories are not reachable from the build sandbox, so the project is
built with an offline pipeline (`tools/build_apk.py`) assembled from openly licensed pieces:
Kotlin CLI compiler (Apache-2.0, npm `kotlin-compiler`), `aapt2`/`zipalign`/`dx` prebuilts
(AOSP, Apache-2.0), `android.jar` (Sable/android-platforms), Temurin JRE (jdk4py), plus our own
APK v2 signer verified against `apksigtool`. The Gradle project files are included for normal
Android Studio builds on a normal network. See `tools/fetch_toolchain.sh`.
