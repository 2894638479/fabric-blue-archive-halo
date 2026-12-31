package io.github.u2894638479.bahalo.share

import java.io.DataOutputStream
import java.nio.ByteBuffer

/** Independent, explicitly numbered registries for styles and samplers. No class names on the wire. */
internal class BlockCodec<T : Any>(
    val id: Int,
    val type: Class<T>,
    val read: (ByteBuffer) -> T,
    val write: (T) -> ByteArray
) {
    init { require(id in 2..0xffff) }
    fun encode(value: Any) = write(type.cast(value))
}

internal class BlockTypes<T : Any>(vararg codecs: BlockCodec<out T>) {
    private val byId = codecs.associateBy { it.id }
    private val byType = codecs.associateBy { it.type }

    init { require(byId.size == codecs.size && byType.size == codecs.size) }

    fun write(output: DataOutputStream, value: T) {
        val codec = byType[value.javaClass] ?: throw ShareFailure("unsupported")
        val bytes = codec.encode(value)
        require(bytes.size <= 0xffff)
        output.writeShort(codec.id)
        output.writeShort(bytes.size)
        output.write(bytes)
    }

    fun read(input: ByteBuffer): T {
        val id = input.u16()
        require(id >= 2)
        val payload = input.block()
        val codec = byId[id] ?: throw ShareFailure("unsupported")
        val value = codec.read(payload)
        require(!payload.hasRemaining())
        return value
    }
}

internal fun ByteBuffer.u8() = get().toInt() and 0xff
private fun ByteBuffer.u16() = short.toInt() and 0xffff

private fun ByteBuffer.block(): ByteBuffer {
    val length = u16()
    require(length <= remaining())
    val payload = slice(position(), length).asReadOnlyBuffer()
    position(position() + length)
    return payload
}

// No extra properties are registered yet. Optional ones are counted for the preview, never retained.
internal fun ByteBuffer.skipFields(): Int {
    val count = u8()
    require(count != 0)
    var previous = 0
    repeat(count) {
        val tag = u16()
        val id = tag and 0x7fff
        require(id > previous)
        previous = id
        block()
        if (tag and 0x8000 != 0) throw ShareFailure("unsupported")
    }
    return count
}
