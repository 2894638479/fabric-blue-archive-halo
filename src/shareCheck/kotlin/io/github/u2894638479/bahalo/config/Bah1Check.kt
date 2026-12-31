package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.share.*
import kotlinx.serialization.json.*
import java.nio.ByteBuffer
import java.util.HexFormat
import kotlin.random.Random

private val standard = Bah1Codec.standard
private val hex = HexFormat.of()

private fun JsonObject.text(key: String) = getValue(key).jsonPrimitive.content

// Separate JSON fixture reader: comparing just decode(encode(x)) would miss swapped fields.
private fun JsonObject.expectedRing(): SharedRing {
    val style = getValue("style").jsonObject
    val min = style.text("minAlpha").toDouble()
    val max = style.text("maxAlpha").toDouble()
    val sampler = getValue("sampler").jsonObject
    return SharedRing(
        text("autoSide").toBooleanStrict(), text("sides").toInt(),
        text("radius").toDouble(), text("width").toDouble(), text("height").toDouble(), text("cycle").toLong(),
        when (style.text("type")) {
            "radar" -> SharedStyle.Radar(min, max, style.text("length").toDouble())
            "pulse" -> SharedStyle.Pulse(min, max, style.text("count").toInt())
            else -> error("Unknown fixture style")
        },
        when (sampler.text("type")) {
            "fixed" -> SharedSampler.Fixed(HexFormat.fromHexDigits(sampler.text("rgba").removePrefix("#")))
            "sample" -> SharedSampler.Sample(sampler.text("height").toInt())
            else -> error("Unknown fixture sampler")
        },
        getValue("children").jsonArray.map {
            SharedChild(it.jsonObject.text("orbit").toLong(), it.jsonObject.getValue("ring").jsonObject.expectedRing())
        }
    )
}

private fun JsonObject.checkRings(decoded: DecodedShare) {
    val expected = getValue("rings").jsonArray.map { it.jsonObject.expectedRing() }
    val (kind, actual) = decoded.data
    check(expected == actual)
    check(shareData(kind.player, kind.group, actual.map { it.toEditor() }) == decoded.data)
}

private inline fun rejected(action: () -> Unit) {
    try {
        action()
        error("Accepted malformed BAH1 input")
    } catch (_: IllegalArgumentException) {
        // The decoder must not leak e.g. a buffer underflow or an indexing exception.
    }
}

private fun checkStandard(vector: JsonObject) {
    val code = vector.text("code")
    val decoded = standard.decode(code)
    val (kind, body) = Bah1Envelope.unpack(code)
    check(kind == decoded.data.kind && kind.header == "BAH1.${vector.text("kind")}.")
    check(code.length == vector.text("length").toInt())
    check(decoded.skippedFields == 0 && hex.formatHex(body) == vector.text("bodyHex"))
    vector.checkRings(decoded)
    val (writtenKind, written) = Bah1Envelope.unpack(standard.encode(decoded.data))
    check(writtenKind == kind && body.contentEquals(written))
    // These have a valid checksum, so every incomplete prefix reaches the node parser.
    for (n in body.indices) {
        val truncated = Bah1Envelope.pack(kind, body.copyOf(n))
        rejected { standard.decode(truncated) }
    }
}

private data class TestWave(val count: Int, val amplitude: Double) : SharedStyle

private fun checkExtensions(examples: JsonArray) {
    val wave = examples[0].jsonObject.text("code")
    val optional = examples[1].jsonObject
    val testOnly = Bah1Codec(styles = BlockTypes(BlockCodec(
        0xff01, TestWave::class.java,
        read = { TestWave(it.u8(), it.double) },
        write = { ByteBuffer.allocate(9).put(it.count.toByte()).putDouble(it.amplitude).array() }
    )))
    val decoded = testOnly.decode(wave)
    check(decoded.data.rings.single().style == TestWave(5, 0.375))
    val written = Bah1Envelope.unpack(testOnly.encode(decoded.data)).second
    check(hex.formatHex(written) == examples[0].jsonObject.text("bodyHex"))
    val withHints = standard.decode(optional.text("code"))
    optional.checkRings(withHints)
    check(withHints.skippedFields == 2)

    val target = PlayerRings().defaultRings()
    val bounds = PlayerRings().ringConstraint()
    val single = RingShare(target, target[0], 3, bounds) { target }
    single.paste { wave }
    check(single.message?.key == "unsupported" && !single.confirm())
    val group = RingShare(target, null, 3, bounds) { target }
    group.paste { optional.text("code") }
    check(group.preview?.skippedFields == 2 && group.confirm())
    check(shareData(true, true, target) == withHints.data)
    val reopened = RingShare(target, null, 3, bounds) { target }
    reopened.paste { standard.encode(withHints.data) }
    check(reopened.preview?.skippedFields == 0)
}

private fun checkInvalid(examples: JsonArray, valid: String) {
    val rings = PlayerRings().defaultRings()
    val before = Json.encodeToString(rings)
    val session = RingShare(rings, rings.first(), 3, PlayerRings().ringConstraint()) { rings }
    for (value in examples) {
        val bad = value.jsonObject
        val reason = bad.text("reason")
        val expected = when (reason) {
            "crc-mismatch" -> "checksum"
            "unknown-version" -> "version"
            "inflate-limit" -> "large"
            "unsupported-sampler", "unknown-required-field" -> "unsupported"
            else -> "invalid"
        }
        session.paste { valid }
        check(session.preview != null)
        session.paste { bad.text("code") }
        check(session.message?.key == expected && session.preview == null && !session.confirm()) {
            "Unexpected handling of $reason: ${session.message?.key}"
        }
        check(Json.encodeToString(rings) == before)
    }
}

private fun checkBounds(single: String) {
    val (kind, body) = Bah1Envelope.unpack(single)
    val ring = standard.decode(single).data.rings.single()
    fun invalid(bytes: ByteArray) = rejected { standard.decode(Bah1Envelope.pack(kind, bytes)) }
    invalid(body.copyOf().apply { this[1] = 24 }) // 3 children
    invalid(body.copyOf().apply { this[2] = 2 })
    invalid(body.copyOf().apply { this[1] = 68 }) // built-in and extended sampler simultaneously
    invalid(body.copyOf().apply { this[1] = -128 } + byteArrayOf(0)) // empty properties
    invalid(body.copyOf().apply { this[1] = -128 } + byteArrayOf(1, 0, 0, 0, 0)) // id zero
    invalid(body + byteArrayOf(0xe1.toByte(), 1, 0, 5, 0, 0)) // group extension on a single
    // A third level must be rejected before descending into the purported next child.
    val parent = body.copyOfRange(1, body.size).apply { this[0] = 8 }
    invalid(byteArrayOf(1) + parent + 0.toByte() + parent + 0.toByte() + parent)
    // Reject noncanonical Base64URL, even when a decoder accepts the payload bytes.
    val alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    check(single.substring(8).length % 4 == 3)
    rejected { standard.decode(single.dropLast(1) + alphabet[alphabet.indexOf(single.last()) + 1]) }
    invalid(body.copyOf().apply { ByteBuffer.wrap(this).putDouble(11, -0.0) })
    invalid(body.copyOf().apply { this[27] = 2; this[28] = 0 }) // illegal short period
    invalid(body.copyOfRange(0, 27) + ByteArray(10) { -1 } + body.copyOfRange(29, body.size))
    rejected { ring.copy(cycle = Long.MIN_VALUE) }
    rejected { ring.copy(cycle = -79) }
    rejected { ring.copy(width = Double.NaN) }
    rejected { SharedStyle.Radar(0.9, 0.1, 1.0) }
    rejected { SharedStyle.Pulse(0.0, 1.0, 34) }
    rejected { standard.encode(ShareData(kind, listOf(ring.copy(sampler = SharedSampler.Sample(2))))) }
    val random = Random(9821)
    for (cycle in listOf(0L, 80L, -80L, -Long.MAX_VALUE, Long.MAX_VALUE) + List(300) { random.nextLong() }) {
        val child = SharedChild(-cycle, ring.copy(cycle = cycle, width = 0.0))
        val item = ring.copy(cycle = cycle, children = listOf(child))
        val data = ShareData(kind, listOf(item))
        check(standard.decode(standard.encode(data)).data == data)
    }
    val maxGroup = ShareData(ShareKind.BEACON_GROUP, List(255) { ring })
    check(standard.decode(standard.encode(maxGroup)).data == maxGroup)
    rejected { standard.encode(maxGroup.copy(rings = maxGroup.rings + ring)) }
    rejected { Bah1Envelope.pack(kind, random.nextBytes(130000)) }
    rejected { Bah1Envelope.pack(kind, ByteArray(262145)) }
    val large = ByteArray(262144)
    check(Bah1Envelope.unpack(Bah1Envelope.pack(kind, large)).second.contentEquals(large))
}

internal fun checkBah1() {
    val file = checkNotNull(ShareKind::class.java.getResourceAsStream("/bah1-vectors.json"))
    val fixtures = Json.parseToJsonElement(file.bufferedReader().use { it.readText() }).jsonObject
    val valid = fixtures.getValue("valid").jsonArray
    val extensions = fixtures.getValue("extensions").jsonArray
    val invalid = fixtures.getValue("invalid").jsonArray
    check(valid.size == 5 && extensions.size == 2 && invalid.size == 18)
    for (item in valid) checkStandard(item.jsonObject)
    val single = valid.first().jsonObject.text("code")
    checkExtensions(extensions)
    checkInvalid(invalid, single)
    checkBounds(single)
    println("BAH1: ${valid.size} standard, ${extensions.size} extension, ${invalid.size} negative vectors passed")
}
