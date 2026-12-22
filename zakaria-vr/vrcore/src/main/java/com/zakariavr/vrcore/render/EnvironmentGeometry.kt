package com.zakariavr.vrcore.render

/**
 * Procedural geometry for the five virtual environments (pure Kotlin, no
 * external assets — everything is generated, unit tested for sanity bounds).
 *
 * Output is non-indexed triangle soup, interleaved [x, y, z, r, g, b] with
 * per-face shading already baked in (a simple key-light model: up-facing
 * surfaces bright, down-facing dark, sides in between).
 *
 * Environments: workstation, gaming, office, space, cinema.
 */
object EnvironmentGeometry {

    data class EnvScene(
        val triangles: FloatArray,   // 6 floats per vertex
        val points: FloatArray,      // star field (6 floats per point), may be empty
        val clearR: Float,
        val clearG: Float,
        val clearB: Float,
        /** Ambient tint multiplied over everything (scene mood). */
        val ambient: FloatArray,     // rgb
    )

    private const val ROOM = 12f
    private const val WALL_H = 4f

    fun build(envId: String): EnvScene = when (envId) {
        "gaming" -> gamingRoom()
        "office" -> minimalistOffice()
        "space" -> spaceStation()
        "cinema" -> cinemaRoom()
        else -> workstation()
    }

    fun environmentIds(): List<String> =
        listOf("workstation", "gaming", "office", "space", "cinema")

    // ------------------------------------------------------------- helpers

    private class Buf {
        val v = ArrayList<Float>(4096)
        fun tri(
            ax: Float, ay: Float, az: Float,
            bx: Float, by: Float, bz: Float,
            cx: Float, cy: Float, cz: Float,
            col: FloatArray, shade: Float,
        ) {
            val r = col[0] * shade; val g = col[1] * shade; val b = col[2] * shade
            v.add(ax); v.add(ay); v.add(az); v.add(r); v.add(g); v.add(b)
            v.add(bx); v.add(by); v.add(bz); v.add(r); v.add(g); v.add(b)
            v.add(cx); v.add(cy); v.add(cz); v.add(r); v.add(g); v.add(b)
        }

        fun quad(
            p: FloatArray, // 12: a.xyz b.xyz c.xyz d.xyz (a-b-c-d counter-clockwise)
            col: FloatArray,
            shade: Float,
        ) {
            tri(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], col, shade)
            tri(p[0], p[1], p[2], p[6], p[7], p[8], p[9], p[10], p[11], col, shade)
        }

        fun box(cx: Float, cy: Float, cz: Float, sx: Float, sy: Float, sz: Float, col: FloatArray) {
            val x0 = cx - sx / 2; val x1 = cx + sx / 2
            val y0 = cy - sy / 2; val y1 = cy + sy / 2
            val z0 = cz - sz / 2; val z1 = cz + sz / 2
            // top / bottom
            quad(floatArrayOf(x0, y1, z0, x1, y1, z0, x1, y1, z1, x0, y1, z1), col, 1.0f)
            quad(floatArrayOf(x0, y0, z1, x1, y0, z1, x1, y0, z0, x0, y0, z0), col, 0.35f)
            // +z / -z
            quad(floatArrayOf(x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1), col, 0.75f)
            quad(floatArrayOf(x1, y0, z0, x0, y0, z0, x0, y1, z0, x1, y1, z0), col, 0.6f)
            // +x / -x
            quad(floatArrayOf(x1, y0, z1, x1, y0, z0, x1, y1, z0, x1, y1, z1), col, 0.7f)
            quad(floatArrayOf(x0, y0, z0, x0, y0, z1, x0, y1, z1, x0, y1, z0), col, 0.7f)
        }

        fun floorGrid(col: FloatArray, tiles: Int, size: Float, alt: FloatArray) {
            val step = size / tiles
            for (i in 0 until tiles) {
                for (j in 0 until tiles) {
                    val x0 = -size / 2 + i * step
                    val z0 = -size / 2 + j * step
                    val c = if ((i + j) % 2 == 0) col else alt
                    // one tile as two triangles, shade varies slightly with distance from centre
                    val cx = x0 + step / 2; val cz = z0 + step / 2
                    val shade = 0.75f + 0.25f * (1f - (kotlin.math.abs(cx) + kotlin.math.abs(cz)) / size)
                    tri(x0, 0f, z0, x0 + step, 0f, z0, x0 + step, 0f, z0 + step, c, shade)
                    tri(x0, 0f, z0, x0 + step, 0f, z0 + step, x0, 0f, z0 + step, c, shade)
                }
            }
        }

        fun wallQuad(
            x0: Float, z0: Float, x1: Float, z1: Float,
            y0: Float, y1: Float, col: FloatArray, shade: Float,
        ) {
            quad(floatArrayOf(x0, y0, z0, x1, y0, z1, x1, y1, z1, x0, y1, z0), col, shade)
        }

        fun toFloatArray(): FloatArray = v.toFloatArray()
    }

    // ------------------------------------------------------- environments

    /** Futuristic workstation: dark deck, glowing cyan strips, desk slab, pillars. */
    private fun workstation(): EnvScene {
        val b = Buf()
        val floor = floatArrayOf(0.05f, 0.06f, 0.09f)
        val alt = floatArrayOf(0.07f, 0.08f, 0.12f)
        b.floorGrid(floor, 8, ROOM, alt)
        val wall = floatArrayOf(0.04f, 0.05f, 0.08f)
        val half = ROOM / 2
        b.wallQuad(-half, -half, half, -half, 0f, WALL_H, wall, 0.8f)   // back (-Z)
        b.wallQuad(half, half, -half, half, 0f, WALL_H, wall, 0.6f)     // front (+Z)
        b.wallQuad(-half, half, -half, -half, 0f, WALL_H, wall, 0.7f)   // left
        b.wallQuad(half, -half, half, half, 0f, WALL_H, wall, 0.7f)     // right
        val strip = floatArrayOf(0.0f, 0.85f, 1.0f)
        b.box(0f, 0.02f, -half + 0.1f, ROOM, 0.04f, 0.06f, strip)       // back floor light
        b.box(-half + 0.1f, 0.02f, 0f, 0.06f, 0.04f, ROOM, strip)       // left floor light
        b.box(half - 0.1f, 0.02f, 0f, 0.06f, 0.04f, ROOM, strip)        // right floor light
        b.box(-4.5f, WALL_H - 0.15f, -half + 0.15f, 3f, 0.06f, 0.06f, strip)
        b.box(4.5f, WALL_H - 0.15f, -half + 0.15f, 3f, 0.06f, 0.06f, strip)
        // desk slab under the main screen
        val desk = floatArrayOf(0.10f, 0.11f, 0.15f)
        b.box(0f, 0.72f, -2.15f, 4.6f, 0.06f, 1.1f, desk)
        b.box(-2.1f, 0.36f, -2.15f, 0.08f, 0.72f, 0.9f, desk)
        b.box(2.1f, 0.36f, -2.15f, 0.08f, 0.72f, 0.9f, desk)
        // side pillars
        val pillar = floatArrayOf(0.08f, 0.09f, 0.13f)
        b.box(-half + 0.4f, WALL_H / 2, -half + 0.4f, 0.5f, WALL_H, 0.5f, pillar)
        b.box(half - 0.4f, WALL_H / 2, -half + 0.4f, 0.5f, WALL_H, 0.5f, pillar)
        return EnvScene(b.toFloatArray(), FloatArray(0), 0.02f, 0.03f, 0.05f, floatArrayOf(1f, 1f, 1f))
    }

    /** Modern gaming room: warm dark floor, magenta/red accents, platform. */
    private fun gamingRoom(): EnvScene {
        val b = Buf()
        b.floorGrid(floatArrayOf(0.09f, 0.06f, 0.08f), 6, ROOM, floatArrayOf(0.11f, 0.07f, 0.10f))
        val wall = floatArrayOf(0.10f, 0.05f, 0.09f)
        val half = ROOM / 2
        b.wallQuad(-half, -half, half, -half, 0f, WALL_H, wall, 0.85f)
        b.wallQuad(half, half, -half, half, 0f, WALL_H, wall, 0.6f)
        b.wallQuad(-half, half, -half, -half, 0f, WALL_H, wall, 0.7f)
        b.wallQuad(half, -half, half, half, 0f, WALL_H, wall, 0.7f)
        val neon = floatArrayOf(1.0f, 0.15f, 0.45f)
        b.box(0f, 2.9f, -half + 0.1f, 7f, 0.07f, 0.07f, neon)
        b.box(-half + 0.1f, 2.2f, -1f, 0.07f, 3.4f, 0.07f, neon)
        b.box(half - 0.1f, 2.2f, -1f, 0.07f, 3.4f, 0.07f, neon)
        val blue = floatArrayOf(0.15f, 0.4f, 1.0f)
        b.box(0f, 0.02f, -half + 0.35f, ROOM - 1f, 0.03f, 0.05f, blue)
        // rug / play platform
        b.box(0f, 0.015f, -1.4f, 5f, 0.03f, 3f, floatArrayOf(0.14f, 0.09f, 0.13f))
        // shelf blocks
        b.box(-half + 0.7f, 1.1f, -half + 0.7f, 1.1f, 2.2f, 0.4f, floatArrayOf(0.13f, 0.09f, 0.12f))
        b.box(half - 0.7f, 1.1f, -half + 0.7f, 1.1f, 2.2f, 0.4f, floatArrayOf(0.13f, 0.09f, 0.12f))
        return EnvScene(b.toFloatArray(), FloatArray(0), 0.05f, 0.02f, 0.04f, floatArrayOf(1f, 0.97f, 0.97f))
    }

    /** Minimalist office: light deck, white walls, one blue accent line. */
    private fun minimalistOffice(): EnvScene {
        val b = Buf()
        b.floorGrid(floatArrayOf(0.72f, 0.73f, 0.75f), 6, ROOM, floatArrayOf(0.68f, 0.69f, 0.71f))
        val wall = floatArrayOf(0.88f, 0.89f, 0.91f)
        val half = ROOM / 2
        b.wallQuad(-half, -half, half, -half, 0f, WALL_H, wall, 0.95f)
        b.wallQuad(half, half, -half, half, 0f, WALL_H, wall, 0.85f)
        b.wallQuad(-half, half, -half, -half, 0f, WALL_H, wall, 0.9f)
        b.wallQuad(half, -half, half, half, 0f, WALL_H, wall, 0.9f)
        b.box(0f, 2.98f, -half + 0.06f, ROOM - 2f, 0.04f, 0.04f, floatArrayOf(0.2f, 0.5f, 0.9f))
        // ceiling
        b.quad(
            floatArrayOf(-half, WALL_H, -half, half, WALL_H, -half, half, WALL_H, half, -half, WALL_H, half),
            floatArrayOf(0.94f, 0.95f, 0.96f), 1f,
        )
        // simple bench
        b.box(0f, 0.45f, -2.4f, 3.4f, 0.08f, 0.8f, floatArrayOf(0.80f, 0.78f, 0.74f))
        b.box(-1.5f, 0.22f, -2.4f, 0.08f, 0.45f, 0.7f, floatArrayOf(0.5f, 0.5f, 0.52f))
        b.box(1.5f, 0.22f, -2.4f, 0.08f, 0.45f, 0.7f, floatArrayOf(0.5f, 0.5f, 0.52f))
        return EnvScene(b.toFloatArray(), FloatArray(0), 0.85f, 0.87f, 0.90f, floatArrayOf(1f, 1f, 1f))
    }

    /** Space station: dark metal deck, ring ribs, star field through the viewport. */
    private fun spaceStation(): EnvScene {
        val b = Buf()
        b.floorGrid(floatArrayOf(0.10f, 0.11f, 0.13f), 10, ROOM, floatArrayOf(0.08f, 0.09f, 0.11f))
        val hull = floatArrayOf(0.07f, 0.08f, 0.10f)
        val half = ROOM / 2
        b.wallQuad(-half, -half, half, -half, 0f, WALL_H, hull, 0.8f)
        b.wallQuad(half, half, -half, half, 0f, WALL_H, hull, 0.45f)
        b.wallQuad(-half, half, -half, -half, 0f, WALL_H, hull, 0.65f)
        b.wallQuad(half, -half, half, half, 0f, WALL_H, hull, 0.65f)
        // hull ribs
        val rib = floatArrayOf(0.16f, 0.17f, 0.20f)
        for (i in -2..2) {
            b.box(i * 2.2f, WALL_H / 2, -half + 0.12f, 0.25f, WALL_H, 0.18f, rib)
            b.box(-half + 0.12f, WALL_H / 2, i * 2.2f, 0.18f, WALL_H, 0.25f, rib)
            b.box(half - 0.12f, WALL_H / 2, i * 2.2f, 0.18f, WALL_H, 0.25f, rib)
        }
        // orange console strips
        val amber = floatArrayOf(1.0f, 0.55f, 0.1f)
        b.box(0f, 1.15f, -half + 0.2f, 5f, 0.08f, 0.1f, amber)
        b.box(-half + 0.2f, 1.6f, 0f, 0.1f, 0.08f, 5f, amber)
        // ceiling with centre light
        b.quad(
            floatArrayOf(-half, WALL_H, -half, half, WALL_H, -half, half, WALL_H, half, -half, WALL_H, half),
            floatArrayOf(0.05f, 0.06f, 0.08f), 1f,
        )
        b.box(0f, WALL_H - 0.05f, -1f, 3f, 0.06f, 0.6f, floatArrayOf(0.85f, 0.9f, 1f))
        // star field: points scattered on a 40 m sphere shell
        val rng = java.util.Random(42)
        val stars = FloatArray(450 * 6)
        for (i in 0 until 450) {
            val u = rng.nextFloat() * 2f - 1f
            val phi = rng.nextFloat() * Math.PI.toFloat() * 2f
            val rr = 38f + rng.nextFloat() * 4f
            val s = kotlin.math.sqrt(1f - u * u)
            stars[i * 6] = rr * s * kotlin.math.cos(phi)
            stars[i * 6 + 1] = rr * u * 0.6f + 6f
            stars[i * 6 + 2] = rr * s * kotlin.math.sin(phi)
            val tw = 0.55f + rng.nextFloat() * 0.45f
            stars[i * 6 + 3] = tw
            stars[i * 6 + 4] = tw
            stars[i * 6 + 5] = tw
        }
        return EnvScene(b.toFloatArray(), stars, 0.005f, 0.006f, 0.012f, floatArrayOf(1f, 1f, 1f))
    }

    /** Dark cinema: acoustic panels, dim red aisle lights, near-black walls. */
    private fun cinemaRoom(): EnvScene {
        val b = Buf()
        b.floorGrid(floatArrayOf(0.05f, 0.03f, 0.04f), 6, ROOM, floatArrayOf(0.06f, 0.04f, 0.05f))
        val wall = floatArrayOf(0.045f, 0.03f, 0.04f)
        val half = ROOM / 2
        b.wallQuad(-half, -half, half, -half, 0f, WALL_H, wall, 0.7f)
        b.wallQuad(half, half, -half, half, 0f, WALL_H, wall, 0.4f)
        b.wallQuad(-half, half, -half, -half, 0f, WALL_H, wall, 0.55f)
        b.wallQuad(half, -half, half, half, 0f, WALL_H, wall, 0.55f)
        // acoustic panel columns
        val panel = floatArrayOf(0.09f, 0.05f, 0.06f)
        for (i in -2..2) {
            b.box(i * 2.4f, 1.8f, -half + 0.15f, 1.6f, 3f, 0.1f, panel)
        }
        // aisle lights
        val red = floatArrayOf(1.0f, 0.12f, 0.2f)
        b.box(-3.6f, 0.02f, 0f, 0.1f, 0.04f, ROOM - 2f, red)
        b.box(3.6f, 0.02f, 0f, 0.1f, 0.04f, ROOM - 2f, red)
        // ceiling
        b.quad(
            floatArrayOf(-half, WALL_H, -half, half, WALL_H, -half, half, WALL_H, half, -half, WALL_H, half),
            floatArrayOf(0.03f, 0.02f, 0.03f), 1f,
        )
        // seating blocks behind the user
        val seat = floatArrayOf(0.12f, 0.05f, 0.08f)
        for (i in -1..1) {
            b.box(i * 2.2f, 0.4f, 3.2f, 1.8f, 0.8f, 1.4f, seat)
        }
        return EnvScene(b.toFloatArray(), FloatArray(0), 0.015f, 0.008f, 0.012f, floatArrayOf(1f, 1f, 1f))
    }

    /** Bounds helper used by tests: min/max of a triangle soup on each axis. */
    fun bounds(triangles: FloatArray): FloatArray {
        require(triangles.size % 6 == 0) { "not a triangle soup" }
        val min = floatArrayOf(Float.MAX_VALUE, Float.MAX_VALUE, Float.MAX_VALUE)
        val max = floatArrayOf(-Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE)
        var i = 0
        while (i < triangles.size) {
            for (a in 0 until 3) {
                min[a] = kotlin.math.min(min[a], triangles[i + a])
                max[a] = kotlin.math.max(max[a], triangles[i + a])
            }
            i += 6
        }
        return floatArrayOf(min[0], min[1], min[2], max[0], max[1], max[2])
    }
}
