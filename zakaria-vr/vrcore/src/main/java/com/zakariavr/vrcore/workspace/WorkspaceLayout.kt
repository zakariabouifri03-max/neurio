package com.zakariavr.vrcore.workspace

import com.zakariavr.vrcore.workspace.MiniJson.Value

/** What a virtual screen is currently showing. */
enum class ScreenSource(val wire: String) {
    EMPTY("empty"),          // no source attached — shows a real "connect" prompt
    LOCAL_PANEL("local"),    // local app panel (browser/media/settings rendered locally)
    VIDEO("video"),          // local video file via MediaPlayer -> SurfaceTexture
    WEBVIEW("web"),          // WebView drawn into a bitmap texture
    VNC("vnc"),              // remote desktop over RFB/VNC
    MOONLIGHT("moonlight");  // remote game/desktop over GameStream (experimental)

    companion object {
        fun fromWire(s: String): ScreenSource =
            values().firstOrNull { it.wire == s } ?: EMPTY
    }
}

/**
 * One floating virtual screen in the workspace. All angles are degrees,
 * distances in metres, sizes in metres at [distanceM] = 1 (scaled by distance).
 * [curvature] 0..1 bends the plane around the user (cylindrical).
 */
data class ScreenSpec(
    val id: Int,
    val label: String,
    val source: ScreenSource = ScreenSource.EMPTY,
    val sourceRef: String = "",           // file path / url / host:port
    val yawDeg: Float = 0f,               // horizontal angle, 0 = straight ahead
    val pitchDeg: Float = 0f,             // vertical angle, + = up
    val distanceM: Float = 2.5f,
    val widthM: Float = 1.6f,
    val heightM: Float = 0.9f,
    val curvature: Float = 0f,            // 0 = flat, 1 = strongly curved
    val rotationDeg: Float = 0f,          // roll around the screen normal
    val minimized: Boolean = false,
) {
    fun toJson(): Value = MiniJson.obj(
        "id" to MiniJson.num(id),
        "label" to MiniJson.str(label),
        "source" to MiniJson.str(source.wire),
        "ref" to MiniJson.str(sourceRef),
        "yaw" to MiniJson.num(yawDeg),
        "pitch" to MiniJson.num(pitchDeg),
        "dist" to MiniJson.num(distanceM),
        "w" to MiniJson.num(widthM),
        "h" to MiniJson.num(heightM),
        "curve" to MiniJson.num(curvature),
        "rot" to MiniJson.num(rotationDeg),
        "min" to MiniJson.bool(minimized),
    )

    companion object {
        fun fromJson(v: Value): ScreenSpec {
            val o = v.obj()
            return ScreenSpec(
                id = o.fields["id"]!!.int(),
                label = o.fields["label"]!!.optStr("Screen"),
                source = ScreenSource.fromWire(o.fields["source"]?.optStr("empty") ?: "empty"),
                sourceRef = o.fields["ref"]?.optStr("") ?: "",
                yawDeg = o.fields["yaw"]?.optFloat(0f) ?: 0f,
                pitchDeg = o.fields["pitch"]?.optFloat(0f) ?: 0f,
                distanceM = o.fields["dist"]?.optFloat(2.5f) ?: 2.5f,
                widthM = o.fields["w"]?.optFloat(1.6f) ?: 1.6f,
                heightM = o.fields["h"]?.optFloat(0.9f) ?: 0.9f,
                curvature = o.fields["curve"]?.optFloat(0f) ?: 0f,
                rotationDeg = o.fields["rot"]?.optFloat(0f) ?: 0f,
                minimized = o.fields["min"]?.optBool(false) ?: false,
            )
        }
    }
}

/** A named, saveable arrangement of screens plus the environment it belongs to. */
data class WorkspaceLayout(
    val name: String,
    val environmentId: String = "workstation",
    val screens: List<ScreenSpec> = emptyList(),
) {
    fun toJson(): Value = MiniJson.obj(
        "name" to MiniJson.str(name),
        "env" to MiniJson.str(environmentId),
        "screens" to MiniJson.arr(*screens.map { it.toJson() }.toTypedArray()),
    )

    fun toJsonString(): String = MiniJson.write(toJson())

    companion object {
        fun fromJsonString(text: String): WorkspaceLayout {
            val o = MiniJson.parse(text).obj()
            val screens = o.fields["screens"]?.arr()?.items
                ?.map { ScreenSpec.fromJson(it) } ?: emptyList()
            return WorkspaceLayout(
                name = o.fields["name"]?.optStr("layout") ?: "layout",
                environmentId = o.fields["env"]?.optStr("workstation") ?: "workstation",
                screens = screens,
            )
        }
    }
}

/**
 * Mutable workspace model: screen list, selection, next-id allocation and
 * the built-in presets. Pure Kotlin (unit tested); rendering consumes specs.
 */
class Workspace(initial: List<ScreenSpec> = emptyList()) {

    private val _screens = initial.toMutableList()
    val screens: List<ScreenSpec> get() = _screens

    var selectedId: Int = initial.firstOrNull()?.id ?: -1
        private set

    private var nextId = (_screens.maxOfOrNull { it.id } ?: 0) + 1

    fun add(spec: ScreenSpec): ScreenSpec {
        val stored = if (_screens.any { it.id == spec.id }) spec.copy(id = nextId++) else spec
        if (stored.id >= nextId) nextId = stored.id + 1
        _screens.add(stored)
        selectedId = stored.id
        return stored
    }

    fun update(spec: ScreenSpec) {
        val i = _screens.indexOfFirst { it.id == spec.id }
        if (i >= 0) _screens[i] = spec
    }

    fun patch(id: Int, transform: (ScreenSpec) -> ScreenSpec) {
        val i = _screens.indexOfFirst { it.id == id }
        if (i >= 0) _screens[i] = transform(_screens[i])
    }

    fun remove(id: Int) {
        _screens.removeAll { it.id == id }
        if (selectedId == id) selectedId = _screens.firstOrNull()?.id ?: -1
    }

    fun select(id: Int) {
        if (_screens.any { it.id == id }) selectedId = id
    }

    fun selected(): ScreenSpec? = _screens.firstOrNull { it.id == selectedId }

    fun toggleMinimized(id: Int) = patch(id) { it.copy(minimized = !it.minimized) }

    fun clear() {
        _screens.clear()
        selectedId = -1
    }

    fun toLayout(name: String, environmentId: String): WorkspaceLayout =
        WorkspaceLayout(name, environmentId, _screens.toList())

    fun loadLayout(layout: WorkspaceLayout) {
        _screens.clear()
        _screens.addAll(layout.screens)
        nextId = (_screens.maxOfOrNull { it.id } ?: 0) + 1
        selectedId = _screens.firstOrNull()?.id ?: -1
    }

    companion object {
        /** Single big monitor straight ahead — the default first-run workspace. */
        fun singleMonitor(): Workspace = Workspace(
            listOf(
                ScreenSpec(
                    id = 1, label = "Main display",
                    source = ScreenSource.EMPTY, yawDeg = 0f, pitchDeg = 0f,
                    distanceM = 2.6f, widthM = 2.0f, heightM = 1.15f, curvature = 0.25f,
                ),
            ),
        )

        /** Dual monitors side by side. */
        fun dualMonitors(): Workspace = Workspace(
            listOf(
                ScreenSpec(
                    id = 1, label = "Left display", yawDeg = -24f, pitchDeg = 0f,
                    distanceM = 2.6f, widthM = 1.7f, heightM = 0.98f, curvature = 0.2f,
                ),
                ScreenSpec(
                    id = 2, label = "Right display", yawDeg = 24f, pitchDeg = 0f,
                    distanceM = 2.6f, widthM = 1.7f, heightM = 0.98f, curvature = 0.2f,
                ),
            ),
        )

        /** Triple monitor wrap-around cockpit. */
        fun tripleMonitors(): Workspace = Workspace(
            listOf(
                ScreenSpec(
                    id = 1, label = "Left display", yawDeg = -40f, pitchDeg = 0f,
                    distanceM = 2.7f, widthM = 1.6f, heightM = 0.92f, curvature = 0.15f,
                ),
                ScreenSpec(
                    id = 2, label = "Center display", yawDeg = 0f, pitchDeg = 0f,
                    distanceM = 2.6f, widthM = 1.9f, heightM = 1.1f, curvature = 0.3f,
                ),
                ScreenSpec(
                    id = 3, label = "Right display", yawDeg = 40f, pitchDeg = 0f,
                    distanceM = 2.7f, widthM = 1.6f, heightM = 0.92f, curvature = 0.15f,
                ),
            ),
        )

        /** One very large curved screen for gaming / cinema. */
        fun cinemaScreen(): Workspace = Workspace(
            listOf(
                ScreenSpec(
                    id = 1, label = "Cinema screen", yawDeg = 0f, pitchDeg = 4f,
                    distanceM = 4.2f, widthM = 5.2f, heightM = 2.9f, curvature = 0.55f,
                ),
            ),
        )

        fun presets(): LinkedHashMap<String, () -> Workspace> = linkedMapOf(
            "Single monitor" to ::singleMonitor,
            "Dual monitors" to ::dualMonitors,
            "Triple cockpit" to ::tripleMonitors,
            "Cinema" to ::cinemaScreen,
        )
    }
}
