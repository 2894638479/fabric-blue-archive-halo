package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.config.RingInfo.Constraint.Companion.contains
import kotlinx.serialization.json.Json
import java.io.ByteArrayOutputStream
import java.util.Base64
import java.util.zip.Deflater
import java.util.zip.DeflaterOutputStream
import kotlin.random.Random

// A pre-migration single ring: raw DEFLATE + URL-safe Base64 without padding.
private const val LEGACY = "PYxNCsMgFITvMmsTjGBavE3Q1yrYRqLSSvDufXaR3fx8Mydss5FgJrVKgWNzoWYYOWst4Ck8fRnuJvAJrvihJTd5e6VIB8yJ0hLP8QhfchCwe9w5n1at7ktnsrRxf3Gpxkx_rr75elG9_wA"
private val players = PlayerRings()
private val beacons = BeaconLevelRings()

private fun player(list: MutableList<RingInfo>, selected: RingInfo? = null, bonus: Boolean = false) =
    RingShare(list, selected, players.ringNum(bonus), players.ringConstraint()) { list }

private fun beacon(list: MutableList<RingInfo>) =
    RingShare(list, null, beacons.ringNum(1, false), beacons.ringConstraint(1, false)) { list }

private fun RingShare.code(): String {
    var result = ""
    copy { result = it }
    check(result.isNotEmpty() && message?.key == "copied")
    return result
}

private fun RingShare.reject(code: String, key: String) {
    paste { code }
    check(preview == null && message?.key == key && !confirm()) { "Expected $key, got ${message?.key}" }
}

private fun legacyAndAtomicReplace() {
    val list = players.defaultRings(false)
    val before = list.toList()
    val share = player(list, list[1])
    var clipboard = " \n" + LEGACY.chunked(17).joinToString("\r\n") + "= "
    share.paste { clipboard }
    check(share.preview?.changes?.isEmpty() == true && list == before)
    clipboard = "another value"
    check(share.confirm() && !share.confirm())
    check(list.first() === before.first() && list.last() !== before.last())
    val ring = list.last()
    check(ring.cycle == -260L && (ring.style as RingStyle.Pulse).count == 12)
    check((ring.sampler as ColorSampler.Fixed).color.rgbaInt == -65281)
    val json = ShareCompression.decode(player(list, ring).code())
    check(Json.decodeFromString<RingInfo>(json).cycle == -260L)
    val stale = player(list, ring)
    stale.paste { LEGACY }
    list.removeLast()
    check(!stale.confirm() && stale.message?.key == "stale" && list.size == 1)
}

private fun groupsAndConstraints() {
    val source = beacons.defaultRings(1, false)
    source[1].apply {
        sides = 9
        autoSide = false
        cycle = 0
        subRings += SubRingInfo().apply {
            cycle = -321
            ringInfo.radius = 12.0
            ringInfo.width = 1.0
            ringInfo.sampler = ColorSampler.Sample()
        }
    }
    val code = beacon(source).code()
    val copy = mutableListOf<RingInfo>()
    beacon(copy).apply {
        paste { code }
        check(preview!!.changes.isEmpty() && copy.isEmpty() && confirm())
    }
    check(Json.encodeToString(copy) == Json.encodeToString(source))
    check(copy.first() !== source.first())
    val target = players.defaultRings(false)
    val before = Json.encodeToString(target)
    val group = player(target)
    group.reject(LEGACY, "useSingle")
    player(target, target.first()).reject(code, "useGroup")
    group.paste { code }
    val preview = checkNotNull(group.preview)
    check(preview.fixedColors == listOf("1", "2", "2.1"))
    check(preview.changes.any { it.field == "radius" })
    check(before == Json.encodeToString(target))
    check(group.confirm() && target.all { it in players.ringConstraint() })
    check(target[0].radius < target[1].radius && target[1].subRings.single().cycle == -321L)
    check(target.last().sides == 9 && !target.last().autoSide && target.last().cycle == 0L)
    val reverse = beacon(copy)
    reverse.paste { player(target).code() }
    check(reverse.confirm() && copy.all { it in beacons.ringConstraint(1, false) })
    check(copy[0].radius < copy[1].radius)

    val three = player(players.defaultRings(true), bonus = true).code()
    val normal = player(target)
    val unchanged = Json.encodeToString(target)
    normal.reject(three, "capacity")
    check(normal.message!!.args.toList() == listOf(3, 2))
    repeat(2) { source[1].subRings += SubRingInfo() }
    normal.reject(beacon(source).code(), "children")
    check(Json.encodeToString(target) == unchanged)
    player(target, bonus = true).apply {
        paste { three }
        check(confirm() && target.size == 3)
    }
}

private fun invalidAndStaleGroup() {
    val target = players.defaultRings(false)
    val code = player(target).code()
    val json = ShareCompression.decode(code)
    val share = player(target)
    share.reject(ShareCompression.encode(json.replace("\"version\":1", "\"version\":2")), "version")
    share.reject(ShareCompression.encode("""{"version":1,"player":true,"rings":[]}"""), "invalid")
    share.reject(ShareCompression.encode("""{"version":1,"player":true,"rings":[{},{"cycle":1}]}"""), "invalid")
    var active = target
    val stale = RingShare(target, null, 2, players.ringConstraint()) { active }
    stale.paste { code }
    active = mutableListOf()
    check(!stale.confirm() && target.size == 2 && active.isEmpty())
    val small = player(target, target.first())
    small.paste { ShareCompression.encode("""{"sides":2147483647,"cycle":1,"style":{"type":"pulse","count":-1}}""") }
    check(small.preview!!.changes.map { it.field }.containsAll(listOf("sides", "speed", "count")))
    check(small.confirm())
    val r = target.first()
    check(r.sides == 100 && r.speed == 5.0 && (r.style as RingStyle.Pulse).count == 2)
}

private fun rawCode(input: ByteArray): String {
    val output = ByteArrayOutputStream()
    val compressor = Deflater(9, true)
    try {
        DeflaterOutputStream(output, compressor).use { it.write(input) }
    } finally { compressor.end() }
    return Base64.getUrlEncoder().withoutPadding().encodeToString(output.toByteArray())
}

private fun malformedInput() {
    val list = players.defaultRings(false)
    val before = Json.encodeToString(list)
    val share = player(list, list.first())
    val bytes = Base64.getUrlDecoder().decode(LEGACY)
    val base64 = Base64.getUrlEncoder().withoutPadding()
    for (code in listOf("", "not a code!", base64.encodeToString(bytes.copyOf(bytes.size - 1)),
        base64.encodeToString(bytes + 0), rawCode(byteArrayOf(-1)), ShareCompression.encode("{}"),
        ShareCompression.encode("""{"radius":1e999}"""), ShareCompression.encode("[".repeat(5000)))) {
        share.paste { LEGACY }
        check(share.preview != null)
        share.reject(code, "invalid")
    }
    share.reject("a".repeat(400_000), "large")
    share.reject(rawCode(ByteArray(300_000)), "large")
    share.paste { error("clipboard unavailable") }
    check(share.message?.key == "clipboard" && !share.confirm())
    share.copy { error("clipboard unavailable") }
    check(share.message?.key == "clipboard" && Json.encodeToString(list) == before)
    val random = Random(17)
    val text = CharArray(180_000) { random.nextInt(32, 127).toChar() }.concatToString()
    check(ShareCompression.decode(ShareCompression.encode(text)) == text)
}

fun main() {
    legacyAndAtomicReplace()
    groupsAndConstraints()
    invalidAndStaleGroup()
    malformedInput()
    println("Halo sharing checks passed")
}
