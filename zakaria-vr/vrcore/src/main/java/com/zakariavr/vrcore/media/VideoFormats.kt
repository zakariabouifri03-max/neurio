package com.zakariavr.vrcore.media

/**
 * Video layout detection and screen mapping (pure Kotlin, unit tested).
 *
 * Filename tags follow the convention used by Cardboard-style players:
 * `_360`, `_180`, `_sbs`, `_tb` (top/bottom), `_mono`, plus automatic
 * detection from resolution for SBS (aspect ≥ 2.4 for "SBS full SBS",
 * ≥ 1.6 for "SBS half").
 */
object VideoFormats {

    enum class Projection { FLAT, EQUIRECT_360, EQUIRECT_180 }
    enum class StereoLayout { MONO, SBS, TOP_BOTTOM }

    data class Format(
        val projection: Projection = Projection.FLAT,
        val stereo: StereoLayout = StereoLayout.MONO,
    )

    /** Detect the format from a file name; falls back to [fromResolution]. */
    fun fromName(name: String, width: Int = 0, height: Int = 0): Format {
        val n = name.lowercase()
        val proj = when {
            "_360" in n || "360" in n && "vr" in n -> Projection.EQUIRECT_360
            "_180" in n -> Projection.EQUIRECT_180
            else -> Projection.FLAT
        }
        val stereo = when {
            "_sbs" in n -> StereoLayout.SBS
            "_tb" in n || "_ou" in n -> StereoLayout.TOP_BOTTOM
            else -> if (proj != Projection.FLAT) StereoLayout.MONO else fromResolution(width, height).stereo
        }
        return Format(proj, stereo)
    }

    /** Aspect-ratio based SBS guess (width/height ≥ 1.6 when SBS side-by-side). */
    fun fromResolution(width: Int, height: Int): Format {
        if (width <= 0 || height <= 0) return Format()
        val aspect = width.toFloat() / height
        return when {
            aspect >= 3.0f -> Format(Projection.FLAT, StereoLayout.SBS)      // full-SBS
            aspect >= 1.9f && aspect <= 2.15f -> Format(Projection.FLAT, StereoLayout.SBS)
            else -> Format()
        }
    }

    /** Crop UV rect (u0, v0, u1, v1) of the LEFT eye for a texture of [Format]. */
    fun leftEyeUv(f: Format): FloatArray = when (f.stereo) {
        StereoLayout.MONO -> floatArrayOf(0f, 0f, 1f, 1f)
        StereoLayout.SBS -> floatArrayOf(0f, 0f, 0.5f, 1f)
        StereoLayout.TOP_BOTTOM -> floatArrayOf(0f, 0.5f, 1f, 1f)
    }

    /** Right-eye crop rect. */
    fun rightEyeUv(f: Format): FloatArray = when (f.stereo) {
        StereoLayout.MONO -> floatArrayOf(0f, 0f, 1f, 1f)
        StereoLayout.SBS -> floatArrayOf(0.5f, 0f, 1f, 1f)
        StereoLayout.TOP_BOTTOM -> floatArrayOf(0f, 0f, 1f, 0.5f)
    }

    /** True when the content should be mapped onto a sphere/panorama surface. */
    fun isSpherical(f: Format): Boolean = f.projection != Projection.FLAT

    /** Human-readable description for the UI. */
    fun describe(f: Format): String {
        val p = when (f.projection) {
            Projection.FLAT -> "flat"
            Projection.EQUIRECT_360 -> "360°"
            Projection.EQUIRECT_180 -> "180°"
        }
        val s = when (f.stereo) {
            StereoLayout.MONO -> "mono"
            StereoLayout.SBS -> "SBS 3D"
            StereoLayout.TOP_BOTTOM -> "top/bottom 3D"
        }
        return "$p · $s"
    }
}
