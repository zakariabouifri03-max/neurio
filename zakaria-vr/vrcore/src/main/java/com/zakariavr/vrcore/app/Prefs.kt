package com.zakariavr.vrcore.app

import android.content.Context
import android.content.SharedPreferences
import com.zakariavr.vrcore.workspace.WorkspaceLayout

/**
 * All persisted ZAKARIA VR settings (SharedPreferences + MiniJson layouts).
 * Keys are stable so upgrades keep user data.
 */
class Prefs(context: Context) {

    private val sp: SharedPreferences =
        context.getSharedPreferences("zakaria-vr", Context.MODE_PRIVATE)

    // ---- VR display -------------------------------------------------------

    var ipdMeters: Float
        get() = sp.getFloat("ipd", 0.063f)
        set(v) = sp.edit().putFloat("ipd", v.coerceIn(0.045f, 0.080f)).apply()

    var fovDegrees: Float
        get() = sp.getFloat("fov", 88f)
        set(v) = sp.edit().putFloat("fov", v.coerceIn(60f, 110f)).apply()

    var distortionStrength: Float
        get() = sp.getFloat("distortion", 1f)
        set(v) = sp.edit().putFloat("distortion", v.coerceIn(0f, 1.5f)).apply()

    var predictionMs: Float
        get() = sp.getFloat("predictionMs", 30f)
        set(v) = sp.edit().putFloat("predictionMs", v.coerceIn(0f, 60f)).apply()

    var dwellMs: Int
        get() = sp.getInt("dwellMs", 900)
        set(v) = sp.edit().putInt("dwellMs", v.coerceIn(300, 2500)).apply()

    var showReticle: Boolean
        get() = sp.getBoolean("reticle", true)
        set(v) = sp.edit().putBoolean("reticle", v).apply()

    var gameRotationVector: Boolean
        get() = sp.getBoolean("gameRv", true)
        set(v) = sp.edit().putBoolean("gameRv", v).apply()

    // ---- workspace --------------------------------------------------------

    var environmentId: String
        get() = sp.getString("env", "workstation") ?: "workstation"
        set(v) = sp.edit().putString("env", v).apply()

    var savedLayoutJson: String?
        get() = sp.getString("layout", null)
        set(v) = sp.edit().putString("layout", v).apply()

    fun saveLayout(layout: WorkspaceLayout) {
        savedLayoutJson = layout.toJsonString()
    }

    fun loadLayout(): WorkspaceLayout? =
        savedLayoutJson?.let {
            try {
                WorkspaceLayout.fromJsonString(it)
            } catch (_: Exception) {
                null
            }
        }

    // ---- streaming --------------------------------------------------------

    var lastVncHost: String
        get() = sp.getString("vncHost", "") ?: ""
        set(v) = sp.edit().putString("vncHost", v).apply()

    var lastVncPort: Int
        get() = sp.getInt("vncPort", 5900)
        set(v) = sp.edit().putInt("vncPort", v).apply()

    var vncPassword: String
        get() = sp.getString("vncPass", "") ?: ""
        set(v) = sp.edit().putString("vncPass", v).apply()

    var lastMoonlightHost: String
        get() = sp.getString("mlHost", "") ?: ""
        set(v) = sp.edit().putString("mlHost", v).apply()

    var streamingQuality: Int          // 0 low, 1 balanced, 2 high
        get() = sp.getInt("quality", 1)
        set(v) = sp.edit().putInt("quality", v).apply()

    var streamingFps: Int
        get() = sp.getInt("fps", 60)
        set(v) = sp.edit().putInt("fps", v).apply()

    var streamingBitrateKbps: Int
        get() = sp.getInt("bitrateKbps", 10000)
        set(v) = sp.edit().putInt("bitrateKbps", v).apply()

    // ---- hand tracking ----------------------------------------------------

    var pinchTrackingEnabled: Boolean
        get() = sp.getBoolean("pinch", false)
        set(v) = sp.edit().putBoolean("pinch", v).apply()

    // ---- media / browser ----------------------------------------------------

    var lastVideoUri: String
        get() = sp.getString("videoUri", "") ?: ""
        set(v) = sp.edit().putString("videoUri", v).apply()

    var browserUrl: String
        get() = sp.getString("browserUrl", "https://") ?: "https://"
        set(v) = sp.edit().putString("browserUrl", v).apply()

    // ---- diagnostics --------------------------------------------------------

    var lastSessionFps: Float
        get() = sp.getFloat("lastFps", 0f)
        set(v) = sp.edit().putFloat("lastFps", v).apply()
}
