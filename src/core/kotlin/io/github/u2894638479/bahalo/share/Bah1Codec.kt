package io.github.u2894638479.bahalo.share

import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.nio.BufferUnderflowException
import java.nio.ByteBuffer

internal class Bah1Codec(
    private val styles: BlockTypes<SharedStyle> = BlockTypes(),
    private val samplers: BlockTypes<SharedSampler> = BlockTypes()
) {
    companion object {
        val standard = Bah1Codec()
        private const val AUTO = 1
        private const val PULSE = 2
        private const val SAMPLE = 4
        private const val OTHER_STYLE = 32
        private const val OTHER_SAMPLER = 64
        private const val FIELDS = 128
        private const val GROUP_FIELDS = 0xe1
    }

    fun encode(data: ShareData): String {
        data.kind.checkCount(data.rings.size)
        val bytes = ByteArrayOutputStream()
        val output = DataOutputStream(bytes)
        output.writeByte(data.rings.size)
        data.rings.forEachIndexed { i, ring ->
            output.node(ring, data.kind.player, 0, (i + 1).toString())
        }
        return Bah1Envelope.pack(data.kind, bytes.toByteArray())
    }

    fun decode(code: String): DecodedShare {
        val (kind, bytes) = Bah1Envelope.unpack(code)
        try {
            return Reader(kind, ByteBuffer.wrap(bytes)).read()
        } catch (_: BufferUnderflowException) {
            throw ShareFailure("invalid")
        }
    }

    private fun DataOutputStream.node(ring: SharedRing, player: Boolean, depth: Int, path: String) {
        checkChildren(path, ring.children.size, depth)
        val style = ring.style
        val sampler = ring.sampler
        require(!player || sampler is SharedSampler.Fixed)
        var flags = (ring.children.size shl 3) or (if (ring.autoSide) AUTO else 0)
        flags = flags or when (style) {
            is SharedStyle.Radar -> 0
            is SharedStyle.Pulse -> PULSE
            else -> OTHER_STYLE
        }
        flags = flags or when (sampler) {
            is SharedSampler.Fixed -> 0
            is SharedSampler.Sample -> SAMPLE
            else -> OTHER_SAMPLER
        }
        writeByte(flags)
        writeByte(ring.sides)
        number(ring.radius)
        number(ring.width)
        number(ring.height)
        period(ring.cycle)
        when (style) {
            is SharedStyle.Radar -> {
                number(style.min)
                number(style.max)
                number(style.length)
            }
            is SharedStyle.Pulse -> {
                number(style.min)
                number(style.max)
                writeByte(style.count)
            }
            else -> styles.write(this, style)
        }
        when (sampler) {
            is SharedSampler.Fixed -> writeInt(sampler.rgba)
            is SharedSampler.Sample -> writeInt(sampler.height)
            else -> samplers.write(this, sampler)
        }
        ring.children.forEachIndexed { i, child ->
            period(child.orbit)
            node(child.ring, player, depth + 1, "$path.${i + 1}")
        }
    }

    private inner class Reader(val kind: ShareKind, val input: ByteBuffer) {
        private var skipped = 0

        fun read(): DecodedShare {
            val count = input.u8()
            kind.checkCount(count)
            val rings = List(count) { node(0, (it + 1).toString()) }
            if (input.hasRemaining()) {
                require(kind.group && input.u8() == GROUP_FIELDS)
                skipped += input.skipFields()
            }
            require(!input.hasRemaining())
            return DecodedShare(ShareData(kind, rings), skipped)
        }

        private fun node(depth: Int, path: String): SharedRing {
            val flags = input.u8()
            val count = (flags ushr 3) and 3
            checkChildren(path, count, depth)
            require(flags and OTHER_STYLE == 0 || flags and PULSE == 0)
            require(flags and OTHER_SAMPLER == 0 || flags and SAMPLE == 0)
            require(!kind.player || flags and (SAMPLE or OTHER_SAMPLER) == 0)
            val sides = input.u8()
            val radius = input.number()
            val width = input.number()
            val height = input.number()
            val cycle = input.period()
            val style = when {
                flags and OTHER_STYLE != 0 -> styles.read(input)
                flags and PULSE != 0 -> SharedStyle.Pulse(input.number(), input.number(), input.u8())
                else -> SharedStyle.Radar(input.number(), input.number(), input.number())
            }
            val sampler = when {
                flags and OTHER_SAMPLER != 0 -> samplers.read(input)
                flags and SAMPLE != 0 -> SharedSampler.Sample(input.int)
                else -> SharedSampler.Fixed(input.int)
            }
            if (flags and FIELDS != 0) skipped += input.skipFields()
            val children = List(count) { i ->
                SharedChild(input.period(), node(depth + 1, "$path.${i + 1}"))
            }
            return SharedRing(flags and AUTO != 0, sides, radius, width, height, cycle, style, sampler, children)
        }
    }
}

private fun DataOutputStream.number(value: Double) = writeDouble(if (value == 0.0) 0.0 else value)

private fun ByteBuffer.number(): Double {
    val value = double
    require(value.isFinite() && value.toRawBits() != Long.MIN_VALUE)
    return value
}

// ZigZag then shortest unsigned LEB128. Shift unsigned even for periods near Long.MAX_VALUE.
private fun DataOutputStream.period(ticks: Long) {
    var bits = (ticks shl 1) xor (ticks shr 63)
    while (bits and -128L != 0L) {
        writeByte(bits.toInt() or 0x80)
        bits = bits ushr 7
    }
    writeByte(bits.toInt())
}

private fun ByteBuffer.period(): Long {
    var bits = 0L
    for (shift in 0..63 step 7) {
        val byte = u8()
        require(shift < 63 || byte == 1)
        bits = bits or ((byte and 127).toLong() shl shift)
        if (byte < 128) {
            require(shift == 0 || byte != 0)
            return (bits ushr 1) xor -(bits and 1L)
        }
    }
    throw ShareFailure("invalid")
}
