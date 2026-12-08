#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build no-op "stub" shared libraries so that the pip ``bpy`` wheel can be
imported on a bare Linux box (no X11 / OpenGL / desktop stack installed).

Why is this needed?
-------------------
The ``bpy`` wheel is Blender compiled as a Python module.  Its ``__init__.so``
is linked against libXrender, libXi, libXfixes, libXxf86vm, libxkbcommon,
libSM, libICE, libGL … even when you only want to *render with Cycles on the
CPU*, where none of those are ever called.  On a container without those
libraries the import dies with

    ImportError: libXrender.so.1: cannot open shared object file

so we generate tiny shared objects with the right sonames that export the
missing symbols as no-ops (allocators get real malloc/free so TBB keeps
working).  Cycles never touches the GL/X entry points, so a CPU render is
completely unaffected.

Usage
-----
    python3 tools/blender/bpy_stubs.py --out .stublibs
    LD_LIBRARY_PATH=$PWD/.stublibs python3 tools/blender/minecraft_anim.py ...

(``setup_headless.sh`` does all of this for you.)
"""

import argparse
import glob
import os
import re
import subprocess
import sys

# symbols that must keep real allocator semantics (TBB's malloc proxy)
SPECIAL = {
    "scalable_malloc":
        "void* scalable_malloc(size_t n){ return malloc(n); }",
    "scalable_free":
        "void scalable_free(void *p){ free(p); }",
    "scalable_aligned_malloc":
        "void* scalable_aligned_malloc(size_t n, size_t a){ void *p = NULL;"
        " if (posix_memalign(&p, a ? a : 16, n)) return NULL; return p; }",
    "scalable_aligned_free":
        "void scalable_aligned_free(void *p){ free(p); }",
}

MISSING_SONAMES = [
    "libXrender.so.1", "libXxf86vm.so.1", "libXfixes.so.3", "libXi.so.6",
    "libxkbcommon.so.0", "libSM.so.6", "libICE.so.6", "libGL.so.1",
    "libEGL.so.1", "libGLX.so.0", "libGLdispatch.so.0",
]

SYS_DIRS = ["/usr/lib/x86_64-linux-gnu", "/lib/x86_64-linux-gnu",
            "/usr/lib64", "/usr/lib", "/lib"]


def nm(paths, flag):
    out = set()
    for p in paths:
        try:
            r = subprocess.run(["nm", "-D", flag, "--format=posix", p],
                               capture_output=True, text=True)
        except Exception:
            continue
        for line in r.stdout.splitlines():
            name = line.split()[0] if line.strip() else ""
            if name:
                out.add(re.sub(r"@.*$", "", name))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".stublibs")
    ap.add_argument("--python", default=sys.executable,
                    help="interpreter that has bpy installed")
    a = ap.parse_args()

    mod = subprocess.run([a.python, "-c",
                          "import bpy, os; print(os.path.dirname(bpy.__file__))"],
                         capture_output=True, text=True)
    if mod.returncode:
        sys.exit("cannot import bpy with %s:\n%s" % (a.python, mod.stderr))
    bpy_dir = mod.stdout.strip().splitlines()[-1]

    bpy_libs = sorted(glob.glob(os.path.join(bpy_dir, "lib", "*.so"))) + \
        [os.path.join(bpy_dir, "__init__.so")]

    undef = nm(bpy_libs, "--undefined-only")
    defined_bpy = nm(bpy_libs, "--defined-only")

    sys_libs = []
    for d in SYS_DIRS:
        sys_libs += glob.glob(os.path.join(d, "*.so*"))
    provided = nm(sorted(set(sys_libs)), "--defined-only")
    provided |= nm([sys.executable], "--defined-only")

    # C++ (mangled) symbols come from plugins that are dlopen()ed at runtime
    # (OpenImageDenoise …) — never stub those, the real library provides them.
    need = sorted(s for s in (undef - defined_bpy - provided)
                  if not s.startswith("_Z") and not s.startswith("_ITM")
                  and s != "__gmon_start__")

    print("stubbing %d symbols into %s" % (len(need), a.out))
    os.makedirs(a.out, exist_ok=True)
    src = os.path.join(a.out, "stub.c")
    with open(src, "w") as f:
        f.write("#include <stdlib.h>\n")
        for s in need:
            f.write(SPECIAL.get(s, "long %s(void){ return 0; }" % s) + "\n")

    so = os.path.join(a.out, "stub.so")
    subprocess.check_call(["gcc", "-shared", "-fPIC", "-O1", "-o", so, src])
    for name in MISSING_SONAMES:
        dst = os.path.join(a.out, name)
        if not os.path.exists(dst):
            subprocess.check_call(["cp", so, dst])

    print("done — use:  LD_LIBRARY_PATH=$PWD/%s python3 …" % a.out)


if __name__ == "__main__":
    main()
