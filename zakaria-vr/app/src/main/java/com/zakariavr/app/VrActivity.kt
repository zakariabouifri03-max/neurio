package com.zakariavr.app

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import com.zakariavr.app.ui.Ui
import com.zakariavr.app.vr.ScreenContentManager
import com.zakariavr.vrcore.input.GazeDwell
import com.zakariavr.vrcore.math.Vec3
import com.zakariavr.vrcore.render.StereoRenderer
import com.zakariavr.vrcore.tracking.HeadTracker
import com.zakariavr.vrcore.workspace.ScreenSource
import com.zakariavr.vrcore.workspace.Workspace

/**
 * The VR experience: stereo GL view + head tracking + gaze/touch/gamepad
 * input + content sessions + an in-VR control menu (Android overlay panel).
 *
 * Input model:
 *  - tap on the screen       → click at the touch ray (select a screen)
 *  - hold tap (≥600 ms)      → recenter
 *  - gaze dwell              → click hovered screen (configurable time)
 *  - gamepad A / DPAD        → click / cycle screens, B → recenter,
 *                              START → menu, BACK → menu
 */
class VrActivity : Activity() {

    companion object {
        const val REQUEST_PICK_VIDEO = 42
        const val REQUEST_HAND_CAMERA = 43
    }

    private lateinit var glView: android.opengl.GLSurfaceView
    private lateinit var renderer: StereoRenderer
    private lateinit var tracker: HeadTracker
    private var contentManager: ScreenContentManager? = null

    private lateinit var root: FrameLayout
    private lateinit var hud: TextView
    private lateinit var menuPanel: LinearLayout
    private lateinit var webHost: FrameLayout
    private var menuVisible = false

    private lateinit var dwell: GazeDwell
    private val handler = Handler(Looper.getMainLooper())
    private var downAt = 0L
    private var downX = 0f
    private var downY = 0f
    private var handSession: com.zakariavr.app.vr.HandTrackingSession? = null

    private val cycleEnvs = listOf("workstation", "gaming", "office", "space", "cinema")
    private var presetIdx = 0

    // ------------------------------------------------------------- lifecycle

    private var crashOverlay: TextView? = null
    private var glErrorShown = false

    override fun onCreate(savedInstanceState: Bundle?) {
        CrashGuard.install(application)
        CrashGuard.track(this)
        super.onCreate(savedInstanceState)
        try {
            boot(savedInstanceState)
        } catch (t: Throwable) {
            android.util.Log.e("ZvCrash", "VrActivity.onCreate failed", t)
            setContentView(CrashGuard.errorView(this, t))
        }
    }

    private fun showGlError(error: Throwable) {
        if (glErrorShown) return
        glErrorShown = true
        android.util.Log.e("ZvCrash", "GL thread error", error)
        runOnUiThread {
            try {
                val overlay = crashOverlay ?: return@runOnUiThread
                overlay.visibility = View.VISIBLE
                overlay.text = buildString {
                    appendLine("ZAKARIA VR — ERROR — SCREENSHOT THIS RED SCREEN")
                    appendLine()
                    appendLine(error.toString())
                    error.stackTrace.take(30).forEach { appendLine("    at $it") }
                }
            } catch (_: Throwable) {
            }
        }
    }

    private var versionLabel = ""
    private var hudWarned = false

    private fun boot(savedInstanceState: Bundle?) {
        // never let the panel sleep while a VR session is active
        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        AppRuntime.init(application)
        val prefs = AppRuntime.prefs
        versionLabel = try {
            packageManager.getPackageInfo(packageName, 0).versionName ?: ""
        } catch (_: Throwable) {
            ""
        }

        tracker = HeadTracker(this)
        tracker.fusion.predictionMs = prefs.predictionMs
        tracker.start()

        renderer = StereoRenderer(tracker.fusion).also {
            it.ipdMeters = prefs.ipdMeters
            it.fovYDegrees = prefs.fovDegrees
            it.distortionStrength = prefs.distortionStrength
            it.showReticle = prefs.showReticle
            it.environmentId = prefs.environmentId
            it.workspace = AppRuntime.workspace
        }
        AppRuntime.renderer = renderer

        glView = android.opengl.GLSurfaceView(this)
        glView.setEGLContextClientVersion(2)
        glView.setEGLConfigChooser(8, 8, 8, 8, 16, 0)
        glView.preserveEGLContextOnPause = true
        glView.setRenderer(object : android.opengl.GLSurfaceView.Renderer {
            override fun onSurfaceCreated(gl: javax.microedition.khronos.opengles.GL10?, config: javax.microedition.khronos.egl.EGLConfig?) {
                try {
                    renderer.onSurfaceCreated(gl, config)
                } catch (t: Throwable) {
                    showGlError(t)
                }
            }

            override fun onSurfaceChanged(gl: javax.microedition.khronos.opengles.GL10?, width: Int, height: Int) {
                try {
                    renderer.onSurfaceChanged(gl, width, height)
                } catch (t: Throwable) {
                    showGlError(t)
                }
            }

            override fun onDrawFrame(gl: javax.microedition.khronos.opengles.GL10?) {
                try {
                    renderer.onDrawFrame(gl)
                } catch (t: Throwable) {
                    showGlError(t)
                }
            }
        })
        glView.renderMode = android.opengl.GLSurfaceView.RENDERMODE_CONTINUOUSLY

        root = FrameLayout(this)
        root.setBackgroundColor(Color.BLACK)
        root.addView(
            glView,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT,
            ),
        )

        // hidden host for the WebView that feeds the web screen
        webHost = FrameLayout(this)
        webHost.visibility = View.INVISIBLE
        webHost.layoutParams = FrameLayout.LayoutParams(1, 1)
        root.addView(webHost)

        // HUD (fps + gaze status) — top-left, subtle
        hud = TextView(this)
        hud.setTextColor(Color.parseColor("#80E8F4FF"))
        hud.textSize = 14f
        hud.setBackgroundColor(Color.parseColor("#66000000"))
        hud.setPadding(Ui.dp(10, this), Ui.dp(8, this), Ui.dp(10, this), Ui.dp(6, this))
        root.addView(
            hud,
            FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT),
        )

        crashOverlay = TextView(this).also {
            it.setTextColor(Color.WHITE)
            it.typeface = android.graphics.Typeface.MONOSPACE
            it.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14f)
            it.setBackgroundColor(Color.parseColor("#CC2200"))
            it.setPadding(Ui.dp(12, this), Ui.dp(12, this), Ui.dp(12, this), Ui.dp(12, this))
            it.visibility = View.GONE
            root.addView(
                it,
                FrameLayout.LayoutParams(
                    FrameLayout.LayoutParams.MATCH_PARENT,
                    FrameLayout.LayoutParams.MATCH_PARENT,
                ),
            )
        }

        menuPanel = try {
            buildMenu()
        } catch (t: Throwable) {
            android.util.Log.e("ZvCrash", "menu build failed", t)
            LinearLayout(this)
        }
        menuPanel.visibility = View.GONE
        root.addView(
            menuPanel,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.WRAP_CONTENT,
            ).apply { gravity = android.view.Gravity.CENTER },
        )

        setContentView(root)

        try {
            contentManager = ScreenContentManager(this, renderer, webHost)
            AppRuntime.contentManager = contentManager
            contentManager?.sync()
        } catch (t: Throwable) {
            // screens stay texture-less: the environment + reticle still render
            android.util.Log.e("ZvCrash", "content manager failed", t)
        }

        dwell = GazeDwell(dwellMs = prefs.dwellMs.toLong())
        dwell.listener = object : GazeDwell.Listener {
            override fun onDwellClick(targetId: Int) {
                onScreenClick(targetId)
            }

            override fun onHoverChanged(targetId: Int) = Unit
        }

        handler.postDelayed(dwellTick, 80)
        applyLiveSettings()
        maybeStartHandTracking()
    }

    /** Experimental pinch input — only when the user enabled it in settings. */
    private fun maybeStartHandTracking() {
        if (!AppRuntime.prefs.pinchTrackingEnabled) return
        if (com.zakariavr.app.vr.HandTrackingSession.hasPermission(this)) {
            startHandTracking()
        } else {
            requestPermissions(arrayOf(com.zakariavr.app.vr.HandTrackingSession.PERMISSION),
                REQUEST_HAND_CAMERA)
        }
    }

    private fun startHandTracking() {
        if (handSession != null) return
        handSession = com.zakariavr.app.vr.HandTrackingSession(
            this,
            onPinch = {
                // pinch rising edge = click on whatever the gaze is on
                onScreenClick(renderer.hoveredScreenId)
            },
            onStatus = { msg -> android.util.Log.i("ZvHand", msg) },
        ).also { it.start() }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>, grantResults: IntArray,
    ) {
        if (requestCode == REQUEST_HAND_CAMERA) {
            if (grantResults.isNotEmpty() &&
                grantResults[0] == android.content.pm.PackageManager.PERMISSION_GRANTED
            ) {
                startHandTracking()
            } else {
                AppRuntime.prefs.pinchTrackingEnabled = false
                Toast.makeText(this, "Camera denied — pinch tracking off", Toast.LENGTH_SHORT).show()
            }
        } else {
            super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        }
    }

    private fun applyLiveSettings() {
        val prefs = AppRuntime.prefs
        renderer.ipdMeters = prefs.ipdMeters
        renderer.fovYDegrees = prefs.fovDegrees
        renderer.distortionStrength = prefs.distortionStrength
        renderer.showReticle = prefs.showReticle
        renderer.environmentId = prefs.environmentId
        tracker.fusion.predictionMs = prefs.predictionMs
    }

    override fun onResume() {
        super.onResume()
        CrashGuard.track(this)
        applyLiveSettings()
        glView.onResume()
        contentManager?.sync()
        handler.postDelayed(dwellTick, 80)
    }

    override fun onPause() {
        handler.removeCallbacks(dwellTick)
        AppRuntime.prefs.lastSessionFps = renderer.frameStats.snapshot().fps
        AppRuntime.saveLayout()
        glView.onPause()
        tracker.stop()
        super.onPause()
    }

    override fun onDestroy() {
        handler.removeCallbacks(dwellTick)
        handSession?.stop()
        handSession = null
        contentManager?.shutdown()
        AppRuntime.contentManager = null
        AppRuntime.renderer = null
        tracker.stop()
        super.onDestroy()
    }

    // ---------------------------------------------------------------- input

    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                downAt = System.currentTimeMillis()
                downX = event.x
                downY = event.y
                return true
            }
            MotionEvent.ACTION_UP -> {
                val dt = System.currentTimeMillis() - downAt
                val moved = kotlin.math.hypot(event.x - downX, event.y - downY)
                when {
                    dt in 250..6000 && moved < Ui.dp(30, this) -> {
                        val id = rayPick(event.x, event.y)
                        if (id >= 0) onScreenClick(id)
                    }
                    dt >= 600 -> recenter()
                }
                return true
            }
        }
        return super.onTouchEvent(event)
    }

    private fun rayPick(x: Float, y: Float): Int {
        val w = root.width.toFloat().coerceAtLeast(1f)
        val h = root.height.toFloat().coerceAtLeast(1f)
        val ndcX = (x / w) * 2f - 1f
        val ndcY = 1f - (y / h) * 2f
        val fov = Math.toRadians(renderer.fovYDegrees.toDouble()).toFloat()
        val tanY = kotlin.math.tan(fov / 2f)
        val aspect = (w / 2f) / h          // per-eye aspect (stereo side-by-side)
        val tanX = tanY * aspect
        val dirCam = Vec3(ndcX * tanX, ndcY * tanY, -1f).normalized()
        val pose = tracker.fusion.orientation()
        val dirWorld = pose.rotate(dirCam)
        val hit = renderer.pickScreen(dirWorld, pose) ?: return -1
        return hit.first
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (event.action == KeyEvent.ACTION_DOWN) {
            when (event.keyCode) {
                KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER -> {
                    onScreenClick(renderer.hoveredScreenId)
                    return true
                }
                KeyEvent.KEYCODE_BUTTON_B, KeyEvent.KEYCODE_BACK -> {
                    if (event.keyCode == KeyEvent.KEYCODE_BUTTON_B) recenter() else toggleMenu()
                    return true
                }
                KeyEvent.KEYCODE_BUTTON_START, KeyEvent.KEYCODE_MENU -> {
                    toggleMenu()
                    return true
                }
                KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_BUTTON_Y -> {
                    cycleSelection(-1)
                    return true
                }
                KeyEvent.KEYCODE_DPAD_RIGHT, KeyEvent.KEYCODE_BUTTON_X -> {
                    cycleSelection(1)
                    return true
                }
                KeyEvent.KEYCODE_DPAD_UP -> {
                    AppRuntime.workspace.selected()?.let {
                        AppRuntime.workspace.patch(it.id) { s -> s.copy(distanceM = (s.distanceM - 0.2f).coerceAtLeast(1.2f)) }
                    }
                    return true
                }
                KeyEvent.KEYCODE_DPAD_DOWN -> {
                    AppRuntime.workspace.selected()?.let {
                        AppRuntime.workspace.patch(it.id) { s -> s.copy(distanceM = (s.distanceM + 0.2f).coerceAtLeast(1.2f)) }
                    }
                    return true
                }
            }
        }
        return super.dispatchKeyEvent(event)
    }

    private fun cycleSelection(dir: Int) {
        val ws = AppRuntime.workspace
        val screens = ws.screens.filter { !it.minimized }
        if (screens.isEmpty()) return
        val idx = screens.indexOfFirst { it.id == ws.selectedId }
        val next = screens[(idx + dir + screens.size) % screens.size]
        ws.select(next.id)
        toast("▸ ${next.label}")
    }

    private fun recenter() {
        tracker.recenter()
        toast("Recentered")
    }

    private fun onScreenClick(id: Int) {
        if (id < 0) return
        val ws = AppRuntime.workspace
        ws.select(id)
        val spec = ws.screens.firstOrNull { it.id == id } ?: return
        when (spec.source) {
            ScreenSource.EMPTY -> toggleMenu()
            ScreenSource.MOONLIGHT -> toast("GameStream: discovery only in v1.0 — use VNC")
            else -> toast("▸ ${spec.label}")
        }
    }

    // ------------------------------------------------------------ dwell/HUD

    private val dwellTick = object : Runnable {
        override fun run() {
            try {
            if (!renderer.surfaceReady) {
                // GL never started — make it impossible to miss
                hud.text = "⚠ GL SURFACE NOT STARTING\nScreenshot this and send it"
                hud.setTextColor(0xFFFF5252.toInt())
                hud.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 20f)
                hudWarned = true
                handler.postDelayed(this, 500)
                return
            }
            if (hudWarned) {
                hud.setTextColor(Color.parseColor("#80E8F4FF"))
                hud.textSize = 14f
                hudWarned = false
            }
            val now = System.currentTimeMillis()
            dwell.onHover(renderer.hoveredScreenId, now)
            val stats = renderer.frameStats.snapshot()
            val ws = AppRuntime.workspace
            val hover = ws.screens.firstOrNull { it.id == renderer.hoveredScreenId }
            hud.text = buildString {
                if (versionLabel.isNotEmpty()) {
                    append("ZAKARIA VR ").append(versionLabel).append(" · ")
                }
                append("%.0f fps".format(stats.fps))
                append("  ·  ")
                append(if (hover != null) "gaze: ${hover.label}" else "gaze: —")
                if (dwell.progress > 0.02f && dwell.currentTarget() >= 0) {
                    append("  ◎ %.0f%%".format(dwell.progress * 100))
                }
                append("\n")
                append("IPD %.1f mm · FOV %.0f°".format(renderer.ipdMeters * 1000, renderer.fovYDegrees))
                if (handSession?.running == true) append(" · ✋ pinch-ready")
                append("\n").append(renderer.glDiagnostics)
                if (stats.hitches > 0) append(" · ${stats.hitches} hitches")
            }
            handler.postDelayed(this, 80)
            } catch (t: Throwable) {
                android.util.Log.e("ZvCrash", "hud tick failed", t)
                handler.postDelayed(this, 500)
            }
        }
    }

    // ---------------------------------------------------------------- menu

    private fun buildMenu(): LinearLayout {
        val panel = LinearLayout(this)
        panel.orientation = LinearLayout.VERTICAL
        val bg = android.graphics.drawable.GradientDrawable()
        bg.setColor(Ui.PANEL)
        bg.cornerRadius = Ui.dp(14, this).toFloat()
        bg.setStroke(Ui.dp(2, this), Ui.ACCENT)
        panel.background = bg
        panel.setPadding(Ui.dp(24, this), Ui.dp(18, this), Ui.dp(24, this), Ui.dp(18, this))
        val lp = LinearLayout.LayoutParams(Ui.dp(460, this), LinearLayout.LayoutParams.WRAP_CONTENT)
        lp.leftMargin = Ui.dp(20, this)
        lp.rightMargin = Ui.dp(20, this)
        panel.layoutParams = lp

        panel.addView(Ui.title(this, "ZAKARIA VR — MENU"))

        panel.addView(Ui.button(this, "Recenter view") {
            recenter()
            toggleMenu()
        })
        panel.addView(Ui.button(this, "Next environment", accent = false) {
            val prefs = AppRuntime.prefs
            val next = cycleEnvs[(cycleEnvs.indexOf(prefs.environmentId) + 1) % cycleEnvs.size]
            prefs.environmentId = next
            renderer.environmentId = next
            toast("Environment: $next")
        })
        panel.addView(Ui.button(this, "Next layout preset", accent = false) {
            val names = Workspace.presets().keys.toList()
            presetIdx = (presetIdx + 1) % names.size
            val name = names[presetIdx]
            val factory = Workspace.presets()[name]!!
            AppRuntime.workspace.loadLayout(factory().toLayout(name, AppRuntime.prefs.environmentId))
            contentManager?.sync()
            toast("Layout: $name")
        })
        panel.addView(Ui.button(this, "Add screen", accent = false) {
            AppRuntime.workspace.add(
                com.zakariavr.vrcore.workspace.ScreenSpec(
                    id = 0,
                    label = "Screen ${AppRuntime.workspace.screens.size + 1}",
                    yawDeg = 0f,
                    distanceM = 3f,
                    widthM = 1.6f,
                    heightM = 0.92f,
                ),
            )
            contentManager?.sync()
            toast("Screen added")
        })
        panel.addView(Ui.button(this, "Cycle source of selected", accent = false) {
            val sel = AppRuntime.workspace.selected() ?: return@button
            val order = listOf(
                ScreenSource.EMPTY, ScreenSource.VNC, ScreenSource.WEBVIEW, ScreenSource.VIDEO,
            )
            val next = order[(order.indexOf(sel.source) + 1) % order.size]
            val ref = when (next) {
                ScreenSource.VNC -> "${AppRuntime.pendingVncHost}:${AppRuntime.pendingVncPort}"
                ScreenSource.WEBVIEW -> AppRuntime.prefs.browserUrl
                ScreenSource.VIDEO -> AppRuntime.prefs.lastVideoUri
                else -> ""
            }
            if ((next == ScreenSource.VNC && AppRuntime.pendingVncHost.isEmpty()) ||
                (next == ScreenSource.VIDEO && ref.isEmpty())
            ) {
                toast("Set the source first in the home app")
            } else {
                AppRuntime.workspace.patch(sel.id) { it.copy(source = next, sourceRef = ref) }
                contentManager?.sync()
                toast("Source: ${next.name}")
            }
        })
        panel.addView(Ui.button(this, "Minimize / restore selected", accent = false) {
            AppRuntime.workspace.selected()?.let { AppRuntime.workspace.toggleMinimized(it.id) }
            contentManager?.sync()
        })
        panel.addView(Ui.button(this, "Exit VR", accent = false) {
            finish()
        })

        panel.addView(Ui.space(this, Ui.dp(6, this)))
        panel.addView(
            Ui.label(
                this,
                "Gaze at a screen and wait to click · hold tap to recenter · " +
                    "gamepad: A click, B recenter, START menu",
                12, Ui.TEXT_DIM,
            ),
        )
        return panel
    }

    private fun toggleMenu() {
        menuVisible = !menuVisible
        menuPanel.visibility = if (menuVisible) View.VISIBLE else View.GONE
        if (menuVisible) dwell.reset(System.currentTimeMillis())
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }
}
