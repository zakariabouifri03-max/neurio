package com.zakariavr.app

import android.app.Application
import com.zakariavr.vrcore.app.Prefs
import com.zakariavr.vrcore.render.StereoRenderer
import com.zakariavr.vrcore.workspace.Workspace

/**
 * Process-wide shared state between the 2D UI and the VR activity:
 * preferences, the live workspace (one instance, mutated in place), the
 * renderer when VR is running, and pending intents (video uri, stream target).
 */
object AppRuntime {

    @Volatile lateinit var prefs: Prefs
        private set

    /** The single workspace instance shared with [StereoRenderer]. */
    val workspace: Workspace by lazy {
        val saved = prefs.loadLayout()
        if (saved != null && saved.screens.isNotEmpty()) Workspace(saved.screens)
        else Workspace.singleMonitor()
    }

    /** Non-null while VrActivity is alive. */
    @Volatile
    var renderer: StereoRenderer? = null

    /** Pending VNC target: "host" to port. */
    @Volatile var pendingVncHost: String = ""

    @Volatile var pendingVncPort: Int = 5900

    @Volatile var pendingVncPassword: String = ""

    /** Pending video content uri for the next VR session. */
    @Volatile var pendingVideoUri: String = ""

    /** URL loaded into the VR web screen. */
    @Volatile var pendingWebUrl: String = ""

    /** Which screen (id) should receive the pending source, -1 = first EMPTY. */
    @Volatile var pendingTargetScreenId: Int = -1

    /** Live content manager while VR is running (textures/web/vnc sessions). */
    @Volatile
    var contentManager: com.zakariavr.app.vr.ScreenContentManager? = null

    /** Push workspace changes into running GL content, if any. */
    fun syncContent() {
        contentManager?.sync()
    }

    fun init(app: Application) {
        if (!::prefs.isInitialized) {
            prefs = Prefs(app)
        }
    }

    /** Persist the current workspace under [name]. */
    fun saveLayout(name: String = "default") {
        prefs.saveLayout(workspace.toLayout(name, prefs.environmentId))
    }

    /** Pick the screen a pending source should attach to (or create one). */
    fun targetScreenForNewSource(): com.zakariavr.vrcore.workspace.ScreenSpec {
        val ws = workspace
        val id = pendingTargetScreenId
        if (id >= 0) {
            ws.screens.firstOrNull { it.id == id }?.let { return it }
        }
        ws.screens.firstOrNull {
            it.source == com.zakariavr.vrcore.workspace.ScreenSource.EMPTY
        }?.let { return it }
        val created = ws.add(
            com.zakariavr.vrcore.workspace.ScreenSpec(
                id = 0,
                label = "Stream",
                yawDeg = 0f,
                distanceM = 2.6f,
                widthM = 2.2f,
                heightM = 1.25f,
                curvature = 0.3f,
            ),
        )
        return created
    }
}
