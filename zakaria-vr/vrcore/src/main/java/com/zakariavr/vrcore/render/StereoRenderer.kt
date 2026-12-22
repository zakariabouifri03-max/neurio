package com.zakariavr.vrcore.render

import android.opengl.GLES20
import com.zakariavr.vrcore.math.Mat4
import com.zakariavr.vrcore.math.Quat
import com.zakariavr.vrcore.math.Vec3
import com.zakariavr.vrcore.perf.FrameStats
import com.zakariavr.vrcore.tracking.HeadFusion
import com.zakariavr.vrcore.workspace.ScreenSpec
import com.zakariavr.vrcore.workspace.ScreenSource
import com.zakariavr.vrcore.workspace.Workspace
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.ConcurrentLinkedQueue
import javax.microedition.khronos.egl.EGLConfig
import javax.microedition.khronos.opengles.GL10

/**
 * The stereoscopic renderer.
 *
 * Pass 1: both eyes are rendered side-by-side into an off-screen FBO
 *         (environment + floating screens, depth tested, asymmetric-free
 *         per-eye view with IPD translation).
 * Pass 2: two distortion meshes warp the FBO halves onto the display using
 *         the Cardboard-style polynomial (k1/k2), covering the full panel.
 *
 * Head orientation comes from [HeadFusion] (rotation-vector + gyro + recenter
 * + prediction). Screen sources push frames through [ScreenTexture] objects;
 * arbitrary GL work is marshalled through [queueGl].
 */
class StereoRenderer(
    private val headFusion: HeadFusion,
) : android.opengl.GLSurfaceView.Renderer {

    // ------------------------------------------------------------- settings

    /** Inter-pupillary distance in metres. */
    @Volatile var ipdMeters = 0.063f

    /** Vertical field of view in degrees (rendered FOV of one eye). */
    @Volatile var fovYDegrees = 88f

    /** Lens distortion strength multiplier (0 = off). */
    @Volatile var distortionStrength = 1f

    /** Base k1/k2 (Cardboard-v1-like defaults, scaled by strength). */
    @Volatile var distortionK1 = 0.32f
    @Volatile var distortionK2 = 0.42f

    /** Draw the gaze reticle. */
    @Volatile var showReticle = true

    /** Frame statistics for the HUD/telemetry. */
    val frameStats = FrameStats()

    /** Active workspace (replace the whole reference to publish changes). */
    @Volatile
    var workspace: Workspace = Workspace.singleMonitor()

    /** Environment id: workstation | gaming | office | space | cinema. */
    @Volatile
    var environmentId: String = "workstation"

    /** Per-screen textures, keyed by screen id. */
    private val textures = ConcurrentHashMap<Int, ScreenTexture>()

    /** GL-thread task queue (drained at the start of each frame). */
    private val glTasks = ConcurrentLinkedQueue<() -> Unit>()

    /** Screen id currently under the gaze ray (-1 = none), read by input code. */
    @Volatile
    var hoveredScreenId: Int = -1
        private set

    /** UV hit inside the hovered screen (0..1), for touchpad-style pointers. */
    @Volatile
    var hoveredU = 0f

    @Volatile
    var hoveredV = 0f

    // -------------------------------------------------------- GL resources

    private var colorProgram = 0
    private var texProgram = 0
    private var oesProgram = 0
    private var distProgram = 0

    private var envVbo = 0
    private var envStarsVbo = 0
    private var envStarCount = 0
    private var envTriCount = 0
    private var clearR = 0.02f
    private var clearG = 0.03f
    private var clearB = 0.05f
    private var builtEnvId: String? = null

    private var fboId = 0
    private var fboTex = 0
    private var fboDepth = 0
    private var fboW = 0
    private var fboH = 0

    private data class ScreenGl(
        val vbo: Int,
        val ibo: Int,
        val indexCount: Int,
        val signature: String,
    )

    private val screenGl = HashMap<Int, ScreenGl>()

    private data class DistGl(val vbo: Int, val tbo: Int, val ibo: Int, val count: Int, val k1: Float, val k2: Float)

    private var distLeft: DistGl? = null
    private var distRight: DistGl? = null

    private val projScratch = FloatArray(16)

    fun queueGl(task: () -> Unit) {
        glTasks.add(task)
    }

    fun attachTexture(screenId: Int, texture: ScreenTexture?) {
        queueGl {
            if (texture == null) {
                textures.remove(screenId)?.glDelete()
            } else {
                textures[screenId] = texture
                texture.glCreate()
            }
        }
    }

    // ---------------------------------------------------------- callbacks

    /** One-line GL diagnostics for the HUD (set on the GL thread). */
    @Volatile
    var glDiagnostics: String = "GL: starting…"

    /** True once the GL surface callback has run (HUD watchdog watches this). */
    @Volatile
    var surfaceReady = false

    override fun onSurfaceCreated(gl: GL10?, config: EGLConfig?) {
        surfaceReady = true
        glDiagnostics = "GL: " + (GLES20.glGetString(GLES20.GL_RENDERER) ?: "?") +
            " / " + (GLES20.glGetString(GLES20.GL_VENDOR) ?: "?")
        GLES20.glClearColor(0.02f, 0.02f, 0.04f, 1f)
        GLES20.glEnable(GLES20.GL_DEPTH_TEST)
        GLES20.glDepthFunc(GLES20.GL_LEQUAL)

        colorProgram = GlToolkit.compileProgram(COLOR_VS, COLOR_FS)
        texProgram = GlToolkit.compileProgram(TEX_VS, TEX_FS)
        oesProgram = GlToolkit.compileProgram(TEX_VS, OES_FS)
        distProgram = GlToolkit.compileProgram(DIST_VS, DIST_FS)

        builtEnvId = null
        screenGl.clear()
        distLeft = null
        distRight = null
        textures.values.forEach { it.glCreate() }
    }

    override fun onSurfaceChanged(gl: GL10?, width: Int, height: Int) {
        ensureFbo(width, height)
    }

    override fun onDrawFrame(gl: GL10?) {
        var task = glTasks.poll()
        while (task != null) {
            try {
                task()
            } catch (t: Throwable) {
                android.util.Log.e("ZvGl", "GL task failed", t)
            }
            task = glTasks.poll()
        }
        frameStats.onFrame(System.nanoTime())
        textures.values.forEach { it.glUpdate() }

        val rawPose = headFusion.orientation()
        // A corrupt sensor value (NaN/Inf) would clip every vertex to nothing
        // and black out the panel with no GL error — fall back to identity.
        val pose = if (
            rawPose.x.isFinite() && rawPose.y.isFinite() &&
            rawPose.z.isFinite() && rawPose.w.isFinite()
        ) rawPose.normalized() else Quat.IDENTITY
        val viewBase = pose.conjugate().toMat4()          // world -> camera
        val ipd = ipdMeters
        val aspect = (fboW / 2f) / fboH.toFloat()
        val proj = Mat4.perspective(
            Math.toRadians(fovYDegrees.toDouble()).toFloat(),
            aspect, 0.05f, 120f,
        )
        System.arraycopy(proj.m, 0, projScratch, 0, 16)

        // ---- pass 1: scene into FBO ----
        ensureEnvironment()
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, fboId)
        GLES20.glViewport(0, 0, fboW, fboH)
        GLES20.glClearColor(clearR, clearG, clearB, 1f)
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT or GLES20.GL_DEPTH_BUFFER_BIT)

        for (eye in 0..1) {
            if (eye == 0) GLES20.glViewport(0, 0, fboW / 2, fboH)
            else GLES20.glViewport(fboW / 2, 0, fboW / 2, fboH)
            val eyeShift = if (eye == 0) ipd / 2f else -ipd / 2f
            val view = viewBase * Mat4.translation(eyeShift, 0f, 0f)
            val mvpScratch = proj * view
            drawEnvironment(mvpScratch)
            drawScreens(mvpScratch)
            if (showReticle) drawReticle(mvpScratch, pose)
        }

        // ---- pass 2: distortion to the panel ----
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0)
        GLES20.glViewport(0, 0, fboW, fboH)
        GLES20.glDisable(GLES20.GL_DEPTH_TEST)
        GLES20.glClearColor(0f, 0f, 0f, 1f)
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT)
        ensureDistortion()
        // Each eye's warp quad is fullscreen; scissor it to its panel half
        // so the right eye cannot overwrite the left (side-by-side stereo).
        GLES20.glEnable(GLES20.GL_SCISSOR_TEST)
        GLES20.glScissor(0, 0, fboW / 2, fboH)
        drawDistortion(0, 0f)
        GLES20.glScissor(fboW / 2, 0, fboW - fboW / 2, fboH)
        drawDistortion(1, 0.5f)
        GLES20.glDisable(GLES20.GL_SCISSOR_TEST)
        GLES20.glEnable(GLES20.GL_DEPTH_TEST)

        updateHover(pose)

        // diagnostics (cheap; HUD shows the last values)
        val err = GLES20.glGetError()
        if (err != GLES20.GL_NO_ERROR || diagFrame % 30 == 0) {
            glDiagnostics = buildString {
                append((GLES20.glGetString(GLES20.GL_RENDERER) ?: "?"))
                append(" · fbo ").append(fboW).append('x').append(fboH)
                append(" · env ").append(envTriCount)
                append(" · scr ").append(workspace.screens.size)
                append(" · err0x").append(Integer.toHexString(err))
            }
        }
        diagFrame++
    }

    private var diagFrame = 0

    // ------------------------------------------------------------ pass 1

    private fun ensureEnvironment() {
        if (builtEnvId == environmentId) return
        if (envVbo != 0) GlToolkit.deleteBuffer(envVbo)
        if (envStarsVbo != 0) GlToolkit.deleteBuffer(envStarsVbo)
        val scene = EnvironmentGeometry.build(environmentId)
        envVbo = GlToolkit.createBuffer(GLES20.GL_ARRAY_BUFFER, scene.triangles)
        envStarCount = scene.points.size / 6
        envTriCount = scene.triangles.size / 6
        clearR = scene.clearR; clearG = scene.clearG; clearB = scene.clearB
        envStarsVbo = if (envStarCount > 0) {
            GlToolkit.createBuffer(GLES20.GL_ARRAY_BUFFER, scene.points)
        } else 0
        builtEnvId = environmentId
        android.util.Log.i("ZvGl", "environment '$environmentId' built " +
            "${scene.triangles.size / 6} tris, $envStarCount stars")
    }

    private fun drawEnvironment(mvp: Mat4) {
        GLES20.glUseProgram(colorProgram)
        val uMvp = GLES20.glGetUniformLocation(colorProgram, "uMvp")
        GLES20.glUniformMatrix4fv(uMvp, 1, false, mvp.m, 0)
        val aPos = GLES20.glGetAttribLocation(colorProgram, "aPos")
        val aColor = GLES20.glGetAttribLocation(colorProgram, "aColor")
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, envVbo)
        GLES20.glEnableVertexAttribArray(aPos)
        GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, 24, 0)
        GLES20.glEnableVertexAttribArray(aColor)
        GLES20.glVertexAttribPointer(aColor, 3, GLES20.GL_FLOAT, false, 24, 12)
        GLES20.glDrawArrays(GLES20.GL_TRIANGLES, 0, envTriCount)
        GLES20.glDisableVertexAttribArray(aPos)
        GLES20.glDisableVertexAttribArray(aColor)
        if (envStarsVbo != 0 && envStarCount > 0) {
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, envStarsVbo)
            GLES20.glEnableVertexAttribArray(aPos)
            GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, 24, 0)
            GLES20.glEnableVertexAttribArray(aColor)
            GLES20.glVertexAttribPointer(aColor, 3, GLES20.GL_FLOAT, false, 24, 12)
            GLES20.glDrawArrays(GLES20.GL_POINTS, 0, envStarCount)
            GLES20.glDisableVertexAttribArray(aPos)
            GLES20.glDisableVertexAttribArray(aColor)
        }
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, 0)
    }

    private fun drawScreens(mvpBase: Mat4) {
        val ws = workspace
        for (spec in ws.screens) {
            if (spec.minimized) continue
            val gl = ensureScreenGl(spec) ?: continue
            val tex = textures[spec.id] ?: continue
            val model = Mat4(
                ScreenGeometry.modelMatrix(spec.yawDeg, spec.pitchDeg, spec.rotationDeg, spec.distanceM),
            )
            val mvp = mvpBase * model
            val program = if (tex.isExternal) oesProgram else texProgram
            GLES20.glUseProgram(program)
            GLES20.glUniformMatrix4fv(
                GLES20.glGetUniformLocation(program, "uMvp"), 1, false, mvp.m, 0,
            )
            GLES20.glUniformMatrix4fv(
                GLES20.glGetUniformLocation(program, "uTexMatrix"), 1, false, tex.texMatrix(), 0,
            )
            val hovered = spec.id == hoveredScreenId
            GLES20.glUniform1f(GLES20.glGetUniformLocation(program, "uBright"), if (hovered) 1.25f else 1f)
            tex.glBind()
            val aPos = GLES20.glGetAttribLocation(program, "aPos")
            val aUv = GLES20.glGetAttribLocation(program, "aUv")
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, gl.vbo)
            GLES20.glEnableVertexAttribArray(aPos)
            GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, 20, 0)
            GLES20.glEnableVertexAttribArray(aUv)
            GLES20.glVertexAttribPointer(aUv, 2, GLES20.GL_FLOAT, false, 20, 12)
            GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, gl.ibo)
            GLES20.glDrawElements(GLES20.GL_TRIANGLES, gl.indexCount, GLES20.GL_SHORT, 0)
            GLES20.glDisableVertexAttribArray(aPos)
            GLES20.glDisableVertexAttribArray(aUv)
            GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, 0)
            GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, 0)
        }
    }

    private fun ensureScreenGl(spec: ScreenSpec): ScreenGl? {
        val sig = "${spec.widthM}x${spec.heightM}c${spec.curvature}"
        val existing = screenGl[spec.id]
        if (existing != null && existing.signature == sig) return existing
        if (existing != null) {
            GlToolkit.deleteBuffer(existing.vbo)
            GlToolkit.deleteBuffer(existing.ibo)
        }
        val verts = ScreenGeometry.build(spec.widthM, spec.heightM, spec.curvature)
        val idx = ScreenGeometry.indices(18, 10)
        val gl = ScreenGl(
            vbo = GlToolkit.createBuffer(GLES20.GL_ARRAY_BUFFER, verts),
            ibo = GlToolkit.createIndexBuffer(idx),
            indexCount = idx.size,
            signature = sig,
        )
        screenGl[spec.id] = gl
        return gl
    }

    private var reticleVbo = 0
    private var reticleIbo = 0

    private fun drawReticle(mvpBase: Mat4, pose: Quat) {
        // reticle floats 1.6 m ahead along the gaze direction
        val forward = pose.rotate(Vec3.FORWARD) * 1.6f
        val size = 0.018f
        val right = pose.rotate(Vec3(1f, 0f, 0f)) * size
        val up = pose.rotate(Vec3(0f, 1f, 0f)) * size
        val c = forward
        val verts = floatArrayOf(
            c.x - right.x - up.x, c.y - right.y - up.y, c.z - right.z - up.z, 0.15f, 0.95f, 1f,
            c.x + right.x - up.x, c.y + right.y - up.y, c.z + right.z - up.z, 0.15f, 0.95f, 1f,
            c.x + right.x + up.x, c.y + right.y + up.y, c.z + right.z + up.z, 0.15f, 0.95f, 1f,
            c.x - right.x + up.x, c.y - right.y + up.y, c.z - right.z + up.z, 0.15f, 0.95f, 1f,
        )
        if (reticleVbo == 0) {
            val ids = IntArray(2)
            GLES20.glGenBuffers(2, ids, 0)
            reticleVbo = ids[0]
            reticleIbo = ids[1]
            GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, reticleIbo)
            GLES20.glBufferData(
                GLES20.GL_ELEMENT_ARRAY_BUFFER, 12,
                java.nio.ShortBuffer.wrap(shortArrayOf(0, 1, 2, 0, 2, 3)),
                GLES20.GL_STATIC_DRAW,
            )
            GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, 0)
        }
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, reticleVbo)
        GLES20.glBufferData(GLES20.GL_ARRAY_BUFFER, verts.size * 4, java.nio.FloatBuffer.wrap(verts), GLES20.GL_DYNAMIC_DRAW)
        GLES20.glUseProgram(colorProgram)
        GLES20.glUniformMatrix4fv(
            GLES20.glGetUniformLocation(colorProgram, "uMvp"), 1, false, mvpBase.m, 0,
        )
        val aPos = GLES20.glGetAttribLocation(colorProgram, "aPos")
        val aColor = GLES20.glGetAttribLocation(colorProgram, "aColor")
        GLES20.glEnableVertexAttribArray(aPos)
        GLES20.glVertexAttribPointer(aPos, 3, GLES20.GL_FLOAT, false, 24, 0)
        GLES20.glEnableVertexAttribArray(aColor)
        GLES20.glVertexAttribPointer(aColor, 3, GLES20.GL_FLOAT, false, 24, 12)
        GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, reticleIbo)
        GLES20.glDisable(GLES20.GL_DEPTH_TEST)
        GLES20.glDrawElements(GLES20.GL_TRIANGLES, 6, GLES20.GL_SHORT, 0)
        GLES20.glEnable(GLES20.GL_DEPTH_TEST)
        GLES20.glDisableVertexAttribArray(aPos)
        GLES20.glDisableVertexAttribArray(aColor)
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, 0)
        GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, 0)
    }

    // ------------------------------------------------------------ pass 2

    private fun ensureFbo(width: Int, height: Int) {
        if (fboId != 0 && width == fboW && height == fboH) return
        if (fboId != 0) {
            GLES20.glDeleteFramebuffers(1, intArrayOf(fboId), 0)
            GlToolkit.deleteTexture(fboTex)
            GLES20.glDeleteRenderbuffers(1, intArrayOf(fboDepth), 0)
        }
        fboW = width.coerceAtLeast(2)
        fboH = height.coerceAtLeast(2)
        fboTex = GlToolkit.createTexture2D()
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, fboTex)
        GLES20.glTexImage2D(
            GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, fboW, fboH, 0,
            GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null,
        )
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, 0)
        fboDepth = 0
        val rb = IntArray(1)
        GLES20.glGenRenderbuffers(1, rb, 0)
        fboDepth = rb[0]
        GLES20.glBindRenderbuffer(GLES20.GL_RENDERBUFFER, fboDepth)
        GLES20.glRenderbufferStorage(GLES20.GL_RENDERBUFFER, GLES20.GL_DEPTH_COMPONENT16, fboW, fboH)
        GLES20.glBindRenderbuffer(GLES20.GL_RENDERBUFFER, 0)
        val fb = IntArray(1)
        GLES20.glGenFramebuffers(1, fb, 0)
        fboId = fb[0]
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, fboId)
        GLES20.glFramebufferTexture2D(
            GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0,
            GLES20.GL_TEXTURE_2D, fboTex, 0,
        )
        GLES20.glFramebufferRenderbuffer(
            GLES20.GL_FRAMEBUFFER, GLES20.GL_DEPTH_ATTACHMENT,
            GLES20.GL_RENDERBUFFER, fboDepth,
        )
        val status = GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER)
        if (status != GLES20.GL_FRAMEBUFFER_COMPLETE) {
            // An incomplete FBO silently swallows every draw → pure black VR.
            // Fail loudly so CrashGuard shows the reason on screen.
            throw IllegalStateException(
                "FBO incomplete: 0x${Integer.toHexString(status)} (${fboW}x${fboH})",
            )
        }
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0)
        distLeft = null
        distRight = null
    }

    private fun ensureDistortion() {
        val k1 = distortionK1 * distortionStrength
        val k2 = distortionK2 * distortionStrength
        if (distLeft != null && distLeft!!.k1 == k1 && distLeft!!.k2 == k2) return
        distLeft?.let {
            GlToolkit.deleteBuffer(it.vbo); GlToolkit.deleteBuffer(it.tbo); GlToolkit.deleteBuffer(it.ibo)
        }
        distRight?.let {
            GlToolkit.deleteBuffer(it.vbo); GlToolkit.deleteBuffer(it.tbo); GlToolkit.deleteBuffer(it.ibo)
        }
        val mesh = DistortionMesh(k1, k2, 33)
        distLeft = makeDistGl(mesh)
        distRight = makeDistGl(mesh)
    }

    private fun makeDistGl(mesh: DistortionMesh): DistGl = DistGl(
        vbo = GlToolkit.createBuffer(GLES20.GL_ARRAY_BUFFER, mesh.positions()),
        tbo = GlToolkit.createBuffer(GLES20.GL_ARRAY_BUFFER, mesh.texCoords()),
        ibo = GlToolkit.createIndexBuffer(mesh.indices()),
        count = mesh.indexCount(),
        k1 = mesh.k1,
        k2 = mesh.k2,
    )

    private fun drawDistortion(eye: Int, xOffset: Float) {
        val gl = if (eye == 0) distLeft ?: return else distRight ?: return
        GLES20.glUseProgram(distProgram)
        GLES20.glActiveTexture(GLES20.GL_TEXTURE0)
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, fboTex)
        GLES20.glUniform1i(GLES20.glGetUniformLocation(distProgram, "uFbo"), 0)
        // map mesh uv [0,1] to the eye's half of the FBO
        GLES20.glUniform4f(
            GLES20.glGetUniformLocation(distProgram, "uEyeMap"),
            0.5f, 1f, xOffset, 0f,
        )
        val aPos = GLES20.glGetAttribLocation(distProgram, "aPos")
        val aUv = GLES20.glGetAttribLocation(distProgram, "aUv")
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, gl.vbo)
        GLES20.glEnableVertexAttribArray(aPos)
        GLES20.glVertexAttribPointer(aPos, 2, GLES20.GL_FLOAT, false, 8, 0)
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, gl.tbo)
        GLES20.glEnableVertexAttribArray(aUv)
        GLES20.glVertexAttribPointer(aUv, 2, GLES20.GL_FLOAT, false, 8, 0)
        GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, gl.ibo)
        GLES20.glDrawElements(GLES20.GL_TRIANGLES, gl.count, GLES20.GL_SHORT, 0)
        GLES20.glDisableVertexAttribArray(aPos)
        GLES20.glDisableVertexAttribArray(aUv)
        GLES20.glBindBuffer(GLES20.GL_ARRAY_BUFFER, 0)
        GLES20.glBindBuffer(GLES20.GL_ELEMENT_ARRAY_BUFFER, 0)
    }

    // -------------------------------------------------------------- input

    /** Recompute the gazed screen from the current pose (called each frame). */
    private fun updateHover(pose: Quat) {
        val hit = pickScreen(pose.rotate(Vec3.FORWARD), pose)
        hoveredScreenId = hit?.first ?: -1
        if (hit != null) {
            hoveredU = hit.second
            hoveredV = hit.third
        }
    }

    data class PickResult(val screenId: Int, val u: Float, val v: Float)

    /**
     * Cast the gaze ray (world space, direction [dirWorld]) against every
     * visible screen. Returns screen id + local UV.
     */
    fun pickScreen(dirWorld: Vec3, pose: Quat): Triple<Int, Float, Float>? {
        val ws = workspace
        var best: Triple<Int, Float, Float>? = null
        var bestT = Float.MAX_VALUE
        // ray origin is the head (origin in 3DoF)
        val originWorld = Vec3.ZERO
        for (spec in ws.screens) {
            if (spec.minimized) continue
            val model = Mat4(
                ScreenGeometry.modelMatrix(spec.yawDeg, spec.pitchDeg, spec.rotationDeg, spec.distanceM),
            )
            val inv = model.invert()
            val oLocal = inv.transform(originWorld)
            val dLocal = inv.transform(dirWorld) - oLocal
            val hit = ScreenGeometry.rayIntersect(
                oLocal, dLocal.normalized(), spec.widthM, spec.heightM, spec.curvature,
            ) ?: continue
            // distance along the world ray
            val t = (model.transformPoint(hit) - originWorld).dot(dirWorld)
            if (t in 1e-3f..bestT) {
                bestT = t
                val u = (hit.x / spec.widthM + 0.5f).coerceIn(0f, 1f)
                val v = (0.5f - hit.y / spec.heightM).coerceIn(0f, 1f)
                best = Triple(spec.id, u, v)
            }
        }
        return best
    }

    // ------------------------------------------------------------ shaders

    companion object {
        private const val GL_SCISSOR_TEST = 0x0C11

        private const val COLOR_VS = """
            attribute vec3 aPos;
            attribute vec3 aColor;
            uniform mat4 uMvp;
            varying vec3 vColor;
            void main() {
              gl_Position = uMvp * vec4(aPos, 1.0);
              vColor = aColor;
            }
        """

        private const val COLOR_FS = """
            precision mediump float;
            varying vec3 vColor;
            void main() {
              gl_FragColor = vec4(vColor, 1.0);
            }
        """

        private const val TEX_VS = """
            attribute vec3 aPos;
            attribute vec2 aUv;
            uniform mat4 uMvp;
            uniform mat4 uTexMatrix;
            varying vec2 vUv;
            void main() {
              gl_Position = uMvp * vec4(aPos, 1.0);
              vUv = (uTexMatrix * vec4(aUv, 0.0, 1.0)).xy;
            }
        """

        private const val TEX_FS = """
            precision mediump float;
            uniform sampler2D uTex;
            uniform float uBright;
            varying vec2 vUv;
            void main() {
              gl_FragColor = vec4(texture2D(uTex, vUv).rgb * uBright, 1.0);
            }
        """

        private const val OES_FS = """
            #extension GL_OES_EGL_image_external : require
            precision mediump float;
            uniform samplerExternalOES uTex;
            uniform float uBright;
            varying vec2 vUv;
            void main() {
              gl_FragColor = vec4(texture2D(uTex, vUv).rgb * uBright, 1.0);
            }
        """

        private const val DIST_VS = """
            attribute vec2 aPos;
            attribute vec2 aUv;
            uniform vec4 uEyeMap;   // scaleX, scaleY, offX, offY
            varying vec2 vUv;
            void main() {
              gl_Position = vec4(aPos, 0.0, 1.0);
              vUv = aUv * uEyeMap.xy + uEyeMap.zw;
            }
        """

        private const val DIST_FS = """
            precision mediump float;
            uniform sampler2D uFbo;
            varying vec2 vUv;
            void main() {
              gl_FragColor = texture2D(uFbo, vUv);
            }
        """
    }
}
