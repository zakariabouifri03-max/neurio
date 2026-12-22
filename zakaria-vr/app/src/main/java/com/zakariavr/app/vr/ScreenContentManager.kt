package com.zakariavr.app.vr

import android.app.Activity
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Shader
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.os.Handler
import android.os.Looper
import android.view.View
import android.view.ViewGroup
import android.webkit.WebView
import com.zakariavr.app.AppRuntime
import com.zakariavr.vrcore.render.BitmapTexture
import com.zakariavr.vrcore.render.OesVideoTexture
import com.zakariavr.vrcore.render.ScreenTexture
import com.zakariavr.vrcore.render.StereoRenderer
import com.zakariavr.vrcore.streaming.vnc.RfbClient
import com.zakariavr.vrcore.workspace.ScreenSource
import com.zakariavr.vrcore.workspace.ScreenSpec
import com.zakariavr.vrcore.workspace.Workspace

/**
 * Keeps GL textures + content sessions (MediaPlayer, WebView, RFB client)
 * in sync with the workspace's screens. All GL work goes through
 * [StereoRenderer.queueGl]; producers push frames via [ScreenTexture]
 * submit methods.
 */
class ScreenContentManager(
    private val activity: Activity,
    private val renderer: StereoRenderer,
    private val webHost: ViewGroup,
) {

    private class Entry(
        val source: ScreenSource,
        val ref: String,
        var texture: ScreenTexture? = null,
        var player: MediaPlayer? = null,
        var rfb: RfbClient? = null,
        var webView: WebView? = null,
        var pump: Runnable? = null,
        var surfacePoll: Runnable? = null,
    )

    private val entries = HashMap<Int, Entry>()
    private val handler = Handler(Looper.getMainLooper())
    private var webSeq = 0

    /** Reconcile GL content with the current workspace. Safe to call often. */
    fun sync() {
        val ws: Workspace = AppRuntime.workspace

        // drop entries whose screen vanished or changed source/ref
        val stale = entries.filter { (id, e) ->
            val spec = ws.screens.firstOrNull { it.id == id }
            spec == null || spec.source != e.source || spec.sourceRef != e.ref
        }.keys.toList()
        for (id in stale) {
            entries[id]?.let { destroy(it) }
            entries.remove(id)
            renderer.attachTexture(id, null)
        }

        for (spec in ws.screens) {
            if (entries.containsKey(spec.id)) continue
            create(spec)
        }
    }

    fun shutdown() {
        for ((id, e) in entries) {
            destroy(e)
            renderer.attachTexture(id, null)
        }
        entries.clear()
    }

    // ------------------------------------------------------------- create

    private fun create(spec: ScreenSpec) {
        when (spec.source) {
            ScreenSource.VIDEO -> createVideo(spec)
            ScreenSource.WEBVIEW -> createWeb(spec)
            ScreenSource.VNC -> createVnc(spec)
            ScreenSource.MOONLIGHT -> createStatic(
                spec,
                "GAMESTREAM HOST",
                "Discovery + status only in v1.0.\n" +
                    "Connect over VNC for a real stream today —\n" +
                    "Moonlight transport is on the roadmap.",
            )
            ScreenSource.LOCAL_PANEL -> createStatic(
                spec, "ZAKARIA PANEL", "Local application panel.",
            )
            ScreenSource.EMPTY -> createStatic(
                spec,
                "NO SOURCE",
                "Assign a source in the desktop editor,\nor connect under PC Streaming.",
            )
        }
    }

    private fun createStatic(spec: ScreenSpec, title: String, subtitle: String) {
        val tex = BitmapTexture()
        tex.submit(PromptBitmap.make(activity, title, subtitle))
        entries[spec.id] = Entry(spec.source, spec.sourceRef, texture = tex)
        renderer.attachTexture(spec.id, tex)
    }

    private fun createVideo(spec: ScreenSpec) {
        val uri = spec.sourceRef.ifEmpty { AppRuntime.pendingVideoUri }
        if (uri.isEmpty()) {
            createStatic(spec, "NO VIDEO", "Pick a file in Media first.")
            return
        }
        val tex = OesVideoTexture()
        val entry = Entry(spec.source, spec.sourceRef, texture = tex)
        entries[spec.id] = entry
        renderer.attachTexture(spec.id, tex)

        // wait (bounded) for the GL thread to create the SurfaceTexture
        var tries = 0
        val poll = object : Runnable {
            override fun run() {
                if (entries[spec.id] !== entry) return
                if (tex.hasSurface()) {
                    startPlayer(entry, tex, uri)
                } else if (tries++ < 100) {
                    handler.postDelayed(this, 100)
                }
            }
        }
        entry.surfacePoll = poll
        handler.postDelayed(poll, 100)
    }

    private fun startPlayer(entry: Entry, tex: OesVideoTexture, uri: String) {
        try {
            val player = MediaPlayer()
            player.setDataSource(activity, android.net.Uri.parse(uri))
            player.isLooping = true
            player.setSurface(tex.surface())
            player.setOnPreparedListener { p ->
                if (p.videoWidth > 0 && p.videoHeight > 0) {
                    tex.setDefaultBufferSize(p.videoWidth, p.videoHeight)
                }
                p.start()
            }
            player.setOnErrorListener { _, what, extra ->
                android.util.Log.e("ZvMedia", "MediaPlayer error $what/$extra")
                true
            }
            player.prepareAsync()
            entry.player = player
        } catch (e: Exception) {
            android.util.Log.e("ZvMedia", "failed to start player", e)
        }
    }

    private fun createWeb(spec: ScreenSpec) {
        val url = spec.sourceRef.ifEmpty { AppRuntime.pendingWebUrl.ifEmpty { "about:blank" } }
        val tex = BitmapTexture()
        val entry = Entry(spec.source, spec.sourceRef, texture = tex)
        entries[spec.id] = entry
        renderer.attachTexture(spec.id, tex)

        val w = 1280
        val h = 720
        val web = WebView(activity)
        web.layout(0, 0, w, h)
        web.loadUrl(url)
        // attached off-screen so the WebView is part of the view hierarchy
        val lp = ViewGroup.LayoutParams(w, h)
        webHost.addView(web, lp)
        web.translationX = -100000f
        entry.webView = web

        val frames = arrayOf(
            Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888),
            Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888),
        )
        var idx = 0
        val pump = object : Runnable {
            override fun run() {
                if (entries[spec.id] !== entry) return
                try {
                    val bmp = frames[idx]
                    idx = 1 - idx
                    val canvas = Canvas(bmp)
                    web.measure(
                        View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY),
                        View.MeasureSpec.makeMeasureSpec(h, View.MeasureSpec.EXACTLY),
                    )
                    web.layout(0, 0, w, h)
                    web.draw(canvas)
                    tex.submitShared(bmp)
                } catch (e: Exception) {
                    android.util.Log.w("ZvWeb", "web pump: ${e.message}")
                }
                handler.postDelayed(this, 50)   //20 fps bridge
            }
        }
        entry.pump = pump
        handler.postDelayed(pump, 400)
    }

    private fun createVnc(spec: ScreenSpec) {
        val ref = spec.sourceRef.ifEmpty {
            "${AppRuntime.pendingVncHost}:${AppRuntime.pendingVncPort}"
        }
        val host = ref.substringBefore(':')
        val port = ref.substringAfter(':', "5900").toIntOrNull() ?: 5900
        if (host.isEmpty()) {
            createStatic(spec, "NO VNC TARGET", "Set a PC address under PC Streaming.")
            return
        }
        val tex = BitmapTexture()
        tex.submit(PromptBitmap.make(activity, "CONNECTING…", "VNC $host:$port"))
        val entry = Entry(spec.source, spec.sourceRef, texture = tex)
        entries[spec.id] = entry
        renderer.attachTexture(spec.id, tex)

        val client = RfbClient(
            host, port, AppRuntime.pendingVncPassword,
            object : RfbClient.Listener {
                override fun onConnected(width: Int, height: Int, name: String) {
                    android.util.Log.i("ZvVnc", "connected ${width}x$height ($name)")
                }

                override fun onFrame(frame: Bitmap) {
                    tex.submitShared(frame)
                }

                override fun onDesktopSize(width: Int, height: Int) {
                    android.util.Log.i("ZvVnc", "desktop resized ${width}x$height")
                }

                override fun onDisconnected(reason: String) {
                    android.util.Log.w("ZvVnc", "disconnected: $reason")
                    activity.runOnUiThread {
                        if (entries[spec.id] === entry) {
                            tex.submit(
                                PromptBitmap.make(activity, "DISCONNECTED", reason.take(60)),
                            )
                        }
                    }
                }
            },
        )
        entry.rfb = client
        client.connect()
    }

    // ------------------------------------------------------------- destroy

    private fun destroy(e: Entry) {
        e.pump?.let { handler.removeCallbacks(it) }
        e.surfacePoll?.let { handler.removeCallbacks(it) }
        e.player?.let {
            try {
                it.stop()
            } catch (_: Exception) {
            }
            try {
                it.release()
            } catch (_: Exception) {
            }
        }
        e.rfb?.disconnect()
        e.webView?.let {
            try {
                webHost.removeView(it)
                it.destroy()
            } catch (_: Exception) {
            }
        }
    }
}

/** Renders real on-screen prompts/status cards into bitmaps for EMPTY screens. */
object PromptBitmap {

    const val W = 1024
    const val H = 576

    fun make(activity: Activity, title: String, subtitle: String): Bitmap {
        val bmp = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888)
        val c = Canvas(bmp)

        // background
        val bg = Paint()
        bg.shader = LinearGradient(0f, 0f, 0f, H.toFloat(), 0xFF0A0F1C.toInt(), 0xFF05070C.toInt(), Shader.TileMode.CLAMP)
        c.drawRect(0f, 0f, W.toFloat(), H.toFloat(), bg)

        // accent border
        val border = Paint()
        border.style = Paint.Style.STROKE
        border.strokeWidth = 6f
        border.color = 0xFF00E5FF.toInt()
        c.drawRect(10f, 10f, W - 10f, H - 10f, border)

        val t = Paint(Paint.ANTI_ALIAS_FLAG)
        t.color = 0xFF00E5FF.toInt()
        t.textSize = 72f
        t.typeface = android.graphics.Typeface.create(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD)
        centerText(c, title, t, H / 2f - 20f)

        t.textSize = 34f
        t.color = 0xFF9FB4CC.toInt()
        t.typeface = android.graphics.Typeface.DEFAULT
        var y = H / 2f + 50f
        for (line in subtitle.split('\n')) {
            centerText(c, line, t, y)
            y += 44f
        }

        // footer
        t.textSize = 22f
        t.color = 0xFF4A5B74.toInt()
        c.drawText("ZAKARIA VR", 28f, H - 28f, t)
        return bmp
    }

    private fun centerText(c: Canvas, text: String, paint: Paint, y: Float) {
        val w = paint.measureText(text)
        c.drawText(text, (W - w) / 2f, y, paint)
    }
}
