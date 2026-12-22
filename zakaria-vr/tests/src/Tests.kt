package zvakaria.tests

import com.zakariavr.vrcore.input.GazeDwell
import com.zakariavr.vrcore.math.Mat4
import com.zakariavr.vrcore.math.Quat
import com.zakariavr.vrcore.math.Vec3
import com.zakariavr.vrcore.media.VideoFormats
import com.zakariavr.vrcore.perf.FrameStats
import com.zakariavr.vrcore.streaming.ConnectionManager
import com.zakariavr.vrcore.streaming.vnc.ZRLE
import com.zakariavr.vrcore.tracking.HeadFusion
import com.zakariavr.vrcore.workspace.MiniJson
import com.zakariavr.vrcore.workspace.ScreenSource
import com.zakariavr.vrcore.workspace.ScreenSpec
import com.zakariavr.vrcore.workspace.Workspace
import com.zakariavr.vrcore.workspace.WorkspaceLayout
import kotlin.math.PI
import kotlin.math.abs

// ---------------------------------------------------------------- harness

var passed = 0
var failed = 0

fun check(name: String, cond: Boolean, detail: String = "") {
    if (cond) {
        passed++
        println("  PASS  $name")
    } else {
        failed++
        println("  FAIL  $name ${if (detail.isNotEmpty()) "— $detail" else ""}")
    }
}

fun near(name: String, actual: Float, expected: Float, eps: Float = 1e-4f) =
    check(name, abs(actual - expected) <= eps, "got $actual want $expected")

fun main() {
    println("== ZAKARIA VR unit tests ==")
    testMath()
    testQuat()
    testMat4()
    testWorkspace()
    testMiniJson()
    testHeadFusion()
    testGazeDwell()
    testFrameStats()
    testVideoFormats()
    testZrle()
    testGameStreamXml()
    testConnectionDiagnostics()
    testStereoRenderer()
    println("== $passed passed, $failed failed ==")
    if (failed > 0) throw AssertionError("$failed test(s) failed")
}

// ---------------------------------------------------------------- math

fun testMath() {
    println("-- math --")
    val v = Vec3(1f, 2f, 3f)
    near("length", v.length(), kotlin.math.sqrt(14f))
    near("normalized", v.normalized().length(), 1f, 1e-5f)
    near("dot orthogonal", Vec3(1f, 0f, 0f).dot(Vec3(0f, 1f, 0f)), 0f)
    val c = Vec3(1f, 0f, 0f).cross(Vec3(0f, 1f, 0f))
    near("cross z", c.z, 1f)
    val r = Quat.fromAxisAngle(Vec3.UP, (PI / 2).toFloat()).rotate(Vec3(1f, 0f, 0f))
    near("quat yaw90 maps x→-z", r.z, -1f, 1e-3f)
    val back = Quat.fromAxisAngle(Vec3.UP, (-PI / 2).toFloat()).rotate(r)
    near("inverse maps back", back.x, 1f, 1e-3f)
}

fun testQuat() {
    println("-- quat --")
    val v = Vec3(1f, 0f, 0f)
    near("identity rotate", Quat.IDENTITY.rotate(v).x, 1f)

    val yaw90 = Quat.fromAxisAngle(Vec3.UP, (PI / 2).toFloat())
    val r = yaw90.rotate(Vec3(0f, 0f, -1f))
    near("yaw90 maps -z→-x? ", r.x, -1f, 1e-3f)

    // composition: yaw then pitch equals Euler yaw*pitch
    val a = Quat.fromAxisAngle(Vec3.UP, 0.5f)
    val b = Quat.fromAxisAngle(Vec3(1f, 0f, 0f), 0.3f)
    val ab = a * b
    val single = Quat.fromEuler(0.5f, 0.3f, 0f)
    val probe = Vec3(0.3f, -0.5f, -1f)
    val d = (ab.rotate(probe) - single.rotate(probe)).length()
    check("compose≈euler", d < 1e-4f, "diff=$d")

    val inv = yaw90.conjugate()
    near("conjugate roundtrip", (yaw90 * inv).rotate(v).x, 1f, 1e-3f)

    val m = yaw90.toMat4()
    val mp = m.transformPoint(Vec3(0f, 0f, -1f))
    near("quat→mat4 yaw", mp.x, -1f, 1e-3f)
}

fun testMat4() {
    println("-- mat4 --")
    val p = Mat4.translation(1f, 2f, 3f).transformPoint(Vec3.ZERO)
    near("translate x", p.x, 1f)
    near("translate y", p.y, 2f)

    val ry = Mat4.rotation(Quat.fromAxisAngle(Vec3.UP, (PI / 2).toFloat()))
    val rp = ry.transformPoint(Vec3(1f, 0f, 0f))
    near("rotY x→-z", rp.z, -1f, 1e-3f)

    val composed = ry * Mat4.translation(1f, 0f, 0f)
    val cp = composed.transformPoint(Vec3.ZERO)
    near("Ry*T", cp.z, -1f, 1e-3f)

    // invert roundtrip
    val t = Mat4.translation(3f, -2f, 5f)
    val back = t.invert().transformPoint(t.transformPoint(Vec3(1f, 1f, 1f)))
    near("invert x", back.x, 1f, 1e-3f)
    near("invert y", back.y, 1f, 1e-3f)
}

// ------------------------------------------------------------- workspace

fun testWorkspace() {
    println("-- workspace --")
    val ws = Workspace.singleMonitor()
    check("single has1 screen", ws.screens.size == 1)

    ws.loadLayout(Workspace.tripleMonitors().toLayout("triple", "workstation"))
    check("triple has3 screens", ws.screens.size == 3)

    val mid = ws.screens[1]
    ws.select(mid.id)
    check("selected mid", ws.selectedId == mid.id)

    ws.patch(mid.id) { it.copy(distanceM = 5f) }
    check("patch applied", ws.screens[1].distanceM == 5f)

    ws.toggleMinimized(mid.id)
    check("minimized", ws.screens[1].minimized)
    ws.toggleMinimized(mid.id)
    check("restored", !ws.screens[1].minimized)

    ws.remove(mid.id)
    check("removed", ws.screens.size == 2)

    ws.loadLayout(Workspace.cinemaScreen().toLayout("cinema", "cinema"))
    val cinema = ws.screens[0]
    check("cinema big", cinema.widthM > 4f)

    // round-trip through WorkspaceLayout persistence
    val layout = ws.toLayout("t", "space")
    val json = layout.toJsonString()
    val back = WorkspaceLayout.fromJsonString(json)
    check("layout roundtrip name", back.name == "t", back.name)
    check("layout roundtrip env", back.environmentId == "space", back.environmentId)
    check("layout roundtrip count", back.screens.size == 1, "${back.screens.size}")
    check(
        "layout roundtrip width",
        abs(back.screens[0].widthM - cinema.widthM) < 0.01f,
        "${back.screens[0].widthM} vs ${cinema.widthM}",
    )
    check("layout roundtrip source", back.screens[0].source == ScreenSource.EMPTY)

    // ids stay unique after add
    val before = ws.screens.map { it.id }.toSet()
    ws.add(ScreenSpec(id = 0, label = "new", yawDeg = 0f, distanceM = 3f, widthM = 1f, heightM = 1f))
    check("unique ids", ws.screens.map { it.id }.toSet().size == ws.screens.size)
    check("old ids kept", before.all { id -> ws.screens.any { it.id == id } })
    check("added one", ws.screens.size == 2)
}

// ------------------------------------------------------------- minijson

fun testMiniJson() {
    println("-- minijson --")
    val json = MiniJson.write(
        MiniJson.obj(
            "name" to MiniJson.str("zakaria"),
            "n" to MiniJson.num(42),
            "f" to MiniJson.num(3.5),
            "b" to MiniJson.bool(true),
            "arr" to MiniJson.arr(MiniJson.num(1), MiniJson.num(2)),
            "nested" to MiniJson.obj("k" to MiniJson.str("v")),
            "empty" to MiniJson.str(""),
        ),
    )
    val root = MiniJson.parse(json).obj()
    check("str", root.fields["name"]!!.str() == "zakaria")
    check("int", root.fields["n"]!!.int() == 42)
    check("float", abs(root.fields["f"]!!.float() - 3.5f) < 1e-6f)
    check("bool", root.fields["b"]!!.bool())
    check("arr size", root.fields["arr"]!!.arr().items.size == 2)
    check("nested", root.fields["nested"]!!.obj().fields["k"]!!.str() == "v")
    check("empty str roundtrip", root.fields["empty"]!!.str() == "")

    // escapes survive write→parse
    val tricky = MiniJson.write(MiniJson.str("a\"b\\c\nd\te"))
    check("escapes survive", MiniJson.parse(tricky).str() == "a\"b\\c\nd\te")

    val uni = MiniJson.write(MiniJson.str("héllo\t\u0001"))
    check("unicode+ctrl", MiniJson.parse(uni).str() == "héllo\t\u0001")

    // numbers round-trip
    val nums = MiniJson.write(MiniJson.obj("a" to MiniJson.num(-1.5), "b" to MiniJson.num(1e6)))
    val np = MiniJson.parse(nums).obj()
    check("neg float", abs(np.fields["a"]!!.float() + 1.5f) < 1e-6f)
    check("big num", abs(np.fields["b"]!!.float() - 1e6f) < 1f)

    var threw = false
    try {
        MiniJson.parse("{broken")
    } catch (_: Exception) {
        threw = true
    }
    check("bad json throws", threw)
}

// ------------------------------------------------------------ head fusion

fun testHeadFusion() {
    println("-- head fusion --")
    val f = HeadFusion()

    f.onRotationVector(floatArrayOf(0f, 0f, 0f, 1f), 1_000_000L)
    near("identity yaw", Math.toDegrees(HeadFusion.yawAt(f.orientation()).toDouble()).toFloat(), 0f, 0.5f)

    //90° yaw rotation vector (x,y,z,w of a +90° yaw quat)
    val q90 = Quat.fromAxisAngle(Vec3.UP, (PI / 2).toFloat())
    f.onRotationVector(floatArrayOf(q90.x, q90.y, q90.z, q90.w), 2_000_000L)
    near("rv yaw90", Math.toDegrees(HeadFusion.yawAt(f.orientation()).toDouble()).toFloat(), 90f, 1f)

    // stationary gyro keeps it stable
    f.onGyro(0f, 0f, 0f, 3_000_000L)
    near("stationary", Math.toDegrees(HeadFusion.yawAt(f.orientation()).toDouble()).toFloat(), 90f, 1f)

    // recenter zeroes yaw
    f.recenterYaw()
    near("recenterYaw →0", Math.toDegrees(HeadFusion.yawAt(f.orientation()).toDouble()).toFloat(), 0f, 0.001f)

    // full recenter zeroes the whole pose (yaw at least)
    f.recenter()
    near("recenter →0 yaw", Math.toDegrees(HeadFusion.yawAt(f.orientation()).toDouble()).toFloat(), 0f, 0.001f)

    // prediction extrapolates a constant-rate rotation
    val f2 = HeadFusion()
    f2.predictionMs = 30f
    f2.onRotationVector(floatArrayOf(0f, 0f, 0f, 1f), 0L)
    val half = (PI / 2).toFloat()          //90°/s in rad/s
    f2.onGyro(0f, half, 0f, 1_000_000_000L)
    val baseYaw = Math.toDegrees(HeadFusion.yawAt(f2.orientationAt(1_000_000_000L)).toDouble())
    val predYaw = Math.toDegrees(HeadFusion.yawAt(f2.orientationAt(1_000_000_000L + 30_000_000L)).toDouble())
    check("prediction extends rotation", predYaw > baseYaw + 1.0, "base=$baseYaw pred=$predYaw")
    check("prediction≈+2.7°", abs(predYaw - (baseYaw + 2.7)) < 0.6, "pred=$predYaw")
}

// ------------------------------------------------------------ gaze dwell

fun testGazeDwell() {
    println("-- gaze dwell --")
    var clicked = -2
    var hover = -2
    val dwell = GazeDwell(dwellMs = 500L, resetGraceMs = 120L)
    dwell.listener = object : GazeDwell.Listener {
        override fun onDwellClick(targetId: Int) {
            clicked = targetId
        }

        override fun onHoverChanged(targetId: Int) {
            hover = targetId
        }
    }

    dwell.onHover(1, 0L)                     // within grace → ignored
    check("grace ignores first", dwell.currentTarget() == -1)

    dwell.onHover(1, 150L)                   // persists past grace → accepted
    check("hover accepted", hover == 1 && dwell.currentTarget() == 1)
    near("progress at start", dwell.progress, 0f, 0.01f)

    dwell.onHover(1, 400L)
    near("progress mid", dwell.progress, 0.5f, 0.02f)

    dwell.onHover(1, 649L)
    check("not yet fired", clicked == -2)
    dwell.onHover(1, 650L)
    check("click fired", clicked == 1, "clicked=$clicked")
    check("ring restarts", dwell.progress == 0f)

    // switching target resets the ring
    dwell.onHover(2, 700L)
    check("target switch", dwell.currentTarget() == 2 && dwell.progress < 0.05f)

    // idle clears
    dwell.onHover(-1, 900L)
    check("idle clears", dwell.currentTarget() == -1 && dwell.progress == 0f)

    // short dwell pref fires early
    val short = GazeDwell(dwellMs = 100L)
    var c2 = -2
    short.listener = object : GazeDwell.Listener {
        override fun onDwellClick(targetId: Int) {
            c2 = targetId
        }

        override fun onHoverChanged(targetId: Int) = Unit
    }
    short.onHover(9, 0L)
    short.onHover(9, 150L)
    short.onHover(9, 250L)
    check("short dwell fires", c2 == 9, "c2=$c2")

    // manual reset
    short.reset(300L)
    check("reset clears", short.currentTarget() == -1 && short.progress == 0f)
}

// ------------------------------------------------------------ frame stats

fun testFrameStats() {
    println("-- frame stats --")
    val s = FrameStats(window = 120)
    val base = 1_000_000_000L
    repeat(120) { i -> s.onFrame(base + i * 8_333_333L) }   //8.33 ms frames
    var snap = s.snapshot()
    near("fps ≈120", snap.fps, 120f, 2f)
    near("avg ≈8.33ms", snap.avgMs, 8.33f, 0.5f)
    check("no hitches", snap.hitches == 0, "${snap.hitches}")
    check("frames counted", snap.frames == 120L, "${snap.frames}")

    // one34 ms hitch
    s.onFrame(base + 120 * 8_333_333L + 34_000_000L)
    snap = s.snapshot()
    check("hitch counted", snap.hitches == 1, "${snap.hitches}")
    check("worst shows hitch", snap.worstMs > 30f, "${snap.worstMs}")

    s.reset()
    snap = s.snapshot()
    check("reset", snap.frames == 0L && snap.hitches == 0)
}

// ---------------------------------------------------------- video formats

fun testVideoFormats() {
    println("-- video formats --")
    val flat = VideoFormats.fromName("movie.mp4", 1920, 1080)
    check("plain flat", flat.projection == VideoFormats.Projection.FLAT && flat.stereo == VideoFormats.StereoLayout.MONO)

    val sbs = VideoFormats.fromName("clip_sbs.mp4", 3840, 1080)
    check("sbs by name", sbs.stereo == VideoFormats.StereoLayout.SBS, describe(sbs))
    check("sbs proj flat", sbs.projection == VideoFormats.Projection.FLAT)

    val tb = VideoFormats.fromName("movie_tb.mp4", 1920, 2160)
    check("top-bottom", tb.stereo == VideoFormats.StereoLayout.TOP_BOTTOM, describe(tb))

    val p360 = VideoFormats.fromName("tour_360.mp4", 3840, 1920)
    check("360 by name", p360.projection == VideoFormats.Projection.EQUIRECT_360, describe(p360))
    check("360 defaults mono", p360.stereo == VideoFormats.StereoLayout.MONO)

    val p180 = VideoFormats.fromName("front_180.mp4", 2880, 1440)
    check("180 by name", p180.projection == VideoFormats.Projection.EQUIRECT_180)

    val sbs360 = VideoFormats.fromName("clip_sbs_360.mp4", 7680, 3840)
    check("sbs360 stereo", sbs360.stereo == VideoFormats.StereoLayout.SBS)
    check("sbs360 proj", sbs360.projection == VideoFormats.Projection.EQUIRECT_360)

    check("aspect SBS", VideoFormats.fromResolution(4000, 1000).stereo == VideoFormats.StereoLayout.SBS)
    check("16:9 not SBS", VideoFormats.fromResolution(1920, 1080).stereo == VideoFormats.StereoLayout.MONO)

    val uvL = VideoFormats.leftEyeUv(sbs)
    val uvR = VideoFormats.rightEyeUv(sbs)
    check("sbs left u1=0.5", abs(uvL[2] - 0.5f) < 1e-6f)
    check("sbs right u0=0.5", abs(uvR[0] - 0.5f) < 1e-6f)

    check("spherical360", VideoFormats.isSpherical(p360))
    check("flat not spherical", !VideoFormats.isSpherical(flat))
    check("describe non-empty", VideoFormats.describe(p360).isNotEmpty())
}

private fun describe(f: VideoFormats.Format) = VideoFormats.describe(f)

// ----------------------------------------------------------------- ZRLE

/** little-endian CPIXEL bytes (B,G,R) of an ARGB int */
private fun cpix(argb: Int): ByteArray = byteArrayOf(
    (argb and 0xff).toByte(),
    ((argb shr 8) and 0xff).toByte(),
    ((argb shr 16) and 0xff).toByte(),
)

fun testZrle() {
    println("-- ZRLE --")

    // --- raw tile (subencoding0),2×1, two pixels
    val red = 0xFFFF0000.toInt()
    val green = 0xFF00FF00.toInt()
    val raw = byteArrayOf(0) + cpix(red) + cpix(green)
    var dest = IntArray(2)
    var consumed = ZRLE.decodeTile(raw, 0, raw.size, dest, 2, 1, 0, 0, 2, 1)
    check("raw consumed", consumed == raw.size, "$consumed")
    check("raw red", dest[0] == red, dest[0].toString(16))
    check("raw green", dest[1] == green, dest[1].toString(16))

    // --- solid tile (subencoding1)
    val blue = 0xFF0000FF.toInt()
    val solid = byteArrayOf(1) + cpix(blue)
    dest = IntArray(4)
    consumed = ZRLE.decodeTile(solid, 0, solid.size, dest, 2, 2, 0, 0, 2, 2)
    check("solid consumed", consumed == solid.size)
    check("solid fills4", dest.all { it == blue })

    // --- packed palette,2 colors,1 bit/pixel (subencoding2)
    //    tile4×1 → index bits MSB-first:1,0,1,0 → byte0b1010_0000
    val pal2 = byteArrayOf(2) + cpix(red) + cpix(blue) + 0b10100000.toByte()
    dest = IntArray(4)
    consumed = ZRLE.decodeTile(pal2, 0, pal2.size, dest, 4, 1, 0, 0, 4, 1)
    check("palette2 consumed", consumed == pal2.size, "$consumed")
    // MSB-first indices of0b10100000 →1,0,1,0 → pal[1],pal[0],pal[1],pal[0]
    check("palette2 pattern", dest[0] == blue && dest[1] == red && dest[2] == blue && dest[3] == red,
        dest.joinToString { it.toString(16) })

    // --- plain RLE (subencoding128): solid run of10 in a4×3 tile (12 px)
    val plainRle = byteArrayOf(0x80.toByte()) + cpix(green) + byteArrayOf(11)  // run =1+11=12
    dest = IntArray(12)
    consumed = ZRLE.decodeTile(plainRle, 0, plainRle.size, dest, 4, 3, 0, 0, 4, 3)
    check("plain rle consumed", consumed == plainRle.size, "$consumed")
    check("plain rle fills", dest.all { it == green })

    // --- palette RLE (subencoding130 =128+2): palette of2, then a run
    //     index byte128|0=128 → run of palette[0], then length11 →12 red
    val palRle = byteArrayOf(130.toByte()) + cpix(red) + cpix(blue) + byteArrayOf(128.toByte(), 11)
    dest = IntArray(12)
    consumed = ZRLE.decodeTile(palRle, 0, palRle.size, dest, 4, 3, 0, 0, 4, 3)
    check("palette rle consumed", consumed == palRle.size, "$consumed")
    check("palette rle run", dest.all { it == red })

    // --- tile offset respected (absolute x/y write)
    dest = IntArray(4)  //2×2 dest
    ZRLE.decodeTile(solid, 0, solid.size, dest, 2, 2, 1, 1, 1, 1)
    check("offset write", dest[3] == blue && dest[0] == 0)

    // --- multi-tile stream: two raw tiles back to back (as a rect would)
    val t1 = byteArrayOf(0) + cpix(red) + cpix(red)
    val t2 = byteArrayOf(0) + cpix(blue) + cpix(blue)
    val both = t1 + t2
    dest = IntArray(4)
    val after1 = ZRLE.decodeTile(both, 0, both.size, dest, 2, 2, 0, 0, 2, 1)
    val after2 = ZRLE.decodeTile(both, after1, both.size, dest, 2, 2, 0, 1, 2, 1)
    check("tile chain consumed", after1 == t1.size && after2 == both.size,
        "after1=$after1 after2=$after2 size=${both.size}")
    check("tile chain pixels", dest[0] == red && dest[1] == red && dest[2] == blue && dest[3] == blue,
        dest.joinToString { it.toString(16) })
}

// ------------------------------------------------------ GameStream XML

fun testGameStreamXml() {
    println("-- gamestream xml --")
    val xml = """
        <root status_code="200">
          <hostname>sunshine-box</hostname>
          <mac>aa:bb:cc:dd:ee:ff</mac>
          <uuid>1234-5678</uuid>
          <uniqueid>0123456789</uniqueid>
          <appcount>12</appcount>
        </root>
    """.trimIndent()
    val host = ConnectionManager.parseGameStreamXml(xml, "192.168.1.50", 47984)
    check("parsed", host != null)
    check("name", host?.name == "sunshine-box", "${host?.name}")
    check("address", host?.address == "192.168.1.50")
    check("uuid", host?.uuid == "1234-5678")
    check("appcount", host?.appCount == 12, "${host?.appCount}")
    check("kind", host?.kind == ConnectionManager.DiscoveredHost.Kind.GAMESTREAM)

    val err = ConnectionManager.parseGameStreamXml(
        """<root status_code="401"><hostname>x</hostname></root>""",
        "1.2.3.4", 47984,
    )
    check("status401 rejected", err == null)

    val junk = ConnectionManager.parseGameStreamXml("not xml at all", "1.2.3.4", 47984)
    check("junk rejected", junk == null)

    val list = listOf(
        ConnectionManager.DiscoveredHost("a", "10.0.0.1", 47984, ConnectionManager.DiscoveredHost.Kind.GAMESTREAM, "u1", 3),
        ConnectionManager.DiscoveredHost("b", "10.0.0.2", 5900, ConnectionManager.DiscoveredHost.Kind.VNC),
    )
    val json = ConnectionManager.hostsToJson(list)
    val back = ConnectionManager.hostsFromJson(json)
    check("host list roundtrip", back.size == 2 && back[0].name == "a" && back[1].port == 5900,
        back.joinToString { it.name })
    check("host kind roundtrip", back[0].kind == ConnectionManager.DiscoveredHost.Kind.GAMESTREAM &&
        back[1].kind == ConnectionManager.DiscoveredHost.Kind.VNC)
}

// ----------------------------------------------------- network diagnostics

fun testConnectionDiagnostics() {
    println("-- connection --")
    val closed = ConnectionManager.probeLatency("127.0.0.1", 1, 300)
    check("closed port fails", closed < 0, "latency=$closed")

    val server = java.net.ServerSocket(0)
    try {
        val port = server.localPort
        val ms = ConnectionManager.probeLatency("127.0.0.1", port, 500)
        check("open port ok", ms >= 0, "latency=$ms")
        check("latency sane", ms < 500, "latency=$ms")
    } finally {
        server.close()
    }

    val subnet = ConnectionManager.localSubnetPrefix()
    check("subnet format", subnet.matches(Regex("""\d+\.\d+\.\d+""")), subnet)
}
