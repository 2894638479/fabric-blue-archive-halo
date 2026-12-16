package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.Entry
import io.github.u2894638479.bahalo.Entry.logger
import net.fabricmc.loader.api.FabricLoader
import kotlinx.serialization.Serializable
import kotlinx.serialization.Transient
import kotlinx.serialization.json.Json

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

        private fun loadInstance() = storage.readOrElse { Config() }.check()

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
