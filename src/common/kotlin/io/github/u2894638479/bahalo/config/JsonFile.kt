package io.github.u2894638479.bahalo.config

import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json
import java.io.File
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.NoSuchFileException
import java.nio.file.StandardCopyOption.ATOMIC_MOVE
import java.nio.file.StandardCopyOption.REPLACE_EXISTING

/** Preserve the last file on failed writes and keep unreadable input before replacing it. */
internal class JsonFile<T>(
    file: File,
    private val json: Json,
    private val serializer: KSerializer<T>,
    private val report: (String, Exception) -> Unit
) {
    private val path = file.toPath().toAbsolutePath()
    private var needsBackup = false

    fun readOrElse(default: () -> T): T {
        needsBackup = false
        return try {
            json.decodeFromString(serializer, Files.readString(path).removePrefix("\uFEFF"))
        } catch (_: NoSuchFileException) {
            default()
        } catch (e: Exception) {
            needsBackup = true
            report("Cannot read ${path.fileName}; using defaults until reload", e)
            default()
        }
    }

    fun save(value: T): Boolean = try {
        val text = json.encodeToString(serializer, value)
        val target = if (Files.isSymbolicLink(path)) path.toRealPath() else path
        val temp = Files.createTempFile(target.parent, "${target.fileName}.", ".tmp")
        try {
            Files.writeString(temp, text)
            if (needsBackup && !Files.notExists(target)) {
                // A failed copy must not be followed by overwriting the original.
                val backup = Files.createTempFile(target.parent, "${target.fileName}.broken-", ".bak")
                try {
                    Files.copy(target, backup, REPLACE_EXISTING)
                } catch (e: Exception) {
                    Files.deleteIfExists(backup)
                    throw e
                }
                needsBackup = false
            }
            try {
                Files.move(temp, target, ATOMIC_MOVE, REPLACE_EXISTING)
            } catch (_: AtomicMoveNotSupportedException) {
                Files.move(temp, target, REPLACE_EXISTING)
            }
            needsBackup = false
            true
        } finally {
            Files.deleteIfExists(temp)
        }
    } catch (e: Exception) {
        report("Cannot save ${path.fileName}", e)
        false
    }
}
