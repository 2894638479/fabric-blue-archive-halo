package io.github.u2894638479.bahalo.config

import java.io.ByteArrayOutputStream
import java.nio.charset.CharacterCodingException
import java.util.Base64
import java.util.zip.DataFormatException
import java.util.zip.Deflater
import java.util.zip.Inflater

/** Compression helpers for the legacy raw-DEFLATE, URL-safe Base64 share format. */
internal object ShareCompression {
    private const val MAX_JSON_BYTES = 256 * 1024
    private const val MAX_ENCODED_CHARS = 384 * 1024

    class TooLarge : IllegalArgumentException()

    fun encode(json: String): String {
        val input = json.encodeToByteArray()
        if (input.size > MAX_JSON_BYTES) throw TooLarge()

        val deflater = Deflater(Deflater.BEST_COMPRESSION, true)
        try {
            deflater.setInput(input)
            deflater.finish()
            val output = ByteArrayOutputStream()
            val buffer = ByteArray(8192)
            while (!deflater.finished()) {
                val count = deflater.deflate(buffer)
                if (count <= 0) throw IllegalArgumentException("Invalid compression state")
                output.write(buffer, 0, count)
            }
            return Base64.getUrlEncoder().withoutPadding().encodeToString(output.toByteArray())
        } finally {
            deflater.end()
        }
    }

    fun decode(code: String): String {
        if (code.length > MAX_ENCODED_CHARS) throw TooLarge()
        val compact = buildString(code.length) {
            for (char in code) {
                if (!char.isWhitespace()) append(char)
            }
        }
        val compressed = Base64.getUrlDecoder().decode(compact)
        val inflater = Inflater(true)
        try {
            inflater.setInput(compressed)
            val output = ByteArrayOutputStream()
            val buffer = ByteArray(8192)
            while (!inflater.finished()) {
                val count = try {
                    inflater.inflate(buffer)
                } catch (_: DataFormatException) {
                    throw IllegalArgumentException("Invalid share code")
                }
                if (count > 0) {
                    if (output.size() > MAX_JSON_BYTES - count) throw TooLarge()
                    output.write(buffer, 0, count)
                } else if (!inflater.finished()) {
                    throw IllegalArgumentException("Invalid share code")
                }
            }
            if (inflater.remaining != 0) throw IllegalArgumentException("Invalid share code")
            return try {
                output.toByteArray().decodeToString(throwOnInvalidSequence = true)
            } catch (_: CharacterCodingException) {
                throw IllegalArgumentException("Invalid share code")
            }
        } finally {
            inflater.end()
        }
    }
}
