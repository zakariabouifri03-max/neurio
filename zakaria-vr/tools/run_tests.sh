#!/usr/bin/env bash
# Compiles and runs the ZAKARIA VR pure-Kotlin unit tests with the offline
# toolchain (no Gradle/JUnit — see docs/TESTING.md).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLCHAIN="$HOME/.toolchain"
JAVA_HOME="${JAVA_HOME:-/tmp/jdkx/jdk4py/java-runtime}"
JAVA="$JAVA_HOME/bin/java"
KOTLINC_HOME="$TOOLCHAIN/kotlinc/package"
STDLIB="$KOTLINC_HOME/lib/kotlin-stdlib.jar"

OUT="$ROOT/build/tests-classes"
rm -rf "$OUT"
mkdir -p "$OUT"

# Pure sources only (no Android dependencies).
SOURCES=(
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/math/Math3D.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/workspace/MiniJson.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/workspace/WorkspaceLayout.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/tracking/HeadFusion.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/perf/FrameStats.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/input/GazeDwell.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/media/VideoFormats.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/streaming/vnc/ZRLE.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/streaming/ConnectionManager.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/render/EnvironmentGeometry.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/render/ScreenGeometry.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/render/DistortionMesh.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/render/GlToolkit.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/render/ScreenTexture.kt"
  "$ROOT/vrcore/src/main/java/com/zakariavr/vrcore/render/StereoRenderer.kt"
  "$ROOT/tests/stubs/AndroidGl.kt"
  "$ROOT/tests/stubs/AndroidUtil.kt"
  "$ROOT/tests/stubs/AndroidGraphics.kt"
  "$ROOT/tests/stubs/AndroidView.kt"
  "$ROOT/tests/stubs/KhronosGl.kt"
  "$ROOT/tests/stubs/KhronosEgl.kt"
  "$ROOT/tests/src/FakeGl.kt"
  "$ROOT/tests/src/RendererTest.kt"
  "$ROOT/tests/src/Tests.kt"
)

echo "[zv-test] compiling ${#SOURCES[@]} sources…"
"$JAVA" -cp "$KOTLINC_HOME/lib/kotlin-compiler.jar:$KOTLINC_HOME/lib/kotlin-stdlib-1.9.25.jar" \
  org.jetbrains.kotlin.cli.jvm.K2JVMCompiler \
  -jvm-target 1.8 -no-stdlib -no-reflect \
  -classpath "$STDLIB" \
  -d "$OUT" \
  "${SOURCES[@]}"

echo "[zv-test] running…"
"$JAVA" -cp "$OUT:$STDLIB" zvakaria.tests.TestsKt
