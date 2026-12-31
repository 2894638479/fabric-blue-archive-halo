package io.github.u2894638479.bahalo.share

import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.util.Base64
import java.util.zip.CRC32
import java.util.zip.DataFormatException
import java.util.zip.Deflater
import java.util.zip.DeflaterOutputStream
import java.util.zip.Inflater

/** See docs/BAH1.md. CRC covers the kind as well as the uncompressed bytes. */
internal object Bah1Envelope {
    private const val MAX_BODY = 256 * 1024
    private const val MAX_TEXT = 128 * 1024
    private val encoder = Base64.getUrlEncoder().withoutPadding()

    private fun checksum(kind: ShareKind, body: ByteArray): Int = CRC32().apply {
        update(kind.header.toByteArray(Charsets.US_ASCII))
        update(body)
    }.value.toInt()

    fun pack(kind: ShareKind, body: ByteArray): String {
        if (body.size > MAX_BODY) throw ShareFailure("large")
        val compressed = ByteArrayOutputStream()
        val deflater = Deflater(Deflater.BEST_COMPRESSION, true)
        try {
            DeflaterOutputStream(compressed, deflater).use { it.write(body) }
        } finally {
            deflater.end()
        }
        compressed.write(ByteBuffer.allocate(4).putInt(checksum(kind, body)).array())
        val code = kind.header + encoder.encodeToString(compressed.toByteArray())
        if (code.length > MAX_TEXT) throw ShareFailure("large")
        return code
    }

    fun unpack(code: String): Pair<ShareKind, ByteArray> {
        if (code.length > MAX_TEXT) throw ShareFailure("large")
        val text = code.filterNot { it == ' ' || it == '\t' || it == '\r' || it == '\n' }
        val version = text.substringBefore('.')
        if (version != "BAH1" && version.startsWith("BAH") && version.length > 3 &&
            version.drop(3).all { it in '0'..'9' } && '.' in text) throw ShareFailure("version")
        val kind = ShareKind.entries.firstOrNull { text.startsWith(it.header) }
            ?: throw ShareFailure("invalid")
        val payload = text.substring(kind.header.length)
        val bytes = Base64.getUrlDecoder().decode(payload)
        // Java accepts both '=' padding and nonzero unused bits. Neither is canonical.
        require(bytes.size > 4 && encoder.encodeToString(bytes) == payload)
        val body = inflate(bytes, bytes.size - 4)
        val expected = ByteBuffer.wrap(bytes, bytes.size - 4, 4).int
        if (checksum(kind, body) != expected) throw ShareFailure("checksum")
        return kind to body
    }

    private fun inflate(bytes: ByteArray, size: Int): ByteArray {
        val inflater = Inflater(true)
        try {
            inflater.setInput(bytes, 0, size)
            val output = ByteArrayOutputStream()
            val buffer = ByteArray(8192)
            while (!inflater.finished()) {
                val count = inflater.inflate(buffer)
                require(count > 0 || inflater.finished())
                if (output.size() > MAX_BODY - count) throw ShareFailure("large")
                output.write(buffer, 0, count)
            }
            require(inflater.remaining == 0)
            return output.toByteArray()
        } catch (_: DataFormatException) {
            throw ShareFailure("invalid")
        } finally {
            inflater.end()
        }
    }
}
