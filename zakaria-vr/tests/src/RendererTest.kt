package zvakaria.tests

import android.graphics.Bitmap
import com.zakariavr.vrcore.render.BitmapTexture
import com.zakariavr.vrcore.render.StereoRenderer
import com.zakariavr.vrcore.tracking.HeadFusion
import com.zakariavr.vrcore.workspace.Workspace
import zvakaria.gl.FakeGl

/**
 * End-to-end "does ENTER VR actually show a scene?" test: runs the REAL
 * StereoRenderer through onSurfaceCreated/onSurfaceChanged/onDrawFrame on a
 * software GL and asserts the default framebuffer (what the user sees) is
 * populated with bright content — the exact regression that produced the
 * black-screen bug.
 */
fun testStereoRenderer() {
    println("-- stereo renderer (software GL rasterizer) --")
    runRendererCase("landscape1600x720", 1600, 720, nanPose = false)
    runRendererCase("portrait720x1600", 720, 1600, nanPose = false)
    runRendererCase("nan-sensor-pose", 1600, 720, nanPose = true)
}

private fun runRendererCase(label: String, w: Int, h: Int, nanPose: Boolean) {
    FakeGl.reset()
    val fusion = HeadFusion()
    if (nanPose) {
        // a corrupt first sensor reading must never black out the scene
        fusion.onRotationVector(floatArrayOf(Float.NaN, 0f, 0f, 1f), 1_000_000L)
    }
    val r = StereoRenderer(fusion)
    r.workspace = Workspace.singleMonitor()
    r.environmentId = "workstation"
    r.onSurfaceCreated(null, null)
    check("$label: four programs linked", FakeGl.programs.size == 4 && FakeGl.programs.values.all { it.linked })

    r.onSurfaceChanged(null, w, h)

    val tex = BitmapTexture()
    tex.submit(Bitmap(64, 64))   // bright prompt card, like ScreenContentManager
    r.attachTexture(1, tex)

    repeat(3) { r.onDrawFrame(null) }

    val total = FakeGl.defaultW * FakeGl.defaultH
    check("$label: panel framebuffer sized", total == w * h, "${FakeGl.defaultW}x${FakeGl.defaultH}")

    // Bright content only: the environment's clear colour is near-black, so a
    // working scene must produce pixels far brighter than the clear.
    var bright = 0
    val px = FakeGl.defaultPx
    var i = 0
    while (i < px.size) {
        if (px[i] + px[i + 1] + px[i + 2] > 0.25f) bright++
        i += 3
    }
    val frac = bright.toFloat() / total.coerceAtLeast(1)
    check("$label: scene visible on panel", frac > 0.02f, "bright-fraction=$frac")

    // Both eyes' halves must carry content (per-eye viewports + scissored distortion).
    val halfW = FakeGl.defaultW / 2
    var left = 0; var right = 0
    var y = 0
    while (y < FakeGl.defaultH) {
        var x = 0
        while (x < FakeGl.defaultW) {
            val idx = (y * FakeGl.defaultW + x) * 3
            val s = px[idx] + px[idx + 1] + px[idx + 2]
            if (s > 0.25f) {
                if (x < halfW) left++ else right++
            }
            x++
        }
        y++
    }
    check("$label: left eye half lit", left > total / 400, "left=$left")
    check("$label: right eye half lit", right > total / 400, "right=$right")

    check("$label: triangles rasterized", FakeGl.triangles > 100, "${FakeGl.triangles}")
    check("$label: no GL errors", FakeGl.errors.isEmpty(), FakeGl.errors.joinToString { "0x" + it.toString(16) })
    check("$label: diagnostics report no GL error", r.glDiagnostics.contains("err0x0"), r.glDiagnostics)
}
