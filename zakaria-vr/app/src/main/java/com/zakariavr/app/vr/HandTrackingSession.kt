package com.zakariavr.app.vr

import android.app.Activity
import android.graphics.ImageFormat
import android.hardware.Camera
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import com.zakariavr.vrcore.hand.PinchDetector

/**
 * Experimental camera pinch session (see docs/LIMITATIONS.md).
 *
 * Opens the rear camera at a small NV21 preview size and runs
 * [PinchDetector] on a background thread. Rising pinch edges are delivered
 * on the main thread. Uses the legacy android.hardware.Camera API on purpose:
 * it delivers NV21 directly (Camera2 would need a YUV_420_888→NV21 stride
 * conversion) and is still functional on every supported API level.
 *
 * Typical setup: the phone held with its rear camera facing outward from the
 * viewer (or the viewer removed) so the hand is visible — ordinary Cardboard
 * housings block the camera, which is why gaze + tap and Bluetooth
 * controllers remain the primary inputs.
 */
class HandTrackingSession(
    private val activity: Activity,
    private val onPinch: (PinchDetector.Result) -> Unit,
    private val onStatus: (String) -> Unit = {},
) {
    private var thread: HandlerThread? = null
    private var camHandler: Handler? = null
    private var mainHandler: Handler? = null
    private var camera: Camera? = null
    private var detector: PinchDetector? = null
    @Volatile private var lastPinch = false
    @Volatile var running = false
        private set

    fun start() {
        if (running) return
        running = true
        mainHandler = Handler(activity.mainLooper)
        thread = HandlerThread("zv-hand").also {
            it.start()
            camHandler = Handler(it.looper)
        }
        camHandler?.post { openCamera() }
    }

    private fun openCamera() {
        if (!running) return
        try {
            val cam = Camera.open() ?: run {
                postStatus("no camera available")
                return
            }
            val params = cam.parameters
            val sizes = params.supportedPreviewSizes
            // prefer a small NV21 preview — the detector samples every 4th px
            val size = sizes?.firstOrNull { it.width in 320..640 }
                ?: sizes?.lastOrNull()
            if (size != null) params.setPreviewSize(size.width, size.height)
            params.previewFormat = ImageFormat.NV21
            // focus is irrelevant for a blob heuristic; keep default
            cam.parameters = params

            val w = size?.width ?: 640
            val h = size?.height ?: 480
            detector = PinchDetector(w, h)

            cam.setPreviewCallback { data, _ ->
                val d = detector ?: return@setPreviewCallback
                val result = try {
                    d.analyze(data)
                } catch (_: Exception) {
                    return@setPreviewCallback
                }
                if (result.pinch && !lastPinch) {
                    mainHandler?.post { if (running) onPinch(result) }
                }
                lastPinch = result.pinch
            }
            cam.startPreview()
            camera = cam
            postStatus("hand tracking active ${w}x$h")
        } catch (e: SecurityException) {
            postStatus("camera permission denied")
            running = false
        } catch (e: Exception) {
            postStatus("camera failed: ${e.message}")
            running = false
        }
    }

    private fun postStatus(msg: String) {
        mainHandler?.post { onStatus(msg) }
    }

    fun stop() {
        running = false
        val cam = camera
        camera = null
        val handler = camHandler
        camHandler = null
        handler?.post {
            try {
                cam?.setPreviewCallback(null)
                cam?.stopPreview()
                cam?.release()
            } catch (_: Exception) {
            }
        }
        thread?.quitSafely()
        thread = null
        detector = null
    }

    companion object {
        const val PERMISSION = android.Manifest.permission.CAMERA
        const val PERMISSION_CODE = 77

        fun hasPermission(activity: Activity): Boolean =
            Build.VERSION.SDK_INT < 23 || activity.checkSelfPermission(PERMISSION) ==
                android.content.pm.PackageManager.PERMISSION_GRANTED
    }
}
