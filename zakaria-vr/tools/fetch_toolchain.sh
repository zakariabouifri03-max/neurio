#!/usr/bin/env bash
# Fetch the offline build toolchain for ZAKARIA VR.
#
# This sandbox can only reach github.com / codeload.github.com / api.github.com /
# registry.npmjs.org / pypi.org / files.pythonhosted.org, so every tool below is
# obtained from one of those hosts. On a normal machine you can simply open the
# project in Android Studio instead — this script exists so the APK can also be
# reproduced here, fully offline from Google's servers.
set -euo pipefail

T="${ZV_TOOLCHAIN:-$HOME/.toolchain}"
mkdir -p "$T"

gh_raw() { # gh_raw <owner/repo> <path> <dest>
  local repo="$1" path="$2" dest="$3" sha
  sha=$(curl -s "https://api.github.com/repos/$repo/contents/$path" \
        | python3 -c "import json,sys; print(json.load(sys.stdin).get('sha',''))")
  [ -n "$sha" ] || { echo "!! $repo/$path not found"; return 1; }
  curl -s -L -H "Accept: application/vnd.github.raw" \
       "https://api.github.com/repos/$repo/git/blobs/$sha" -o "$dest"
  echo "ok  $dest"
}

echo "== 1/5 Kotlin compiler (npm,1.9.25) + indy-free stdlib (1.6.21) =="
if [ ! -f "$T/kotlinc/package/lib/kotlin-compiler.jar" ]; then
  curl -sL "https://registry.npmjs.org/kotlin-compiler/-/kotlin-compiler-1.9.25.tgz" -o /tmp/kc.tgz
  mkdir -p "$T/kotlinc"
  tar xzf /tmp/kc.tgz -C "$T/kotlinc"
fi

# kotlin-stdlib1.6.21 ships ZERO invokedynamic (dx turns indy into dex
# invoke-custom which can VerifyError on some devices → instant crash).
curl -sL "https://registry.npmjs.org/kotlin-compiler/-/kotlin-compiler-1.6.21.tgz" -o /tmp/kc16.tgz
tar xzf /tmp/kc16.tgz -C /tmp package/lib/kotlin-stdlib.jar 2>/dev/null || \
  (mkdir -p /tmp/kc16x && tar xzf /tmp/kc16.tgz -C /tmp/kc16x)
if [ -f /tmp/package/lib/kotlin-stdlib.jar ]; then
  cp /tmp/package/lib/kotlin-stdlib.jar "$T/kotlinc/package/lib/kotlin-stdlib.jar"
elif [ -f /tmp/kc16x/package/lib/kotlin-stdlib.jar ]; then
  cp /tmp/kc16x/package/lib/kotlin-stdlib.jar "$T/kotlinc/package/lib/kotlin-stdlib.jar"
fi

echo "== 2/5 JDK runtime (PyPI jdk4py17 — Temurin image) =="
if [ ! -d /tmp/jdkx/jdk4py/java-runtime ]; then
  pip install --user --break-system-packages jdk4py==17.0.9.2 >/dev/null
  python3 - <<'EOF'
import glob, zipfile, os
w = sorted(glob.glob(os.path.expanduser('~/.local/lib/python*/site-packages/jdk4py/*.whl'))) or \
    sorted(glob.glob('/tmp/*.whl'))
EOF
  # wheel is cached by pip; easiest: extract from the installed package data
  python3 -c "
import jdk4py, zipfile, os, shutil
whl = os.path.join(os.path.dirname(jdk4py.__file__), '*.whl')
import glob
w = glob.glob(whl)
if w:
    zipfile.ZipFile(w[0]).extractall('/tmp/jdkx')
else:
    # package ships the runtime directly
    src = os.path.dirname(jdk4py.__file__)
    os.makedirs('/tmp/jdkx/jdk4py', exist_ok=True)
    for item in os.listdir(src):
        s = os.path.join(src, item); d = os.path.join('/tmp/jdkx/jdk4py', item)
        if not os.path.exists(d): shutil.copytree(s, d, symlinks=True)
" 2>/dev/null || python3 -c "
import jdk4py, os, shutil
src = os.path.dirname(jdk4py.__file__)
os.makedirs('/tmp/jdkx/jdk4py', exist_ok=True)
for item in os.listdir(src):
    s = os.path.join(src, item); d = os.path.join('/tmp/jdkx/jdk4py', item)
    if not os.path.exists(d): shutil.copytree(s, d, symlinks=True)
"
  chmod -R u+rwX,go+rX /tmp/jdkx 2>/dev/null || true
fi

echo "== 3/5 android.jar (Sable/android-platforms, sparse clone) =="
if [ ! -f "$HOME/android-platforms/android-34/android.jar" ]; then
  ( cd "$HOME" && rm -rf android-platforms &&
    git clone --filter=blob:none --sparse --depth 1 \
      https://github.com/Sable/android-platforms.git &&
    cd android-platforms && git sparse-checkout set android-34 )
fi

echo "== 4/5 aapt2 + zipalign + dx (AOSP prebuilts on GitHub) =="
mkdir -p "$T/aapt2/x" "$T/dx" "$T/zipalign"
gh_raw VindroidH/prebuilt-binaries-aapt-aapt_64-aapt2-aapt2_64-windows-linux-macosx \
       linux/aapt2_64.zip "$T/aapt2/aapt2_64.zip" >/dev/null || true
[ -f "$T/aapt2/aapt2_64.zip" ] && python3 -c "
import zipfile,os
z=zipfile.ZipFile('$T/aapt2/aapt2_64.zip'); z.extractall('$T/aapt2/x')
os.chmod('$T/aapt2/x/aapt2_64', 0o755)"
gh_raw LineageOS/android_prebuilts_build-tools common/bin/dx "$T/dx/dx" >/dev/null || true
gh_raw LineageOS/android_prebuilts_build-tools common/framework/dx.jar "$T/dx/dx.jar" >/dev/null || true
gh_raw LineageOS/android_prebuilts_build-tools linux-x86/bin/zipalign "$T/zipalign/zipalign" >/dev/null || true
chmod +x "$T/dx/dx" "$T/zipalign/zipalign" 2>/dev/null || true

echo "== 5/5 signature verification (PyPI) + gradle wrapper jar =="
pip install --user --break-system-packages apksigtool >/dev/null || true
mkdir -p "$T/gradle-wrapper"
gh_raw android/architecture-samples gradle/wrapper/gradle-wrapper.jar \
       "$T/gradle-wrapper/gradle-wrapper.jar" >/dev/null || true

echo "toolchain ready in $T"
