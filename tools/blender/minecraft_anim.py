#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BLOCK WORLD — a 24 s Minecraft-style voxel animation, built 100 % from Python.

No external assets: every block, tree, character, cloud and torch is generated
by this file, materials are procedural node colours, the "camera" is a plain
Blender camera with baked keyframes.

--------------------------------------------------------------------------
1) Inside Blender (recommended, full quality on a real PC)
--------------------------------------------------------------------------
   Blender 4.x  ->  Scripting workspace  ->  Open  ->  minecraft_anim.py
                ->  ▶ Run Script
   The scene is rebuilt from scratch. Then  Render ▸ Render Animation
   (already set to 1080×1920, 12 fps, Cycles 48 spp + denoise).

   Fast preview in the viewport while animating: switch the render engine to
   EEVEE (Render ▸ Render Engine ▸ EEVEE Next) — same scene, same keyframes.

--------------------------------------------------------------------------
2) Headless (this is how video/blockworld-24s.mp4 was produced)
--------------------------------------------------------------------------
   # a) with a real Blender binary
   blender -b -P minecraft_anim.py -- --blend /tmp/blockworld.blend \
           --mp4 out.mp4 --res 432x768 --samples 24

   # b) with the pip "bpy" module (no Blender install needed)
   python minecraft_anim.py --blend blockworld.blend --mp4 out.mp4 \
          --res 432x768 --samples 24

   Other useful flags
     --stills 1.5,5,11,17,22       render single frames at those times (s)
     --frames DIR                  dump PNG frames instead of an mp4
     --start 0 --end 96            render only a slice (in frames)
     --fps 12                      frame rate of the render
     --blend-only                  just write the .blend and exit

--------------------------------------------------------------------------
The short, shot by shot
--------------------------------------------------------------------------
  0.0 – 3.2   sunrise over the block hills, 3D title "BLOCK WORLD"
  3.2 – 9.6   the miner walks across the meadow (trees, clouds, sheep)
  9.6 – 14.0  he climbs the stone staircase and grabs a spinning diamond
 14.0 – 19.2  night, torches, a creeper walks in … BOOM
 19.2 – 24.0  dawn, the house is still standing, logo card, fade to black
"""

import argparse
import math
import os
import random
import subprocess
import sys
import tempfile
import time

import bpy
from mathutils import Vector

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------
DURATION = 24.0          # seconds
FPS = 12
RES = (1080, 1920)       # vertical 9:16
SAMPLES = 48

TAU = math.pi * 2.0


# --------------------------------------------------------------------------
# tiny maths helpers
# --------------------------------------------------------------------------
def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def smoothstep(u):
    u = clamp(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def ease_out(u, p=3.0):
    u = clamp(u, 0.0, 1.0)
    return 1.0 - (1.0 - u) ** p


def ease_in(u, p=3.0):
    u = clamp(u, 0.0, 1.0)
    return u ** p


def lerpc(c0, c1, u):
    return tuple(lerp(a, b, u) for a, b in zip(c0, c1))


def curve(t, pts, ease=False):
    """Piece-wise interpolation through (time, value) points.

    value is a float or a tuple of floats (colours).
    """
    if t <= pts[0][0]:
        return pts[0][1]
    if t >= pts[-1][0]:
        return pts[-1][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
            if ease:
                u = smoothstep(u)
            if isinstance(v0, (tuple, list)):
                return lerpc(v0, v1, u)
            return lerp(v0, v1, u)
    return pts[-1][1]                                        # pragma: no cover


def pulse(t, t0, t1):
    """0 → 1 → 0 bell between t0 and t1."""
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / (t1 - t0)
    return math.sin(math.pi * u)


# --------------------------------------------------------------------------
# scene / render settings
# --------------------------------------------------------------------------
def reset_scene(fps=FPS, res=RES, samples=SAMPLES):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 3
    sc.cycles.transparent_max_bounces = 2
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    sc.render.filter_size = 1.2
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = 0.0
    sc.frame_start = 1
    sc.frame_end = int(round(DURATION * fps))
    sc.render.film_transparent = False
    return sc


# --------------------------------------------------------------------------
# compositor — a touch of bloom on the torches/diamond + a soft vignette
# --------------------------------------------------------------------------
def setup_compositor(sc):
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = 'FOG_GLOW'
    glare.quality = 'MEDIUM'
    glare.threshold = 3.2
    glare.size = 6
    glare.mix = -0.55                       # gentle: mostly the original image
    mask = nt.nodes.new("CompositorNodeEllipseMask")
    mask.x = -0.75
    mask.y = 0.35
    mask.width = 1.15
    mask.height = 1.15
    blur = nt.nodes.new("CompositorNodeBlur")
    blur.filter_type = 'GAUSS'
    blur.size_x = blur.size_y = 220
    vig = nt.nodes.new("CompositorNodeMixRGB")
    vig.blend_type = 'MULTIPLY'
    vig.inputs[0].default_value = 0.85
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(mask.outputs["Mask"], blur.inputs["Image"])
    # the mask is white inside → invert it so the corners go dark
    inv = nt.nodes.new("CompositorNodeInvert")
    nt.links.new(blur.outputs["Image"], inv.inputs["Color"])
    nt.links.new(glare.outputs["Image"], vig.inputs[1])
    nt.links.new(inv.outputs["Color"], vig.inputs[2])
    nt.links.new(vig.outputs["Image"], comp.inputs["Image"])
    return nt


# --------------------------------------------------------------------------
# materials (procedural, flat, "Minecraft" look)
# --------------------------------------------------------------------------
MATS = {}


def _bsdf(mat_name):
    nt = bpy.data.materials[mat_name].node_tree
    return nt, nt.nodes["Principled BSDF"]


def _set(node, names, value):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return True
    return False


def make_mat(name, color, rough=0.95, metal=0.0, emission=0.0,
             emit_color=None, variation=0.10, two_tone=None):
    """Flat diffuse material.

    variation   : per-object random darkening (0 = none)
    two_tone    : (top_color, side_color) — mixes by the face normal's Z,
                  which gives the classic grass-block / log look with one
                  material and one shared cube mesh.
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    _set(bsdf, ["Roughness"], rough)
    _set(bsdf, ["Metallic"], metal)
    _set(bsdf, ["Specular IOR Level", "Specular"], 0.15)
    if emission:
        _set(bsdf, ["Emission Color", "Emission"], (*(emit_color or color), 1.0))
        _set(bsdf, ["Emission Strength"], emission)

    base = (*(color if len(color) == 3 else color[:3]), 1.0)

    if two_tone:
        top, side = two_tone
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = 'GREATER_THAN'
        gt.inputs[1].default_value = 0.55
        mix = nt.nodes.new("ShaderNodeMixRGB")
        mix.inputs[1].default_value = (*side, 1.0)
        mix.inputs[2].default_value = (*top, 1.0)
        nt.links.new(geo.outputs["Normal"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], gt.inputs[0])
        nt.links.new(gt.outputs[0], mix.inputs["Fac"])
        out = mix.outputs[0]
    else:
        out = None

    if variation:
        info = nt.nodes.new("ShaderNodeObjectInfo")
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = variation
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = 'SUBTRACT'
        inv.inputs[0].default_value = 1.0
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = 'SUBTRACT'
        sub.inputs[0].default_value = 1.0
        vmix = nt.nodes.new("ShaderNodeMixRGB")
        nt.links.new(info.outputs["Random"], mul.inputs[0])
        nt.links.new(mul.outputs[0], inv.inputs[1])
        nt.links.new(inv.outputs[0], sub.inputs[1])
        vmix.inputs[1].default_value = (1, 1, 1, 1)   # keep = white multiplier
        nt.links.new(sub.outputs[0], vmix.inputs["Fac"])
        vmul = nt.nodes.new("ShaderNodeMixRGB")
        vmul.blend_type = 'MULTIPLY'
        vmul.inputs[0].default_value = 1.0
        if out is not None:
            nt.links.new(out, vmul.inputs[1])
        else:
            vmul.inputs[1].default_value = base
        nt.links.new(sub.outputs[0], vmul.inputs["Fac"])
        nt.links.new(vmul.outputs[0], bsdf.inputs["Base Color"])
    elif out is not None:
        nt.links.new(out, bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = base

    MATS[name] = m
    return m


def build_materials():
    make_mat("grass", (0.42, 0.72, 0.24), variation=0.16,
             two_tone=((0.33, 0.66, 0.18), (0.48, 0.35, 0.20)))
    make_mat("dirt", (0.42, 0.30, 0.18), variation=0.14)
    make_mat("stone", (0.52, 0.52, 0.54), variation=0.12)
    make_mat("sand", (0.86, 0.80, 0.58), variation=0.08)
    make_mat("planks", (0.66, 0.48, 0.24), variation=0.10)
    make_mat("planks_dark", (0.42, 0.29, 0.15), variation=0.10)
    make_mat("log", (0.44, 0.31, 0.17), variation=0.10,
             two_tone=((0.72, 0.56, 0.32), (0.38, 0.26, 0.14)))
    make_mat("leaves", (0.22, 0.55, 0.16), variation=0.20)
    make_mat("water", (0.16, 0.44, 0.78), rough=0.05, variation=0.0)
    make_mat("cloud", (0.94, 0.96, 1.0), rough=1.0, variation=0.0,
             emission=0.12, emit_color=(1, 1, 1))
    make_mat("skin", (0.76, 0.53, 0.36), variation=0.0)
    make_mat("shirt", (0.16, 0.62, 0.68), variation=0.0)
    make_mat("pants", (0.20, 0.26, 0.52), variation=0.0)
    make_mat("hair", (0.20, 0.13, 0.07), variation=0.0)
    make_mat("dark", (0.07, 0.07, 0.08), rough=1.0, variation=0.0)
    make_mat("creeper", (0.26, 0.66, 0.20), variation=0.12,
             emission=0.22, emit_color=(0.30, 0.75, 0.22))
    make_mat("sheep", (0.92, 0.92, 0.88), variation=0.10)
    make_mat("diamond", (0.25, 0.92, 0.88), rough=0.15, variation=0.0,
             emission=1.1, emit_color=(0.15, 0.90, 0.88))
    make_mat("flame", (1.0, 0.62, 0.14), rough=0.6, variation=0.0,
             emission=14.0, emit_color=(1.0, 0.62, 0.16))
    make_mat("logo", (0.95, 0.98, 1.0), rough=0.5, variation=0.0,
             emission=1.6, emit_color=(0.85, 0.95, 1.0))
    make_mat("logo_sub", (1.0, 0.86, 0.42), rough=0.5, variation=0.0,
             emission=2.2, emit_color=(1.0, 0.82, 0.35))
    make_mat("sun", (1.0, 0.92, 0.72), rough=1.0, variation=0.0,
             emission=4.5, emit_color=(1.0, 0.86, 0.62))
    make_mat("star", (0.9, 0.95, 1.0), rough=1.0, variation=0.0,
             emission=4.0, emit_color=(1.0, 0.98, 0.9))
    make_mat("flash", (1.0, 0.95, 0.7), rough=1.0, variation=0.0,
             emission=11.0, emit_color=(1.0, 0.82, 0.48))


# --------------------------------------------------------------------------
# cubes — one base mesh per material, every block is an instance
# --------------------------------------------------------------------------
CUBE_MESH = {}


def _cube_mesh(mat_name):
    if mat_name in CUBE_MESH:
        return CUBE_MESH[mat_name]
    bpy.ops.mesh.primitive_cube_add(size=1.0, calc_uvs=True)
    ob = bpy.context.object
    me = ob.data
    me.name = "cube_" + mat_name
    me.materials.clear()
    me.materials.append(MATS[mat_name])
    bpy.data.objects.remove(ob, do_unlink=True)
    CUBE_MESH[mat_name] = me
    return me


BLOCKS = []


def block(name, mat_name, loc, size=(1, 1, 1), parent=None, rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, _cube_mesh(mat_name))
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.scale = size
    ob.rotation_euler = rot
    if parent:
        ob.parent = parent
    BLOCKS.append(ob)
    return ob


def box(name, mat_name, size, offset=(0, 0, 0), loc=(0, 0, 0), parent=None):
    """A box whose geometry is offset from its origin — used for limbs that
    must rotate around a joint (hip / shoulder)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    ob = bpy.context.object
    ob.name = name
    me = ob.data
    me.name = name + "_me"
    sx, sy, sz = size
    ox, oy, oz = offset
    for v in me.vertices:
        v.co.x = v.co.x * sx + ox
        v.co.y = v.co.y * sy + oy
        v.co.z = v.co.z * sz + oz
    me.materials.clear()
    me.materials.append(MATS[mat_name])
    ob.location = loc
    if parent:
        ob.parent = parent
    return ob


# --------------------------------------------------------------------------
# the world
# --------------------------------------------------------------------------
def terrain_height(x, y):
    """Height (top face of the ground block) for meadow position (x, y)."""
    if 15 <= x <= 24 and 4 <= y <= 12:      # flat plot for the cottage
        return 0
    h = 0
    if y >= 5:                       # back hills
        h += int(min(3, (y - 4) // 2))
    if x <= -12:                     # left hill
        h += int(min(3, (-12 - x) // 2 + 1))
    if x >= 25 and y >= 2:           # right rise
        h += 1
    rnd = random.Random(x * 977 + y * 131)
    if h == 0 and y > 2 and rnd.random() < 0.16:
        h += 1
    return h


POND = (-8, -3, -8, -4)              # x0, x1, y0, y1


def build_ground():
    for x in range(-16, 27):
        for y in range(-10, 13):
            h = terrain_height(x, y)
            in_pond = POND[0] <= x <= POND[1] and POND[2] <= y <= POND[3]
            if in_pond:
                block("water_%d_%d" % (x, y), "water", (x, y, -0.55))
                block("wbed_%d_%d" % (x, y), "sand", (x, y, -1.5))
                continue
            top = "grass" if h == 0 or y < 5 else "grass"
            block("g_%d_%d" % (x, y), top, (x, y, h - 0.5))
            # one block of dirt under the surface for the edges of the world
            if x in (-16, 26) or y in (-10, 12):
                for d in range(1, 3):
                    block("d_%d_%d_%d" % (x, y, d), "dirt",
                          (x, y, h - 0.5 - d))
    # stone shore under the pond
    for x in range(POND[0] - 1, POND[1] + 2):
        for y in range(POND[2] - 1, POND[3] + 2):
            if POND[0] <= x <= POND[1] and POND[2] <= y <= POND[3]:
                continue
            block("shore_%d_%d" % (x, y), "sand", (x, y, -0.52))


def tree(x, y, base_h=None, trunk=4, crown=1.6):
    z = terrain_height(x, y) if base_h is None else base_h
    for i in range(trunk):
        block("trunk_%d_%d_%d" % (x, y, i), "log", (x, y, z + i + 0.5))
    top = z + trunk

    def leaf(dx, dy, dz, sx=1.0, sy=1.0, sz=1.0):
        block("leaf_%d_%d_%d_%d_%d" % (x, y, int(dx * 10), int(dy * 10), int(dz * 10)),
              "leaves", (x + dx, y + dy, top + dz), (sx, sy, sz))

    # wide skirt, full middle, rounded cap
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if abs(dx) == 1 and abs(dy) == 1:
                continue
            leaf(dx, dy, 0.5)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            leaf(dx * 1.02, dy * 1.02, 1.5)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if abs(dx) == 1 and abs(dy) == 1:
                continue
            leaf(dx * 0.55, dy * 0.55, 2.5, 0.85, 0.85, 1)
    leaf(0, 0, 3.2, 0.8, 0.8, 0.8)


def build_trees():
    spots = [(-13, 7, 5), (-7, 8, 4), (-2, 9, 5), (3, 8, 4), (7, 10, 5),
             (12, 9, 4), (25, 10, 5), (26, 2, 4), (-9, 11, 4), (1, 12, 5)]
    for i, (x, y, trunk) in enumerate(spots):
        tree(x, y, trunk=trunk)
    # little bushes
    for x, y in [(5, 4), (-5, 5), (15, 8)]:
        z = terrain_height(x, y)
        block("bush_%d_%d" % (x, y), "leaves", (x, y, z + 0.4), (0.9, 0.9, 0.9))


def build_flowers():
    rnd = random.Random(11)
    mats = ["logo_sub", "sheep", "diamond"]
    for i in range(26):
        x = rnd.randint(-14, 24)
        y = rnd.randint(-8, 8)
        if abs(y) <= 1 or terrain_height(x, y) != 0:
            continue
        m = mats[i % len(mats)]
        block("flower_%d" % i, m, (x + rnd.uniform(-0.4, 0.4),
                                  y + rnd.uniform(-0.4, 0.4), 0.15),
              (0.14, 0.14, 0.3), rot=(0, 0, rnd.uniform(0, 1)))
        block("stem_%d" % i, "leaves", (x, y, 0.06), (0.06, 0.06, 0.14))


def build_clouds():
    rnd = random.Random(7)
    clouds = []
    for i in range(7):
        x = rnd.uniform(-30, 40)
        y = rnd.uniform(42, 85)
        z = rnd.uniform(30, 44)
        w = rnd.uniform(6.0, 11.0)
        d = rnd.uniform(4.0, 7.0)
        ob = block("cloud_%d" % i, "cloud", (x, y, z), (w, d, 3.2))
        block("cloudb_%d" % i, "cloud", (x + w * 0.42, y + 0.5, z + 0.9),
              (w * 0.6, d * 0.75, 2.0))
        block("cloudc_%d" % i, "cloud", (x - w * 0.38, y - 0.4, z - 0.5),
              (w * 0.45, d * 0.6, 1.4))
        clouds.append((ob, x, w))
    return clouds


def build_stairs():
    """Stone staircase the miner climbs in shot 3 (x = 7 … 12)."""
    for i in range(6):
        x = 7 + i
        for y in (-1, 0, 1):
            for k in range(i + 1):
                mat = "stone" if k == i else "stone"
                block("step_%d_%d_%d" % (i, y, k), mat,
                      (x, y, k + 0.5), (1, 1, 1))
    # a couple of decorative rocks
    block("rock_a", "stone", (13.4, 1.2, 0.4), (0.8, 0.8, 0.8), rot=(0, 0, 0.4))
    block("rock_b", "stone", (6.2, -1.4, 0.3), (0.8, 0.8, 0.6), rot=(0, 0, 0.9))


def build_house():
    """Small plank cottage, x 17…22, y 6…10."""
    x0, x1 = 17, 22
    y0, y1 = 6, 10
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            block("floor_%d_%d" % (x, y), "planks", (x, y, 0.5))
    # walls (front wall gets a door and a window)
    for x in range(x0, x1 + 1):
        for y in (y0, y1):
            for z in (1, 2, 3):
                door = (y == y0 and x in (19, 20) and z <= 2)
                win = (y == y0 and x == 21 and z == 2) or \
                      (y == y1 and x in (18, 19) and z == 2)
                if door or win:
                    continue
                block("wall_%d_%d_%d" % (x, y, z), "planks",
                      (x, y, z + 0.5))
    for y in range(y0 + 1, y1):
        for x in (x0, x1):
            for z in (1, 2, 3):
                win = (z == 2 and y in (7, 9))
                if win:
                    continue
                block("wallS_%d_%d_%d" % (x, y, z), "planks", (x, y, z + 0.5))
    # roof: two steps of planks
    for x in range(x0 - 1, x1 + 2):
        for y in range(y0 - 1, y1 + 2):
            block("roof_%d_%d" % (x, y), "planks_dark", (x, y, 4.5))
    for x in range(x0 + 1, x1):
        for y in range(y0 + 1, y1):
            block("roof2_%d_%d" % (x, y), "planks_dark", (x, y, 5.5))
    # chimney
    for z in range(6):
        block("chimney_%d" % z, "stone", (21.5, 9.5, 5.0 + z), (0.7, 0.7, 1))
    return (x0 + x1) / 2.0, y0


TORCHES = []


def torch(x, y, z, facing="front"):
    """Torch = thin stick + glowing tip + a real point light (night only)."""
    stick = block("torch_%d_%d" % (x, y), "log", (x, y, z + 0.35),
                  (0.12, 0.12, 0.7))
    tip = block("flame_%d_%d" % (x, y), "flame", (x, y, z + 0.8),
                (0.26, 0.26, 0.26))
    lt = bpy.data.lights.new("torchlight_%d_%d" % (x, y), type='POINT')
    lt.color = (1.0, 0.62, 0.25)
    lt.shadow_soft_size = 0.35
    lo = bpy.data.objects.new("torchlight_%d_%d" % (x, y), lt)
    bpy.context.collection.objects.link(lo)
    lo.location = (x, y, z + 0.9)
    TORCHES.append(lo)
    return stick, tip, lo


def build_torches():
    torch(17.1, 5.4, 0.0)
    torch(21.9, 5.4, 0.0)
    torch(19.5, 5.4, 0.0)


def build_sheep(x, y, rot=0.0):
    root = bpy.data.objects.new("sheep", None)
    bpy.context.collection.objects.link(root)
    root.location = (x, y, terrain_height(x, y))
    root.rotation_euler = (0, 0, rot)
    body = box("sheep_body", "sheep", (0.9, 0.6, 0.6), offset=(0, 0, 0.55),
               loc=(0, 0, 0), parent=root)
    head = box("sheep_head", "sheep", (0.45, 0.45, 0.45), offset=(0, 0, 0),
               loc=(0.55, 0, 0.85), parent=root)
    box("sheep_face", "skin", (0.3, 0.12, 0.3), offset=(0, 0, 0),
        loc=(0.62, 0, 0.85), parent=root)
    for i, (lx, ly) in enumerate([(0.3, -0.2), (0.3, 0.2), (-0.3, -0.2), (-0.3, 0.2)]):
        box("sheep_leg%d" % i, "sheep", (0.2, 0.2, 0.5), offset=(0, 0, -0.25),
            loc=(lx, ly, 0.4), parent=root)
    return root


# --------------------------------------------------------------------------
# the miner (blocky humanoid, 2 blocks tall)
# --------------------------------------------------------------------------
class Miner:
    def __init__(self, name="miner"):
        self.root = bpy.data.objects.new(name + "_root", None)
        bpy.context.collection.objects.link(self.root)
        self.root.empty_display_size = 0.4

        self.torso = box(name + "_torso", "shirt", (0.52, 0.30, 0.72),
                         offset=(0, 0, 0.36), parent=self.root)
        self.torso.location = (0, 0, 0.78)
        self.head = box(name + "_head", "skin", (0.52, 0.52, 0.52),
                        offset=(0, 0, 0.26), parent=self.root)
        self.head.location = (0, 0, 1.5)
        # face
        for i, ex in enumerate((-0.13, 0.13)):
            box(name + "_eye%d" % i, "dark", (0.11, 0.06, 0.12),
                offset=(0, 0, 0), loc=(ex, -0.27, 1.80), parent=self.root)
        box(name + "_mouth", "dark", (0.18, 0.06, 0.05), offset=(0, 0, 0),
            loc=(0, -0.27, 1.60), parent=self.root)
        box(name + "_hair", "hair", (0.55, 0.55, 0.09), offset=(0, 0, 0),
            loc=(0, 0.01, 2.01), parent=self.root)

        self.legs = []
        for i, lx in enumerate((-0.13, 0.13)):
            leg = box(name + "_leg%d" % i, "pants", (0.22, 0.22, 0.78),
                      offset=(0, 0, -0.39), parent=self.root)
            leg.location = (lx, 0, 0.78)
            self.legs.append(leg)
        self.arms = []
        for i, ax in enumerate((-0.37, 0.37)):
            arm = box(name + "_arm%d" % i, "shirt", (0.20, 0.20, 0.72),
                      offset=(0, 0, -0.34), parent=self.root)
            arm.location = (ax, 0, 1.44)
            # skin hand at the end of the sleeve
            box(name + "_hand%d" % i, "skin", (0.18, 0.18, 0.16),
                offset=(0, 0, -0.08), loc=(0, 0, -0.68), parent=arm)
            self.arms.append(arm)

    # -- animation ---------------------------------------------------------
    def pose(self, loc, facing, walk_phase=None, look=(0, 0), jump=0.0):
        self.root.location = loc
        self.root.rotation_euler = (0, 0, facing)
        for i, leg in enumerate(self.legs):
            s = 1 if i == 0 else -1
            ang = 0.0
            if walk_phase is not None:
                ang = 0.55 * math.sin(walk_phase + (0 if i == 0 else math.pi))
            leg.rotation_euler = (ang, 0, 0)
        for i, arm in enumerate(self.arms):
            ang = 0.0
            if walk_phase is not None:
                ang = -0.5 * math.sin(walk_phase + (0 if i == 0 else math.pi))
            arm.rotation_euler = (ang, 0, 0)
        self.head.rotation_euler = (look[0], 0, look[1])
        self.torso.rotation_euler = (jump * 0.25, 0, 0)


# --------------------------------------------------------------------------
# the creeper
# --------------------------------------------------------------------------
class Creeper:
    def __init__(self):
        self.root = bpy.data.objects.new("creeper_root", None)
        bpy.context.collection.objects.link(self.root)
        self.body = box("creeper_body", "creeper", (0.62, 0.42, 1.0),
                        offset=(0, 0, 0.5), parent=self.root)
        self.head = box("creeper_head", "creeper", (0.56, 0.56, 0.56),
                        offset=(0, 0, 0.28), parent=self.root)
        self.head.location = (0, 0, 1.0)
        # face — four dark blocks
        box("creeper_eye0", "dark", (0.14, 0.06, 0.14), offset=(0, 0, 0),
            loc=(-0.13, -0.30, 1.36), parent=self.root)
        box("creeper_eye1", "dark", (0.14, 0.06, 0.14), offset=(0, 0, 0),
            loc=(0.13, -0.30, 1.36), parent=self.root)
        box("creeper_mouth", "dark", (0.16, 0.06, 0.22), offset=(0, 0, 0),
            loc=(0, -0.30, 1.12), parent=self.root)
        self.legs = []
        for i, (lx, ly) in enumerate([(0.18, -0.14), (0.18, 0.14),
                                      (-0.18, -0.14), (-0.18, 0.14)]):
            leg = box("creeper_leg%d" % i, "creeper", (0.2, 0.2, 0.42),
                      offset=(0, 0, -0.21), parent=self.root)
            leg.location = (lx, ly, 0.44)
            self.legs.append(leg)

    def pose(self, loc, facing, phase=None):
        self.root.location = loc
        self.root.rotation_euler = (0, 0, facing)
        for i, leg in enumerate(self.legs):
            ang = 0.0 if phase is None else 0.5 * math.sin(
                phase + (0 if i % 2 == 0 else math.pi))
            leg.rotation_euler = (ang, 0, 0)


# --------------------------------------------------------------------------
# text
# --------------------------------------------------------------------------
def load_font():
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "C:/Windows/Fonts/arialbd.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            try:
                return bpy.data.fonts.load(p)
            except Exception:
                pass
    return None                                     # Blender's built-in font


FONT = None


def add_text(name, body, size, mat_name, loc, rot=(math.pi / 2, 0, 0),
             extrude=0.06, align='CENTER', spacing=1.0):
    data = bpy.data.curves.new(name + "_curve", type='FONT')
    data.body = body
    data.size = size
    data.extrude = extrude
    data.align_x = align
    data.align_y = 'CENTER'
    data.space_character = spacing
    if FONT:
        data.font = FONT
    data.materials.append(MATS[mat_name])
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


# --------------------------------------------------------------------------
# hide / show helpers (dense keyframes, linear interpolation)
# --------------------------------------------------------------------------
def vis(ob, f, visible):
    ob.hide_render = not visible
    ob.keyframe_insert("hide_render", frame=f)
    ob.hide_viewport = not visible
    ob.keyframe_insert("hide_viewport", frame=f)


def vis_roll(obs, f, visible):
    for ob in obs:
        vis(ob, f, visible)


# --------------------------------------------------------------------------
# animation
# --------------------------------------------------------------------------
SHOTS = [(0.0, 3.2), (3.2, 9.6), (9.6, 14.0), (14.0, 19.2), (19.2, 24.0)]


def cam_pose(cam, loc, target, f, lens=None):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
    if lens is not None:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=f)


def build():
    global FONT
    sc = reset_scene(fps=FPS, res=RES, samples=SAMPLES)
    setup_compositor(sc)
    FONT = load_font()
    build_materials()

    # ---------------- world ----------------
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    sc.world = world
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.45, 0.70, 1.0, 1.0)
    bg.inputs[1].default_value = 0.6

    build_ground()
    build_trees()
    build_stairs()
    hx, hy = build_house()
    build_torches()
    clouds = build_clouds()
    sheep = build_sheep(2.4, 4.0, rot=-0.5)
    sheep2 = build_sheep(-4.5, 3.0, rot=2.2)

    # ---------------- lights ----------------
    sun_data = bpy.data.lights.new("sun", type='SUN')
    sun_data.energy = 3.0
    sun_data.angle = math.radians(3.0)
    sun_data.color = (1.0, 0.96, 0.88)
    sun = bpy.data.objects.new("sun", sun_data)
    bpy.context.collection.objects.link(sun)

    disc = block("sun_disc", "sun", (0, 60, 10), (5.5, 5.5, 5.5))

    # stars (visible only at night)
    stars = []
    rnd = random.Random(21)
    for i in range(40):
        sx = rnd.uniform(-40, 60)
        sy = rnd.uniform(20, 90)
        sz = rnd.uniform(22, 55)
        s = block("star_%d" % i, "star", (sx, sy, sz),
                  (rnd.uniform(0.3, 0.7),) * 3)
        stars.append(s)

    # ---------------- actors ----------------
    miner = Miner()
    creeper = Creeper()

    # diamond, above the top of the staircase
    diamond = block("diamond", "diamond", (12.6, 0, 7.2), (0.72, 0.72, 0.72),
                    rot=(0.6, 0.4, 0))

    # explosion flash + debris
    flash = block("flash", "flash", (0, 0, 0), (0.01, 0.01, 0.01), rot=(0.5, 0.4, 0.2))
    flash_light = bpy.data.lights.new("flashlight", type='POINT')
    flash_light.color = (1.0, 0.8, 0.45)
    flash_light.shadow_soft_size = 1.0
    flash_light.energy = 0.0
    flash_ob = bpy.data.objects.new("flashlight", flash_light)
    bpy.context.collection.objects.link(flash_ob)

    debris = []
    rnd = random.Random(5)
    for i in range(26):
        ob = block("debris_%d" % i, "dirt" if i % 3 else "grass",
                   (0, 0, 0), (0.5, 0.5, 0.5))
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1),
                    rnd.uniform(0.35, 1.4))).normalized()
        speed = rnd.uniform(4.0, 9.0)
        debris.append((ob, d * speed, rnd.uniform(-8, 8)))

    # ---------------- titles ----------------
    title = add_text("title", "BLOCK WORLD", 1.95, "logo", (0.0, 6.0, 8.4))
    subtitle = add_text("subtitle", "a   v o x e l   s h o r t", 0.70,
                        "logo_sub", (0.0, 6.0, 6.9))
    logo = add_text("logo", "BLOCK WORLD", 1.55, "logo", (17.5, 4.2, 7.2))
    logo_sub = add_text("logo_sub", "MADE IN BLENDER  ·  100% PROCEDURAL",
                        0.46, "logo_sub", (17.5, 4.2, 5.9))

    # ---------------- camera ----------------
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 32
    cam_data.sensor_width = 36
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam

    # ---------------- animation ----------------
    t_expl = 17.65
    frames = sc.frame_end

    for f in range(1, frames + 1):
        t = (f - 1) / float(sc.render.fps)
        shot = 0
        for i, (a, b) in enumerate(SHOTS):
            if a <= t < b:
                shot = i
                break
        else:
            shot = len(SHOTS) - 1

        # ---------------- sky / light ----------------
        elevation = curve(t, [(0.0, 4), (3.2, 16), (9.6, 42), (13.9, 30),
                              (14.05, 8), (19.15, 6), (19.35, 14),
                              (22.0, 34), (24.0, 38)], ease=True)
        azimuth = curve(t, [(0.0, -35), (3.2, -20), (9.6, 5), (14.0, 25),
                            (19.2, 40), (24.0, 55)])
        if 14.05 <= t < 19.15:                     # the moon at night
            elevation = curve(t, [(14.05, 34), (16.5, 46), (19.15, 58)])
            azimuth = 150.0

        el = math.radians(elevation)
        az = math.radians(azimuth)
        d = Vector((math.cos(el) * math.cos(az),
                    math.cos(el) * math.sin(az), math.sin(el)))
        sun.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        sun.keyframe_insert("rotation_euler", frame=f)

        sun.data.energy = curve(t, [(0.0, 1.1), (2.6, 2.6), (3.4, 3.2),
                                    (9.6, 3.6), (13.9, 2.8), (14.05, 0.12),
                                    (19.15, 0.12), (19.45, 2.3), (22.0, 3.4),
                                    (24.0, 3.0)])
        sun.data.color = curve(t, [(0.0, ( (1.0, 0.55, 0.28))),
                                   (2.6, (1.0, 0.78, 0.55)),
                                   (4.2, (1.0, 0.96, 0.88)),
                                   (13.9, (1.0, 0.88, 0.70)),
                                   (14.05, (0.45, 0.55, 0.95)),
                                   (19.15, (0.45, 0.55, 0.95)),
                                   (19.5, (1.0, 0.72, 0.48)),
                                   (22.0, (1.0, 0.95, 0.88))], ease=True)
        sun.data.keyframe_insert("energy", frame=f)
        sun.data.keyframe_insert("color", frame=f)

        sky_col = curve(t, [(0.0, (0.22, 0.22, 0.40)), (1.4, (0.88, 0.52, 0.44)),
                            (3.4, (0.45, 0.70, 1.00)), (9.6, (0.40, 0.66, 1.00)),
                            (13.9, (0.55, 0.62, 0.92)),
                            (14.05, (0.03, 0.04, 0.10)),
                            (19.15, (0.03, 0.04, 0.10)),
                            (19.6, (0.95, 0.60, 0.42)),
                            (21.0, (0.55, 0.62, 0.95)),
                            (22.6, (0.44, 0.69, 1.00))], ease=True)
        sky_str = curve(t, [(0.0, 0.25), (2.0, 0.45), (3.4, 0.65), (13.9, 0.62),
                            (14.05, 0.24), (19.15, 0.24), (19.6, 0.62),
                            (22.0, 0.78)], ease=True)
        bg.inputs[0].default_value = (*sky_col, 1.0)
        bg.inputs[1].default_value = sky_str
        bg.inputs[0].keyframe_insert("default_value", frame=f)
        bg.inputs[1].keyframe_insert("default_value", frame=f)

        disc.location = d * 55.0 + Vector((0, 0, 0))
        disc.keyframe_insert("location", frame=f)
        disc.scale = (5.5, 5.5, 5.5) if not (14.05 <= t < 19.15) else (4.2, 4.2, 4.2)
        disc.keyframe_insert("scale", frame=f)
        for s in stars:
            vis(s, f, 14.05 <= t < 19.15)
        for tl in TORCHES:
            tl.data.energy = curve(t, [(0.0, 0.0), (13.9, 0.0), (14.05, 26.0),
                                       (19.15, 26.0), (19.3, 0.0)])
            tl.data.keyframe_insert("energy", frame=f)

        # fade in / out
        sc.view_settings.exposure = curve(t, [(0.0, -7.0), (0.85, 0.0),
                                              (22.9, 0.0), (24.0, -9.0)],
                                          ease=True)
        sc.view_settings.keyframe_insert("exposure", frame=f)


        # ---------------- actors ----------------
        # miner path
        if t < 3.2:
            x = -12.0 + t * 1.85
            z, y = 0.0, 0.6
            walking = True
            facing = math.pi / 2
        elif t < 9.6:
            u = t - 3.2
            x = -6.0 + u * 1.95
            z, y = 0.0, 0.0
            walking = True
            facing = math.pi / 2
        elif t < 12.9:
            u = t - 9.6
            x = 5.7 + u * 1.75
            z = float(clamp(math.floor(x - 6.0), 0, 6))
            y = 0.0
            walking = True
            facing = math.pi / 2
        elif t < 14.0:
            u = (t - 12.9) / 1.1
            x = lerp(11.5, 12.4, ease_out(u, 2))
            z = 5.0 + 1.75 * math.sin(math.pi * clamp(u, 0, 1))
            y = 0.0
            walking = False
            facing = math.pi / 2
        elif t < 19.2:
            x, y, z = 17.6, 1.0, 0.0
            walking = (t > 18.6)
            facing = math.pi / 2
        else:
            x, y, z = 16.9, 1.2, 0.0
            walking = False
            facing = math.pi / 2 + 0.25

        if 17.65 <= t < 18.3:                       # knocked back by the blast
            x -= 0.55 * math.sin(math.pi * clamp((t - 17.65) / 0.65, 0, 1))

        phase = (t * 4.6) % TAU
        miner.pose((x, y, z), facing,
                   walk_phase=phase if walking else None,
                   look=(0.05 * math.sin(t * 2), 0.12 * math.sin(t * 0.7)))
        for ob in [miner.root, miner.torso, miner.head] + miner.legs + miner.arms:
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)

        # creeper
        if 14.3 <= t < t_expl:
            u = (t - 14.3) / (t_expl - 14.3)
            cx = lerp(25.0, 20.4, u)
            creeper.pose((cx, 1.6, 0.0), -math.pi / 2, phase=t * 5.2)
            creeper_visible = True
        else:
            creeper.pose((20.4, 1.6, 0.0), -math.pi / 2, phase=None)
            creeper_visible = False
        for ob in ([creeper.root, creeper.body, creeper.head] + creeper.legs):
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)
            if ob is creeper.root:
                vis(ob, f, creeper_visible)
        for ob in ([creeper.body, creeper.head] + creeper.legs +
                   [o for o in bpy.data.objects if o.name.startswith("creeper_")]):
            vis(ob, f, creeper_visible)

        # diamond
        diamond.rotation_euler = (0.6 + 0.9 * t, 0.9 * t, 0.3)
        diamond.location = (12.6, 0, 7.2 + 0.16 * math.sin(t * 3.0))
        diamond.keyframe_insert("rotation_euler", frame=f)
        diamond.keyframe_insert("location", frame=f)
        got = 13.35
        vis(diamond, f, 11.0 <= t < got + 0.85)
        if t >= got:                                # grabbed → shrinks away
            s = 0.72 * max(0.0, 1.0 - (t - got) / 0.7)
            diamond.scale = (s, s, s)
            diamond.keyframe_insert("scale", frame=f)

        # ---------------- explosion ----------------
        dt = t - t_expl
        if 0.0 <= dt <= 0.30:
            s = 2.2 * math.sin(math.pi * clamp(dt / 0.30, 0, 1) ** 0.55)
            flash.scale = (s, s, s)
        else:
            flash.scale = (0.001, 0.001, 0.001)
        flash.location = (20.3, 1.7, 1.2)
        flash.keyframe_insert("scale", frame=f)
        flash.keyframe_insert("location", frame=f)
        vis(flash, f, 0.0 <= dt <= 0.30)
        flash_ob.data.energy = 1500.0 * math.exp(-11.0 * dt) if dt >= 0 else 0.0
        flash_ob.data.keyframe_insert("energy", frame=f)

        for ob, vel, spin in debris:
            if 0.0 <= dt <= 1.05:
                p = Vector((20.0, 1.6, 1.0)) + vel * dt + \
                    Vector((0, 0, -9.0 * dt * dt))
                ob.location = p
                ob.rotation_euler = (spin * dt, spin * 0.6 * dt, spin * 0.3 * dt)
                vis(ob, f, True)
            else:
                vis(ob, f, False)
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)

        # ---------------- titles ----------------
        vis(title, f, 0.55 <= t < 3.15)
        vis(subtitle, f, 1.0 <= t < 3.15)
        u = clamp((t - 0.55) / 0.8, 0, 1)
        title.scale = (ease_out(u) * 1.0, ease_out(u) * 1.0, ease_out(u) * 1.0)
        title.location = (0.0, 6.0, 8.0 + 0.5 * (1 - ease_out(u)))
        title.rotation_euler = (math.pi / 2, 0.10 * (1 - ease_out(u)), 0.02)
        title.keyframe_insert("scale", frame=f)
        title.keyframe_insert("location", frame=f)
        title.keyframe_insert("rotation_euler", frame=f)
        subtitle.location = (0.0, 6.0, 6.9)
        subtitle.keyframe_insert("location", frame=f)

        u2 = clamp((t - 19.9) / 0.9, 0, 1)
        vis(logo, f, t >= 19.9)
        vis(logo_sub, f, t >= 20.6)
        logo.scale = (ease_out(u2, 2) * 1.0,) * 3
        logo.location = (17.5, 4.2, 7.2 + 0.35 * (1 - ease_out(u2, 2)))
        logo.keyframe_insert("scale", frame=f)
        logo.keyframe_insert("location", frame=f)
        logo_sub.scale = (ease_out(clamp((t - 20.6) / 0.6, 0, 1)),) * 3
        logo_sub.keyframe_insert("scale", frame=f)

        # ---------------- camera ----------------
        shake = Vector((0, 0, 0))
        if dt > 0:
            amp = 0.55 * math.exp(-3.2 * dt)
            shake = Vector((amp * math.sin(dt * 47.0),
                            amp * 0.5 * math.sin(dt * 39.0 + 1.1),
                            amp * math.sin(dt * 53.0 + 2.0)))
        if shot == 0:
            u = t / 3.2
            loc = (2.5 - 1.6 * u, -21.0 + 2.0 * u, 7.4 + 1.6 * u)
            tgt = (0.0, 4.0, 6.4 + 1.2 * u)
            lens = 34
        elif shot == 1:
            u = (t - 3.2) / 6.4
            loc = (x + 3.4 - 0.5 * u, -4.5 - 0.4 * u, 2.05 + 0.25 * u)
            tgt = (x + 0.6, 0.5, 1.05)
            lens = 22
        elif shot == 2:
            u = (t - 9.6) / 4.4
            loc = (x - 2.6 - 1.6 * u, -3.9 - 1.4 * u, z * 0.62 + 1.25 + 0.5 * u)
            tgt = (x + 0.9, 0.0, z + 1.35)
            lens = 22
        elif shot == 3:
            u = (t - 14.0) / 5.2
            loc = (12.4 + 1.1 * u, -8.4 + 0.8 * u, 3.4 + 0.4 * u)
            tgt = (19.6, 3.0, 1.9)
            lens = 28
        else:
            u = clamp((t - 19.2) / 4.8, 0, 1)
            loc = (17.5, -10.4 + 0.9 * u, 2.6 + 0.2 * u)
            tgt = (17.5, 6.0, 4.6)
            lens = 24
        cam_pose(cam, tuple(Vector(loc) + shake), tgt, f, lens=lens)

    # ---------------- clouds drift (2 keys, linear) ----------------
    for ob, x0, w in clouds:
        speed = 0.55 + 0.1 * w
        ob.location = (x0, ob.location.y, ob.location.z)
        ob.keyframe_insert("location", frame=1)
        ob.location = (x0 + speed * DURATION, ob.location.y, ob.location.z)
        ob.keyframe_insert("location", frame=frames)

    return sc


# --------------------------------------------------------------------------
# render helpers
# --------------------------------------------------------------------------
def linearize():
    for act in bpy.data.actions:
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()


def ffmpeg_exe():
    env = os.environ.get("FFMPEG")
    if env:
        return env
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def encode(frames_dir, out_mp4, fps, pattern="frame_%04d.png", audio=None):
    exe = ffmpeg_exe()
    cmd = [exe, "-y", "-framerate", str(fps), "-i",
           os.path.join(frames_dir, pattern)]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += [out_mp4]
    print(" ".join(cmd))
    subprocess.check_call(cmd)


def render_frames(start, end, outdir, res=None, samples=None, stride=1):
    sc = bpy.context.scene
    os.makedirs(outdir, exist_ok=True)
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    if samples:
        sc.cycles.samples = samples
    t0 = time.time()
    if stride == 1:
        sc.frame_start, sc.frame_end = start, end
        sc.render.filepath = os.path.join(outdir, "frame_####")
        sc.render.use_overwrite = True
        bpy.ops.render.render(animation=True)
        n = end - start + 1
    else:                                    # quick motion test: every n-th frame
        n = 0
        for f in range(start, end + 1, stride):
            sc.frame_set(f)
            sc.render.filepath = os.path.join(outdir, "frame_%04d.png" % n)
            bpy.ops.render.render(write_still=True)
            n += 1
    print("rendered %d frames in %.1f s" % (n, time.time() - t0))


def render_still(t, path, res=None, samples=None):
    sc = bpy.context.scene
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    if samples:
        sc.cycles.samples = samples
    f = int(round(1 + t * sc.render.fps))
    sc.frame_set(f)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("wrote", path, "at frame", f)


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def parse_args():
    argv = sys.argv
    if "--" in argv:                      # launched as  blender -b -P this.py -- ...
        argv = argv[argv.index("--") + 1:]
    else:                                 # launched as  python this.py -- ...
        argv = argv[1:]
    p = argparse.ArgumentParser(description="Block World — voxel animation")
    p.add_argument("--blend", help="write the .blend here")
    p.add_argument("--blend-only", action="store_true")
    p.add_argument("--mp4", help="render and encode this mp4")
    p.add_argument("--frames", help="dump PNG frames into this folder")
    p.add_argument("--stills", help="comma separated times (seconds)")
    p.add_argument("--stills-dir", default=None)
    p.add_argument("--res", default=None, help="WxH for this render")
    p.add_argument("--samples", type=int, default=None)
    p.add_argument("--fps", type=int, default=None)
    p.add_argument("--start", type=int, default=None)
    p.add_argument("--end", type=int, default=None)
    p.add_argument("--audio", default=None, help="optional music file")
    p.add_argument("--stride", type=int, default=1,
                   help="render every n-th frame (quick motion test)")
    return p.parse_known_args(argv)[0]


def main():
    a = parse_args()
    if a.fps:
        global FPS
        FPS = a.fps
    sc = build()
    if a.fps:
        sc.render.fps = a.fps
        sc.frame_end = int(round(DURATION * a.fps))
    linearize()

    if a.blend:
        # save with the *final* quality settings, whatever we render next
        sc.render.resolution_x, sc.render.resolution_y = RES
        sc.cycles.samples = SAMPLES
        sc.frame_start, sc.frame_end = 1, int(round(DURATION * sc.render.fps))
        sc.render.filepath = "//frames/frame_####"
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
        print("saved", a.blend)

    if a.blend_only:
        return

    res = tuple(int(v) for v in a.res.lower().split("x")) if a.res else None

    if a.stills:
        outdir = os.path.abspath(a.stills_dir or ".")
        os.makedirs(outdir, exist_ok=True)
        for item in a.stills.split(","):
            t = float(item)
            render_still(t, os.path.join(outdir, "still_%05.2f.png" % t),
                         res=res, samples=a.samples)

    if a.frames or a.mp4:
        start = a.start or 1
        end = a.end or int(round(DURATION * sc.render.fps))
        outdir = a.frames or tempfile.mkdtemp(prefix="blockworld_")
        render_frames(start, end, outdir, res=res, samples=a.samples,
                      stride=a.stride)
        if a.mp4:
            encode(outdir, os.path.abspath(a.mp4), sc.render.fps / a.stride,
                   pattern="frame_%04d.png", audio=a.audio)


if __name__ == "__main__":
    main()
