package io.github.u2894638479.bahalo.config

import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import java.io.File
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.NoSuchFileException
import java.nio.file.Path
import java.nio.file.StandardCopyOption.ATOMIC_MOVE
import java.nio.file.StandardCopyOption.REPLACE_EXISTING

/** Preserve the last file on failed writes and keep unreadable input before replacing it. */
internal class JsonFile<T>(
    file: File,
    private val json: Json,
    private val serializer: KSerializer<T>,
    private val copyBackup: (Path, Path) -> Unit = { from, to -> Files.copy(from, to, REPLACE_EXISTING) },
    private val report: (String, Exception) -> Unit
) {
    private val path = file.toPath().toAbsolutePath()
    private var backupKind: String? = null

    fun readOrElse(isV1: ((JsonElement) -> Boolean)? = null, default: () -> T): T {
        backupKind = null
        return try {
            val text = Files.readString(path).removePrefix("\uFEFF")
            if (isV1 == null) return json.decodeFromString(serializer, text)
            // Detect 1.x before ignoreUnknownKeys can silently discard its global settings.
            val root = json.parseToJsonElement(text)
            if (!isV1(root)) return json.decodeFromJsonElement(serializer, root)
            backupKind = "v1"
            default().also { save(it) }
        } catch (_: NoSuchFileException) {
            default()
        } catch (e: Exception) {
            backupKind = "broken"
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
            val kind = backupKind
            if (kind != null && (kind == "v1" || !Files.notExists(target))) {
                // A failed copy must not be followed by overwriting the original.
                val backup = Files.createTempFile(target.parent, "${target.fileName}.$kind-", ".bak")
                try {
                    copyBackup(target, backup)
                    check(Files.mismatch(target, backup) == -1L) { "Incomplete backup of ${target.fileName}" }
                } catch (e: Exception) {
                    Files.deleteIfExists(backup)
                    throw e
                }
            }
            try {
                Files.move(temp, target, ATOMIC_MOVE, REPLACE_EXISTING)
            } catch (_: AtomicMoveNotSupportedException) {
                Files.move(temp, target, REPLACE_EXISTING)
            }
            backupKind = null
            true
        } finally {
            Files.deleteIfExists(temp)
        }
    } catch (e: Exception) {
        report("Cannot save ${path.fileName}", e)
        false
    }
}
