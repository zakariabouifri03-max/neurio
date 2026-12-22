package com.zakariavr.vrcore.tracking

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.SystemClock

/**
 * Android sensor front-end for [HeadFusion].
 *
 * Prefers TYPE_GAME_ROTATION_VECTOR (magnetometer-free, drift-free locally,
 * ideal inside a viewer) and falls back to TYPE_ROTATION_VECTOR, plus the
 * gyroscope for dead-reckoning between absolute updates and for prediction.
 * Optionally reads accelerometer as a last-resort orientation source.
 */
class HeadTracker(context: Context) : SensorEventListener {

    val fusion = HeadFusion(predictionMs = 30f)

    private val sensorManager =
        context.getSystemService(Context.SENSOR_SERVICE) as SensorManager

    private var rotationSensor: Sensor? = null
    private var gyroSensor: Sensor? = null

    /** Total sensor events seen (diagnostics). */
    @Volatile var eventCount = 0L
        private set

    @Volatile private var usingGameRv = false

    fun start() {
        rotationSensor = sensorManager.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR)
            ?.also { usingGameRv = true }
            ?: sensorManager.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR)
        gyroSensor = sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE)
        rotationSensor?.let {
            sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME)
        }
        gyroSensor?.let {
            sensorManager.registerListener(this, it, SensorManager.SENSOR_DELAY_GAME)
        }
    }

    fun stop() {
        sensorManager.unregisterListener(this)
    }

    fun recenter() = fusion.recenter()

    fun usingGameRotationVector(): Boolean = usingGameRv

    override fun onSensorChanged(event: SensorEvent) {
        eventCount++
        when (event.sensor.type) {
            Sensor.TYPE_GAME_ROTATION_VECTOR, Sensor.TYPE_ROTATION_VECTOR -> {
                val q = event.values
                // event.values = [x, y, z, (w omitted)] for rotation vectors —
                // compute w to feed a full quaternion.
                val x = q[0]; val y = q[1]; val z = q[2]
                val w = kotlin.math.sqrt(
                    (1f - x * x - y * y - z * z).coerceAtLeast(0f),
                )
                val ts = if (event.timestamp > 0) event.timestamp else SystemClock.elapsedRealtimeNanos()
                fusion.onRotationVector(floatArrayOf(x, y, z, w), ts)
            }
            Sensor.TYPE_GYROSCOPE -> {
                val ts = if (event.timestamp > 0) event.timestamp else SystemClock.elapsedRealtimeNanos()
                fusion.onGyro(event.values[0], event.values[1], event.values[2], ts)
            }
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
}
