package io.github.u2894638479.bahalo.cache

import io.github.u2894638479.bahalo.Entry
import io.github.u2894638479.bahalo.Entry.logger
import io.github.u2894638479.bahalo.config.JsonFile
import net.fabricmc.loader.api.FabricLoader
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json


@Serializable
@JvmInline
value class BeaconCacheMapMap(
    val map: MutableMap<WorldKey, BeaconCacheMap> = mutableMapOf(),
) : Map<WorldKey, BeaconCacheMap> by map {
    override fun get(key: WorldKey) = map[key] ?: BeaconCacheMap().also { map[key] = it }
    companion object {
        private val json = Json {
            ignoreUnknownKeys = true
            allowStructuredMapKeys = true
        }
        val file get() = FabricLoader.getInstance().configDir.resolve("${Entry.id}-beacon-cache.json").toFile()

        private val storage = JsonFile(file, json, serializer()) { message, error -> logger.error(message, error) }

        var instance = loadInstance()
            private set

        private fun loadInstance() = storage.readOrElse { BeaconCacheMapMap() }

        fun load() { instance = loadInstance() }
        fun save() { storage.save(instance) }
    }
}
