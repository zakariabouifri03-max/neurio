#!/usr/bin/env python3
"""
ZAKARIA VR — offline APK build pipeline.

Builds the complete Android application without Gradle/Maven, using only:
  * a JDK/JRE (java, keytool)          — e.g. jdk4py wheel (Temurin runtime)
  * kotlinc                            — Kotlin CLI compiler (npm 'kotlin-compiler')
  * android.jar                        — Android platform (Sable/android-platforms)
  * aapt2 + zipalign                   — Android build-tools prebuilts
  * dx                                 — AOSP dexer (LineageOS android_prebuilts_build-tools)
  * sign_apk.py                        — APK Signature Scheme v2 signer (pure python)
  * apksigtool (pip)                   — independent signature verification

Usage:
  python3 tools/build_apk.py [--debug|--release] [--skip-sign] [--no-verify]

Environment overrides:
  ZV_TOOLCHAIN   toolchain root        (default ~/.toolchain)
  ZV_ANDROID_JAR android.jar path      (default ~/android-platforms/android-34/android.jar)
  JAVA_HOME      JDK/JRE home          (default ~/.toolchain/jdk or /tmp/jdkx/jdk4py/java-runtime)
  ZV_KOTLINC     kotlinc home          (default $ZV_TOOLCHAIN/kotlinc/package)
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)                     # zakaria-vr/
REPO = os.path.dirname(PROJECT)                     # repo root
BUILD = os.path.join(PROJECT, "build", "offline")

TOOLCHAIN = os.environ.get("ZV_TOOLCHAIN", os.path.expanduser("~/.toolchain"))
ANDROID_JAR = os.environ.get(
    "ZV_ANDROID_JAR",
    os.path.expanduser("~/android-platforms/android-34/android.jar"),
)
JAVA_HOME = os.environ.get(
    "JAVA_HOME",
    os.environ.get("ZV_JAVA_HOME", "/tmp/jdkx/jdk4py/java-runtime"),
)
KOTLINC_HOME = os.environ.get("ZV_KOTLINC", os.path.join(TOOLCHAIN, "kotlinc", "package"))
DX_JAR = os.path.join(TOOLCHAIN, "dx", "dx.jar")
AAPT2 = os.path.join(TOOLCHAIN, "aapt2", "x", "aapt2_64")
ZIPALIGN = os.path.join(TOOLCHAIN, "zipalign", "zipalign")
STDLIB_JAR = os.path.join(KOTLINC_HOME, "lib", "kotlin-stdlib.jar")
KOTLIN_COMPILER_JAR = os.path.join(KOTLINC_HOME, "lib", "kotlin-compiler.jar")
KOTLINC_RUNTIME_STDLIB = os.path.join(os.path.dirname(KOTLIN_COMPILER_JAR), "kotlin-stdlib-1.9.25.jar")

APP_ID = "com.zakariavr.app"
VERSION_CODE = "3"
VERSION_NAME = "1.0.2"
MIN_SDK = "26"
TARGET_SDK = "34"


def log(msg):
    print(f"\033[1;36m[zv]\033[0m {msg}", flush=True)


def die(msg, code=1):
    print(f"\033[1;31m[zv-error]\033[0m {msg}", file=sys.stderr, flush=True)
    sys.exit(code)


def run(cmd, **kw):
    kw.setdefault("stdout", subprocess.PIPE)
    kw.setdefault("stderr", subprocess.STDOUT)
    kw.setdefault("text", True)
    r = subprocess.run(cmd, **kw)
    if r.returncode != 0:
        out = r.stdout or ""
        die(f"command failed ({r.returncode}): {' '.join(map(str, cmd))}\n{out[-6000:]}")
    return r.stdout


def check_toolchain():
    java = os.path.join(JAVA_HOME, "bin", "java")
    keytool = os.path.join(JAVA_HOME, "bin", "keytool")
    for p, what in [
        (java, "java"),
        (keytool, "keytool"),
        (ANDROID_JAR, "android.jar"),
        (STDLIB_JAR, "kotlin-stdlib.jar"),
        (KOTLIN_COMPILER_JAR, "kotlin-compiler.jar"),
        (DX_JAR, "dx.jar"),
        (AAPT2, "aapt2"),
    ]:
        if not os.path.exists(p):
            die(f"missing {what}: {p}\nSee tools/fetch_toolchain.sh for how to obtain it.")
    return java, keytool


def step_clean():
    log("clean build dir")
    if os.path.isdir(BUILD):
        shutil.rmtree(BUILD)
    for d in ("gen", "flat", "classes", "out"):
        os.makedirs(os.path.join(BUILD, d), exist_ok=True)


def step_resources(debug, java):
    """aapt2 compile + link -> base.apk (manifest + resources) and R.java."""
    flat = os.path.join(BUILD, "flat.zip")
    res_dir = os.path.join(PROJECT, "app", "src", "main", "res")
    src_manifest = os.path.join(PROJECT, "app", "src", "main", "AndroidManifest.xml")
    # AGP 8 requires the package attribute to live in build.gradle.kts (namespace),
    # but aapt2 requires it in the manifest — inject it into a temp copy here.
    manifest = os.path.join(BUILD, "AndroidManifest.xml")
    m = open(src_manifest).read()
    if "package=" not in m.split(">", 1)[0]:
        m = m.replace("<manifest ", f'<manifest package="{APP_ID}" ', 1)
    open(manifest, "w").write(m)
    log("aapt2 compile res/")
    run([AAPT2, "compile", "--dir", res_dir, "-o", flat])
    base = os.path.join(BUILD, "base.apk")
    gen = os.path.join(BUILD, "gen")
    log("aapt2 link base.apk")
    cmd = [
        AAPT2, "link",
        "-o", base,
        "-I", ANDROID_JAR,
        "--manifest", manifest,
        "--java", gen,
        "--min-sdk-version", MIN_SDK,
        "--target-sdk-version", TARGET_SDK,
        "--version-code", VERSION_CODE,
        "--version-name", VERSION_NAME,
        "--auto-add-overlay",
        flat,
    ]
    if debug:
        cmd.append("--debug-mode")
    run(cmd)
    return base


def step_r_kotlin():
    """Convert aapt2-generated R.java into R.kt so kotlinc can compile it."""
    java_files = []
    for root, _, files in os.walk(os.path.join(BUILD, "gen")):
        for f in files:
            if f == "R.java":
                java_files.append(os.path.join(root, f))
    if not java_files:
        die("R.java not generated by aapt2")
    src = open(java_files[0]).read()
    pkg = re.search(r"package\s+([\w.]+);", src).group(1)
    out_dir = os.path.join(BUILD, "gen-kt", pkg.replace(".", "/"))
    os.makedirs(out_dir, exist_ok=True)
    body = []
    # public static final class name { public static final int id = 0x...; ... }
    for m in re.finditer(
        r"public static final class (\w+) \{(.*?)\}", src, re.S
    ):
        cls, inner = m.group(1), m.group(2)
        body.append(f"  object {cls} {{")
        for im in re.finditer(
            r"public static final int (\w+)=(0x[0-9a-fA-F]+|\d+);", inner
        ):
            body.append(f"    const val {im.group(1)} = {im.group(2)}")
        body.append("  }")
    kt = f"package {pkg}\n\n@Suppress(\"unused\")\nobject R {{\n" + "\n".join(body) + "\n}\n"
    out = os.path.join(out_dir, "R.kt")
    open(out, "w").write(kt)
    log(f"R.kt generated ({len(body)} entries) -> {os.path.relpath(out, PROJECT)}")
    return out


def collect_kotlin_sources(r_kt):
    sources = []
    for module in ("vrcore", "app"):
        root = os.path.join(PROJECT, module, "src", "main", "java")
        if not os.path.isdir(root):
            continue
        for dirpath, _, files in os.walk(root):
            for f in files:
                if f.endswith(".kt"):
                    sources.append(os.path.join(dirpath, f))
    sources.append(r_kt)
    if len(sources) < 3:
        die(f"too few Kotlin sources found ({len(sources)}) — wrong project layout?")
    return sources


def step_kotlinc(sources, java):
    log(f"kotlinc {len(sources)} files")
    classes = os.path.join(BUILD, "classes")
    cp = os.pathsep.join([ANDROID_JAR, STDLIB_JAR])
    cmd = [
        java, "-Xmx1500m", "-cp", KOTLIN_COMPILER_JAR + os.pathsep + KOTLINC_RUNTIME_STDLIB,
        "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler",
        "-jvm-target", "1.8",
        # class-based lambdas: dx turns Kotlin's default invokedynamic lambdas
        # into dex invoke-custom, which some devices fail to verify at class
        # load (instant crash on open). Class lambdas work everywhere.
        "-Xlambdas=class",
        "-Xsam-conversions=class",
        "-no-stdlib",
        "-no-reflect",
        "-classpath", cp,
        "-d", classes,
    ] + sources
    run(cmd)
    n = sum(len(f) for _, _, f in os.walk(classes))
    if n == 0:
        die("kotlinc produced no class files")
    log(f"compiled {n} class files")


def prepare_stdlib_for_dx():
    """dx cannot digest multi-release/module-info entries inside kotlin-stdlib.jar."""
    out = os.path.join(BUILD, "stdlib-classes")
    if os.path.isdir(out):
        return out
    os.makedirs(out, exist_ok=True)
    import zipfile as _zf
    with _zf.ZipFile(STDLIB_JAR) as z:
        for name in z.namelist():
            if name.endswith("/"):
                continue
            if name.endswith("module-info.class") or name.startswith("META-INF/versions/"):
                continue
            if not name.endswith(".class"):
                continue
            target = os.path.join(out, name)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(z.read(name))
    return out


def step_dx(java):
    log("dx -> classes.dex")
    classes = os.path.join(BUILD, "classes")
    stdlib = prepare_stdlib_for_dx()
    dex = os.path.join(BUILD, "classes.dex")
    cmd = [
        java, "-Xmx1024m", "-cp", DX_JAR,
        "com.android.dx.command.dexer.Main",
        "--output=" + dex,
        "--min-sdk-version=" + MIN_SDK,
        classes, stdlib,
    ]
    out = run(cmd)
    if not os.path.exists(dex):
        die("dx did not produce classes.dex\n" + out[-4000:])
    return dex


def step_package(base, dex):
    log("package classes.dex into apk")
    out = os.path.join(BUILD, "unsigned.apk")
    with zipfile.ZipFile(base) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "classes.dex":
                continue
            zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
            zi.external_attr = item.external_attr
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, data)
        zout.writestr("classes.dex", open(dex, "rb").read(), zipfile.ZIP_DEFLATED)
    return out


def step_zipalign(apk):
    """zipalign if the prebuilt runs on this host; otherwise return input unchanged."""
    try:
        r = subprocess.run([ZIPALIGN, "-c", "-v", "4", apk],
                           capture_output=True, text=True, timeout=20)
        if r.returncode == 0:
            log("zipalign already satisfied")
            return apk
    except (OSError, subprocess.TimeoutExpired):
        pass
    out = apk.replace(".apk", "-aligned.apk")
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = os.pathsep.join([
        os.path.join(TOOLCHAIN, "lib"), env.get("LD_LIBRARY_PATH", "")
    ])
    try:
        r = subprocess.run([ZIPALIGN, "-f", "4", apk, out],
                           capture_output=True, text=True, timeout=60, env=env)
        if r.returncode == 0 and os.path.exists(out):
            log("zipalign ok")
            return out
        log("zipalign unavailable on this host (skipped — APK installs without it)")
    except (OSError, subprocess.TimeoutExpired):
        log("zipalign unavailable on this host (skipped — APK installs without it)")
    return apk


def step_sign(apk, release):
    out = apk.replace(".apk", "-signed.apk")
    signer = os.path.join(HERE, "sign_apk.py")
    keystore = os.path.join(HERE, "release.keystore")
    if release:
        if not os.path.exists(keystore):
            die(f"release keystore missing: {keystore}\n"
                f"Generate one:\n"
                f"  keytool -genkeypair -keystore {keystore} -alias zakaria-vr "
                f"-keyalg RSA -keysize 2048 -validity 10000 "
                f"-storepass zakaria -keypass zakaria "
                f"-dname 'CN=ZAKARIA VR, O=ZAKARIA VR, C=MA'")
        cmd = [sys.executable, signer, apk, out, "--keystore", keystore,
               "--alias", "zakaria-vr", "--storepass", "zakaria"]
    else:
        cmd = [sys.executable, signer, apk, out, "--debug"]
    run(cmd)
    return out


def step_verify(apk):
    log("verify signature (apksigtool)")
    try:
        out = run([sys.executable, "-m", "apksigtool", "verify", apk])
        log("signature verify: OK\n" + "\n".join("    " + l for l in out.strip().splitlines()[:8]))
    except SystemExit:
        die("signature verification failed")
    except Exception as e:  # apksigtool not installed
        log(f"apksigtool not available, skipping verify ({e})")


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--debug", action="store_true", default=True)
    g.add_argument("--release", action="store_true")
    ap.add_argument("--skip-sign", action="store_true")
    ap.add_argument("--no-verify", action="store_true")
    args = ap.parse_args()
    release = args.release

    java, _ = check_toolchain()
    step_clean()
    base = step_resources(debug=not release, java=java)
    r_kt = step_r_kotlin()
    sources = collect_kotlin_sources(r_kt)
    step_kotlinc(sources, java)
    dex = step_dx(java)
    apk = step_package(base, dex)
    apk = step_zipalign(apk)
    if not args.skip_sign:
        apk = step_sign(apk, release)
        if not args.no_verify:
            step_verify(apk)
    final = os.path.join(PROJECT, "build",
                         f"zakaria-vr-{'release' if release else 'debug'}-{VERSION_NAME}.apk")
    os.makedirs(os.path.dirname(final), exist_ok=True)
    shutil.copy(apk, final)
    size = os.path.getsize(final) / (1024 * 1024)
    log(f"DONE: {final} ({size:.1f} MB)")


if __name__ == "__main__":
    main()
