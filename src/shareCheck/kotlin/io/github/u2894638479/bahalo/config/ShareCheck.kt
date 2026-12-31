package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.config.RingInfo.Constraint.Companion.contains
import io.github.u2894638479.bahalo.math.HaloColor
import kotlinx.serialization.json.Json
import kotlin.math.abs

// A pre-migration single ring: raw DEFLATE + URL-safe Base64 without padding.
private const val LEGACY = "PYxNCsMgFITvMmsTjGBavE3Q1yrYRqLSSvDufXaR3fx8Mydss5FgJrVKgWNzoWYYOWst4Ck8fRnuJvAJrvihJTd5e6VIB8yJ0hLP8QhfchCwe9w5n1at7ktnsrRxf3Gpxkx_rr75elG9_wA"
private val players = PlayerRings()
private val beacons = BeaconLevelRings()

private fun player(list: MutableList<RingInfo>, selected: RingInfo? = null) =
    RingShare(list, selected, players.limit, players.ringConstraint()) { list }

private fun beacon(list: MutableList<RingInfo>) =
    RingShare(list, null, beacons.limit(1), beacons.ringConstraint(1)) { list }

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

private fun singleAndAtomicReplace() {
    val source = players.defaultRings()
    source.first().apply {
        cycle = -260L
        style = RingStyle.Pulse().apply { count = 12 }
        sampler = ColorSampler.Fixed().apply { color = HaloColor(-65281) }
    }
    val single = player(source, source.first()).code()
    check(single.startsWith("BAH1.PS."))
    val list = players.defaultRings()
    val before = list.toList()
    val share = player(list, list[1])
    var clipboard = " \n" + single.chunked(17).joinToString("\r\n") + "\t "
    share.paste { clipboard }
    check(share.preview?.changes?.isEmpty() == true && list == before)
    clipboard = "another value"
    check(share.confirm() && !share.confirm())
    check(list.first() === before.first() && list.last() !== before.last())
    val ring = list.last()
    check(ring.cycle == -260L && (ring.style as RingStyle.Pulse).count == 12)
    check((ring.sampler as ColorSampler.Fixed).color.rgbaInt == -65281)
    check(player(list, ring).code() == single)
    val stale = player(list, ring)
    stale.paste { single }
    list.removeLast()
    check(!stale.confirm() && stale.message?.key == "stale" && list.size == 1)
}

// Neither a small radius nor the presence of just one root determines the source or scope.
private fun explicitKind() {
    val source = beacons.defaultRings(1).take(1).toMutableList()
    source.first().apply { radius = 0.5; height = 0.4; width = 0.1 }
    val target = players.defaultRings()
    val selected = player(target, target.first())
    val before = Json.encodeToString(target)
    selected.reject(beacon(source).code(), "useGroup")
    val single = RingShare(source, source.single(), 1, beacons.ringConstraint(1)) { source }
    selected.paste { single.code() }
    val preview = checkNotNull(selected.preview)
    check(!preview.source.player && !preview.source.group && preview.scale == 0.72)
    check(preview.rings.single().radius == 0.36 && preview.fixedColors == listOf("1"))
    check(Json.encodeToString(target) == before)
    val group = player(target)
    group.paste { beacon(source).code() }
    check(group.confirm() && target.size == 1 && target.single().height == 0.70)
}

private fun groupsAndConstraints() {
    val source = beacons.defaultRings(1)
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
    val target = players.defaultRings()
    val before = Json.encodeToString(target)
    val group = player(target)
    group.reject(player(target, target.first()).code(), "useSingle")
    player(target, target.first()).reject(code, "useGroup")
    group.paste { code }
    val preview = checkNotNull(group.preview)
    check(!preview.source.player && preview.source.group && preview.scale < 1.0)
    check(preview.fixedColors == listOf("1", "2", "2.1"))
    check(preview.changes.any { it.field == "radius" })
    check(before == Json.encodeToString(target))
    check(group.confirm() && target.all { it in players.ringConstraint() })
    check(target[0].radius < target[1].radius && target[1].subRings.single().cycle == -321L)
    check(target.last().sides == 9 && !target.last().autoSide && target.last().cycle == 0L)
    val reverse = beacon(copy)
    reverse.paste { player(target).code() }
    check(reverse.confirm() && copy.all { it in beacons.ringConstraint(1) })
    check(copy[0].radius < copy[1].radius)

    val three = player(players.defaultRings().apply { add(players.newRing()) }).code()
    val normal = player(target)
    val unchanged = Json.encodeToString(target)
    val four = beacon(MutableList(4) { beacons.newRing(1) }).code()
    normal.reject(four, "capacity")
    check(normal.message!!.args.toList() == listOf(4, 3))
    val levelOne = mutableListOf<RingInfo>()
    beacon(levelOne).apply {
        paste { four }
        check(confirm() && levelOne.size == 4)
    }
    val five = beacons.defaultRings(4)
    beacon(levelOne).reject(RingShare(five, null, beacons.limit(4), beacons.ringConstraint(4)) { five }.code(), "capacity")
    check(levelOne.size == 4)
    repeat(2) { source[1].subRings += SubRingInfo() }
    val tooMany = beacon(source)
    tooMany.copy { error("Should not write an invalid ring") }
    check(tooMany.message?.key == "children")
    check(Json.encodeToString(target) == unchanged)
    player(target).apply {
        paste { three }
        check(confirm() && target.size == 3)
    }
}

private fun invalidAndStaleGroup() {
    val target = players.defaultRings()
    val code = player(target).code()
    val share = player(target)
    share.reject(code.replaceFirst("BAH1.", "BAH2."), "version")
    share.reject(code.replaceFirst(".PG.", ".BG."), "checksum")
    share.reject(LEGACY, "invalid")
    var active = target
    val stale = RingShare(target, null, players.limit, players.ringConstraint()) { active }
    stale.paste { code }
    active = mutableListOf()
    check(!stale.confirm() && target.size == 2 && active.isEmpty())
    val inPlace = player(target)
    inPlace.paste { code }
    check(inPlace.preview != null)
    val edited = target.first()
    edited.subRings += SubRingInfo()
    check(!inPlace.confirm() && inPlace.message?.key == "stale") { "Preview replaced newer in-place edits" }
    check(target.first() === edited && edited.subRings.size == 1)
    edited.subRings.clear()
    val invalidEdit = player(target)
    invalidEdit.paste { code }
    check(invalidEdit.preview != null)
    val width = edited.width
    edited.width = Double.NaN
    check(!invalidEdit.confirm() && invalidEdit.message?.key == "stale")
    edited.width = width
    val small = player(target, target.first())
    edited.sides = 101
    small.copy { error("Invalid geometry must not overwrite the clipboard") }
    check(small.message?.key == "cannotCopy")
}

private fun beaconToPlayerScaling() {
    val source = beacons.defaultRings(1)
    source[0].apply { radius = 10.0; width = 0.8; height = 9.0 }
    source[1].apply { radius = 15.0; width = 0.6; height = 9.0 }
    val target = players.defaultRings()
    val before = Json.encodeToString(target)
    val share = player(target)
    share.paste { beacon(source).code() }
    val preview = checkNotNull(share.preview)
    check(Json.encodeToString(target) == before) // paste is preview-only
    val scaled = preview.rings
    check(abs(scaled[0].radius - 0.24) < 1e-9)
    check(abs(scaled[1].radius - 0.36) < 1e-9)
    check(abs(scaled[0].width - 0.0192) < 1e-9)
    check(abs(scaled[1].width - 0.0144) < 1e-9)
    check(scaled.all { it.height == 0.70 })
    check(preview.changes.count { it.field == "height" && it.before == 9.0 && it.after == 0.70 } == 2)
    check(share.confirm())
    val unchanged = player(target)
    unchanged.paste { player(target).code() }
    check(unchanged.preview!!.changes.isEmpty() && unchanged.confirm())
    check(Json.encodeToString(target) == Json.encodeToString(scaled))

    for ((height, expected) in listOf(15.0 to 0.844, 180.0 to 1.0)) {
        source[1].height = height
        val spaced = player(target)
        spaced.paste { beacon(source).code() }
        val rings = spaced.preview!!.rings
        check(rings.first().height == 0.70 && abs(rings.last().height - expected) < 1e-9)
    }

    val nested = beacons.defaultRings(1).take(1).toMutableList()
    nested[0].apply {
        radius = 12.0
        width = 0.8
        height = 9.0
        subRings += SubRingInfo().apply {
            ringInfo.radius = 3.0
            ringInfo.width = 0.4
            ringInfo.height = -1.0
        }
    }
    val oneTarget = players.defaultRings().take(1).toMutableList()
    val single = RingShare(oneTarget, oneTarget.first(), 1, players.ringConstraint()) { oneTarget }
    val fromBeacon = RingShare(nested, nested.single(), 1, beacons.ringConstraint(1)) { nested }.code()
    check(fromBeacon.startsWith("BAH1.BS."))
    single.paste { fromBeacon }
    val item = checkNotNull(single.preview).rings.single()
    val child = item.subRings.single().ringInfo
    check(abs(item.radius - 0.288) < 1e-9) // reach = 12 + 3
    check(abs(child.radius - 0.072) < 1e-9 && abs(child.height + 0.024) < 1e-9)
    check(item.height == 0.70 && item in players.ringConstraint())
    check(single.confirm())
}

private fun radarOpacity() {
    val radar = RingStyle.Radar().apply { minAlpha = 0.6; maxAlpha = 1.0; length = 0.5 }
    fun alpha(angle: Double) = radar.color(angle, HaloColor.WHITE).rgbaInt and 255
    check(alpha(0.0) == 255 && alpha(0.25) == 204 && alpha(0.75) == 153)
    radar.length = 0.0
    check(alpha(0.0) == 153 && alpha(1.0) == 153)
}

private fun playerOpacity() {
    fun solidRadar() = RingStyle.Radar().apply { minAlpha = 1.0; maxAlpha = 1.0 }
    val ring = RingInfo()
    val group = mutableListOf(ring)
    check(!emptyList<RingInfo>().isOpaquePlayerGroup())
    check(!group.isOpaquePlayerGroup())
    ring.style = solidRadar()
    check(group.isOpaquePlayerGroup())
    ring.sampler = ColorSampler.Sample()
    check(!group.isOpaquePlayerGroup())
    val fixed = ColorSampler.Fixed()
    ring.sampler = fixed
    fixed.color = HaloColor.ofARGB(0xfeffff00.toInt())
    check(!group.isOpaquePlayerGroup())
    fixed.color = HaloColor.ofARGB(0xff000000.toInt())
    val pulse = RingStyle.Pulse().apply { minAlpha = 1.0; maxAlpha = 1.0 }
    val second = RingInfo().apply { style = pulse }
    group.add(second)
    check(group.isOpaquePlayerGroup())
    pulse.minAlpha = 0.15
    check(!group.isOpaquePlayerGroup())
    pulse.minAlpha = 1.0
    val child = SubRingInfo().apply { ringInfo.style = solidRadar() }
    second.subRings.add(child)
    check(group.isOpaquePlayerGroup())
    val nested = SubRingInfo()
    child.ringInfo.subRings.add(nested)
    check(!group.isOpaquePlayerGroup())
    nested.ringInfo.style = solidRadar()
    check(group.isOpaquePlayerGroup())
}

private fun rosterBehavior() {
    val players = PlayerRings()
    val legacy = players.defaultRings()
    players.map["legacy-key"] = legacy
    val roster = PlayerRoster(players)
    roster.encounter("not-rendered")
    check("not-rendered" in roster.names("self") && roster.current("not-rendered") == null)
    repeat(1024) { roster.rings("view-$it") }
    check(players.map.size == 1 && "legacy-key" in players.map)
    val names = roster.names("self")
    check(names.first() == "self" && names.containsAll(listOf("legacy-key", "view-0", "view-1023")))
    check(roster.names("self") === names)
    check(roster.names("other").first() == "other")
    val viewed = roster.edit("view-1")
    val copy = player(viewed).code()
    player(viewed).apply { paste { copy }; check(preview != null) }
    roster.flush()
    check(players.keys == setOf("legacy-key"))
    check(roster.edit("legacy-key") === legacy)
    check(!roster.staysListed("legacy-key", "self"))
    check(roster.staysListed("self", "self") && roster.staysListed("view-1", "self"))

    val expanded = roster.edit("edited")
    expanded.first().subRings += SubRingInfo().apply { ringInfo.radius = 4.0 }
    roster.flush()
    check(players.map["edited"] === expanded && roster.edit("edited") === expanded)
    check(players.map["legacy-key"] === legacy)

    val unchanged = roster.edit("untouched")
    roster.flush()
    check("untouched" !in players.map)
    unchanged.clear()
    roster.flush()
    check(players.map["untouched"]!!.isEmpty())
    roster.remove("edited")
    check("edited" !in players.map && "edited" in roster.names("self"))
    check(roster.rings("edited").size == 2)

    val importedTarget = roster.edit("imported")
    val share = RingShare(importedTarget, null, players.limit, players.ringConstraint()) { roster.current("imported") }
    share.paste { copy }
    check(share.confirm())
    roster.keep("imported")
    check(players.map["imported"] === importedTarget)

    val extra = roster.edit("third")
    extra.add(players.newRing())
    roster.flush()
    check(players.check().map.getValue("third").size == 3)
    roster.remove("third")
    roster.disconnect()
    val session = PlayerRoster(players)
    val temporary = session.rings("session-only")
    check(session.current("session-only") === temporary)
    val stale = RingShare(temporary, null, players.limit, players.ringConstraint()) { session.current("session-only") }
    stale.paste { copy }
    session.disconnect()
    check(!stale.confirm())
    check(session.current("session-only") == null)
    check(session.names("self") == setOf("self", "legacy-key", "imported", "untouched"))
    session.remove("legacy-key")
    check("legacy-key" !in session.names("self"))
}

private fun malformedInput() {
    val list = players.defaultRings()
    val before = Json.encodeToString(list)
    val share = player(list, list.first())
    val code = share.code()
    for (invalid in listOf("", "not a code!", LEGACY, code + "=", code.dropLast(2), code + "\u00a0")) {
        share.paste { code }
        check(share.preview != null)
        share.reject(invalid, "invalid")
    }
    share.reject("a".repeat(131073), "large")
    share.paste { error("clipboard unavailable") }
    check(share.message?.key == "clipboard" && !share.confirm())
    share.copy { error("clipboard unavailable") }
    check(share.message?.key == "clipboard" && Json.encodeToString(list) == before)
}

private fun fixedLimits() {
    val json = Json { ignoreUnknownKeys = true }
    for (flag in listOf("false", "true")) {
        val old = json.decodeFromString<Special>("""{"bonus":$flag,"clientCache":false}""")
        check(!old.clientCache && "bonus" !in json.encodeToString(old))
    }
    val player = PlayerRings()
    check(player.limit == 3 && player.defaultRings().size == 2)
    player.map["test"] = MutableList(4) { player.newRing() }
    check(player.check().map.getValue("test").size == 3)
    val levels = BeaconLevelRings()
    for (level in listOf(1, 4, 7)) {
        check(levels.defaultRings(level).size == level + 1)
        check(levels.limit(level) == level + 3)
        levels.map[level] = MutableList(level + 4) { levels.newRing(level) }
        check(levels.check().map.getValue(level).size == level + 3)
        check(levels.ringConstraint(level).radiusRange.endInclusive == (level + 3) * 50.0 + 100.0)
    }
}

fun main() {
    fixedLimits()
    checkBah1()
    singleAndAtomicReplace()
    explicitKind()
    groupsAndConstraints()
    invalidAndStaleGroup()
    beaconToPlayerScaling()
    radarOpacity()
    playerOpacity()
    rosterBehavior()
    malformedInput()
    checkEditorSessions()
    checkPersistence()
    checkBeaconCache()
    println("Halo sharing checks passed")
}
