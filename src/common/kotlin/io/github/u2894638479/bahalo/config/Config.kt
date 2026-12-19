package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.Entry
import io.github.u2894638479.bahalo.Entry.logger
import net.fabricmc.loader.api.FabricLoader
import kotlinx.serialization.Serializable
import kotlinx.serialization.Transient
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.doubleOrNull

// 1.x stored a LevelConfig object per level (including the historical "henght" key).
// 2.0 stores lists. Never reset a 2.0 file just because it has an extra legacy key.
internal fun isV1Config(root: JsonElement): Boolean {
    if (root !is JsonObject || "special" in root || "players" in root) return false
    val levels = root["levels"]
    if (levels != null) {
        if (levels !is JsonObject) return false
        if (levels.isNotEmpty()) return levels.all { (key, level) ->
            key.toIntOrNull() != null && level is JsonObject &&
                level.keys.any { it == "level" || it == "rings" || it == "henght" || it == "colorSpacing" }
        }
    }
    // 1.x can save only the settings that were edited, without activating any beacon.
    return listOf("baseAlpha", "spacingAlpha", "spacingCount", "mixWhite", "pulseTail").any {
        val value = root[it]
        value is JsonPrimitive && !value.isString && value.doubleOrNull != null
    }
}

@Serializable
class Config {
    companion object {
        private val json = Json {
            ignoreUnknownKeys = true
            prettyPrint = true
        }
        val file get() = FabricLoader.getInstance().configDir.resolve("${Entry.id}-config.json").toFile()

        private val storage = JsonFile(file, json, serializer()) { message, error -> logger.error(message, error) }

        var instance = loadInstance()
            private set

        private fun loadInstance() = storage.readOrElse(::isV1Config) { Config() }.check()

        fun load() { instance = loadInstance() }
        fun save() {
            instance.roster.flush()
            storage.save(instance.check())
        }
    }

    fun check() = apply {
        levels.check(special.bonus)
        players.check(special.bonus)
    }

    val special = Special()
    val levels = BeaconLevelRings()
    val players = PlayerRings()
    @Transient
    internal val roster = PlayerRoster(players)
}
