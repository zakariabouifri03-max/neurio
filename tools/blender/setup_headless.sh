#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# BLOCK WORLD — one-shot headless setup:  bpy (Blender as a Python module)
# + the no-op X11/GL stubs it needs on a bare Linux container.
#
#   ./tools/blender/setup_headless.sh                     # install into ./.venv
#   LD_LIBRARY_PATH=$PWD/.stublibs .venv/bin/python \
#       tools/blender/minecraft_anim.py --mp4 out.mp4 --res 432x768 --samples 10
#
# Needs: python3 + venv, gcc, nm (binutils).  ~350 MB of downloads.
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")/../.."

PY=${PYTHON:-python3}
VENV=${VENV:-.venv}

echo "▸ virtualenv $VENV"
[ -d "$VENV" ] || "$PY" -m venv "$VENV" --system-site-packages
"$VENV/bin/python" -m pip install -q --upgrade pip

echo "▸ bpy 4.2 (Blender as a module) + imageio-ffmpeg"
"$VENV/bin/pip" install -q "bpy==4.2.0" numpy pillow imageio-ffmpeg

echo "▸ stub X11/GL libs (Cycles on the CPU never calls them)"
"$VENV/bin/python" tools/blender/bpy_stubs.py --out .stublibs --python "$VENV/bin/python"

echo "▸ smoke test"
LD_LIBRARY_PATH="$PWD/.stublibs" "$VENV/bin/python" - <<'PY'
import bpy
print("   bpy", bpy.app.version_string, "ready")
PY

cat <<'EOS'

Done.  Render the 24 s short:

    LD_LIBRARY_PATH=$PWD/.stublibs .venv/bin/python tools/blender/minecraft_anim.py \
        --blend video/blockworld.blend --mp4 video/blockworld-24s.mp4 \
        --res 432x768 --samples 10

    # music (numpy only) and muxing is handled by --audio:
    .venv/bin/python tools/blender/blockworld_audio.py --out /tmp/bw.wav
    LD_LIBRARY_PATH=$PWD/.stublibs .venv/bin/python tools/blender/minecraft_anim.py \
        --mp4 video/blockworld-24s.mp4 --res 432x768 --samples 10 --audio /tmp/bw.wav

(On a machine with a real Blender install you do not need any of this — just
open tools/blender/minecraft_anim.py in Blender's Scripting tab and press Run.)
EOS
