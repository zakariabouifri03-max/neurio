package com.zakariavr.vrcore.streaming.moonlight

import com.zakariavr.vrcore.streaming.ConnectionManager
import com.zakariavr.vrcore.streaming.ConnectionManager.DiscoveredHost
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress

/**
 * GameStream host discovery (Sunshine / NVIDIA GameStream compatible).
 *
 * Sunshine answers the classic GameStream UDP discovery probe on port47984
 * with an XML document — the same one [ConnectionManager.parseGameStreamXml]
 * parses. This class wraps broadcast sending + collection and also offers
 * unicast probing of a known address (used after manual IP entry).
 *
 * The full pairing/RTSP/video transport of the Moonlight protocol is
 * intentionally NOT shipped in v1.0 — see docs/STREAMING.md for the analysis
 * and roadmap. Discovery, diagnostics and the VNC/RFB stream path are real.
 */
object GameStreamDiscovery {

    private const val DISCOVER = "DISCOVER"

    /** Broadcast discovery; returns hosts that answered with valid XML. */
    fun discover(timeoutMs: Long = 1500): List<DiscoveredHost> =
        ConnectionManager.discoverGameStream(timeoutMs)

    /** Unicast probe of one host (all GameStream service ports). */
    fun probe(address: String, timeoutMs: Long = 900): DiscoveredHost? {
        try {
            DatagramSocket().use { s ->
                s.soTimeout = 300
                val payload = DISCOVER.toByteArray(Charsets.US_ASCII)
                val target = InetAddress.getByName(address)
                for (port in intArrayOf(47984, 47989, 47998, 47999)) {
                    try {
                        s.send(DatagramPacket(payload, payload.size, target, port))
                    } catch (_: Exception) {
                    }
                }
                val deadline = System.currentTimeMillis() + timeoutMs
                val buf = ByteArray(8192)
                while (System.currentTimeMillis() < deadline) {
                    try {
                        val packet = DatagramPacket(buf, buf.size)
                        s.receive(packet)
                        val text = String(packet.data, 0, packet.length, Charsets.UTF_8)
                        if (text.contains("<")) {
                            return ConnectionManager.parseGameStreamXml(
                                text, address, ConnectionManager.GAMESTREAM_HTTPS_PORT,
                            )
                        }
                    } catch (_: java.net.SocketTimeoutException) {
                    }
                }
            }
        } catch (_: Exception) {
        }
        return null
    }

    /**
     * Status of a known GameStream host: which service ports are up.
     * Powers the "connection status" row in the UI.
     */
    data class PortStatus(
        val https: Boolean,
        val rtsp: Boolean,
        val control: Boolean,
        val video: Boolean,
    ) {
        val allUp: Boolean get() = https && rtsp && control && video
    }

    fun statusOf(address: String, timeoutMs: Int = 500): PortStatus = PortStatus(
        https = ConnectionManager.probeTcp(address, 47984, timeoutMs),
        rtsp = ConnectionManager.probeTcp(address, 47989, timeoutMs),
        control = ConnectionManager.probeTcp(address, 47990, timeoutMs),
        video = ConnectionManager.probeTcp(address, 47998, timeoutMs),
    )
}
