package com.zakariavr.app.ui

import android.app.Activity
import android.content.Intent
import android.graphics.Typeface
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.zakariavr.app.AppRuntime
import com.zakariavr.app.BrowserActivity
import com.zakariavr.app.MainActivity
import com.zakariavr.app.R
import com.zakariavr.app.VrActivity
import com.zakariavr.vrcore.render.EnvironmentGeometry
import com.zakariavr.vrcore.streaming.ConnectionManager
import com.zakariavr.vrcore.streaming.moonlight.GameStreamDiscovery
import com.zakariavr.vrcore.workspace.ScreenSource
import com.zakariavr.vrcore.workspace.Workspace
import java.util.concurrent.Executors

/** Builders for the eight main sections of the home screen. */
object Sections {

    private val io = Executors.newFixedThreadPool(2)

    // ----------------------------------------------------------------- home

    fun home(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "ZAKARIA VR"))
        body.addView(
            Ui.label(
                a,
                "A mobile-powered VR workstation: floating screens, PC streaming, " +
                    "gaming, media and browser — inside a Cardboard-style viewer.",
                14, Ui.TEXT_DIM,
            ),
        )
        body.addView(Ui.space(a, Ui.dp(8, a)))

        val status = Ui.card(a)
        val prefs = AppRuntime.prefs
        status.addView(Ui.label(a, "SYSTEM STATUS", 12, Ui.ACCENT_DIM))
        status.addView(Ui.label(a, "Environment: ${prefs.environmentId}", 14))
        status.addView(Ui.label(a, "Screens: ${AppRuntime.workspace.screens.size}", 14))
        val fps = prefs.lastSessionFps
        status.addView(
            Ui.label(
                a,
                if (fps > 0f) "Last session: %.0f fps".format(fps) else "No VR session yet",
                14, Ui.TEXT_DIM,
            ),
        )
        val vnc = AppRuntime.pendingVncHost
        status.addView(
            Ui.label(
                a,
                if (vnc.isNotEmpty()) "Stream target: $vnc:${AppRuntime.pendingVncPort}" else "No stream target set",
                14, if (vnc.isNotEmpty()) Ui.OK else Ui.TEXT_DIM,
            ),
        )
        body.addView(status)

        val enter = Ui.button(a, "ENTER VR") { a.startActivity(Intent(a, VrActivity::class.java)) }
        body.addView(enter)

        body.addView(Ui.space(a, Ui.dp(6, a)))
        val nav = Ui.card(a)
        nav.addView(Ui.label(a, "QUICK NAVIGATION", 12, Ui.ACCENT_DIM))
        val row1 = Ui.hRow(
            a,
            Ui.button(a, "Virtual Desktop") { (a as MainActivity).goto(MainActivity.SEC_DESKTOP) },
            Ui.button(a, "PC Streaming") { (a as MainActivity).goto(MainActivity.SEC_STREAMING) },
        )
        val row2 = Ui.hRow(
            a,
            Ui.button(a, "Media") { (a as MainActivity).goto(MainActivity.SEC_MEDIA) },
            Ui.button(a, "Environments") { (a as MainActivity).goto(MainActivity.SEC_ENV) },
        )
        nav.addView(row1)
        nav.addView(row2)
        body.addView(nav)
    }

    // ------------------------------------------------------------- desktop

    fun desktop(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "VIRTUAL DESKTOP"))
        body.addView(
            Ui.label(
                a, "Arrange floating monitors, pick a preset, save and restore layouts. " +
                    "Everything here applies live while VR is running.", 14, Ui.TEXT_DIM,
            ),
        )

        val presets = Ui.card(a)
        presets.addView(Ui.label(a, "LAYOUT PRESETS", 12, Ui.ACCENT_DIM))
        for ((name, factory) in Workspace.presets()) {
            presets.addView(
                Ui.button(a, name, accent = false) {
                    val ws = AppRuntime.workspace
                    ws.loadLayout(factory().toLayout(name, AppRuntime.prefs.environmentId))
                    AppRuntime.saveLayout(name)
                    AppRuntime.syncContent()
                    toast(a, "Applied preset: $name")
                    (a as? MainActivity)?.goto(MainActivity.SEC_DESKTOP)
                },
            )
        }
        body.addView(presets)

        val layoutOps = Ui.card(a)
        layoutOps.addView(Ui.label(a, "LAYOUT STORAGE", 12, Ui.ACCENT_DIM))
        layoutOps.addView(
            Ui.hRow(
                a,
                Ui.button(a, "Save layout") {
                    AppRuntime.saveLayout()
                    toast(a, "Layout saved")
                },
                Ui.button(a, "Restore saved", accent = false) {
                    val saved = AppRuntime.prefs.loadLayout()
                    if (saved != null) {
                        AppRuntime.workspace.loadLayout(saved)
                        AppRuntime.syncContent()
                        toast(a, "Layout restored")
                        (a as? MainActivity)?.goto(MainActivity.SEC_DESKTOP)
                    } else toast(a, "No saved layout")
                },
            ),
        )
        body.addView(layoutOps)

        // screen list + editor for the selected screen
        val ws = AppRuntime.workspace
        val listCard = Ui.card(a)
        listCard.addView(Ui.label(a, "SCREENS", 12, Ui.ACCENT_DIM))
        if (ws.screens.isEmpty()) {
            listCard.addView(Ui.label(a, "No screens — add one below.", 14, Ui.TEXT_DIM))
        }
        for (spec in ws.screens) {
            val selected = spec.id == ws.selectedId
            val b = Ui.button(
                a,
                "${if (selected) "▸ " else ""}${spec.label} · " +
                    "yaw ${spec.yawDeg.toInt()}° · ${spec.widthM}×${spec.heightM} m" +
                    if (spec.minimized) " · MINIMIZED" else "",
                accent = selected,
            ) {
                ws.select(spec.id)
                (a as? MainActivity)?.goto(MainActivity.SEC_DESKTOP)
            }
            listCard.addView(b)
        }
        listCard.addView(Ui.space(a, Ui.dp(4, a)))
        listCard.addView(
            Ui.hRow(
                a,
                Ui.button(a, "+ Add screen", accent = false) {
                    ws.add(
                        com.zakariavr.vrcore.workspace.ScreenSpec(
                            id = 0,
                            label = "Screen ${ws.screens.size + 1}",
                            yawDeg = ((ws.screens.size % 5) - 2) * 18f,
                            distanceM = 2.6f,
                            widthM = 1.6f,
                            heightM = 0.92f,
                            curvature = 0.2f,
                        ),
                    )
                    AppRuntime.syncContent()
                    (a as? MainActivity)?.goto(MainActivity.SEC_DESKTOP)
                },
                Ui.button(a, "Remove selected", accent = false) {
                    ws.selected()?.let { ws.remove(it.id) }
                    AppRuntime.syncContent()
                    (a as? MainActivity)?.goto(MainActivity.SEC_DESKTOP)
                },
            ),
        )
        listCard.addView(
            Ui.button(a, "Minimize / restore selected", accent = false) {
                ws.selected()?.let { ws.toggleMinimized(it.id) }
                (a as? MainActivity)?.goto(MainActivity.SEC_DESKTOP)
            },
        )
        body.addView(listCard)

        val sel = ws.selected()
        if (sel != null) {
            val edit = Ui.card(a)
            edit.addView(Ui.label(a, "EDIT: ${sel.label}", 12, Ui.ACCENT_DIM))
            edit.addView(Ui.slider(a, "Yaw (°) — ${sel.yawDeg.toInt()}°", norm(sel.yawDeg, -80f, 80f)) { p ->
                ws.patch(sel.id) { it.copy(yawDeg = denorm(p, -80f, 80f)) }
            })
            edit.addView(Ui.slider(a, "Pitch (°) — ${sel.pitchDeg.toInt()}°", norm(sel.pitchDeg, -40f, 40f)) { p ->
                ws.patch(sel.id) { it.copy(pitchDeg = denorm(p, -40f, 40f)) }
            })
            edit.addView(Ui.slider(a, "Distance — %.1f m".format(sel.distanceM), norm(sel.distanceM, 1.2f, 7f)) { p ->
                ws.patch(sel.id) { it.copy(distanceM = denorm(p, 1.2f, 7f)) }
            })
            edit.addView(Ui.slider(a, "Width — %.2f m".format(sel.widthM), norm(sel.widthM, 0.5f, 6f)) { p ->
                ws.patch(sel.id) { it.copy(widthM = denorm(p, 0.5f, 6f)) }
            })
            edit.addView(Ui.slider(a, "Height — %.2f m".format(sel.heightM), norm(sel.heightM, 0.3f, 3.4f)) { p ->
                ws.patch(sel.id) { it.copy(heightM = denorm(p, 0.3f, 3.4f)) }
            })
            edit.addView(Ui.slider(a, "Curvature — %.2f".format(sel.curvature), norm(sel.curvature, 0f, 1f)) { p ->
                ws.patch(sel.id) { it.copy(curvature = denorm(p, 0f, 1f)) }
            })
            edit.addView(Ui.slider(a, "Roll (°) — ${sel.rotationDeg.toInt()}°", norm(sel.rotationDeg, -30f, 30f)) { p ->
                ws.patch(sel.id) { it.copy(rotationDeg = denorm(p, -30f, 30f)) }
            })

            edit.addView(Ui.label(a, "SOURCE", 12, Ui.ACCENT_DIM))
            val sources = listOf(
                ScreenSource.EMPTY to "None / prompt",
                ScreenSource.VNC to "PC via VNC",
                ScreenSource.VIDEO to "Local video",
                ScreenSource.WEBVIEW to "Web page",
                ScreenSource.MOONLIGHT to "GameStream host",
            )
            val srcRow = LinearLayout(a)
            srcRow.orientation = LinearLayout.HORIZONTAL
            for ((src, name) in sources) {
                val b = Ui.button(a, name, accent = sel.source == src) {
                    when (src) {
                        ScreenSource.VNC -> {
                            ws.patch(sel.id) { it.copy(source = ScreenSource.VNC, sourceRef = AppRuntime.pendingVncHost) }
                            AppRuntime.pendingTargetScreenId = sel.id
                            (a as MainActivity).goto(MainActivity.SEC_STREAMING)
                        }
                        ScreenSource.VIDEO -> {
                            AppRuntime.pendingTargetScreenId = sel.id
                            pickVideo(a)
                        }
                        ScreenSource.WEBVIEW -> {
                            ws.patch(sel.id) {
                                it.copy(source = ScreenSource.WEBVIEW, sourceRef = AppRuntime.pendingWebUrl)
                            }
                            AppRuntime.pendingTargetScreenId = sel.id
                            AppRuntime.syncContent()
                            (a as MainActivity).goto(MainActivity.SEC_BROWSER)
                        }
                        ScreenSource.MOONLIGHT -> {
                            ws.patch(sel.id) {
                                it.copy(source = ScreenSource.MOONLIGHT, sourceRef = AppRuntime.pendingVncHost)
                            }
                            AppRuntime.syncContent()
                            toast(a, "GameStream hosts are discovered under PC Streaming (v1: discovery only)")
                        }
                        else -> {
                            ws.patch(sel.id) { it.copy(source = ScreenSource.EMPTY, sourceRef = "") }
                            AppRuntime.syncContent()
                        }
                    }
                }
                b.textSize = 12f
                srcRow.addView(b)
            }
            edit.addView(srcRow)
            body.addView(edit)
        }

        val addCard = Ui.card(a)
        addCard.addView(Ui.label(a, "TIP", 12, Ui.ACCENT_DIM))
        addCard.addView(
            Ui.label(
                a,
                "Inside VR: tap a screen to select it, hold the tap (or press B on a " +
                    "gamepad) to recenter, press START for the in-VR menu.",
                13, Ui.TEXT_DIM,
            ),
        )
        body.addView(addCard)
    }

    // -------------------------------------------------------------- gaming

    fun gaming(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "GAMING"))
        body.addView(
            Ui.label(
                a,
                "Streamed PC games play on a large curved virtual screen with " +
                    "Bluetooth controller support.", 14, Ui.TEXT_DIM,
            ),
        )

        val pad = Ui.card(a)
        pad.addView(Ui.label(a, "CONTROLLERS", 12, Ui.ACCENT_DIM))
        val pads = android.view.InputDevice.getDeviceIds()
            .toList()
            .mapNotNull { id -> android.view.InputDevice.getDevice(id) }
            .filter { dev -> !dev.isVirtual && (dev.sources and android.view.InputDevice.SOURCE_GAMEPAD) != 0 }
        if (pads.isEmpty()) {
            pad.addView(Ui.label(a, "No gamepad connected. Pair one over Bluetooth.", 14, Ui.TEXT_DIM))
        } else {
            pads.forEach { p ->
                pad.addView(Ui.label(a, "✔ ${p.name}", 14, Ui.OK))
            }
        }
        pad.addView(
            Ui.button(a, "Scan for controllers", accent = false) {
                (a as? MainActivity)?.goto(MainActivity.SEC_GAMING)
                toast(a, "Re-scanned input devices")
            },
        )
        body.addView(pad)

        val gameScreen = Ui.card(a)
        gameScreen.addView(Ui.label(a, "GAME SCREEN PRESETS", 12, Ui.ACCENT_DIM))
        gameScreen.addView(
            Ui.button(a, "Big curved gaming screen") {
                AppRuntime.workspace.loadLayout(Workspace.cinemaScreen().toLayout("gaming", AppRuntime.prefs.environmentId))
                AppRuntime.saveLayout("gaming")
                AppRuntime.syncContent()
                toast(a, "Cinema-size screen applied")
            },
        )
        gameScreen.addView(
            Ui.button(a, "Triple-cockpit setup", accent = false) {
                AppRuntime.workspace.loadLayout(Workspace.tripleMonitors().toLayout("cockpit", AppRuntime.prefs.environmentId))
                AppRuntime.saveLayout("cockpit")
                AppRuntime.syncContent()
                toast(a, "Triple cockpit applied")
            },
        )
        gameScreen.addView(
            Ui.label(
                a,
                "Gaming stream source: connect under PC Streaming (VNC/RFB works with " +
                    "any VNC server on the PC; Moonlight/Sunshine transport is on the " +
                    "roadmap — see docs/STREAMING.md).",
                13, Ui.TEXT_DIM,
            ),
        )
        body.addView(gameScreen)

        val audio = Ui.card(a)
        audio.addView(Ui.label(a, "AUDIO", 12, Ui.ACCENT_DIM))
        audio.addView(
            Ui.label(
                a,
                "Streamed audio plays through the phone output (default AudioManager " +
                    "stream). Pair Bluetooth headphones for best latency.",
                13, Ui.TEXT_DIM,
            ),
        )
        body.addView(audio)

        body.addView(Ui.button(a, "LAUNCH VR") { a.startActivity(Intent(a, VrActivity::class.java)) })
    }

    // ------------------------------------------------------------ streaming

    fun streaming(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "PC STREAMING"))
        body.addView(
            Ui.label(
                a,
                "Real remote desktop over VNC/RFB (works with TigerVNC, RealVNC, " +
                    "x11vnc, UltraVNC…). GameStream hosts are discovered for status " +
                    "and future Moonlight support.", 14, Ui.TEXT_DIM,
            ),
        )

        val manual = Ui.card(a)
        manual.addView(Ui.label(a, "MANUAL CONNECTION", 12, Ui.ACCENT_DIM))
        val host = EditText(a)
        host.hint = "PC IP address (e.g.192.168.1.20)"
        host.setText(AppRuntime.pendingVncHost)
        host.inputType = InputType.TYPE_CLASS_TEXT
        styleField(a, host)
        val port = EditText(a)
        port.hint = "VNC port (5900)"
        port.setText(AppRuntime.pendingVncPort.toString())
        port.inputType = InputType.TYPE_CLASS_NUMBER
        styleField(a, port)
        val pass = EditText(a)
        pass.hint = "VNC password (leave empty for none)"
        pass.setText(AppRuntime.pendingVncPassword)
        pass.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        styleField(a, pass)
        manual.addView(host)
        manual.addView(port)
        manual.addView(pass)
        manual.addView(
            Ui.hRow(
                a,
                Ui.button(a, "Connect in VR") {
                    val h = host.text.toString().trim()
                    if (h.isEmpty()) {
                        toast(a, "Enter the PC IP address")
                        return@button
                    }
                    val p = port.text.toString().toIntOrNull() ?: 5900
                    AppRuntime.pendingVncHost = h
                    AppRuntime.pendingVncPort = p
                    AppRuntime.pendingVncPassword = pass.text.toString()
                    AppRuntime.prefs.lastVncHost = h
                    AppRuntime.prefs.lastVncPort = p
                    AppRuntime.prefs.vncPassword = pass.text.toString()
                    val target = AppRuntime.targetScreenForNewSource()
                    AppRuntime.workspace.patch(target.id) {
                        it.copy(source = ScreenSource.VNC, sourceRef = "$h:$p")
                    }
                    AppRuntime.syncContent()
                    a.startActivity(Intent(a, VrActivity::class.java))
                },
                Ui.button(a, "Diagnostics", accent = false) {
                    val h = host.text.toString().trim()
                    if (h.isEmpty()) {
                        toast(a, "Enter the PC IP address")
                        return@button
                    }
                    val p = port.text.toString().toIntOrNull() ?: 5900
                    toast(a, "Probing $h:$p …")
                    io.execute {
                        val d = ConnectionManager.diagnose(h, p)
                        a.runOnUiThread {
                            toast(
                                a,
                                "${d.hostLatencyMs} ms · local ${d.localAddress} · ${d.note}",
                            )
                        }
                    }
                },
            ),
        )
        body.addView(manual)

        val discovery = Ui.card(a)
        discovery.addView(Ui.label(a, "DISCOVERY", 12, Ui.ACCENT_DIM))
        val results = Ui.vlist(a)
        discovery.addView(results)
        discovery.addView(
            Ui.hRow(
                a,
                Ui.button(a, "Find GameStream hosts", accent = false) {
                    results.removeAllViews()
                    results.addView(Ui.label(a, "Searching (UDP broadcast)…", 13, Ui.TEXT_DIM))
                    io.execute {
                        val hosts = GameStreamDiscovery.discover(1800)
                        a.runOnUiThread {
                            results.removeAllViews()
                            if (hosts.isEmpty()) {
                                results.addView(
                                    Ui.label(
                                        a,
                                        "No GameStream/Sunshine host answered. Is Sunshine running?",
                                        13, Ui.TEXT_DIM,
                                    ),
                                )
                            }
                            for (h in hosts) {
                                results.addView(Ui.label(a, "◆ ${h.name} (${h.address})", 14, Ui.OK))
                                results.addView(
                                    Ui.label(
                                        a,
                                        "GameStream ports — v1.0 provides discovery + status only; " +
                                            "streaming transport is on the roadmap.",
                                        12, Ui.TEXT_DIM,
                                    ),
                                )
                            }
                        }
                    }
                },
                Ui.button(a, "Scan LAN for VNC", accent = false) {
                    results.removeAllViews()
                    val subnet = ConnectionManager.localSubnetPrefix()
                    results.addView(Ui.label(a, "Scanning $subnet.0/24:5900-5910 …", 13, Ui.TEXT_DIM))
                    io.execute {
                        val hosts = ConnectionManager.discoverVnc(subnet, 200)
                        a.runOnUiThread {
                            results.removeAllViews()
                            if (hosts.isEmpty()) {
                                results.addView(Ui.label(a, "No VNC server found on the LAN.", 13, Ui.TEXT_DIM))
                            }
                            for (h in hosts) {
                                val b = Ui.button(a, "Use ${h.address}:${h.port}", accent = false) {
                                    AppRuntime.pendingVncHost = h.address
                                    AppRuntime.pendingVncPort = h.port
                                    host.setText(h.address)
                                    port.setText(h.port.toString())
                                    toast(a, "Target set: ${h.address}:${h.port}")
                                }
                                results.addView(b)
                            }
                        }
                    }
                },
            ),
        )
        body.addView(discovery)

        val quality = Ui.card(a)
        quality.addView(Ui.label(a, "STREAM QUALITY", 12, Ui.ACCENT_DIM))
        quality.addView(
            Ui.slider(
                a,
                "Bitrate — ${AppRuntime.prefs.streamingBitrateKbps / 1000} Mbps",
                norm(AppRuntime.prefs.streamingBitrateKbps.toFloat(), 1000f, 50000f),
            ) { p -> AppRuntime.prefs.streamingBitrateKbps = denorm(p, 1000f, 50000f).toInt() },
        )
        quality.addView(
            Ui.slider(
                a,
                "Frame rate — ${AppRuntime.prefs.streamingFps} fps",
                norm(AppRuntime.prefs.streamingFps.toFloat(), 30f, 120f),
            ) { p -> AppRuntime.prefs.streamingFps = denorm(p, 30f, 120f).toInt() },
        )
        quality.addView(
            Ui.label(
                a,
                "RFB resolution follows the server's desktop size (DesktopSize " +
                    "encoding is supported); bitrate/fps settings apply to the " +
                    "Moonlight transport when it lands.",
                12, Ui.TEXT_DIM,
            ),
        )
        body.addView(quality)
    }

    // --------------------------------------------------------------- media

    fun media(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "MEDIA"))
        body.addView(
            Ui.label(
                a,
                "Play local videos on a floating screen or in360°/SBS 3D cinema mode. " +
                    "Files are opened through the system file picker (Storage Access " +
                    "Framework) — no broad storage permission needed.", 14, Ui.TEXT_DIM,
            ),
        )

        val pick = Ui.card(a)
        pick.addView(Ui.label(a, "LOCAL VIDEO", 12, Ui.ACCENT_DIM))
        pick.addView(Ui.button(a, "Choose video file…") { pickVideo(a) })
        val uri = AppRuntime.prefs.lastVideoUri
        pick.addView(
            Ui.label(
                a,
                if (uri.isNotEmpty()) "Selected: ${uri.substringAfterLast('/')}" else "No file selected yet.",
                13, Ui.TEXT_DIM,
            ),
        )
        if (uri.isNotEmpty()) {
            pick.addView(
                Ui.button(a, "Play in VR", accent = false) {
                    AppRuntime.pendingVideoUri = uri
                    AppRuntime.pendingTargetScreenId = -1
                    a.startActivity(Intent(a, VrActivity::class.java))
                },
            )
        }
        body.addView(pick)

        val fmt = Ui.card(a)
        fmt.addView(Ui.label(a, "FORMAT SUPPORT", 12, Ui.ACCENT_DIM))
        fmt.addView(Ui.label(a, "• Flat2D video on a curved screen", 14))
        fmt.addView(Ui.label(a, "• SBS / top-bottom 3D (auto-detected from name or aspect)", 14))
        fmt.addView(Ui.label(a, "• Equirectangular 360° and180° — tag files with _360 / _180 / _sbs / _tb", 14))
        fmt.addView(Ui.label(a, "• Fullscreen cinema mode in VR (Cinema environment)", 14))
        fmt.addView(
            Ui.label(
                a,
                "Decoding is hardware-accelerated (MediaCodec via MediaPlayer); " +
                    "audio follows the phone volume keys.",
                13, Ui.TEXT_DIM,
            ),
        )
        body.addView(fmt)

        val yt = Ui.card(a)
        yt.addView(Ui.label(a, "STREAMING VIDEO /360 HOSTS", 12, Ui.ACCENT_DIM))
        yt.addView(
            Ui.label(
                a,
                "Open the Browser section and paste any video site URL — the page " +
                    "plays on a virtual web screen. DRM-protected streams (Netflix etc.) " +
                    "cannot play in WebView; use the phone's own app for those.",
                13, Ui.TEXT_DIM,
            ),
        )
        body.addView(yt)
    }

    // -------------------------------------------------------------- browser

    fun browser(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "BROWSER"))
        body.addView(
            Ui.label(
                a,
                "A full-screen WebView browser for the phone, and a floating web " +
                    "screen inside VR.", 14, Ui.TEXT_DIM,
            ),
        )

        val urlCard = Ui.card(a)
        urlCard.addView(Ui.label(a, "URL", 12, Ui.ACCENT_DIM))
        val url = EditText(a)
        url.setText(AppRuntime.prefs.browserUrl)
        url.inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
        styleField(a, url)
        urlCard.addView(url)
        urlCard.addView(
            Ui.hRow(
                a,
                Ui.button(a, "Open browser") {
                    AppRuntime.prefs.browserUrl = url.text.toString()
                    a.startActivity(Intent(a, BrowserActivity::class.java))
                },
                Ui.button(a, "Load into VR screen", accent = false) {
                    AppRuntime.prefs.browserUrl = url.text.toString()
                    AppRuntime.pendingWebUrl = url.text.toString()
                    val target = AppRuntime.targetScreenForNewSource()
                    AppRuntime.workspace.patch(target.id) {
                        it.copy(source = ScreenSource.WEBVIEW, sourceRef = url.text.toString())
                    }
                    AppRuntime.syncContent()
                    a.startActivity(Intent(a, VrActivity::class.java))
                },
            ),
        )
        body.addView(urlCard)

        val notes = Ui.card(a)
        notes.addView(Ui.label(a, "HOW IT WORKS", 12, Ui.ACCENT_DIM))
        notes.addView(
            Ui.label(
                a,
                "The VR web screen renders the WebView into a texture at a " +
                    "configurable frame rate — real page content, not a screenshot. " +
                    "JavaScript, video elements and cookies all work; WebGL pages are " +
                    "CPU-rendered through the bitmap bridge (expect lower frame rates " +
                    "on heavy pages).",
                13, Ui.TEXT_DIM,
            ),
        )
        body.addView(notes)
    }

    // -------------------------------------------------------- environments

    fun environments(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "ENVIRONMENTS"))
        body.addView(
            Ui.label(a, "Procedurally generated rooms rendered in real time.", 14, Ui.TEXT_DIM),
        )
        val names = mapOf(
            "workstation" to "Futuristic workstation — dark deck, cyan light strips, desk",
            "gaming" to "Modern gaming room — neon accents, platform, shelves",
            "office" to "Minimalist office — bright, clean, soft blue line",
            "space" to "Space station — hull ribs, star field, amber consoles",
            "cinema" to "Dark cinema room — acoustic panels, red aisle lights",
        )
        val current = AppRuntime.prefs.environmentId
        for ((id, desc) in names) {
            val card = Ui.card(a)
            card.addView(Ui.label(a, desc.substringBefore('—').trim() + if (id == current) "  ✓ ACTIVE" else "", 15,
                if (id == current) Ui.OK else Ui.TEXT))
            card.addView(Ui.label(a, desc.substringAfter('—', "").trim(), 13, Ui.TEXT_DIM))
            card.addView(
                Ui.button(a, if (id == current) "Selected" else "Activate", accent = id != current) {
                    AppRuntime.prefs.environmentId = id
                    AppRuntime.renderer?.environmentId = id
                    (a as? MainActivity)?.goto(MainActivity.SEC_ENV)
                    toast(a, "Environment: ${id}")
                },
            )
            body.addView(card)
        }
        val scene = EnvironmentGeometry.build(current)
        body.addView(
            Ui.label(
                a,
                "Current scene: ${scene.triangles.size / 6} triangles" +
                    (if (scene.points.isNotEmpty()) ", ${scene.points.size / 6} stars" else "") +
                    ".",
                12, Ui.TEXT_DIM,
            ),
        )
    }

    // ------------------------------------------------------------- settings

    fun settings(a: Activity, body: LinearLayout) {
        body.addView(Ui.title(a, "SETTINGS"))
        val prefs = AppRuntime.prefs

        val display = Ui.card(a)
        display.addView(Ui.label(a, "VR DISPLAY", 12, Ui.ACCENT_DIM))
        display.addView(
            Ui.slider(a, "IPD — %.1f mm".format(prefs.ipdMeters * 1000), norm(prefs.ipdMeters, 0.045f, 0.080f)) { p ->
                prefs.ipdMeters = denorm(p, 0.045f, 0.080f)
                AppRuntime.renderer?.ipdMeters = prefs.ipdMeters
            },
        )
        display.addView(
            Ui.slider(a, "Field of view — ${prefs.fovDegrees.toInt()}°", norm(prefs.fovDegrees, 60f, 110f)) { p ->
                prefs.fovDegrees = denorm(p, 60f, 110f)
                AppRuntime.renderer?.fovYDegrees = prefs.fovDegrees
            },
        )
        display.addView(
            Ui.slider(a, "Lens distortion — %.2f".format(prefs.distortionStrength), norm(prefs.distortionStrength, 0f, 1.5f)) { p ->
                prefs.distortionStrength = denorm(p, 0f, 1.5f)
                AppRuntime.renderer?.distortionStrength = prefs.distortionStrength
            },
        )
        display.addView(
            Ui.slider(a, "Motion prediction — ${prefs.predictionMs.toInt()} ms", norm(prefs.predictionMs, 0f, 60f)) { p ->
                prefs.predictionMs = denorm(p, 0f, 60f)
            },
        )
        display.addView(
            Ui.button(a, if (prefs.showReticle) "Reticle: ON (tap to toggle)" else "Reticle: OFF (tap to toggle)", accent = false) {
                prefs.showReticle = !prefs.showReticle
                AppRuntime.renderer?.showReticle = prefs.showReticle
                (a as? MainActivity)?.goto(MainActivity.SEC_SETTINGS)
            },
        )
        body.addView(display)

        val input = Ui.card(a)
        input.addView(Ui.label(a, "INPUT", 12, Ui.ACCENT_DIM))
        input.addView(
            Ui.slider(a, "Gaze dwell time — ${prefs.dwellMs} ms", norm(prefs.dwellMs.toFloat(), 300f, 2500f)) { p ->
                prefs.dwellMs = denorm(p, 300f, 2500f).toInt()
            },
        )
        input.addView(
            Ui.button(
                a,
                if (prefs.pinchTrackingEnabled) "Camera pinch tracking: ON" else "Camera pinch tracking: OFF",
                accent = false,
            ) {
                val enabling = !prefs.pinchTrackingEnabled
                prefs.pinchTrackingEnabled = enabling
                if (enabling && !com.zakariavr.app.vr.HandTrackingSession.hasPermission(a)) {
                    a.requestPermissions(
                        arrayOf(com.zakariavr.app.vr.HandTrackingSession.PERMISSION),
                        com.zakariavr.app.vr.HandTrackingSession.PERMISSION_CODE,
                    )
                }
                (a as? MainActivity)?.goto(MainActivity.SEC_SETTINGS)
            },
        )
        input.addView(
            Ui.label(
                a,
                "Camera pinch tracking is experimental: it needs the rear camera " +
                    "to see your hand (works when the phone's camera faces out of the " +
                    "viewer). Gaze + tap and Bluetooth controllers are the primary, " +
                    "fully supported inputs. See docs/LIMITATIONS.md.",
                12, Ui.TEXT_DIM,
            ),
        )
        body.addView(input)

        val sys = Ui.card(a)
        sys.addView(Ui.label(a, "SYSTEM", 12, Ui.ACCENT_DIM))
        sys.addView(
            Ui.button(a, "Reset workspace to single monitor", accent = false) {
                AppRuntime.workspace.loadLayout(Workspace.singleMonitor().toLayout("default", prefs.environmentId))
                AppRuntime.syncContent()
                toast(a, "Workspace reset")
            },
        )
        sys.addView(
            Ui.button(a, "About ZAKARIA VR", accent = false) {
                toast(a, "ZAKARIA VR1.0.0 — mobile VR workstation")
            },
        )
        body.addView(sys)
    }

    // ------------------------------------------------------------- helpers

    private fun styleField(a: Activity, field: EditText) {
        field.setTextColor(Ui.TEXT)
        field.setHintTextColor(Ui.TEXT_DIM)
        field.setBackgroundColor(Ui.PANEL)
        field.setPadding(Ui.dp(10, a), Ui.dp(8, a), Ui.dp(10, a), Ui.dp(8, a))
        val lp = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT,
        )
        lp.bottomMargin = Ui.dp(6, a)
        field.layoutParams = lp
    }

    private fun toast(a: Activity, msg: String) {
        Toast.makeText(a, msg, Toast.LENGTH_SHORT).show()
    }

    private fun norm(v: Float, min: Float, max: Float): Int =
        (((v - min) / (max - min)).coerceIn(0f, 1f) * 1000).toInt()

    private fun denorm(p: Int, min: Float, max: Float): Float =
        min + (p / 1000f) * (max - min)

    /** SAF video picker shared by Media and Desktop sections. */
    fun pickVideo(a: Activity) {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "video/*"
        }
        a.startActivityForResult(intent, VrActivity.REQUEST_PICK_VIDEO)
    }
}
