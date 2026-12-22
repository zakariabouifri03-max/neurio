package com.zakariavr.vrcore.streaming

import com.zakariavr.vrcore.workspace.MiniJson
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Host discovery + network diagnostics.
 *
 *  - GameStream (Sunshine/GFE): UDP broadcast "DISCOVER" on port47984/47998,
 *    servers answer with an XML document (parsed here — unit tested with
 *    fixtures).
 *  - VNC has no standard discovery: we probe the local subnet's common RFB
 *    port (5900+) with a fast parallel TCP scan plus manual entry.
 *  - [probeTcp] powers the connection-diagnostics panel (latency to a host).
 */
object ConnectionManager {

    const val GAMESTREAM_HTTPS_PORT = 47984
    const val GAMESTREAM_RTSP_PORT = 47989
    const val GAMESTREAM_CONTROL_PORT = 47990
    const val GAMESTREAM_DISCOVER_PORT = 47984
    const val GAMESTREAM_VIDEO_PORT = 47998
    const val VNC_DEFAULT_PORT = 5900

    data class DiscoveredHost(
        val name: String,
        val address: String,
        val port: Int,
        val kind: Kind,
        val uuid: String = "",
        val appCount: Int = -1,
    ) {
        enum class Kind { GAMESTREAM, VNC }
    }

    /** Parse a GameStream discovery/serverinfo XML document. */
    fun parseGameStreamXml(xml: String, address: String, port: Int): DiscoveredHost? {
        return try {
            val tag = { name: String ->
                Regex("<$name>(.*?)</$name>", RegexOption.DOT_MATCHES_ALL)
                    .find(xml)?.groupValues?.get(1)?.trim()
            }
            // Sunshine/GameStream send status_code as an attribute of <root>;
            // accept an element too for tolerant parsing.
            val status = Regex("status_code\\s*=\\s*\"(\\d+)\"").find(xml)?.groupValues?.get(1)
                ?: tag("status_code")
                ?: "200"
            if (status != "200") return null
            val hostname = tag("hostname") ?: return null
            val uuid = tag("uuid") ?: ""
            val appCount = tag("appcount")?.toIntOrNull() ?: -1
            DiscoveredHost(hostname, address, port, DiscoveredHost.Kind.GAMESTREAM, uuid, appCount)
        } catch (_: Exception) {
            null
        }
    }

    /**
     * Broadcast a GameStream DISCOVER request and collect answers for
     * [timeoutMs]. Runs on the calling thread (use a background thread).
     */
    fun discoverGameStream(timeoutMs: Long = 1500): List<DiscoveredHost> {
        val found = LinkedHashMap<String, DiscoveredHost>()
        try {
            DatagramSocket().use { socket ->
                socket.broadcast = true
                socket.soTimeout = 400
                val payload = "DISCOVER".toByteArray(Charsets.US_ASCII)
                val broadcast = InetAddress.getByName("255.255.255.255")
                for (port in intArrayOf(GAMESTREAM_DISCOVER_PORT, GAMESTREAM_VIDEO_PORT)) {
                    try {
                        socket.send(DatagramPacket(payload, payload.size, broadcast, port))
                    } catch (_: Exception) {
                    }
                }
                // also hit the loopback-adjacent broadcast of each interface is
                // handled by255.255.255.255 above; some routers need subnet
                // broadcast — resolved best-effort below.
                val deadline = System.currentTimeMillis() + timeoutMs
                val buf = ByteArray(8192)
                while (System.currentTimeMillis() < deadline) {
                    try {
                        val packet = DatagramPacket(buf, buf.size)
                        socket.receive(packet)
                        val text = String(packet.data, 0, packet.length, Charsets.UTF_8)
                        if (text.contains("<")) {
                            val host = parseGameStreamXml(
                                text, packet.address.hostAddress ?: "", packet.port,
                            )
                            if (host != null) found[host.address] = host
                        }
                    } catch (_: java.net.SocketTimeoutException) {
                        // keep waiting until the deadline
                    }
                }
            }
        } catch (_: Exception) {
        }
        return found.values.toList()
    }

    /** Fast parallel TCP probe of a subnet for RFB servers (5900..5910). */
    fun discoverVnc(subnetPrefix: String, timeoutMs: Int = 250): List<DiscoveredHost> {
        val pool = Executors.newFixedThreadPool(32)
        val found = java.util.Collections.synchronizedList(ArrayList<DiscoveredHost>())
        val running = AtomicBoolean(true)
        val tasks = ArrayList<java.util.concurrent.Future<*>>()
        for (i in 1..254) {
            val ip = "$subnetPrefix.$i"
            tasks.add(pool.submit {
                if (!running.get()) return@submit
                for (port in VNC_DEFAULT_PORT..VNC_DEFAULT_PORT + 10) {
                    if (probeTcp(ip, port, timeoutMs)) {
                        found.add(DiscoveredHost("VNC $ip", ip, port, DiscoveredHost.Kind.VNC))
                        break
                    }
                }
            })
        }
        tasks.forEach {
            try {
                it.get((timeoutMs * 3L + 2000L), TimeUnit.MILLISECONDS)
            } catch (_: Exception) {
                it.cancel(true)
            }
        }
        running.set(false)
        pool.shutdownNow()
        return found.toList()
    }

    /** TCP connect probe; returns reachable + round-trip ms (-1 = failed). */
    fun probeTcp(host: String, port: Int, timeoutMs: Int = 800): Boolean =
        probeLatency(host, port, timeoutMs) >= 0

    fun probeLatency(host: String, port: Int, timeoutMs: Int = 800): Long {
        return try {
            val start = System.nanoTime()
            Socket().use { s ->
                s.connect(InetSocketAddress(host, port), timeoutMs)
            }
            (System.nanoTime() - start) / 1_000_000
        } catch (_: Exception) {
            -1L
        }
    }

    /** Guess the LAN subnet prefix (e.g. "192.168.1") from an active route. */
    fun localSubnetPrefix(): String {
        return try {
            java.net.NetworkInterface.getNetworkInterfaces().toList()
                .filter { it.isUp && !it.isLoopback }
                .flatMap { it.inetAddresses.toList() }
                .firstOrNull { !it.isLoopbackAddress && it is java.net.Inet4Address }
                ?.let { addr ->
                    val parts = addr.hostAddress.split(".")
                    if (parts.size == 4) "${parts[0]}.${parts[1]}.${parts[2]}" else null
                } ?: "192.168.1"
        } catch (_: Exception) {
            "192.168.1"
        }
    }

    /**
     * Network diagnostics snapshot for the UI: local address, gateway reach,
     * host reachability and latency.
     */
    data class Diagnostics(
        val localAddress: String,
        val subnet: String,
        val hostReachable: Boolean,
        val hostLatencyMs: Long,
        val note: String,
    )

    fun diagnose(host: String, port: Int): Diagnostics {
        val subnet = localSubnetPrefix()
        val local = try {
            java.net.NetworkInterface.getNetworkInterfaces().toList()
                .filter { it.isUp && !it.isLoopback }
                .flatMap { it.inetAddresses.toList() }
                .firstOrNull { it is java.net.Inet4Address }?.hostAddress ?: "unknown"
        } catch (_: Exception) {
            "unknown"
        }
        val latency = probeLatency(host, port)
        return Diagnostics(
            localAddress = local,
            subnet = subnet,
            hostReachable = latency >= 0,
            hostLatencyMs = latency,
            note = if (latency >= 0) "TCP connect OK" else "no route / host down / port closed",
        )
    }

    /** Serialise a host list for persistence (MiniJson). */
    fun hostsToJson(hosts: List<DiscoveredHost>): String = MiniJson.write(
        MiniJson.arr(
            *hosts.map {
                MiniJson.obj(
                    "name" to MiniJson.str(it.name),
                    "addr" to MiniJson.str(it.address),
                    "port" to MiniJson.num(it.port),
                    "kind" to MiniJson.str(it.kind.name),
                    "uuid" to MiniJson.str(it.uuid),
                )
            }.toTypedArray(),
        ),
    )

    fun hostsFromJson(json: String): List<DiscoveredHost> = try {
        MiniJson.parse(json).arr().items.map {
            val o = it.obj()
            DiscoveredHost(
                name = o.fields["name"]?.optStr("host") ?: "host",
                address = o.fields["addr"]?.optStr("") ?: "",
                port = o.fields["port"]?.optInt(VNC_DEFAULT_PORT) ?: VNC_DEFAULT_PORT,
                kind = if (o.fields["kind"]?.optStr("") == "GAMESTREAM") {
                    DiscoveredHost.Kind.GAMESTREAM
                } else DiscoveredHost.Kind.VNC,
                uuid = o.fields["uuid"]?.optStr("") ?: "",
            )
        }
    } catch (_: Exception) {
        emptyList()
    }
}
