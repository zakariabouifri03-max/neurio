package com.zakariavr.app

import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import com.zakariavr.app.ui.Sections
import com.zakariavr.app.ui.Ui

/**
 * ZAKARIA VR home: a left navigation rail (Home, Virtual Desktop, Gaming,
 * PC Streaming, Media, Browser, Environments, Settings) with a content area
 * that swaps section views. Framework widgets only, dark futuristic styling.
 */
class MainActivity : Activity() {

    companion object {
        const val SEC_HOME = 0
        const val SEC_DESKTOP = 1
        const val SEC_GAMING = 2
        const val SEC_STREAMING = 3
        const val SEC_MEDIA = 4
        const val SEC_BROWSER = 5
        const val SEC_ENV = 6
        const val SEC_SETTINGS = 7
    }

    private lateinit var content: FrameLayout
    private lateinit var navButtons: List<Button>
    private var current = -1

    override fun onCreate(savedInstanceState: Bundle?) {
        CrashGuard.install(application)
        CrashGuard.track(this)
        super.onCreate(savedInstanceState)
        try {
            boot(savedInstanceState)
        } catch (t: Throwable) {
            android.util.Log.e("ZvCrash", "MainActivity.onCreate failed", t)
            setContentView(CrashGuard.errorView(this, t))
        }
        try {
            maybeShowCrashBanner()
        } catch (_: Throwable) {
        }
    }

    /** Prominent red banner when the previous VR run crashed — the user sees
     *  the real exception in the normal UI instead of a mysterious black VR. */
    private fun maybeShowCrashBanner() {
        val report = CrashGuard.readCrash(this) ?: return
        val banner = android.widget.TextView(this)
        banner.text = "⚠ Last VR run CRASHED — TAP FOR DETAILS"
        banner.setBackgroundColor(0xFFCC2200.toInt())
        banner.setTextColor(android.graphics.Color.WHITE)
        banner.textSize = 15f
        banner.gravity = android.view.Gravity.CENTER
        banner.setPadding(Ui.dp(12, this), Ui.dp(10, this), Ui.dp(12, this), Ui.dp(10, this))
        banner.setOnClickListener {
            android.app.AlertDialog.Builder(this)
                .setTitle("Last VR crash")
                .setMessage(report.take(3500))
                .setPositiveButton("Close", null)
                .setNeutralButton("Clear report") { _, _ ->
                    CrashGuard.clearCrash(this)
                    banner.visibility = android.view.View.GONE
                }
                .show()
        }
        val lp = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.WRAP_CONTENT,
        )
        lp.gravity = android.view.Gravity.TOP
        content.addView(banner, lp)
    }

    private fun boot(savedInstanceState: Bundle?) {
        AppRuntime.init(application)

        val root = LinearLayout(this)
        root.orientation = LinearLayout.HORIZONTAL
        root.setBackgroundColor(Ui.BG)

        // --- navigation rail ---
        val rail = LinearLayout(this)
        rail.orientation = LinearLayout.VERTICAL
        rail.setBackgroundColor(0xFF080B14.toInt())
        rail.setPadding(Ui.dp(10, this), Ui.dp(14, this), Ui.dp(10, this), Ui.dp(14, this))
        val railLp = LinearLayout.LayoutParams(Ui.dp(210, this), LinearLayout.LayoutParams.MATCH_PARENT)
        rail.layoutParams = railLp

        val brand = TextView(this)
        brand.text = "ZAKARIA VR"
        brand.setTextColor(Ui.ACCENT)
        brand.textSize = 20f
        brand.setPadding(Ui.dp(6, this), 0, 0, Ui.dp(18, this))
        rail.addView(brand)

        val labels = listOf(
            "Home", "Virtual Desktop", "Gaming", "PC Streaming",
            "Media", "Browser", "Environments", "Settings",
        )
        navButtons = labels.mapIndexed { i, text ->
            val b = Button(this)
            b.text = text
            b.setAllCaps(false)
            b.setTextColor(Ui.TEXT)
            b.setBackgroundColor(Color.TRANSPARENT)
            b.gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
            b.setPadding(Ui.dp(10, this), Ui.dp(12, this), 0, Ui.dp(12, this))
            b.setOnClickListener { show(i) }
            rail.addView(b)
            b
        }

        val spacer = View(this)
        rail.addView(spacer, LinearLayout.LayoutParams(1, 0, 1f))

        val enter = Ui.button(this, "ENTER VR") { startActivity(Intent(this, VrActivity::class.java)) }
        rail.addView(enter)

        // --- content ---
        content = FrameLayout(this)
        content.layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f)

        root.addView(rail)
        root.addView(content)
        setContentView(root)

        show(SEC_HOME)
    }

    override fun onResume() {
        super.onResume()
        CrashGuard.track(this)
        // refresh the active section when we come back (stream state, prefs…)
        if (current >= 0) show(current, keepScroll = false)
    }

    fun show(section: Int, keepScroll: Boolean = true) {
        current = section
        navButtons.forEachIndexed { i, b ->
            b.setTextColor(if (i == section) Ui.ACCENT else Ui.TEXT)
            b.setTypeface(null, if (i == section) android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL)
        }
        content.removeAllViews()
        val scroll = Ui.scrollable(this)
        val body = Ui.vlist(this)
        when (section) {
            SEC_HOME -> Sections.home(this, body)
            SEC_DESKTOP -> Sections.desktop(this, body)
            SEC_GAMING -> Sections.gaming(this, body)
            SEC_STREAMING -> Sections.streaming(this, body)
            SEC_MEDIA -> Sections.media(this, body)
            SEC_BROWSER -> Sections.browser(this, body)
            SEC_ENV -> Sections.environments(this, body)
            SEC_SETTINGS -> Sections.settings(this, body)
        }
        scroll.addView(body)
        content.addView(
            scroll,
            FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT),
        )
    }

    /** Entry used by section buttons that need to switch nav. */
    fun goto(section: Int) = show(section)

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode == VrActivity.REQUEST_PICK_VIDEO && resultCode == RESULT_OK) {
            val uri = data?.data?.toString()
            if (uri != null) {
                AppRuntime.prefs.lastVideoUri = uri
                AppRuntime.pendingVideoUri = uri
                val target = AppRuntime.targetScreenForNewSource()
                AppRuntime.workspace.patch(target.id) {
                    it.copy(
                        source = com.zakariavr.vrcore.workspace.ScreenSource.VIDEO,
                        sourceRef = uri,
                    )
                }
                AppRuntime.syncContent()
                android.widget.Toast.makeText(this, "Video ready — opening VR", android.widget.Toast.LENGTH_SHORT).show()
                show(current)
                startActivity(Intent(this, VrActivity::class.java))
            }
        } else {
            super.onActivityResult(requestCode, resultCode, data)
        }
    }
}
